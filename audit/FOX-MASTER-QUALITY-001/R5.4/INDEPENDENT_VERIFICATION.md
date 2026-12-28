# R5.4 independent verification note

Date: 2026-12-23
Audited baseline: R5.3 commit `af62dbdd7b095b6c0b01694e6290aa91dac66094`
Working branch: `claude/r5.4-d1-reserve-hardening`
PR: #17 (draft; stacked on #16)

## Evidence integrity finding

The R5.3 report and results are committed at `af62dbd`, but `results.json` declares its local run head as `bb86b227f5d0d1474f9ec3cc33419f94213d3b6a`. The declared run SHA is not the audited R5.3 commit SHA. The report therefore does not prove that the exact audited commit was tested. Treat the local 17/0/1/6 summary as evidence for the declared local code revision only, not as exact-head evidence for `af62dbd`.

The R5.3 GitHub Actions runs inspected independently:
- FOX quality run `51264473746`: test job SUCCESS; separate release-gate job FAILURE.
- NOCT Desk run `51264473624`: job SUCCESS.

Neither outcome establishes master protection, real D1 behaviour, live Telegram behaviour, or production deployment.

## R5.4 code change

At the start of `cron()`, before webhook setup and any D1 operation, defer the invocation when the supplied D1 budget has fewer than eight calls remaining. Return a structured `deferred: d1_reserve` result with remaining/reserve values.

A regression test asserts that a seven-call remaining budget produces zero D1 API calls and zero Telegram posts.

## Verification state

PR #17's NOCT Desk workflow run `51267461157` was observed in progress. No PASS is claimed until the job and all steps complete successfully. FOX quality / release-gate and exact-head evidence must also be checked after CI finishes.

## Still owner-controlled / externally unverified

- Default-branch protection and required status checks.
- Cryptographic proof that an approver is the owner.
- Deployment and migration to production.
- Isolated real Cloudflare D1 validation and real Telegram validation.
- Approval to publish inventoried production code into the public repository.

No merge, deployment, remote database operation, Telegram action, credential change, paid resource, or branch-protection change was performed.


## Updated CI verification (23.12.2026)

Latest R5.4 head tested: `72fb316bd1e5de6204f96360c922bcdbb6cea364`.

- NOCT Desk run `51267583368`: SUCCESS. Unit/regression suite and workerd + local D1 integration completed; 14/14 end-to-end checks and 540/540 concurrency rounds passed.
- FOX Quality run `51267583369`: component tests job SUCCESS. The separate release-gate job FAILED as expected while seven P1 findings remain open. This is a release block, not a component-test failure.

## QB-03 owner-signature implementation in progress

