#!/usr/bin/env python3
"""Local integration run of NOCT Desk in the real Workers runtime (workerd) with a local D1. No account, no network
calls to Cloudflare or Telegram. This is NOT Cloudflare production D1 and NOT real Telegram.

Usage:  WRANGLER=/path/to/wrangler python3 test-local/run_local.py [--harness]
--harness also runs the whole concurrency plan of test-d1/ (540 rounds) on a second, fresh local database.
"""
import json, os, pathlib, shutil, signal, sqlite3, subprocess, sys, tempfile, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
WRANGLER = os.environ.get("WRANGLER", "wrangler")
PORT = int(os.environ.get("PORT", "8791"))
ENV = {**os.environ, "WRANGLER_SEND_METRICS": "false", "NO_PROXY": "localhost,127.0.0.1", "no_proxy": "localhost,127.0.0.1", "CI": "true"}
OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({}))
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"), flush=True)


class Server:
    def __init__(self, state):
        self.state, self.p = state, None

    def sql_file(self, f):
        subprocess.run([WRANGLER, "d1", "execute", "noct-desk-local", "--local", "--persist-to", self.state, "-c",
                        str(HERE / "wrangler.toml"), "--file", str(f)], check=True, env=ENV, capture_output=True, timeout=120)

    def start(self):
        self.log = open(os.path.join(self.state, "dev.log"), "a")
        self.p = subprocess.Popen([WRANGLER, "dev", "-c", str(HERE / "wrangler.toml"), "--local", "--port", str(PORT),
                                   "--persist-to", self.state], env=ENV, stdout=self.log, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, start_new_session=True)
        for _ in range(90):
            try:
                self.req("/nothing")
                return
            except urllib.error.HTTPError:
                return
            except Exception:
                time.sleep(1)
        raise SystemExit("wrangler dev did not start, see " + self.state + "/dev.log")

    def stop(self, sig=signal.SIGTERM):
        if self.p:
            os.killpg(self.p.pid, sig)  # only the process group started above
            self.p.wait(timeout=30)
            self.p = None
            time.sleep(1)

    def req(self, path, body=None, headers=None, timeout=600):
        r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=None if body is None else json.dumps(body).encode(),
                                   headers=headers or {}, method="POST" if body is not None else "GET")
        with OPEN.open(r, timeout=timeout) as resp:
            return resp.status, resp.read()

    def db(self):
        files = [f for f in pathlib.Path(self.state).rglob("*.sqlite") if f.name != "metadata.sqlite"]
        best = None
        for f in files:
            c = sqlite3.connect(f, timeout=30)
            if c.execute("SELECT 1 FROM sqlite_master WHERE name='drafts'").fetchone():
                best = f
            c.close()
        if not best:
            raise SystemExit("local database not found")
        return sqlite3.connect(best, timeout=30, isolation_level=None)

    def q(self, sql, *p):
        c = self.db()
        try:
            return c.execute(sql, p).fetchall()
        finally:
            c.close()


uid = 5000
def nid():
    global uid
    uid += 1
    return uid


def upd_text(text, i=None):
    i = i or nid()
    return {"update_id": i, "message": {"message_id": i, "chat": {"id": 1001, "type": "private"}, "from": {"id": 1001}, "text": text}}


def upd_press(data, i=None):
    i = i or nid()
    return {"update_id": i, "callback_query": {"id": f"cq{i}", "from": {"id": 1001}, "data": data, "message": {"message_id": 1, "chat": {"id": 1001}}}}


SECRET = {"X-Telegram-Bot-Api-Secret-Token": "local_dummy_secret"}


def send(s, u):
    return s.req("/telegram", u, SECRET)[0]


def wait(pred, t=20):
    end = time.time() + t
    while time.time() < end:
        v = pred()
        if v:
            return v
        time.sleep(0.2)
    return pred()


def button(s, draft, op):
    def find():
        for (text,) in s.q("SELECT text FROM stub_calls WHERE method='sendMessage' ORDER BY rowid DESC"):
            for row in json.loads(text).get("reply_markup", {}).get("inline_keyboard", []):
                for b in row:
                    if b["callback_data"].startswith(f"{op}:{draft}:"):
                        return b["callback_data"]
    return wait(find)


def new_draft(s, text):
    u = upd_text(text)
    send(s, u)
    d = f"d{u['update_id']}"
    send(s, upd_press(button(s, d, "a")))
    return d, button(s, d, "c"), u


def status(s, d):
    r = s.q("SELECT status FROM drafts WHERE id=?", d)
    return r[0][0] if r else None


def posts(s, text):
    return sum(1 for (t,) in s.q("SELECT text FROM stub_calls WHERE chat='-100777'") if json.loads(t).get("text") == text)


def chain_ok(s):
    import hashlib
    prev = "GENESIS"
    rows = s.q("SELECT seq, ts, actor, action, draft_id, detail, prev_hash, hash FROM audit_log ORDER BY seq")
    for i, (seq, ts, actor, action, d, detail, ph, h) in enumerate(rows):
        want = hashlib.sha256("|".join([prev, str(seq), ts, actor, action, d or "", detail or ""]).encode()).hexdigest()
        if seq != i + 1 or ph != prev or h != want:
            return False
        prev = h
    return len(rows) > 0


def cron(s):
    return s.req("/__cron")


def age(s, d, minutes=11):
    c = s.db()
    c.execute("UPDATE outbox SET sending_at=strftime('%Y-%m-%dT%H:%M:%fZ','now',?) WHERE draft_id=? AND status='SENDING'", (f"-{minutes} minutes", d))
    c.close()


def fresh():
    state = tempfile.mkdtemp(prefix="noct-local-")
    s = Server(state)
    for f in [ROOT / "schema.sql", ROOT / "test-d1" / "harness_schema.sql", HERE / "stub_schema.sql"]:
        s.sql_file(f)
    return s


