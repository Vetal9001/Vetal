"""FM-AUDIT-EXPORT R1.3 — documented test corpus for the secret / personal-data scanner.

Every sample is SYNTHETIC and built at run time (fixed random seed), so no real credential and no string that
looks like one is stored in this public repository. Three groups:

  MUST_DETECT     known formats and structures the scanner is expected to find
  MUST_NOT_FLAG   common harmless text that must not stop an export (false-positive guard)
  KNOWN_MISSES    things the scanner does NOT find, kept here on purpose so the documentation stays honest
  KNOWN_FALSE_POSITIVES  harmless text that IS flagged (export stops; reviewed allowlist entry needed)

Run `python3 tests/scan_corpus.py` to print the coverage table (used for SCANNER_COVERAGE.md).
"""
from __future__ import annotations

import base64
import json
import random
import string
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOL_DIR))
import fmae_scan as S  # noqa: E402

R = random.Random(20261223)
A = string.ascii_letters + string.digits


def rnd(n, alphabet=A):
    return "".join(R.choice(alphabet) for _ in range(n))


def b64url(obj) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")


def luhn_complete(prefix: str, length: int) -> str:
    body = prefix + "".join(R.choice(string.digits) for _ in range(length - len(prefix) - 1))
    for c in string.digits:
        cand = body + c
        total, alt = 0, False
        for ch in reversed(cand):
            d = int(ch)
            if alt:
                d = d * 2 - 9 if d > 4 else d * 2
            total += d
            alt = not alt
        if total % 10 == 0:
            return cand
    raise AssertionError


def iban(country: str, bban: str) -> str:
    num = "".join(str(int(c, 36)) for c in bban + country + "00")
    return f"{country}{98 - int(num) % 97:02d}{bban}"


def spaced(s: str) -> str:
    return " ".join(s[i:i + 4] for i in range(0, len(s), 4))


P = "".join  # join parts so that no complete token literal exists in this file
VISA = luhn_complete("4", 16)
MC = luhn_complete("53", 16)
AMEX = luhn_complete("37", 15)
IBAN_CZ = iban("CZ", "0800" + "".join(R.choice(string.digits) for _ in range(16)))
IBAN_DE = iban("DE", "".join(R.choice(string.digits) for _ in range(18)))


def cz_birth() -> str:  # valid date, divisible by 11, slash form
    base = "855212"  # 12 Feb 1985 (woman: month + 50)
    for t in range(1000):
        tail = f"{R.randrange(0, 1000):03d}"
        for d in string.digits:
            if int(base + tail + d) % 11 == 0:
                return f"{base}/{tail}{d}"
    raise AssertionError


