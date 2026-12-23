# Threat model: actor verification of the FOX DELTA audit history (R1.3)

Status: prototype for independent audit. Baseline promotion stays refused (`BASELINE_PROMOTION_AUTHORIZED = False`)
until the owner decides after that audit. No keys exist yet: the owner and the auditor generate their own.

## What is protected
The audit history (`History`, JSONL) records who did what: CLAUDE builds a package, AUDITOR gives a verdict,
OWNER accepts or waives. Baseline promotion reads only this history. The question is: can a record be trusted
to come from the actor it names, for this package, at this place in the history?

## Mechanism
- Ed25519 signatures (RFC 8032), implemented in `fmae_sign.py` with the Python standard library only.
  Verification accepts only canonical, non-identity points in the prime-order subgroup: both public key A and
  signature point R must satisfy [q]P = identity and P != identity. Small-order/torsion points are rejected.
  Checked against RFC 8032 test vectors 1 and 2 (L153), with small-order negative tests (L171–L172).
- Signed bytes: `"FOX-DELTA-HISTORY-SIG-v1\n" + canonical JSON {"key_id", "record"}`, where record is the stored
  record without `record_hash`, `actor_proof`, `identity_verified`. The record contains `seq`, `prev_hash`
  (the previous record's hash), `actor`, `action`, `audit_id`, `package_sha256`, `commit`, `verdict`,
  `open_findings`, `owner_confirmation`, `at_utc`, `data`.
- Proof stored with the record: `{"alg": "ed25519", "key_id", "sig": 128 hex}`. Exactly these three fields.
- Keyring: public keys only, per actor, loaded from an owner-controlled file (`fox-delta-keyring-v1`), never
  from the history. A key signs only for its own actor. Keys can be marked revoked.
- Every record must name a valid 64-hex `package_sha256` (package identity is always signed).
- Verification runs at append time and again on every `History.verify()` (so a later file edit is caught).
- Promotion additionally needs: an out-of-band head anchor (rollback / truncation), the auditor verdict for this
  package, the owner's full-SHA token, waivers for open findings, no open P0.

## Threats and answers
| # | Threat | Answer | Test |
|---|---|---|---|
| T1 | Record written with no proof, or with a role string ("trusted:OWNER") | refused at append | L154 |
| T2 | Random or forged signature | refused (Ed25519 verify) | L154 |
| T3 | CLAUDE signs a record that claims actor OWNER | refused: key belongs to another actor | L154 |
| T4 | Unknown key id, extra fields in the proof | refused | L154 |
| T5 | Edit a stored record and recompute the whole hash chain | `verify()` BROKEN: signature no longer matches | L155, L134 |
| T6 | Replay a valid signed record (again in the same history, in another history, duplicated line) | refused / BROKEN: seq and prev_hash are signed | L156 |
| T7 | Reuse the owner's signature for another package, or for a record without package | refused: package_sha256 is signed and required | L157 |
| T8 | Malleable signature (s + q), non-canonical hex | rejected (strict s < q, lowercase hex only) | L159 |
| T9 | Compromised key | owner marks it `revoked` in the keyring; its records then fail verification | L159 |
| T10 | Truncate / roll back the history (all remaining records still valid) | detected only by the out-of-band head anchor | L146 |
| T11 | Replace the keyring file with attacker keys | NOT solved by code: the keyring must come from the owner's channel; its SHA-256 should be anchored out-of-band like the history head | open (F-R13-02) |
| T12 | Non-crypto (callable) verifier used for promotion | promotion refused: keyring must be cryptographic | L158 |
| T13 | Promotion before the verifier is independently audited | refused by policy even when eligible | L158 |
| T14 | Cross-protocol reuse: a signature over the same JSON without the FOX domain prefix | rejected: domain prefix is part of the signed bytes | L170 |
| T15 | Relabel a signature made under a revoked key id to another id of the same public key | rejected: key_id is signed | L170 |
| T16 | Small-order / torsion public key or signature R (including identity-point forgery) | rejected: canonical prime-order subgroup check on A and R | L171–L172 |

## Strict point validation (R1.3.1)

Curve-point decoding alone is not sufficient for strict Ed25519 verification: it admits small-order points.
The verifier now rejects non-canonical encodings, the identity, and every point outside the prime-order subgroup
for both A and R. Keyring loading applies the same public-key rule. This specifically closes the forgery where
A and R are the identity and S is zero. This is a defensive strict-verification policy; it does not replace
external keyring anchoring (F-R13-02) or owner/auditor key provisioning (F-R13-03).

## Mutation evidence
Each check above has a mutant in the R1.3 mutation run (B01–B16, H01, H02, O02, O03); all are killed (see the audit package).

## Not covered (stated, not hidden)
- Signing in pure Python is not constant-time. Sign only on your own device; verification has no secret.
- Private key storage is the signer's responsibility (`keygen` writes the seed with mode 0600). No key is in the repo;
  the lab uses test-only keys derived from public labels (they protect nothing).
- The owner works from an iPhone: signing needs a device that can run Python or another Ed25519 tool that signs the
  same payload. Until the owner has a key, promotion cannot happen (by design).
- Clock: `at_utc` is signed but not checked against real time.
- Ed25519 here is a fresh implementation; the RFC vectors and the negative tests are the evidence, not a formal proof.