The dedicated distribution-gate branch used by the quality suite (`claude/r5.1-qb03-approval`, proposed in stacked draft PR #19 on top of PR #12) now requires an OpenSSH SSHSIG signature for an owner approval. The signed, domain-separated payload binds the signature to the release id, exact release digest, owner principal, approval timestamp and exact target-platform list. Verification uses a pinned OpenSSH `allowed_signers` file. A typed `approved_by` label alone is no longer sufficient.

Tests have been updated to generate ephemeral Ed25519 keys and reject unsigned approvals and approvals signed by an untrusted key. These changes are being exercised by the current R5.4 CI runs (`51280400396` and `51280400436`); no PASS is claimed until both complete.

**QB-03 remains OPEN** until CI passes and the owner's real public signing key is enrolled and independently challenge-verified. The private key must remain on the owner's device and must never be uploaded or pasted into chat. The allowed-signers file must be protected by the eventual default-branch rules (QB-04).

## Remaining owner-controlled / external gates

- Owner supplies a public SSH signing key and completes a possession challenge; no private key is requested.
- Default-branch protection and required status checks.
- Production deployment and migration approval.
- Isolated real Cloudflare D1 validation and real Telegram validation.
- Approval to place inventoried production code into the public repository.


## QB-03 test correction

Direct PR #19 workflow run `51280976587` exercised the new SSHSIG path: 32/33 tests passed. The single failure was an incorrect test expectation after an untrusted signature was rejected; the release correctly remained in `AWAITING_OWNER_APPROVAL`. The test now asserts that no approval is written after the failed signature attempt (fix commit `b0d60f3767195d5d45cbbc6a19c9a457c4bd6099`). A fresh CI run is required before claiming QB-03 implementation tests pass.


## QB-04 read-only repository settings check

Read-only GitHub ruleset inspection found active repository ruleset `protect-master` (ID `30297472`), targeting `~DEFAULT_BRANCH`. It currently requires pull requests, blocks deletion and non-fast-forward updates, and has no bypass actors (`current_user_can_bypass: never`). However, it requires **zero approvals** and does not require any status checks. The branch-protection endpoint itself returned 403 to the connected integration, so no additional classic-protection claims are made.

This is partial protection, not closure of QB-04. Required CI checks and at least one independent approval still need to be configured and verified. No ruleset or branch-protection settings were changed during this audit.


## QB-03 direct verification result

The corrected owner-signature branch passed its own PR workflow run `51281069269` on head `b0d60f3767195d5d45cbbc6a19c9a457c4bd6099`:
- 33/33 distribution-gate tests PASS.
- `py_compile` PASS.
- Default-state publication refusal check PASS.

This verifies the implementation against generated test keys, including rejection of untrusted signatures. It does **not** prove the real owner's identity yet: no real public key is enrolled, no possession challenge has been completed, and QB-04's trust configuration is not complete.

The full FOX quality suite for R5.4 head `84072723d9012a84a36dec15e0bbe481a7b4a75b` remains in progress at the time of this note (`51281115544`); its result will be recorded separately.


## Base synchronization (25.12.2026)

PR #17 was based on R5.3 commit `af62dbd`, while its base branch has advanced to `3b65cf5` (three additional commits: isolated real-D1 evidence, real-Telegram test evidence and owner-enabled secret scanning / scorecard update). The R5.4 changes are carried forward onto that current base in a merge commit. The earlier PR #17 CI run `51281464282` tested the pre-synchronization head and is not evidence for the synchronized head. Fresh exact-head CI is required; results will be appended only after GitHub reports completion.


## Evidence correction after R5.3 base synchronization (25.12.2026)

The earlier list of owner-controlled / externally unverified items above is historical and is superseded for the following checks by the newer R5.3 base commit `3b65cf5`:

- **Real Cloudflare D1:** a separate EU test database and Worker were exercised for 54/54 concurrency rounds; maximum observed D1 API calls per invocation was 23. The test database and Worker were deleted afterward. This is executor evidence, not an independent replication. Higher loads and recovery after killing a process remain untested.
- **Real Telegram:** one successful publication was made by the owner through the test bot and test Worker to the owner-selected test channel; the six-row audit chain verified. Telegram refusal, timeout, retry, duplicate confirmation, media and future scheduling remain untested.
- **Default-branch protection:** ruleset `protect-master` is active and requires PRs, blocks deletion and force-push, with no bypass actors. It currently requires zero approvals and no status checks; therefore it does not yet enforce the trusted gate.
- **Secret scanning:** enabled by the owner; push protection remains off.
- **Production:** still runs `d259a10`; no R5 deployment or migration is authorized or performed.
- **QB-03:** the SSHSIG implementation has 33/33 tests with generated keys, but no real owner public key is enrolled and no possession challenge has been completed.
- **QB-05:** the inventory still identifies 183 project code files, only 12 byte-identical in Git. Publishing the remaining code into the public repository remains owner-controlled.

The current R5.3 scorecard is 57/100 self-assessed and 42/100 evidence-confirmed. Seven P1 findings remain open for release-gate purposes: FQ-01, QB-01, QB-02, QB-03, QB-04, QB-05 and FQ-07. The gate's failure while these remain unresolved is expected and must not be reported as a component-test failure.
