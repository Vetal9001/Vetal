#!/usr/bin/env python3
"""FQ-04: read-only collection of primary evidence (GET requests and SELECT statements only), sanitized.

  CF_ACCOUNT_ID=... CF_D1_ID=... python3 quality/collect_evidence.py --out DIR   (needs Cloudflare and GitHub access)

Account id, database id, secret values, chat ids and row contents are never written. Each file records the UTC time,
the endpoint or command, and the result; INDEX.json holds the SHA-256 of every file.
"""
import argparse, datetime as dt, hashlib, json, os, pathlib, re, subprocess, urllib.request

API = "https://api.cloudflare.com/client/v4"
REPO = "vetal9001/vetal"


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cf(path, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": "Bearer " + os.environ.get("CF_API_TOKEN", "dummy"), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def gh(path):
    p = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    try:
        return json.loads(p.stdout)
    except ValueError:
        return {"error": p.stderr.strip()[:200]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    out = pathlib.Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    acct, db = os.environ["CF_ACCOUNT_ID"], os.environ["CF_D1_ID"]
    root = pathlib.Path(__file__).resolve().parent.parent
    index = []

    def save(eid, goal, source, result, hidden="nothing"):
        f = out / f"{eid}.json"
        f.write_text(json.dumps(dict(id=eid, goal=goal, source=source, utc=now(), hidden=hidden, result=result), indent=1) + "\n")
        index.append(dict(id=eid, file=f.name, sha256=hashlib.sha256(f.read_bytes()).hexdigest()))

    script = cf(f"/accounts/{acct}/workers/scripts/noct-desk/content/v2").decode("utf-8", "replace").replace("\r\n", "\n")
    desk = subprocess.run(["git", "show", "d259a10:noct-desk/src/desk.js"], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
    save("E01-deployed-code", "which desk.js runs in production", "GET /accounts/{account}/workers/scripts/noct-desk/content/v2",
         dict(contains_desk_js_of_d259a10_verbatim=desk in script, sha256_of_response_text=hashlib.sha256(script.encode()).hexdigest()),
         "account id; script text not stored")

    s = json.loads(cf(f"/accounts/{acct}/workers/scripts/noct-desk/settings"))["result"]
    keep = ("PUBLISH_ENABLED", "BOT_ENABLED", "SETUP_MODE")
    save("E02-worker-bindings", "production switches and which secrets exist", "GET .../workers/scripts/noct-desk/settings",
         [dict(name=b["name"], type=b["type"], **({"value": b.get("text")} if b["name"] in keep else {})) for b in s["bindings"]],
         "secret values, ids and all other variable values")

    def q(sql):
        assert sql.lstrip().upper().startswith("SELECT"), sql
        r = json.loads(cf(f"/accounts/{acct}/d1/database/{db}/query", {"sql": sql}))["result"][0]
        return r["results"], {k: r["meta"].get(k) for k in ("rows_read", "rows_written", "changes")}

    queries = {
        "inbox": "SELECT status, COUNT(*) n FROM inbox GROUP BY status",
        "drafts": "SELECT status, COUNT(*) n FROM drafts GROUP BY status",
        "outbox": "SELECT class, status, COUNT(*) n FROM outbox GROUP BY class, status",
        "explicit_indexes": "SELECT COUNT(*) n FROM sqlite_master WHERE type='index' AND sql IS NOT NULL",
        "paused": "SELECT value FROM settings WHERE key='paused'",
        "heartbeats": "SELECT id, status FROM outbox WHERE id LIKE 'hb:%' OR id LIKE 'cp:%' ORDER BY id DESC LIMIT 8",
    }
    res = {}
    for k, sql in queries.items():
        rows, meta = q(sql)
        res[k] = dict(sql=sql, rows=rows, meta=meta)
    save("E03-d1-counts", "production database state", "POST .../d1/database/{database}/query (SELECT only)", res, "account and database ids")

    rows, meta = q("SELECT seq, ts, actor, action, draft_id, detail, prev_hash, hash FROM audit_log ORDER BY seq")
    prev, bad = "GENESIS", []
    for i, r in enumerate(rows, 1):
        h = hashlib.sha256("|".join([prev, str(r["seq"]), r["ts"], r["actor"], r["action"], r["draft_id"] or "", r["detail"] or ""]).encode()).hexdigest()
        if r["seq"] != i or r["prev_hash"] != prev or r["hash"] != h:
            bad.append(r["seq"])
        prev = r["hash"]
    dup = len(rows) - len({(r["action"], r["draft_id"], r["detail"], r["ts"]) for r in rows})
    save("E04-audit-chain", "hash chain of the production audit log, recomputed", "POST .../query (SELECT only), recomputed locally",
         dict(rows=len(rows), broken_at=bad, duplicate_rows=dup, last_hash_prefix=prev[:16], meta=meta), "row contents")

    today = now()[:10]
    gq = {"query": '{viewer{accounts(filter:{accountTag:"%s"}){d1AnalyticsAdaptiveGroups(limit:10,filter:{date_geq:"%s"},orderBy:[date_ASC]){sum{rowsRead rowsWritten}dimensions{date}}}}}'
          % (acct, (dt.date.fromisoformat(today) - dt.timedelta(days=2)).isoformat())}
    g = json.loads(cf("/graphql", gq))
    save("E05-d1-usage", "account-wide D1 usage against free limits (5,000,000 read, 100,000 written per day)", "POST /graphql d1AnalyticsAdaptiveGroups",
         g["data"]["viewer"]["accounts"][0]["d1AnalyticsAdaptiveGroups"] if g.get("data") else g.get("errors"), "account id")

    repo = gh(f"repos/{REPO}")
    save("E06-repository", "visibility and security settings", f"gh api repos/{REPO}",
         {k: repo.get(k) for k in ("private", "default_branch", "security_and_analysis")})
    b = gh(f"repos/{REPO}/branches/{repo.get('default_branch', 'master')}")
    save("E07-branch-protection", "is the default branch protected", f"gh api repos/{REPO}/branches/{{default}}", {"protected": b.get("protected"), "sha": (b.get("commit") or {}).get("sha")})
    pulls = gh(f"repos/{REPO}/pulls?state=all&per_page=100")
    save("E08-pull-requests", "open and merged pull requests", f"gh api repos/{REPO}/pulls?state=all",
         [dict(number=p["number"], state=p["state"], draft=p["draft"], merged_at=p["merged_at"], head=p["head"]["sha"], base=p["base"]["ref"]) for p in pulls])
    (out / "INDEX.json").write_text(json.dumps(index, indent=1) + "\n")
    print("\n".join(f"{i['id']} {i['sha256'][:16]}" for i in index))


if __name__ == "__main__":
    main()
