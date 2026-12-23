"""FM-AUDIT-EXPORT R1.3 — second, independent detection layer for secrets and personal data.

The first layer is the regex rule list in fmae_scan.py (known formats and keywords). This module looks at the
same text with methods that do not depend on those patterns:

  entropy   : long random-looking tokens (Shannon entropy over the token's characters), with character-class
              and context filters to keep hashes, UUIDs, identifiers and embedded media out.
  checksum  : numbers that pass a real check-digit test: payment cards (Luhn + issuer prefix), IBAN (ISO 13616
              mod 97, country length), Czech/Slovak birth numbers (date + mod 11).
  structure : tokens that decode to a known secret structure: JWT (base64url JSON header with "alg"),
              OpenSSH private key body ("openssh-key-v1"), PuTTY private key file, PGP private key block.

No detector is perfect. Known false negatives and the measured false-positive rate on the documented corpus and
on real project files are in SCANNER_COVERAGE.md. A finding stops the export (fail closed), exactly like a regex
finding; an allowlist entry (path + rule [+ line]) is the only way to accept a reviewed false positive.
"""
from __future__ import annotations

import base64
import binascii
import datetime as dt
import json
import math
import re
from collections import Counter

TOKEN = re.compile(r"(?<![A-Za-z0-9+/_\-])[A-Za-z0-9+/_\-]{32,200}={0,2}(?![A-Za-z0-9+/=_\-])")
HEXISH = re.compile(r"[0-9a-f\-]+|[0-9A-F\-]+")  # single-case only: real hashes and UUIDs never mix case
DIGIT_RUN = re.compile(r"(?<![\d\-.,])(?:\d[ \-]?){12,18}\d(?![\d\-]|[.,]\d)")
IBAN_CAND = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){10,30}\b")
CZ_BIRTH = re.compile(r"(?<!\d)(\d{2})(\d{2})(\d{2})/(\d{3,4})(?!\d)")
JWT_CAND = re.compile(r"(?<![A-Za-z0-9_\-])([A-Za-z0-9_\-]{8,})\.([A-Za-z0-9_\-]{8,})\.([A-Za-z0-9_\-]{8,})(?![A-Za-z0-9_\-])")
STRUCT_MARKERS = [
    ("openssh_private_key_body", re.compile("b3BlbnNzaC1" + "rZXktdjE")),      # base64 of "openssh-key-v1\0" (split: no self-match)
    ("putty_private_key", re.compile(r"^PuTTY-User-Key-File-\d+:", re.M)),
    ("pgp_private_key_block", re.compile("-----BEGIN PGP " + "PRIVATE KEY BLOCK-----")),
]
IBAN_LEN = {"AT": 20, "BE": 16, "CH": 21, "CZ": 24, "DE": 22, "DK": 18, "ES": 24, "FI": 18, "FR": 27, "GB": 22,
            "HU": 28, "IE": 22, "IT": 27, "LT": 20, "LU": 20, "NL": 18, "NO": 15, "PL": 28, "PT": 25, "RO": 24,
            "SE": 24, "SI": 19, "SK": 24, "UA": 29, "EE": 20, "LV": 21, "HR": 21, "BG": 22, "GR": 27}

WORDLIKE = re.compile(r"[A-Za-z]+\d{0,4}|\d+[A-Za-z]{0,4}|[A-Za-z0-9]{1,3}")  # FM, v1, 60fps, 2026, SH001
CAMEL_WORD = re.compile(r"[A-Z]?[a-z]{3,}")
ENTROPY_MIN = 4.3          # bits per character; random base64 of 32+ chars is ~4.6-5.0, English/identifiers < 4.0
MEDIA_CONTEXT = re.compile(r"(?i)(?:base64,|data:[a-z]+/[a-z0-9.+\-]+;|integrity=[\"']sha\d{3}-)\s*$")


def entropy(s: str) -> float:
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values())


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def _card_issuer(d: str) -> bool:
    n = len(d)
    if d[0] == "4" and n in (13, 16, 19):
        return True
    if n == 16 and (51 <= int(d[:2]) <= 55 or 2221 <= int(d[:4]) <= 2720):
        return True
    if n == 15 and d[:2] in ("34", "37"):
        return True
    if n in (16, 19) and (d.startswith("6011") or d.startswith("65")):
        return True
    return False


