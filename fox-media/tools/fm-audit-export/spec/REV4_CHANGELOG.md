# FM-AUDIT-EXPORT R1.4 — revision 4 change log

Revision 4 resolves the blockers identified in the independent review of revision 3.

| Blocker | Revision 4 change | Evidence expected in implementation |
|---|---|---|
| B1 trust status ambiguity | Anchor match is explicitly separated from global fork exclusion. Reports always state `fork_exclusion=NOT_PROVABLE`. | Status tests and report schema |
| B2 chain transition | Added parent_chain, transition statement, continuity levels and ALL_KEYS_LOST discontinuity. | Transition tests and ceremony records |
| B3 role permissions | Added full OWNER/RECOVERY/AUDITOR/CLAUDE authority matrix; CLAUDE removed from authority keyring. | Role mutation tests |
| B4 seq/revocation | Seq is globally monotonic and never reused; invalidated records remain; replacement decisions use new seq/audit_id and supersedes link. | Recovery/history tests |
| B5 K18 completeness | Added 40 individually identified differential vectors. | K18 fixture manifest + CI logs |
| B6 tests/exit codes | Defined complete verifier status and exit-code contract; required F-5/F-7 and mutation coverage. | Test report and mutation report |
| B7 export security | Export is deny-by-default with explicit allowlist; scanner is supplemental only. | Export allowlist and artifact/history scan |
| B8 transitions | Added normative STATE_TRANSITIONS appendix including crash recovery and compare-and-swap. | Transition and atomicity tests |

Additional hardening:
- Added parser resource limits and duplicate-key rejection before dict construction.
- Added atomic immutable writes, fsync/rename requirements, and concurrent-update handling.
- Added pinned R1.3.1 baseline commit for unchanged regression tests.
- Clarified that laboratory PASS does not authorize production or real key ceremonies.
