#!/usr/bin/env python3
"""FM-IMG-003 local test suite for fox-image-mcp.
Run against `npm run dev:test` (wrangler dev, fake model, test limits: budget 2000, hard cap 2500, token TTL 60 s).
Writes results to test/results.json. Uses only the Python standard library."""
import base64, concurrent.futures as cf, hashlib, hmac, json, os, re, sys, time, urllib.parse as up
import urllib.request as ur, urllib.error as ue

B = os.environ.get("BASE", "http://localhost:8787")
VARS = dict(l.strip().split("=", 1) for l in open(os.path.join(os.path.dirname(__file__), "..", ".dev.vars")) if "=" in l)
API, EXP, PW, LINK = VARS["API_KEY"], VARS["EXPORT_KEY"], VARS["OWNER_PASSWORD"], VARS["LINK_SECRET"]
RED = "https://claude.ai/api/mcp/auth_callback"
results = []

class NoRedirect(ur.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
opener = ur.build_opener(NoRedirect)

def http(method, path, body=None, headers=None, raw=False):
    url = path if path.startswith("http") else B + path
    data = body if isinstance(body, (bytes, type(None))) else body.encode()
    req = ur.Request(url, data=data, method=method, headers=headers or {})
    try:
        r = opener.open(req, timeout=120)
        return r.status, dict(r.headers), r.read()
    except ue.HTTPError as e:
        return e.code, dict(e.headers), e.read()

def check(group, name, ok, detail=""):
    results.append({"group": group, "test": name, "pass": bool(ok), "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + f"[{group}] {name} {detail if not ok else ''}"[:300])

def rpc(method, params=None, key=API, token=None, rid=1):
    h = {"content-type": "application/json"}
    if key: h["x-api-key"] = key
    if token: h["Authorization"] = "Bearer " + token
    s, hd, b = http("POST", "/mcp", json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}), h)
    return s, (json.loads(b) if b and s == 200 else b)

def tool(name, args=None, **kw):
    s, r = rpc("tools/call", {"name": name, "arguments": args or {}}, **kw)
    res = r["result"]
    return res, (json.loads(res["content"][0]["text"]) if not res.get("isError") and res["content"][0]["text"].startswith(("{", "[")) else res["content"][0]["text"])

def cost(w, h, refs): return -(-w // 512) * -(-h // 512) * 26.05 + refs * 5.37

# ------------------------------------------------------------------ 1. MCP + header auth
s, h, _ = http("POST", "/mcp", "{}", {"content-type": "application/json"})
check("auth", "no credentials -> 401 with OAuth resource_metadata", s == 401 and "resource_metadata" in h.get("WWW-Authenticate", ""), (s, h.get("WWW-Authenticate")))
s, _ = rpc("ping", key="wrong")
check("auth", "wrong x-api-key -> 401", s == 401, s)
s, _ = rpc("ping", key=API[:-1] + "X")
check("auth", "x-api-key differing in last char -> 401", s == 401, s)
s, r = rpc("initialize", {"protocolVersion": "2025-06-18"})
check("mcp", "initialize", s == 200 and r["result"]["protocolVersion"] == "2025-06-18", r)
s, r = rpc("tools/list")
names = [t["name"] for t in r["result"]["tools"]]
check("mcp", "tools/list has 6 tools", names == ["generate_image", "get_usage", "list_images", "approve_image", "get_image_link", "archive_image"], names)
s, _, _ = http("GET", "/mcp", None, {"x-api-key": API})
check("mcp", "GET /mcp -> 405", s == 405, s)

# ------------------------------------------------------------------ 2. refund on model failure
res, out = tool("generate_image", {"prompt": "FAIL", "preset": "draft"})
_, u = tool("get_usage")
check("budget", "failed model call returns reservation (usage stays 0)", res.get("isError") and u["reserved_neurons"] == 0, (out, u["reserved_neurons"]))

# ------------------------------------------------------------------ 3. presets, sizes, inline preview, refs
spent = 0.0
res, ref = tool("generate_image", {"prompt": "ink noir mountain ridge plate", "preset": "ref"}); spent += cost(496, 496, 0)
check("image", "ref 496x496 generated, inline preview present", not res.get("isError") and len(res["content"]) == 2, ref)
res, out = tool("generate_image", {"prompt": "draft with draft as ref", "preset": "draft", "reference_ids": ["0123456789abcdef"]})
check("image", "unknown/non-ref reference rejected", res.get("isError"), out)
res, out = tool("generate_image", {"prompt": "too many refs", "preset": "draft", "reference_ids": [ref["id"]] * 5})
check("image", "5 references rejected", res.get("isError"), out)
res, d1 = tool("generate_image", {"prompt": "draft with one ref", "preset": "draft", "reference_ids": [ref["id"]]}); spent += cost(576, 1024, 1)
check("image", "draft + 1 ref: cost 109.57", not res.get("isError") and d1["reserved_neurons"] == 109.57, d1)
sizes = {}
for preset, w, hh in (("final_lite", 864, 1536), ("final", 1088, 1920)):
    t0 = time.time()
    res, f = tool("generate_image", {"prompt": f"{preset} test frame", "preset": preset}); spent += cost(w, hh, 0)
    dt = time.time() - t0
    ok = not res.get("isError") and f["width"] == w and f["height"] == hh and len(res["content"]) == 1
    s, hd, body = http("GET", f["link"])
    ok2 = s == 200 and body[:2] == b"\xff\xd8" and len(body) == int(w * hh * 0.6)
    sizes[preset] = {"bytes": len(body), "base64_chars": len(body) * 4 // 3, "roundtrip_s": round(dt, 2), "reserved": f["reserved_neurons"]}
    check("image", f"{preset} {w}x{hh}: generated, no inline image, link serves exact bytes", ok and ok2, sizes[preset])
    if preset == "final": final = f
    else: lite = f

# ------------------------------------------------------------------ 4. HMAC links
link = final["link"]; q = up.parse_qs(up.urlparse(link).query); exp = q["exp"][0]; sig = q["sig"][0]; fid = final["id"]
def sign(i, e): return base64.urlsafe_b64encode(hmac.new(LINK.encode(), f"img:{i}:{e}".encode(), hashlib.sha256).digest()).decode().rstrip("=")
check("hmac", "server signature equals independent HMAC-SHA256", sig == sign(fid, exp))
check("hmac", "valid link -> 200", http("GET", link)[0] == 200)
check("hmac", "tampered signature -> 403", http("GET", f"/img/{fid}?exp={exp}&sig={sig[:-1] + ('A' if sig[-1] != 'A' else 'B')}")[0] == 403)
check("hmac", "signature reused for another image -> 403", http("GET", f"/img/{lite['id']}?exp={exp}&sig={sig}")[0] == 403)
check("hmac", "extended expiry with old signature -> 403", http("GET", f"/img/{fid}?exp={int(exp) + 3600}&sig={sig}")[0] == 403)
past = int(time.time()) - 10
check("hmac", "correctly signed but expired -> 403", http("GET", f"/img/{fid}?exp={past}&sig={sign(fid, past)}")[0] == 403)
check("hmac", "missing signature -> 403", http("GET", f"/img/{fid}?exp={exp}")[0] == 403)
check("hmac", "non-integer exp -> 403", http("GET", f"/img/{fid}?exp=1e99&sig={sig}")[0] == 403)
check("hmac", "link TTL is 24 h", abs(int(exp) - time.time() - 24 * 3600) < 120, exp)

# ------------------------------------------------------------------ 5. export for render container + approval
check("export", "no export key -> 401", http("GET", "/export/list")[0] == 401)
check("export", "API key is not an export key -> 401", http("GET", "/export/list", None, {"x-export-key": API})[0] == 401)
check("export", "secret in URL is ignored -> 401", http("GET", f"/export/list?x-export-key={EXP}")[0] == 401)
EH = {"x-export-key": EXP}
s, _, b = http("GET", "/export/list", None, EH)
check("export", "list empty before approval", s == 200 and json.loads(b) == [], b[:100])
check("export", "unapproved image -> 403", http("GET", f"/export/{fid}", None, EH)[0] == 403)
res, out = tool("approve_image", {"id": fid})
check("export", "approve_image", not res.get("isError"), out)
s, _, b = http("GET", "/export/list", None, EH)
check("export", "approved image listed", s == 200 and [x["id"] for x in json.loads(b)] == [fid], b[:120])
s, hd, b = http("GET", f"/export/{fid}", None, EH)
check("export", "export returns stored Base64 unchanged", s == 200 and base64.b64decode(b)[:2] == b"\xff\xd8" and hd.get("X-Image-Mime") == "image/jpeg", (s, hd.get("X-Image-Mime")))
s, _, b = http("POST", f"/export/{fid}/done", b"", EH)
check("export", "mark exported; list empty again", s == 200 and json.loads(http("GET", "/export/list", None, EH)[2]) == [])

# ------------------------------------------------------------------ 6. archive_image restrictions (fake GitHub token, repo does not exist)
res, out = tool("archive_image", {"id": lite["id"], "name": "frame01"})
check("archive", "unapproved image refused", res.get("isError") and "approved" in out, out)
for bad in ("../x", "a/b", "x" * 61, ""):
    res, out = tool("archive_image", {"id": fid, "name": bad})
    check("archive", f"bad name {bad[:12]!r} refused", res.get("isError"), out)
for bad in ("../../etc", "/abs", "a/../b", "a/b/c/d", "a.b"):
    res, out = tool("archive_image", {"id": fid, "name": "ok", "folder": bad})
    check("archive", f"bad folder {bad!r} refused", res.get("isError"), out)
res, out = tool("archive_image", {"id": fid, "name": "frame01"})
check("archive", "GitHub failure releases the path claim (no ghost archive)", res.get("isError") and "HTTP" in out, out)
_, lst = tool("list_images", {"limit": 50})
check("archive", "image not marked archived after failure", all(x["archived"] is None for x in lst if x["id"] == fid))

# ------------------------------------------------------------------ 7. parallel reservation (atomicity)
_, u = tool("get_usage")
base = u["reserved_neurons"]
check("budget", "ledger equals sum of successful generations", abs(base - spent) < 0.01, (base, spent))
c = cost(1088, 1920, 0)
def gen(reserve):
    r, o = tool("generate_image", {"prompt": "parallel frame", "preset": "final", "use_reserve": reserve})
    return not r.get("isError")
for label, reserve, limit in (("budget 2000", False, 2000), ("hard cap 2500 (use_reserve)", True, 2500)):
    _, u = tool("get_usage"); before = u["reserved_neurons"]
    expected = int((limit - before) // c)
    with cf.ThreadPoolExecutor(20) as ex: ok = sum(ex.map(gen, [reserve] * 20))
    _, u = tool("get_usage")
    check("budget", f"20 parallel finals vs {label}: accepted exactly {expected}", ok == expected, (ok, expected))
    check("budget", f"after parallel burst ({label}) reserved <= limit and == before + accepted*cost",
          u["reserved_neurons"] <= limit and abs(u["reserved_neurons"] - (before + ok * c)) < 0.01, u["reserved_neurons"])
_, u = tool("get_usage"); before = u["reserved_neurons"]
res, out = tool("generate_image", {"prompt": "ref after cap", "preset": "ref", "use_reserve": True})
fits = before + cost(496, 496, 0) <= 2500
check("budget", "after the burst, a small image is allowed only if it still fits under the hard cap", (not res.get("isError")) == fits, (before, fits, out if res.get("isError") else "generated"))

# ------------------------------------------------------------------ 8. OAuth 2.1 / PKCE
s, _, b = http("POST", "/oauth/register", json.dumps({"redirect_uris": [RED], "client_name": "Claude", "token_endpoint_auth_method": "none"}), {"content-type": "application/json"})
cid = json.loads(b)["client_id"]
check("oauth", "dynamic client registration", s in (200, 201) and cid, s)
def auth_url(challenge=None, method=None, state="s1"):
    p = {"response_type": "code", "client_id": cid, "redirect_uri": RED, "state": state, "scope": "mcp", "resource": B + "/mcp"}
    if challenge: p["code_challenge"] = challenge
    if method: p["code_challenge_method"] = method
    return "/authorize?" + up.urlencode(p)
ver = base64.urlsafe_b64encode(os.urandom(40)).decode().rstrip("=")
chal = base64.urlsafe_b64encode(hashlib.sha256(ver.encode()).digest()).decode().rstrip("=")
def refused(resp):  # either a local 400 page, or an OAuth error redirect to the client carrying no code
    s, hd, _ = resp; loc = hd.get("Location", "")
    return s == 400 or (s == 302 and "error=invalid_request" in loc and "code=" not in loc)
r_ = http("GET", auth_url()); check("oauth", "authorize without PKCE refused (invalid_request, no code)", refused(r_), (r_[0], r_[1].get("Location", "")[:90]))
r_ = http("GET", auth_url(ver, "plain")); check("oauth", "authorize with PKCE plain refused (invalid_request, no code)", refused(r_), (r_[0], r_[1].get("Location", "")[:90]))
def open_page(ch=chal):
    s, hd, b = http("GET", auth_url(ch, "S256"))
    handle = re.search(rb'name="handle" value="([^"]+)"', b).group(1).decode()
    cookie = "; ".join(c.split(";")[0] for k, c in hd.items() if k.lower() == "set-cookie") if hd else ""
    return s, hd, handle, cookie
s, hd, handle, cookie = open_page()
check("oauth", "S256 page shown with CSP and no framing", s == 200 and "frame-ancestors 'none'" in hd.get("Content-Security-Policy", ""), hd.get("Content-Security-Policy"))
def post(handle, cookie, decision="approve", pw=PW):
    return http("POST", "/authorize", up.urlencode({"handle": handle, "decision": decision, "password": pw}),
                {"content-type": "application/x-www-form-urlencoded", "cookie": cookie})
s, _, _ = post(handle, cookie, pw="wrong-password")
check("oauth", "wrong password -> 401", s == 401, s)
s, hd, handle, cookie = open_page()
s, hd, _ = post(handle, cookie, decision="deny")
check("oauth", "deny -> redirect with access_denied", s == 302 and "error=access_denied" in hd.get("Location", ""), hd.get("Location"))
s, hd, handle, cookie = open_page()
s, hd, _ = post(handle, "", pw=PW)
check("oauth", "approval without the browser-binding cookie refused", s != 302, s)
s, hd, handle, cookie = open_page()
s, hd, _ = post(handle, cookie)
loc = hd.get("Location", "")
code = up.parse_qs(up.urlparse(loc).query).get("code", [""])[0]
check("oauth", "correct password -> code to claude.ai callback", s == 302 and loc.startswith(RED) and code, loc[:60])
s, hd, _ = post(handle, cookie)
check("oauth", "consent handle works only once", s != 302, s)
def token(form):
    s, _, b = http("POST", "/oauth/token", up.urlencode(form), {"content-type": "application/x-www-form-urlencoded"})
    return s, json.loads(b or b"{}")
tf = {"grant_type": "authorization_code", "code": code, "redirect_uri": RED, "client_id": cid, "resource": B + "/mcp"}
s, t = token({**tf, "code_verifier": "wrong" + ver})
check("oauth", "wrong PKCE verifier -> invalid_grant", s == 400 and t.get("error") == "invalid_grant", t)
# the failed attempt may consume/revoke the code (spec allows); start a clean flow
s, hd, handle, cookie = open_page(); s, hd, _ = post(handle, cookie)
code = up.parse_qs(up.urlparse(hd["Location"]).query)["code"][0]
tf["code"] = code
s, t = token({**tf, "code_verifier": ver})
at, rt = t.get("access_token"), t.get("refresh_token")
check("oauth", "token issued (access + refresh), expires_in = 60 in test config", s == 200 and at and rt and t.get("expires_in") == 60, {k: t.get(k) for k in ("token_type", "expires_in", "scope")})
s, r = rpc("tools/list", key=None, token=at)
check("oauth", "bearer token works on /mcp", s == 200 and "result" in r)
s, t2 = token({**tf, "code_verifier": ver})
check("oauth", "authorization code reuse -> invalid_grant", s == 400 and t2.get("error") == "invalid_grant", t2)
s, r = rpc("tools/list", key=None, token=at)
check("oauth", "code reuse revokes the grant (old access token rejected)", s == 401, s)
# fresh grant for refresh / expiry / revocation
s, hd, handle, cookie = open_page(); s, hd, _ = post(handle, cookie)
tf["code"] = up.parse_qs(up.urlparse(hd["Location"]).query)["code"][0]
s, t = token({**tf, "code_verifier": ver}); at, rt = t["access_token"], t["refresh_token"]
s, t3 = token({"grant_type": "refresh_token", "refresh_token": rt, "client_id": cid})
check("oauth", "refresh token -> new access token", s == 200 and t3.get("access_token") and t3["access_token"] != at, s)
at2, rt2 = t3.get("access_token"), t3.get("refresh_token", rt)
s, t4 = token({"grant_type": "refresh_token", "refresh_token": "garbage" + rt, "client_id": cid})
check("oauth", "forged refresh token -> rejected", s in (400, 401), (s, t4.get("error")))
print("waiting 65 s for access-token expiry ...", flush=True); time.sleep(65)
s, _ = rpc("tools/list", key=None, token=at2)
check("oauth", "access token expired after TTL -> 401", s == 401, s)
s, t5 = token({"grant_type": "refresh_token", "refresh_token": rt2, "client_id": cid})
at3 = t5.get("access_token")
check("oauth", "refresh still works after access expiry", s == 200 and at3, s)
check("oauth", "admin revoke without key -> 401", http("POST", "/admin/revoke-all", b"")[0] == 401)
check("oauth", "admin revoke with export key -> 401", http("POST", "/admin/revoke-all", b"", {"x-api-key": EXP})[0] == 401)
s, _, b = http("POST", "/admin/revoke-all", b"", {"x-api-key": API})
check("oauth", "admin revoke-all with API key", s == 200 and json.loads(b)["revoked"] >= 1, b)
s, _ = rpc("tools/list", key=None, token=at3)
check("oauth", "access token rejected after revoke-all", s == 401, s)
s, t6 = token({"grant_type": "refresh_token", "refresh_token": t5.get("refresh_token", rt2), "client_id": cid})
check("oauth", "refresh token rejected after revoke-all", s in (400, 401), (s, t6.get("error")))
# login throttle (last: it locks the current hour)
fails = 1  # one wrong password above
while fails < 5:
    s, hd, handle, cookie = open_page(); post(handle, cookie, pw="nope-nope-nope"); fails += 1
s, hd, handle, cookie = open_page(); s, _, _ = post(handle, cookie)
check("oauth", "after 5 wrong passwords even the right one -> 429", s == 429, s)

json.dump({"sizes": sizes, "results": results}, open(os.path.join(os.path.dirname(__file__), "results.json"), "w"), indent=1)
n = sum(r["pass"] for r in results)
print(f"\n{n}/{len(results)} passed")
sys.exit(0 if n == len(results) else 1)
