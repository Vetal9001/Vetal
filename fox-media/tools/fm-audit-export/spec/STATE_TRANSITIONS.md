# FM-AUDIT-EXPORT R1.4 — STATE_TRANSITIONS
## Нормативное приложение к ревизии 4

Это приложение является частью протокола. Любой переход, не перечисленный здесь, запрещён. При неоднозначности — fail-closed.

## 1. Состояния verifier

| State | Значение | Разрешённые действия |
|---|---|---|
| UNANCHORED | Нет внешнего якоря | Только диагностическая проверка; никаких решений/продвижения |
| ANCHORED_VALID | Цепочка и якорь валидны для предъявленного набора | Read/verify; lab-only |
| ANCHORED_LIMITED | Якорь совпал, но набор неполон или ограничен | Read/verify; продвижение запрещено |
| FORK_OBSERVED | Во входном наборе две допустимые конфликтующие ветки | Только диагностика и разрешение fork по правилам |
| INVALID | Подпись, формат, полномочия, anchor или инвариант нарушен | Никаких записей/продвижения |
| INCOMPLETE | Не хватает файла/подписи/предка/артефакта | Запрос недостающих данных; не трактовать как INVALID или OK |

Глобальное отсутствие fork не является достижимым доказуемым состоянием. Даже ANCHORED_VALID сообщает `fork_exclusion=NOT_PROVABLE`.

## 2. Keyring transition table

| Current state | Input | Preconditions | Next state |
|---|---|---|---|
| Genesis candidate | genesis v1 + все genesis signatures | схема/ключи/proofs валидны; внешний anchor ещё не установлен | UNANCHORED |
| UNANCHORED | владелец сверил независимые проверки и установил anchor | точный chain_id/epoch/hash | ANCHORED_VALID |
| ANCHORED_VALID | rotate | подпись OWNER из предыдущей головы; полномочия K-4; CAS старого anchor | новая версия — candidate; до anchor update старый anchor активен |
| ANCHORED_VALID | recover | threshold RECOVERY из предыдущей головы; полномочия K-4; CAS | новая версия — candidate; до anchor update старый anchor активен |
| Candidate | независимая проверка PASS и явное решение владельца обновить anchor | все SHA/signatures/transition rules совпали | ANCHORED_VALID на новой голове |
| Any anchored | anchor mismatch / rollback | любое расхождение | INVALID |
| Any anchored | обязательный предок/подпись отсутствует | неполный набор | INCOMPLETE |
| Any anchored | два rotate или два recover с одним prev/epoch | обе версии валидны | FORK_OBSERVED |
| Any anchored | recover и rotate соседи | обе версии полномочны | recover может быть предложен как recovery branch, но anchor не меняется автоматически; без нового anchor — FORK_OBSERVED/INVALID |
| FORK_OBSERVED | владелец выбрал ветку и создал допустимую разрешающую версию | новая версия от общего предка, полномочия recovery; независимая проверка; новый external anchor | ANCHORED_VALID на новом anchor |

Никакая подпись сама по себе не обновляет внешний anchor. Anchor update — отдельное действие владельца после независимой проверки.

## 3. Полномочия

### rotate
Подписант — минимум один действующий OWNER из предыдущей версии.
- Может добавлять OWNER и AUDITOR с proof-of-possession.
- Может отзывать OWNER и AUDITOR только с `revoked_from_seq >= next_history_seq`.
- Не может добавлять, отзывать, заменять или менять RECOVERY.
- Не может менять recovery_threshold, chain_id, genesis или parent_chain.
- Не может создавать CLAUDE/unknown role.

### recover
Подписанты — число различных действующих RECOVERY ключей, равное immutable recovery_threshold из genesis.
- Может добавлять OWNER/AUDITOR с proof-of-possession.
- Может отзывать OWNER/AUDITOR с любым допустимым seq, включая ретроактивный.
- Может добавлять/заменять RECOVERY только с тем же порогом старых RECOVERY и proof-of-possession каждого нового RECOVERY.
- Не может менять recovery_threshold или chain_id.
- Не может удалять записи ключей; только append + monotonic revoke.