def e2e():
    s = fresh()
    s.start()
    try:
        d, c, u = new_draft(s, "local one")
        send(s, u)  # replayed update
        check("E1 replayed message creates one draft", s.q("SELECT COUNT(*) FROM drafts")[0][0] == 1)
        with ThreadPoolExecutor(10) as ex:
            codes = list(ex.map(lambda _: send(s, upd_press(c)), range(10)))
        wait(lambda: s.q("SELECT COUNT(*) FROM inbox WHERE status!='DONE'")[0][0] == 0)
        check("E2 ten concurrent Confirm presses all accepted", codes == [200] * 10, codes)
        applied = s.q("SELECT COUNT(*) FROM audit_log WHERE action='approve_confirm'")[0][0]
        check("E3 exactly one of them approves", applied == 1, applied)
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(lambda _: cron(s), range(8)))
        cron(s)
        check("E4 eight concurrent crons publish once", posts(s, "local one") == 1 and status(s, d) == "PUBLISHED", (posts(s, "local one"), status(s, d)))
        check("E5 wrong secret -> 401, nothing stored", _code(s, upd_text("intruder"), {"X-Telegram-Bot-Api-Secret-Token": "no"}) == 401 and s.q("SELECT COUNT(*) FROM drafts")[0][0] == 1)

        # delayed response: Telegram hangs longer than the client bound
        s.q("INSERT INTO stub_mode VALUES ('hang')")
        d2, c2, _ = new_draft(s, "local two")
        send(s, upd_press(c2))
        wait(lambda: status(s, d2) == "APPROVED")
        t0 = time.time()
        cron(s)
        took = time.time() - t0
        check("E6 hung Telegram call is aborted by the client bound (~8 s)", 6 < took < 30, f"{took:.1f}s")
        check("E7 row stays SENDING, nothing resent", s.q("SELECT status FROM outbox WHERE id=?", f"cron:{d2}:1")[0][0] == "SENDING")
        age(s, d2)
        cron(s)
        cron(s)
        check("E8 after 10 min: UNKNOWN, one attempt only", status(s, d2) == "UNKNOWN" and posts(s, "local two") == 1, (status(s, d2), posts(s, "local two")))

        # process interruption: kill the runtime while a publication is in flight
        d3, c3, _ = new_draft(s, "local three")
        send(s, upd_press(c3))
        wait(lambda: status(s, d3) == "APPROVED")
        with ThreadPoolExecutor(1) as ex:
            f = ex.submit(cron, s)
            wait(lambda: posts(s, "local three") == 1)
            s.stop(signal.SIGKILL)
            f.exception()
        s.start()
        cron(s)
        check("E9 restart after SIGKILL: not resent", posts(s, "local three") == 1, posts(s, "local three"))
        age(s, d3)
        cron(s)
        check("E10 interrupted publication ends UNKNOWN and visible", status(s, d3) == "UNKNOWN", status(s, d3))
        check("E11 audit chain verifies (independent re-computation)", chain_ok(s))

        # database failure: the outbox table disappears for one cron, then returns
        s.q("UPDATE stub_mode SET value='ok'")
        d4, c4, _ = new_draft(s, "local four")
        s.q("UPDATE settings SET value='1' WHERE key='paused'")
        send(s, upd_press(c4))
        wait(lambda: status(s, d4) == "APPROVED")
        s.q("ALTER TABLE outbox RENAME TO outbox_off")
        s.q("UPDATE settings SET value='0' WHERE key='paused'")
        try:
            cron(s)
        except Exception:
            pass
        s.q("ALTER TABLE outbox_off RENAME TO outbox")
        cron(s)
        cron(s)
        check("E12 after a failed cron (table missing) the post goes out once", posts(s, "local four") == 1 and status(s, d4) == "PUBLISHED", (posts(s, "local four"), status(s, d4)))
        check("E13 audit chain still verifies", chain_ok(s))
    finally:
        s.stop()
        shutil.rmtree(s.state, ignore_errors=True)


def _code(s, body, headers):
    try:
        return s.req("/telegram", body, headers)[0]
    except urllib.error.HTTPError as e:
        return e.code


def harness():
    s = fresh()
    s.start()
    try:
        s.q("INSERT INTO control VALUES ('allow_until', '2999-01-01T00:00:00Z')")
        t0 = time.time()
        while True:
            r = json.loads(s.req("/__harness")[1])
            if r["stopped"]:
                break
        rows = s.q("SELECT scenario, COUNT(*), SUM(ok), SUM(crashed), SUM(batch_errors), MAX(read), MAX(written), SUM(read), SUM(written) FROM results GROUP BY scenario")
        for x in rows:
            print(f"     {x[0]}: rounds {x[1]} ok {x[2]} crashed {x[3]} batch_errors {x[4]} max_read {x[5]} max_written {x[6]}")
        n, ok, rd, wr = s.q("SELECT COUNT(*), SUM(ok), SUM(read), SUM(written) FROM results")[0]
        check(f"H1 harness plan in workerd + local D1: {ok}/{n} rounds ok in {time.time() - t0:.0f}s, rows read {rd}, written {wr} (local D1 meta)",
              r["stopped"] == "plan complete" and n == 540 and ok == 540, r)
    finally:
        s.stop()
        shutil.rmtree(s.state, ignore_errors=True)


if __name__ == "__main__":
    e2e()
    if "--harness" in sys.argv:
        harness()
    print(f"RESULT {'PASS' if all(RESULTS) else 'FAIL'} ({sum(RESULTS)}/{len(RESULTS)})")
    sys.exit(0 if all(RESULTS) else 1)