def _iban_ok(s: str) -> bool:
    s = s.replace(" ", "")
    if IBAN_LEN.get(s[:2]) != len(s):
        return False
    r = s[4:] + s[:4]
    num = "".join(str(int(c, 36)) for c in r)
    return int(num) % 97 == 1


def _cz_birth_ok(m) -> bool:
    yy, mm, dd, tail = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
    if len(tail) == 3:                       # before 1954: no check digit; date only
        year = 1900 + yy
        if year >= 1954:
            return False
    else:
        if int(m.group(1) + m.group(2) + m.group(3) + tail) % 11 != 0:
            # rare legacy rule: remainder 10 -> check digit 0
            if not (int(m.group(1) + m.group(2) + m.group(3) + tail[:3]) % 11 == 10 and tail[3] == "0"):
                return False
        year = 1900 + yy if yy >= 54 else 2000 + yy
    for off in (0, 50, 20, 70):              # women +50; since 2004 also +20 / +70
        if 1 <= mm - off <= 12:
            try:
                dt.date(year, mm - off, dd)
                return True
            except ValueError:
                return False
    return False


def _b64url_json(seg: str):
    try:
        raw = base64.urlsafe_b64decode(seg + "=" * (-len(seg) % 4))
        return json.loads(raw.decode("utf-8"))
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return None


def detect_line(line: str) -> list[tuple[str, str, str]]:
    """Findings (rule, kind, value) of the independent layer for one line of text."""
    out = []
    for m in TOKEN.finditer(line):
        tok = m.group(0)
        core = tok.rstrip("=")
        if re.match(r"sha(?:1|256|384|512)-", core):      # Subresource-Integrity / lockfile hashes (published)
            continue
        if HEXISH.fullmatch(core):                       # hashes, git SHAs, UUIDs: published identifiers, not secrets
            continue
        if not (re.search(r"[A-Z]", core) and re.search(r"[a-z]", core) and re.search(r"\d", core)):
            continue                                     # identifiers, words, paths
        if MEDIA_CONTEXT.search(line[:m.start()]):
            continue                                     # embedded media / SRI hashes
        if "/" in core and core.count("/") >= 2 and not re.search(r"[+=]", tok):
            continue                                     # path-like (a/b/c)
        parts = [x for x in re.split(r"[\-_/.]", core) if x]
        if sum(len(w) for w in CAMEL_WORD.findall(core)) >= 0.7 * len(core):
            continue                                     # CamelCase / snake identifiers made of words
        if len(parts) > 1 and all(WORDLIKE.fullmatch(x) for x in parts):
            continue                                     # names made of words and numbers (AUDIT-FM-CHAR-001_full_report)
        if entropy(core) >= ENTROPY_MIN:
            out.append(("high_entropy_token", "secret", tok))
    for m in DIGIT_RUN.finditer(line):
        d = re.sub(r"[ \-]", "", m.group(0))
        if re.search(r"(\d)\1{5}", d):                 # 6+ equal digits in a row: computed values, not card numbers
            continue
        if 13 <= len(d) <= 19 and _card_issuer(d) and _luhn(d):
            out.append(("payment_card_luhn", "personal_data", m.group(0)))
    for m in IBAN_CAND.finditer(line):
        if _iban_ok(m.group(0)):
            out.append(("iban_checksum", "personal_data", m.group(0)))
    for m in CZ_BIRTH.finditer(line):
        if _cz_birth_ok(m):
            out.append(("birth_number_cz_sk", "personal_data", m.group(0)))
    for m in JWT_CAND.finditer(line):
        hdr = _b64url_json(m.group(1))
        if isinstance(hdr, dict) and "alg" in hdr:
            out.append(("jwt_structure", "secret", m.group(0)))
    for name, rx in STRUCT_MARKERS:
        for m in rx.finditer(line):
            out.append((name, "secret", m.group(0)))
    return out