### AUDITOR
- Может подписать только history verdict с actor=AUDITOR.
- Не может подписывать keyring, recovery, transition или promotion.
- Отзыв AUDITOR инвалидирует его записи начиная с revoked_from_seq по общим правилам.
- AUDITOR не может утверждать собственное добавление/отзыв.

## 4. Seq и retroactive revocation
1. `next_history_seq = max(seq всех ранее выделенных/зафиксированных записей в данном history_lineage_id) + 1`. Seq никогда не переиспользуется внутри lineage, даже если запись позже INVALIDATED. При подтверждённом переходе с сохранённым старым history anchor lineage продолжается. Если старый anchor отсутствует, новая lineage начинается с seq=1 и обязательной отметки DISCONTINUITY.
2. При recover с retroactive revoke verifier вычисляет множество invalidated records, но не удаляет и не редактирует файлы.
3. Все новые решения получают новый seq, новый audit_id и новую подпись.
4. Повторное решение содержит `supersedes = {audit_id, seq, package_sha256}` исходного решения и объяснение причины.
5. History head anchor обновляется только после проверки новой полной истории. До этого старая history head остаётся anchor, но verifier сообщает, что новая keyring может инвалидировать записи.
6. Если последняя заякоренная запись стала недействительной из-за retroactive revoke, нельзя автоматически переписать историю. Требуется append-only recovery record, подписанная новым OWNER после recover, с новым seq и явным перечислением invalidated range; затем новый history anchor устанавливает владелец.

## 5. Chain transition protocol

### RECOVERY_LOST
- Старая OWNER доступна и не считается скомпрометированной.
- Старый OWNER подписывает transition statement под `fox-chain-transition-v1@fox`.
- Создаются новые OWNER и RECOVERY ключи; все новые OWNER/RECOVERY подписывают genesis proof-of-possession.
- parent_chain указывает старые keyring и history anchors.
- continuity = CRYPTOGRAPHIC (при условии валидности старой OWNER и всех anchors).
- Старые файлы сохраняются read-only.

### OWNER_COMPROMISED
- Старый RECOVERY threshold доступен и не скомпрометирован.
- Старый RECOVERY threshold подписывает transition statement.
- Новый OWNER/RECOVERY подписывают genesis.
- continuity = CRYPTOGRAPHIC.
- Старый OWNER отзывается в новой цепочке; подозрительные history seq помечаются INVALIDATED.

### RECOVERY_COMPROMISED
- Старый OWNER доступен и anchor владельца не подменён.
- Старый OWNER подписывает transition statement; старый RECOVERY не участвует.
- Новые OWNER/RECOVERY подписывают genesis.
- continuity = OWNER_ATTESTED, поскольку old owner anchor и offline proof остаются критическим trust boundary.
- До установления нового anchor продвижение заблокировано.

### ALL_KEYS_LOST
- Старые подписи невозможны.
- Владелец проводит новую внешнюю церемонию и устанавливает новый genesis anchor.
- parent_chain содержит старые anchors, если они сохранились; если history anchor отсутствует, поле явно null. continuity = DISCONTINUITY. Новая history_lineage_id создаётся случайно, seq начинается с 1.
- Старые записи только read-only; не заявлять криптографическую связь с новой цепочкой.
- Никакая старая история не переписывается.

## 6. Atomicity / crash recovery
1. Сначала записать объект во временный файл в том же filesystem.
2. flush, fsync файла; проверить bytes/hash/signature.
3. atomic rename в новый immutable path; fsync directory, где поддерживается.
4. Повторно прочитать финальный файл и проверить hash.
5. Независимый verifier проверяет новый объект и цепочку.
6. Только после этого владелец вручную обновляет внешний anchor.
7. Если сбой до шага 6 — новая версия orphan candidate, старый anchor остаётся действующим.
8. Если сбой после anchor update, но файл не читается — STOP; не откатывать anchor автоматически, восстановить exact bytes из проверенной копии или начать incident procedure.
9. Concurrent update: compare-and-swap old anchor; любое несовпадение прекращает операцию. Никакого last-write-wins.

## 7. Promotion hard stop
В R1.4 лабораторный код должен возвращать `promotion_eligible=false` при любых условиях. Ни ANCHORED_VALID, ни PASS tests не меняют этот флаг. Production promotion требует отдельного формального решения владельца и отдельной версии протокола.
