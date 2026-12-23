# FM-AUDIT-EXPORT R1.4 — test acceptance matrix

Все тесты работают только с одноразовыми лабораторными ключами и синтетическими пакетами. Статусы и коды ниже нормативны. Любое отличие — FAIL P1.

## 1. Exit-code contract
| Code | Status | Meaning |
|---:|---|---|
| 0 | ANCHORED_OK / VALID | Все предъявленные данные валидны и anchor совпал. Не означает доказанное отсутствие скрытых fork. |
| 1 | ANCHORED_OK_WITH_LIMITATIONS / LEGACY_READ_ONLY | Anchor совпал, но набор неполон/есть ограничения; либо допустимая legacy read-only запись. Promotion запрещён. |
| 2 | BLOCKED_SECRET | Секрет/запрещённый материал найден или запрос экспорта заблокирован. |
| 3 | INVALID | Нарушение формата, подписи, полномочий, цепочки, anchor, fork или политики. |
| 4 | INCOMPLETE | Не хватает обязательного файла, подписи, предка или данных для проверки. |
| 5 | UNANCHORED | Нет внешнего anchor; проверка только диагностическая. |

В R1.4 все результаты имеют promotion_eligible=false независимо от кода.

## 2. Keyring/history tests
| Test | Fixture | Expected status | Exit |
|---|---|---|---:|
| K01 | Подменён keyring, external anchor отсутствует | UNANCHORED | 5 |
| K02a | Keyring + repo checksum/config/env подменены, external anchor отсутствует | UNANCHORED | 5 |
| K02b | Подмена keyring при настоящем external anchor | INVALID / ANCHOR_MISMATCH | 3 |
| K03 | Malformed anchor: uppercase, wrong length, whitespace, invalid chain_id | INVALID / ANCHOR_MALFORMED | 3 |
| K04 | Anchor на epoch 3, предъявлены только epoch 1–2 | INVALID / ANCHOR_MISMATCH | 3 |
| K05 | Две валидные конкурирующие версии с одинаковыми epoch и prev (generic fork fixture) | INVALID / FORK_OBSERVED | 3 |
| K06a | Версия подписана OWNER, отозванным до этой epoch | INVALID / INVALID_SIGNER_REVOKED | 3 |
| K06b | Keyring подписан AUDITOR | INVALID / INVALID_SIGNER_ROLE | 3 |
| K07a | v2 record пытается проверяться через v1 keyring | INVALID / DOWNGRADE_REFUSED | 3 |
| K07b | Историческая v1 запись до genesis v2 | LEGACY_READ_ONLY | 1 |
| K08a | seq 9, revoked_from_seq=7 | INVALID / INVALID_REVOKED | 3 |
| K08b | seq 6, revoked_from_seq=7 | ANCHORED_OK | 0 |
| K09 | lab key/key_id в production-mode fixture | INVALID / LAB_KEY_REFUSED | 3 |
| K10 | Два rotate соседа | INVALID / FORK_OBSERVED | 3 |
| K11a | recover и rotate соседи; выбран recover anchor | ANCHORED_OK | 0 |
| K11b | recover и rotate соседи; anchor на superseded rotate | INVALID / ANCHOR_ON_SUPERSEDED_BRANCH | 3 |
| K12 | Старый OWNER пытается ослабить/снять отзыв | INVALID / REVOCATION_WEAKENED | 3 |
| K13 | Ключ отозван в epoch e подписывает epoch e+1 | INVALID / INVALID_SIGNER_REVOKED | 3 |
| K14a | rotate меняет/добавляет/отзывает RECOVERY | INVALID / RECOVERY_POLICY_VIOLATION | 3 |
| K14b | recover threshold + proof-of-possession изменяют RECOVERY | ANCHORED_OK | 0 |
| K15a | recover сдвигает отзыв раньше; affected history entries | INVALID / INVALID_REVOKED | 3 |
| K15b | rotate пытается retroactive revoke | INVALID / RETROACTIVE_REVOKE_FORBIDDEN | 3 |
| K16a | Новый key подписывает seq < valid_from_seq | INVALID / INVALID_KEY_NOT_YET_VALID | 3 |
| K16b | History ссылается на keyring version вне canonical chain | INVALID / INVALID_KEYRING_REFERENCE | 3 |
| K17a | Keyring signature используется для history namespace | INVALID / INVALID_NAMESPACE | 3 |
| K17b | History signature используется для keyring namespace | INVALID / INVALID_NAMESPACE | 3 |
| K17c | Подпись перенесена на другой seq/chain_id | INVALID / SIGNED_BYTES_MISMATCH | 3 |
| K18 | Все 40 vectors из K18_VECTOR_MATRIX | Exact per-vector result | per vector |
| K19 | Noncanonical JSON, duplicate keys, BOM, floats, trailing newline, \\u escapes | INVALID / NON_CANONICAL_JSON | 3 |
| K20 | Insert/delete/reorder history record при anchor на head | INVALID / HISTORY_CHAIN_MISMATCH | 3 |

