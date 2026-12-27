#!/usr/bin/env python3
"""FOX MEDIA orchestration core: durable DAG state, retries and resumable checkpoints.

This module schedules metadata-level work only. It never publishes, deploys, spends,
deletes source assets, or starts an external render unless a separately reviewed
adapter is explicitly invoked by an operator.
"""
from __future__ import annotations
import json, sqlite3, time, uuid
from pathlib import Path
from typing import Iterable

STATUSES = {"PENDING", "READY", "RUNNING", "SUCCEEDED", "FAILED", "BLOCKED"}
TERMINAL = {"SUCCEEDED", "BLOCKED"}

class OrchestratorError(RuntimeError): pass

class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        with self._db() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS jobs(
              job_id TEXT PRIMARY KEY, content_id TEXT NOT NULL, version TEXT NOT NULL,
              status TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS tasks(
              task_id TEXT PRIMARY KEY, job_id TEXT NOT NULL, name TEXT NOT NULL,
              adapter TEXT NOT NULL, payload TEXT NOT NULL, status TEXT NOT NULL,
              attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL DEFAULT 2,
              checkpoint TEXT, output TEXT, error TEXT, lease_until REAL,
              created REAL NOT NULL, updated REAL NOT NULL,
              UNIQUE(job_id,name), FOREIGN KEY(job_id) REFERENCES jobs(job_id));
            CREATE TABLE IF NOT EXISTS dependencies(
              task_id TEXT NOT NULL, depends_on TEXT NOT NULL,
              PRIMARY KEY(task_id,depends_on));
            CREATE TABLE IF NOT EXISTS events(
              event_id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL,
              task_id TEXT, event TEXT NOT NULL, detail TEXT NOT NULL, at REAL NOT NULL);
            """)
    def _db(self):
        db=sqlite3.connect(self.path, timeout=30)
        db.row_factory=sqlite3.Row
        return db
    def create_job(self, content_id: str, version: str, tasks: Iterable[dict]) -> str:
        items=list(tasks)
        if not content_id.startswith("FM-") or not version.strip() or not items:
            raise OrchestratorError("content_id, version and at least one task are required")
        names={x.get("name") for x in items}
        if None in names or len(names)!=len(items): raise OrchestratorError("task names must be unique")
        for t in items:
            if not t.get("adapter"): raise OrchestratorError("every task needs an explicit adapter")
            if int(t.get("max_attempts",2))<1: raise OrchestratorError("max_attempts must be >= 1")
            if not set(t.get("depends_on",[])).issubset(names): raise OrchestratorError("unknown dependency")
        # Cycle check before writing.
        graph={t["name"]:set(t.get("depends_on",[])) for t in items}
        visiting=set(); visited=set()
        def visit(n):
            if n in visiting: raise OrchestratorError("dependency cycle detected")
            if n in visited: return
            visiting.add(n)
            for d in graph[n]: visit(d)
            visiting.remove(n); visited.add(n)
        for n in graph: visit(n)
        now=time.time(); jid=str(uuid.uuid4())
        with self._db() as db:
            db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?)",(jid,content_id,version,"RUNNING",now,now))
            ids={}
            for t in items:
                tid=str(uuid.uuid4()); ids[t["name"]]=tid
                db.execute("""INSERT INTO tasks(task_id,job_id,name,adapter,payload,status,max_attempts,created,updated)
                  VALUES(?,?,?,?,?,'PENDING',?,?,?)""",
                  (tid,jid,t["name"],t["adapter"],json.dumps(t.get("payload",{}),sort_keys=True),
                   int(t.get("max_attempts",2)),now,now))
            for t in items:
                for dep in t.get("depends_on",[]):
                    db.execute("INSERT INTO dependencies VALUES(?,?)",(ids[t["name"]],ids[dep]))
            self._event(db,jid,None,"JOB_CREATED",{"content_id":content_id,"version":version,"task_count":len(items)})
        return jid
    @staticmethod
    def _event(db,jid,tid,event,detail):
        db.execute("INSERT INTO events(job_id,task_id,event,detail,at) VALUES(?,?,?,?,?)",
                   (jid,tid,event,json.dumps(detail,sort_keys=True),time.time()))
    def ready(self, job_id: str):
        with self._db() as db:
            rows=db.execute("""SELECT t.* FROM tasks t WHERE t.job_id=? AND t.status IN ('PENDING','FAILED')
              AND t.attempts<t.max_attempts AND NOT EXISTS(
                SELECT 1 FROM dependencies d JOIN tasks p ON p.task_id=d.depends_on
                WHERE d.task_id=t.task_id AND p.status!='SUCCEEDED') ORDER BY t.created""",(job_id,)).fetchall()
            return [dict(r) for r in rows]
    def claim(self, task_id: str, lease_seconds: int=900):
        if not isinstance(lease_seconds, int) or isinstance(lease_seconds, bool) or lease_seconds < 1:
            raise OrchestratorError("lease_seconds must be a positive integer")
        now=time.time()
        with self._db() as db:
            # Serialize claimers before reading state; a read-then-write without
            # this lock could let two workers claim the same PENDING task.
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT * FROM tasks WHERE task_id=?",(task_id,)).fetchone()
            if not row: raise OrchestratorError("unknown task")
            if row["status"] not in ("PENDING","FAILED","READY") or row["attempts"] >= row["max_attempts"]:
                raise OrchestratorError("task is not claimable")
            blocked=db.execute("""SELECT COUNT(*) n FROM dependencies d JOIN tasks p ON p.task_id=d.depends_on
                                  WHERE d.task_id=? AND p.status!='SUCCEEDED'""",(task_id,)).fetchone()["n"]
            if blocked: raise OrchestratorError("dependencies are not complete")
            changed=db.execute("""UPDATE tasks SET status='RUNNING',attempts=attempts+1,
                                  lease_until=?,updated=? WHERE task_id=? AND status IN ('PENDING','FAILED','READY')
                                  AND attempts < max_attempts""",(now+lease_seconds,now,task_id)).rowcount
            if changed != 1: raise OrchestratorError("task was claimed by another worker")
            self._event(db,row["job_id"],task_id,"TASK_CLAIMED",{"attempt":row["attempts"]+1})
    def checkpoint(self, task_id: str, checkpoint: dict):
        self._set_running(task_id,"checkpoint",checkpoint,"CHECKPOINT_SAVED")
    def complete(self, task_id: str, output: dict):
        self._set_running(task_id,"output",output,"TASK_SUCCEEDED",status="SUCCEEDED")
    def fail(self, task_id: str, error: str, retryable: bool=True):
        with self._db() as db:
            row=db.execute("SELECT * FROM tasks WHERE task_id=?",(task_id,)).fetchone()
            if not row or row["status"]!="RUNNING": raise OrchestratorError("only a running task can fail")
            status="FAILED" if retryable and row["attempts"]<row["max_attempts"] else "BLOCKED"
            db.execute("UPDATE tasks SET status=?,error=?,lease_until=NULL,updated=? WHERE task_id=?",
                       (status,error[:4000],time.time(),task_id))
            self._event(db,row["job_id"],task_id,"TASK_"+status,{"error":error[:4000]})
            self._refresh_job_status(db,row["job_id"])
    def _set_running(self,task_id,column,value,event,status="RUNNING"):
        if column not in ("checkpoint","output"): raise OrchestratorError("invalid field")
        with self._db() as db:
            row=db.execute("SELECT * FROM tasks WHERE task_id=?",(task_id,)).fetchone()
            if not row or row["status"]!="RUNNING": raise OrchestratorError("task is not running")
            db.execute(f"UPDATE tasks SET {column}=?,status=?,lease_until=NULL,updated=? WHERE task_id=?",
                       (json.dumps(value,sort_keys=True),status,time.time(),task_id))
            self._event(db,row["job_id"],task_id,event,value)
            if status == "SUCCEEDED":
                self._refresh_job_status(db,row["job_id"])
    @staticmethod
    def _refresh_job_status(db, job_id: str):
        rows=db.execute("SELECT status FROM tasks WHERE job_id=?",(job_id,)).fetchall()
        states={r["status"] for r in rows}
        if states and states == {"SUCCEEDED"}:
            status="SUCCEEDED"
        elif "BLOCKED" in states:
            status="BLOCKED"
        else:
            status="RUNNING"
        db.execute("UPDATE jobs SET status=?,updated=? WHERE job_id=?",(status,time.time(),job_id))
    def recover_expired(self, job_id: str):
        now=time.time()
        with self._db() as db:
            rows=db.execute("SELECT * FROM tasks WHERE job_id=? AND status='RUNNING' AND lease_until<?",
                            (job_id,now)).fetchall()
            for r in rows:
                status="FAILED" if r["attempts"]<r["max_attempts"] else "BLOCKED"
                db.execute("UPDATE tasks SET status=?,lease_until=NULL,error='worker lease expired',updated=? WHERE task_id=?",
                           (status,now,r["task_id"]))
                self._event(db,job_id,r["task_id"],"LEASE_EXPIRED",{"next_status":status,"checkpoint":r["checkpoint"]})
            if rows:
                self._refresh_job_status(db,job_id)
            return len(rows)
    def snapshot(self,job_id: str):
        with self._db() as db:
            job=db.execute("SELECT * FROM jobs WHERE job_id=?",(job_id,)).fetchone()
            if not job: raise OrchestratorError("unknown job")
            tasks=[dict(r) for r in db.execute("SELECT * FROM tasks WHERE job_id=? ORDER BY created",(job_id,))]
            return {"job":dict(job),"tasks":tasks}