MUST_DETECT = [
    # (id, category, text)
    ("D01", "cloud key", P(["AKIA", rnd(16, string.ascii_uppercase + string.digits)])),
    ("D02", "git token", P(["gh", "p_", rnd(36)])),
    ("D03", "git token", P(["github", "_pat_", rnd(82, A + "_")])),
    ("D04", "AI API key", P(["sk-", "ant-api03-", rnd(80, A + "_-")])),
    ("D05", "AI API key", P(["sk-", "proj-", rnd(48, A + "_-")])),
    ("D06", "cloud key", P(["AI", "za", rnd(35, A + "_-")])),
    ("D07", "chat token", P(["xo", "xb-", rnd(12, string.digits), "-", rnd(24)])),
    ("D08", "payment API key", P(["sk", "_live_", rnd(24)])),
    ("D09", "bot token", P([rnd(9, string.digits), ":AA", rnd(33, A + "_-")])),
    ("D10", "JWT", ".".join([b64url({"alg": "HS256", "typ": "JWT"}), b64url({"sub": rnd(8), "iat": 1700000000}), rnd(43, A + "_-")])),
    ("D11", "private key", P(["-----BEGIN ", "RSA PRIVATE KEY-----"])),
    ("D12", "private key", P(["b3BlbnNzaC1", "rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW"])),
    ("D13", "private key", P(["-----BEGIN PGP ", "PRIVATE KEY BLOCK-----"])),
    ("D14", "private key", P(["PuTTY-User-", "Key-File-3: ssh-ed25519"])),
    ("D15", "URL credentials", P(["postgres://admin:", rnd(14), "@db.internal:5432/app"])),
    ("D16", "hardcoded password", P(["DB_PASS", "WORD = \"", rnd(16), "\""])),
    ("D17", "bearer header", P(["Authorization: ", "Bearer ", rnd(40, A + "._-")])),
    ("D18", "git token", P(["gl", "pat-", rnd(20, A + "_-")])),
    ("D19", "package token", P(["np", "m_", rnd(36)])),
    ("D20", "package token", P(["py", "pi-AgEIcHlwaS5vcmc", rnd(60, A + "_-")])),
    ("D21", "AI API key", P(["h", "f_", rnd(34)])),
    ("D22", "mail API key", P(["S", "G.", rnd(22, A + "_-"), ".", rnd(43, A + "_-")])),
    ("D23", "telephony key", P(["S", "K", rnd(32, "0123456789abcdef")])),
    ("D24", "cloud key", P(["DefaultEndpointsProtocol=https;AccountName=x;Account", "Key=", rnd(86, A + "+/"), "=="])),
    ("D25", "netrc", P(["machine api.example.org login bot ", "password ", rnd(16)])),
    ("D26", "unprefixed key (entropy)", rnd(40, A)),
    ("D27", "unquoted YAML key (entropy)", P(["api_key: ", rnd(32, A)])),
    ("D28", "unprefixed key (entropy)", P(["token=", rnd(40, A + "_-")])),
    ("D29", "e-mail", P(["jan.novak", "@", "seznam.cz"])),
    ("D30", "phone", "+420 777 123 456"),
    ("D31", "IBAN", IBAN_CZ),
    ("D32", "IBAN", spaced(IBAN_DE)),
    ("D33", "payment card", spaced(VISA)),
    ("D34", "payment card", MC),
    ("D35", "payment card", AMEX),
    ("D36", "national ID", cz_birth()),
    ("D37", "GPS", "GPS 50.087451, 14.420671"),
]

MUST_NOT_FLAG = [
    ("N01", "SHA-256 hex", "a3f1" * 16),
    ("N02", "git commit", "73a1e95b8a0b7233ba62a5c5d922fb360698f3dd"),
    ("N03", "UUID", "4fa2c1d0-7b6e-4c1a-9f3e-2d8b5a6c7e9f"),
    ("N04", "data URI image", "src=\"data:image/png;base64," + base64.b64encode(bytes(R.randrange(256) for _ in range(120))).decode() + "\""),
    ("N05", "lockfile SRI", "\"integrity\": \"sha512-" + base64.b64encode(bytes(R.randrange(256) for _ in range(64))).decode() + "\""),
    ("N06", "file name", "videos/DT_2026-12-19_dancing-plague_FM-SH-001_60fps.mp4"),
    ("N07", "file name", "4-audit-sources/FOX_MASTER_RULES_v1.4.md"),
    ("N08", "decimal", "\"t\": 0.2663333333333333, \"u\": 1.4536666666666667"),
    ("N09", "nanosecond time", "mtime_ns 1797972443988568290"),
    ("N10", "placeholder", "password = \"changeme\""),
    ("N11", "placeholder", "api_key: ${API_KEY}"),
    ("N12", "doc e-mail", "contact: someone@example.com"),
    ("N14", "card fails Luhn", VISA[:-1] + str((int(VISA[-1]) + 1) % 10)),
    ("N15", "impossible birth date", "851340/1234"),
    ("N16", "identifier", "ThisIsAVeryLongIdentifierNameForTesting123"),
    ("N17", "prose", "The detector should not stop exports for ordinary sentences like this one."),
    ("N18", "Python code", "def classify_and_scan(path: Path, rel: str, cfg: dict, allow: list) -> tuple:"),
    ("N19", "ISBN / order no.", "ISBN 978-80-7432-123-4, order 2026-000123"),
    ("N20", "version", "FM-AUDIT-EXPORT 1.3.0-R1.2.1 (manifest_format 3)"),
    ("N21", "JWT-like dotted names", "fmae_integrity.check_deep_complete.verify_parts"),
    ("N22", "hex key without keyword", "deadbeefcafebabe0123456789abcdef"),
]