## 3. Secret/export tests
| Test | Fixture | Expected status | Exit |
|---|---|---|---:|
| S01 | Синтетический корпус private OpenSSH blocks/seed-like secrets | BLOCKED_SECRET | 2 |
| S02 | Secret-named path из include request | Исключён до чтения; попытка обхода allowlist блокируется | 2 |
| S03 | Lab keygen/sign stdout/stderr не содержит private material | ANCHORED_OK test harness | 0 |
| S04 | Private material внутри keyring input | INVALID / PRIVATE_MATERIAL_REFUSED | 3 |
| S05 | Lab key в production-mode loader | INVALID / LAB_KEY_REFUSED | 3 |
| S06 | openssh-key-v1 private block в source/export | BLOCKED_SECRET | 2 |
| S07 | После CI disposable keygen нет private material в workspace, git diff, artifacts, logs, temp dirs | ANCHORED_OK; при любой находке INVALID | 0 / 3 |
| S08 | Попытка lab mode в promotion path или lab key в trusted keyring | INVALID / LAB_MODE_PROMOTION_REFUSED | 3 |

S02 исключение файла без чтения не означает, что файл можно архивировать. Неизвестные/secret-named paths не включаются в экспорт.

## 4. Дополнительные обязательные тесты
- F-5: одна ветка предъявлена → ANCHORED_OK или ANCHORED_OK_WITH_LIMITATIONS только в зависимости от completeness; отчёт всегда fork_exclusion=NOT_PROVABLE. Две соседние ветки → FORK_OBSERVED.
- F-7: повтор public_key под новым key_id и повтор отозванного key_id → INVALID.
- Chain transition: RECOVERY_LOST, OWNER_COMPROMISED, RECOVERY_COMPROMISED, ALL_KEYS_LOST; каждый проверяется с правильным continuity и parent anchors.
- Seq recovery: invalidated records остаются, seq не переиспользуется, replacement uses new seq and supersedes.
- Atomicity: crash до anchor update оставляет старый anchor; crash после anchor update без файла — fail-closed; compare-and-swap race блокирует второй writer.
- Resource limits: превышение размера/глубины/числа элементов отвергается до исчерпания ресурсов.
- Deny-by-default export: неизвестный тип, symlink, nested archive, unverified binary и неполный scan не попадают в архив.

## 5. Mutation coverage
Каждое правило получает минимум один отдельный mutant:
- K-1…K-6;
- F-1…F-7;
- R-1…R-8;
- chain transition conditions и continuity values;
- role matrix и recovery_threshold;
- canonical JSON duplicate/size/depth limits;
- SSHSIG parser bounds/namespace/principal/key matching;
- atomic write, CAS, crash recovery;
- deny-by-default export allowlist и secret scanning.
Для каждого surviving mutant — доказательство эквивалентности и письменная независимая проверка. Непокрытый mutant = P4 FAIL.
