# FM-AUDIT-EXPORT R1.4 — K18 differential vector matrix
## 40 обязательных векторов SSHSIG

**Purpose:** сравнить собственный SSHSIG parser/verifier и штатный OpenSSH `ssh-keygen -Y verify` на одном и том же временном наборе. Ключи одноразовые, создаются только в CI temp directory, не публикуются и не используются в проектной истории.

**Pinned environment:** CI должен печатать OpenSSH version, Python version, OS image identifier и verifier commit SHA. OpenSSH < 8.1 = FAIL, не SKIP. При обновлении runner K18 повторяется целиком.

**Обозначения:** OUR=наш verifier; SSH=ssh-keygen. Для обычных корректных векторов ожидается ACCEPT/ACCEPT. Для malformed/tampered — REJECT/REJECT. Векторы strict-policy, где поведение OpenSSH зависит от версии/парсера, не объявляются «наш код строже» до фактического измерения.

| ID | Вариация | OUR expected | SSH expected | Проверка |
|---|---|---|---|---|
| V01 | Baseline valid Ed25519, sha512, empty reserved, expected namespace | ACCEPT | ACCEPT | положительный контроль |
| V02 | Второй независимый valid key | ACCEPT | ACCEPT | ключевой материал |
| V03 | Тот же key, другой корректный payload | ACCEPT | ACCEPT | подпись точных байтов |
| V04 | Valid signature с namespace keyring | ACCEPT | ACCEPT | namespace |
| V05 | Valid signature с namespace history | ACCEPT | ACCEPT | namespace |
| V06 | Подпись валидна, но principal не совпадает | REJECT | REJECT | identity lookup |
| V07 | Публичный ключ signature blob не входит в allowed_signers | REJECT | REJECT | unknown key |
| V08 | Signature blob использует другой действующий key | REJECT | REJECT | key binding |
| V09 | Один байт payload изменён после подписи | REJECT | REJECT | tamper |
| V10 | Один байт decoded signature изменён | REJECT | REJECT | tamper |
| V11 | Signature armor обрезан в начале | REJECT | REJECT | truncation |
| V12 | Signature armor обрезан в конце | REJECT | REJECT | truncation |
| V13 | Лишние символы до BEGIN armor | REJECT | REJECT | strict armor |
| V14 | Лишние символы после END armor | REJECT | REJECT | strict armor |
| V15 | Некорректный base64 character | REJECT | REJECT | parser |
| V16 | Неканонический base64 padding | REJECT | REJECT | canonical base64 |
| V17 | Неверная длина SSH wire string | REJECT | REJECT | bounds |
| V18 | Неизвестный signature key type | REJECT | REJECT | algorithm |
| V19 | Неизвестная SSHSIG version | REJECT | REJECT | version |
| V20 | Непустой reserved field | STRICT POLICY REJECT | MUST BE MEASURED | protocol strictness |
| V21 | hash algorithm sha256 | STRICT POLICY REJECT | MUST BE MEASURED | protocol strictness |
| V22 | hash algorithm unknown | REJECT | REJECT | algorithm |
| V23 | Namespace в signature не совпадает с requested namespace | REJECT | REJECT | namespace |
| V24 | Namespace содержит NUL/invalid encoding | REJECT | REJECT | input validation |
| V25 | Пустой namespace | REJECT | REJECT | input validation |
| V26 | Лишние байты в outer SSHSIG structure | REJECT | REJECT | strict parser |
| V27 | Непустой trailing data после signature blob | REJECT | REJECT | strict parser |
| V28 | Публичный ключ blob отличается от keyring key при совпадающем principal | REJECT | REJECT | exact key match |
| V29 | Две строки allowed_signers с одинаковым principal и одинаковым ключом | REJECT before SSH | MUST BE MEASURED | duplicate identity policy |
| V30 | Две строки allowed_signers с одинаковым principal, но разными ключами | REJECT before SSH | MUST BE MEASURED | ambiguous identity policy |
| V31 | Signature point R = identity | REJECT | MUST BE MEASURED | strict Ed25519 point rule |
| V32 | Public key A = identity | REJECT | MUST BE MEASURED | strict Ed25519 point rule |
| V33 | Signature point R — order-2 point | REJECT | MUST BE MEASURED | torsion |
| V34 | Signature point R — order-4 point | REJECT | MUST BE MEASURED | torsion |
| V35 | Public key A — order-2 point | REJECT | MUST BE MEASURED | torsion |
| V36 | Public key A — order-4 point | REJECT | MUST BE MEASURED | torsion |
| V37 | S = q | REJECT | MUST BE MEASURED | scalar canonicality |
| V38 | S = q+1 (if encodable in 32 bytes) | REJECT | MUST BE MEASURED | scalar canonicality |
| V39 | Valid-looking SSHSIG armor больше локального лимита 4 MiB | REJECT before parse | MUST BE MEASURED | resource bound / strict size policy |
| V40 | Nested/duplicate fields or malformed SSH strings | REJECT | REJECT | parser hardening |

## Rules for recording actual results
1. Each vector stores fixture ID, SHA-256 of payload, SHA-256 of signature file, generated public key fingerprint (test-only), OpenSSH version, OUR result, SSH result, exit status, stderr classification, and test log reference. Never store private keys or passphrases.
2. For V20–V21, V29–V30, V31–V39, result MUST be measured. If OpenSSH rejects, record REJECT/REJECT. If OpenSSH accepts and our verifier rejects, it is an allowed strictness difference only if this exact vector is documented, explicitly allowlisted as a strict-policy case, and independently reviewed. If our verifier accepts and OpenSSH rejects, K18 FAIL.
3. If OpenSSH cannot parse a malformed input, classify as REJECT, not tool failure. If OpenSSH itself is missing or cannot execute, K18 FAIL.
4. No expected result may be changed after a failing run without a documented spec change, review, and new test fixture version.
5. The vector corpus must be deterministic and regenerated from fixed public test fixtures or RFC vectors. Private fixture keys are ephemeral and must be deleted; only public fixtures and hashes may persist.
6. K18 PASS requires 40/40 vectors to produce their approved outcomes, zero OUR-ACCEPT / SSH-REJECT cases, and exact OpenSSH version recorded. For the vector runner, ACCEPT maps to status VALID / exit 0; REJECT maps to INVALID / exit 3; pre-parser size-limit rejection maps to INVALID_INPUT / exit 3. MUST BE MEASURED entries are not accepted as final expectations until the pinned CI run records both implementations; the approved result is then frozen in the fixture manifest.