KNOWN_MISSES = [
    ("M01", "low-entropy password in prose", "the wifi password is hunter2"),
    ("M02", "hex-encoded secret without keyword", "4f9a" + "".join(R.choice("0123456789abcdef") for _ in range(60))),
    ("M03", "personal name", "Jan Novák"),
    ("M04", "postal address", "Vinohradská 12, 120 00 Praha 2"),
    ("M05", "birth date", "born 12.03.1985"),
    ("M06", "secret split over two lines", P(["key = \"", rnd(10), "\"\nkey += \"", rnd(10), "\""])),
    ("M07", "short random key", rnd(20, A)),
]

KNOWN_FALSE_POSITIVES = [  # flagged although harmless; accepted because a stop is the safe direction (fail closed)
    ("F01", "IBAN-shaped string with wrong check digits (regex layer)", "CZ00" + IBAN_CZ[4:]),
    ("F02", "base64 of English text (entropy layer)", base64.b64encode(b"This is plain English text, encoded as base64 for transport.").decode()),
]


def scan(text: str, detectors=True) -> list[dict]:
    old = S.DETECTORS_ENABLED
    S.DETECTORS_ENABLED = detectors
    try:
        return S.scan_lines(text.splitlines(), "corpus.txt", [])
    finally:
        S.DETECTORS_ENABLED = old


def evaluate() -> dict:
    rows = []
    for group, items in (("MUST_DETECT", MUST_DETECT), ("MUST_NOT_FLAG", MUST_NOT_FLAG), ("KNOWN_MISSES", KNOWN_MISSES),
                         ("KNOWN_FALSE_POSITIVES", KNOWN_FALSE_POSITIVES)):
        for i, cat, text in items:
            f = scan(text)
            layers = sorted({x["layer"] for x in f})
            rows.append({"id": i, "group": group, "category": cat, "detected": bool(f), "layers": layers,
                         "rules": sorted({x["rule"] for x in f}),
                         "regex_only": bool(scan(text, detectors=False))})
    det = [r for r in rows if r["group"] == "MUST_DETECT"]
    neg = [r for r in rows if r["group"] == "MUST_NOT_FLAG"]
    mis = [r for r in rows if r["group"] == "KNOWN_MISSES"]
    return {"rows": rows,
            "tp": sum(r["detected"] for r in det), "fn": sum(not r["detected"] for r in det),
            "fp": sum(r["detected"] for r in neg), "tn": sum(not r["detected"] for r in neg),
            "regex_only_tp": sum(r["regex_only"] for r in det),
            "known_misses_detected": [r["id"] for r in mis if r["detected"]],
            "known_fp_not_flagged": [r["id"] for r in rows if r["group"] == "KNOWN_FALSE_POSITIVES" and not r["detected"]]}


def table(ev: dict) -> str:
    out = ["| ID | Group | Category | Detected | Layer(s) | Rule(s) | Regex layer alone |", "|---|---|---|---|---|---|---|"]
    for r in ev["rows"]:
        out.append(f"| {r['id']} | {r['group']} | {r['category']} | {'yes' if r['detected'] else 'no'} | {', '.join(r['layers']) or '-'} | "
                   f"{', '.join(r['rules']) or '-'} | {'yes' if r['regex_only'] else 'no'} |")
    return "\n".join(out)


if __name__ == "__main__":
    ev = evaluate()
    print(table(ev))
    print(f"\nMUST_DETECT: {ev['tp']} detected, {ev['fn']} missed (regex layer alone: {ev['regex_only_tp']})")
    print(f"MUST_NOT_FLAG: {ev['fp']} false positives, {ev['tn']} clean")
    print(f"KNOWN_MISSES detected anyway: {ev['known_misses_detected']}")
    print(f"KNOWN_FALSE_POSITIVES no longer flagged: {ev['known_fp_not_flagged']}")
