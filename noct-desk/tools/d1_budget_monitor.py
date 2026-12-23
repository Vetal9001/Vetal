#!/usr/bin/env python3
"""Account-wide D1 budget monitor for the real-D1 harness (FM-SYS-001 R5). Read-only unless --arm is given.

Reads today's (UTC) rows read/written for EVERY D1 database of the account from Cloudflare GraphQL analytics.
--arm TEST_DB_ID: while both totals are below the limits, set control.allow_until = now + 20 min IN THE TEST DATABASE
(the harness stops by itself when that time passes). Never pass the production database id: it is refused.
Exit codes: 0 below limits, 2 limit reached, 3 cannot read analytics (fail closed: do not arm).
Analytics lag by some minutes; the limits keep a margin for that.
"""
import argparse, datetime as dt, json, os, sys, urllib.request

ACCOUNT_LIMIT = {"rowsWritten": 60_000, "rowsRead": 3_000_000}
PRODUCTION_DB = "73250067-de81-417c-8772-7043468db076"
API = "https://api.cloudflare.com/client/v4"


def call(path, body):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + os.environ.get("CF_API_TOKEN", "dummy"),
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def totals(account, day):
    q = ('query{viewer{accounts(filter:{accountTag:"%s"}){d1AnalyticsAdaptiveGroups(limit:100,filter:{date:"%s"})'
         '{sum{rowsRead rowsWritten}}}}}') % (account, day)
    r = call("/graphql", {"query": q})
    if r.get("errors"):
        raise RuntimeError(r["errors"])
    groups = r["data"]["viewer"]["accounts"][0]["d1AnalyticsAdaptiveGroups"]
    return {k: sum(g["sum"][k] for g in groups) for k in ACCOUNT_LIMIT}


def over(t):
    return [k for k, v in ACCOUNT_LIMIT.items() if t[k] >= v]


def main(argv=None, fetch=totals, write=call):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--account", required=True)
    ap.add_argument("--arm", metavar="TEST_DB_ID")
    a = ap.parse_args(argv)
    if a.arm == PRODUCTION_DB:
        print("refused: that is the production database", file=sys.stderr)
        return 3
    now = dt.datetime.now(dt.timezone.utc)
    try:
        t = fetch(a.account, now.date().isoformat())
    except Exception as e:  # fail closed
        print(f"cannot read analytics: {e}", file=sys.stderr)
        return 3
    print(json.dumps({"day": now.date().isoformat(), **t, "over": over(t)}))
    if over(t):
        return 2
    if a.arm:
        until = (now + dt.timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
        write(f"/accounts/{a.account}/d1/database/{a.arm}/query",
              {"sql": "INSERT INTO control (key, value) VALUES ('allow_until', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               "params": [until]})
    return 0


if __name__ == "__main__":
    sys.exit(main())
