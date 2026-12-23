# FM-AUDIT-EXPORT R1.4 — доверие к ключам и истории
## Ревизия 4 — нормативная спецификация для лабораторной реализации

**Статус:** SPECIFICATION / LAB-ONLY. Не готово к эксплуатации.  
**База:** R1.3.1, commit `ad2e65008c75b50afb36f07a6939f59fcfc34e47`.  
**Предыдущая редакция:** R1.4 revision 3 (материал владельца от 23.12.2026).  
**Область:** F-R13-02 (внешний якорь keyring), F-R13-03 (разделение OWNER/RECOVERY/AUDITOR).  
**Результат:** эта редакция заменяет неоднозначные положения R1.4 rev.3. Она не реализует и не разрешает создание реальных ключей.

### Нормативные слова
MUST / MUST NOT / SHOULD / MAY означают обязательность требования. Неопределённое поведение всегда трактуется fail-closed. Никакое значение из репозитория, CI variables, config, environment или audit package не является внешним якорем.

## 0. Неизменяемые ограничения
1. Только лабораторные ключи и синтетические данные. Реальные OWNER/RECOVERY/AUDITOR ключи не создаются.
2. Не использовать a-Shell и телефон без отдельного разрешения владельца.
3. `BASELINE_PROMOTION_AUTHORIZED = False`; никаких baseline promotion, production activation, deployment или миграции.
4. PR #24 и PR #1 не изменять, не сливать и не переводить в другой статус.
5. Все изменения — отдельная ветка от зафиксированного R1.3.1 commit и отдельный Draft PR.
6. 0 EUR: никаких платных сервисов, подписок, кредитов или автоплатежей.
7. Секреты, реальные ключи и пароли не запрашивать, не печатать и не включать в артефакты.

## 1. Модель доверия и термины
- **External anchor** — значение, полученное владельцем вне проверяемого репозитория и переданное verifier явно при запуске. Источники: личное хранилище владельца и/или бумажная копия. Это единственный корень доверия.
- **Keyring chain** — непрерывная цепочка keyring v2 от genesis до версии, чей epoch и SHA-256 в точности равны external anchor.
- **History chain** — непрерывная цепочка подписанных записей истории, заканчивающаяся отдельным external history anchor.
- **Observed input set** — все версии и записи, реально предоставленные проверяющему. Он не доказывает отсутствие неизвестных/скрытых файлов или веток.
- **Anchor match** означает целостность и соответствие предъявленной головы якорю. Это НЕ доказательство, что скрытых веток не существует.
- **Fork observed** означает, что во входном наборе найдены две разные, криптографически допустимые версии одного epoch с одним prev.
- **Chain transition** — явная миграция от старой цепочки keyring к новой с сохранением старых якорей и описанием уровня преемственности.

### 1.1 Результат проверки — не одно булево значение
Verifier MUST выдавать независимые поля:
- `integrity`: VALID / INVALID;
- `anchor`: MATCH / MISMATCH / MISSING / MALFORMED;
- `chain_completeness`: COMPLETE / INCOMPLETE;
- `observed_fork`: NONE_IN_INPUT_SET / FORK;
- `fork_exclusion`: NOT_PROVABLE;
- `promotion_eligible`: всегда FALSE в R1.4 lab-only;
- `status`: один из кодов ниже.

Нельзя выводить текст «fork отсутствует» только потому, что во входном наборе не найден сосед. Допустимо только «fork не обнаружен среди предъявленных файлов; глобальное отсутствие fork не доказано».

## 2. Ключи, подписи и роли

### 2.1 Формат ключей
Все authority-bearing ключи — OpenSSH Ed25519:
- публичный ключ: ровно `ssh-ed25519 ` + canonical padded base64 SSH wire blob;
- blob: `string("ssh-ed25519") || string(A)`, RFC 4251 uint32 big-endian lengths; размер blob 51 байт, base64 68 символов;
- A — 32-байтовая каноническая точка Ed25519 в подгруппе простого порядка; identity и точки вне подгруппы запрещены;
- повторное кодирование base64 должно побайтно совпасть с исходным текстом;
- без комментария, options, завершающих пробелов и дополнительных полей.
- приватный ключ: зашифрованный OpenSSH `openssh-key-v1`, cipher `aes256-ctr`, KDF `bcrypt`, rounds `100`; политика генерации: `ssh-keygen -t ed25519 -a 100 -C "" -f <path>`.
- raw seed, 64-hex seed и извлечение seed из OpenSSH private key запрещены.

`-a 100` — параметр стоимости bcrypt KDF, а не гарантия достаточной стойкости слабого пароля. Пароли должны быть независимыми случайными passphrase (SHOULD: не менее шести Diceware-слов).

### 2.2 Ed25519 validation
Verifier MUST:
1. Проверять длину A и R ровно 32 байта.
2. Отклонять неканонические point encodings.
3. Отклонять identity.
4. Проверять принадлежность prime-order subgroup по нормативному алгоритму, применённому в R1.3.1; не заменять проверку простым curve decode.
5. Проверять `0 <= S < q`.
6. Использовать RFC 8032 test vectors как positive controls и small-order/identity/torsion cases как negative controls.
7. Сверять acceptance differential с OpenSSH в K18. Ни один случай, принятый нашим verifier, не может быть отвергнут OpenSSH. Любые расхождения в сторону более строгого нашего verifier допускаются только в явно перечисленных K18 случаях и только после фактического измерения на зафиксированной версии OpenSSH.

### 2.3 SSHSIG
Все authority signatures — SSHSIG v1:
- hash algorithm только `sha512`;
- reserved string только пустая;
- signature key type только `ssh-ed25519`;
- namespace определяется ролью и типом объекта;
- armor без данных до/после и с canonical base64;
- exact file bytes подписываются как SSHSIG protocol: `"SSHSIG" || string(namespace) || string(reserved) || string("sha512") || string(SHA-512(file_bytes))`.
- public key внутри SSHSIG MUST совпадать побайтно с публичным ключом, выбранным из заякоренного keyring.
- SSHSIG не заменяет проверку полномочий, chain linkage, seq, actor или anchor.

### 2.4 Роли и namespace
Authority keyring v2 допускает только:
| Role | Namespace | Полномочия |
|---|---|---|
| OWNER | `fox-history-v2@fox`, `fox-keyring-v2@fox`, `fox-chain-transition-v1@fox` | История от имени владельца; rotate; переход цепочки по правилам |
| RECOVERY | `fox-keyring-v2@fox`, `fox-chain-transition-v1@fox` | recover; переход цепочки при компрометации OWNER |
| AUDITOR | `fox-history-v2@fox` | Только независимая запись verdict; без keyring, recovery или promotion |
| CLAUDE | отсутствует | Не является ролью authority keyring; заметки Claude — недоверенные данные без полномочий |

CLAUDE MUST NOT быть записью в authority keyring. Одноразовая подпись заметки Claude, если используется, не является доказательством личности, аудита, согласия или полномочия.

Principal: `<key_id>.<ROLE>@fox`. `key_id` соответствует `^[a-z][a-z0-9-]{2,31}$`, уникален навсегда; `lab-` запрещён в боевом режиме. Role, key_id и public key immutable.

### 2.5 allowed_signers
`allowed_signers` MUST строиться заново для каждой проверяемой подписи из конкретной заякоренной версии keyring и проверяемых ограничений роли/seq. Файл не является источником доверия и не хранится как авторитетный артефакт.
Независимый verifier строит свой файл самостоятельно после проверки anchor и chain. Он не принимает готовый allowed_signers из репозитория или от основного verifier.

## 3. Канонический JSON и хеширование
Каждый подписанный объект — отдельный файл; подпись относится к точным байтам:
- UTF-8 без BOM; только печатаемый ASCII 0x20–0x7E;
- верхний уровень — JSON object;
- ключи объектов сортируются по байтам; разделители `,` и `:`; без пробелов и завершающего newline;
- строки используют только допустимые JSON escapes для quote и backslash; `\u` escapes запрещены;
- допустимые значения: строки, целые числа `0 <= n < 2^53`, booleans, null, массивы и объекты;
- запрещены floats, exponent notation, -0, ведущие нули, duplicate keys, invalid UTF-8, непечатный ASCII;
- parse MUST обнаруживать duplicate keys до создания обычного dict;
- после parse: `canonical(parsed) == original_bytes`, иначе reject.
- лимиты R1.4: максимум 1 MiB на keyring/history JSON, 4 MiB на SSHSIG armor, 32 уровня вложенности, 10 000 элементов суммарно, 16 KiB на строку. Превышение — INVALID_INPUT, без частичной обработки.
- SHA-256 считается над exact bytes файла; lowercase hex ровно 64 символа.
- anchor keyring: `fox-keyring-v2:<chain_id>:<epoch>:<sha256>`.
- anchor history: `fox-history-v2:<history_lineage_id>:<seq>:<sha256>`. History records carry both `history_lineage_id` and current `chain_id`.
Сравнение полное; префиксные сравнения запрещены.

## 4. Keyring v2

### 4.1 Файл и схема
Файлы: `keyring/<chain_id>/v000001.json` и detached подписи `v000001.json.<key_id>.sig`. Epoch начинается с 1 и непрерывен внутри chain_id.

Обязательные поля верхнего уровня:
- `format = "fox-keyring-v2"`;
- `chain_id` — 32 lowercase hex chars, случайный идентификатор цепочки;
- `epoch` — положительное целое;
- `change` — genesis / rotate / recover;
- `project = "FOX-MEDIA/FM-AUDIT-EXPORT"`;
- `prev` — SHA-256 предыдущей версии или 64 нуля для genesis;
- `recovery_threshold` — неизменяемое целое, установленное genesis;
- `keys` — полный append-only список ключей;
- `parent_chain` — null для первой цепочки или объект перехода по разделу 6.

Каждая запись ключа содержит ровно:
`key_id, role, public_key, valid_from_seq, revoked_from_seq, revoked_in_epoch`.
Неизвестные поля запрещены в v2.

### 4.2 Инварианты цепочки
- K-1: epoch ровно предыдущий + 1; prev равен SHA-256 точных байтов предыдущего JSON; пропуски запрещены.
- K-2: список append-only; старые key_id/role/public_key/valid_from_seq immutable; key_id и public_key уникальны во всей доступной цепочке и никогда не переиспользуются.
- K-3: отзыв только ужесточается. `revoked_from_seq` может перейти null → r или r → меньший r, но не увеличиваться и не возвращаться в null. `revoked_in_epoch` устанавливается один раз и неизменяем.
- K-4: право подписать epoch n определяется только keyring n-1 (для genesis — genesis ceremony).
- K-5: ключ, отозванный в epoch e, не может подписывать keyring с epoch > e. Подпись в самом epoch e допустима только если она соответствует полномочиям предыдущего keyring.
- K-6: продвижение/проверка как anchored требует точного совпадения chain_id, epoch и SHA-256 головы с external anchor. Нет anchor — UNANCHORED.

### 4.3 Матрица полномочий
Все подписи должны исходить от разных действующих ключей из предыдущей заякоренной версии. Повтор одной подписи или два key_id с одним public key запрещены.

| Изменение | rotate: OWNER threshold 1 | recover: RECOVERY threshold |
|---|---:|---:|
| Добавить OWNER с proof-of-possession | Да | Да |
| Отозвать OWNER с будущего seq | Да | Да |
| Отозвать OWNER ретроактивно | Нет | Да |
| Добавить/отозвать AUDITOR | Да, с будущего seq | Да, включая ретроактивный отзыв |
| Добавить RECOVERY | Нет | Только текущий recovery threshold + proof-of-possession нового ключа |
| Отозвать/заменить RECOVERY | Нет | Только текущий recovery threshold; нельзя уменьшать защиту ниже политики genesis без новой церемонии |
| Изменить chain_id/recovery_threshold | Нет | Нет; только новая церемония |
| Добавить CLAUDE/неизвестную роль | Нет | Нет |

Recovery threshold задаётся genesis и неизменяем. Для одного RECOVERY — threshold 1. Для двух RECOVERY с требованием согласия обоих — threshold 2. Нельзя менять threshold обычным rotate/recover. Подписи threshold должны принадлежать различным active RECOVERY key_id из предыдущей версии. Новый RECOVERY дополнительно подписывает proof-of-possession.

Для rotate OWNER может отозвать OWNER/AUDITOR только с `revoked_from_seq >= next_history_seq`. Для recover RECOVERY может задать более ранний seq. `revoked_in_epoch` всегда равен epoch версии, в которой отзыв впервые записан; последующие изменения revoked_from_seq не меняют revoked_in_epoch.

### 4.4 Genesis
Genesis подписывается каждым ключом OWNER и RECOVERY, перечисленным в genesis, с соответствующим proof-of-possession. AUDITOR может быть добавлен в genesis, но не получает права подписи genesis keyring. Владелец вручную устанавливает внешний anchor после независимой проверки всех полей и подписей. Genesis без external anchor = UNANCHORED.

## 5. Fork, rollback и статусы
- F-1: canonical chain для данной проверки — только цепочка, чья голова совпадает с external anchor.
- F-2: две валидные версии с одинаковыми epoch и prev — соседи. Две rotate или две recover дают FORK. recover против rotate может быть обозначен RECOVERY_SUPERSEDES_ROTATE только после проверки полномочий recover; однако это не меняет anchor автоматически. Продвижение возможно только после явного нового external anchor владельца на выбранную голову.
- F-3: старый OWNER не может отменить отзыв: K-3/K-5.
- F-4: rollback/anchor mismatch — FAIL; нельзя понизить epoch.
- F-5: fork можно обнаружить только среди предъявленных файлов. Скрытый fork не может быть исключён программно при неполном наборе источников.
- F-6: v1 допускается только для проверки исторических v1 записей с LEGACY статусом; v1 никогда не может удостоверять v2 и не допускает promotion.
- F-7: revoked key_id и public_key не могут быть повторно добавлены или использоваться под другим key_id.

### 5.1 Обязательные статусы
| Status | Значение | Exit |
|---|---|---:|
| ANCHORED_OK | Подписи, правила, цепочка и внешний anchor предъявленной головы валидны; глобальное отсутствие скрытого fork не утверждается | 0 |
| ANCHORED_OK_WITH_LIMITATIONS | Anchor совпал, но набор файлов неполон или проверка fork ограничена | 1 |
| BLOCKED_SECRET | Найден секрет или запрещённый материал экспорта | 2 |
| INVALID | Подпись/формат/роль/правило нарушены, anchor mismatch или fork в предъявленном наборе | 3 |
| INCOMPLETE | Не хватает обязательной версии/записи/подписи/предка | 4 |
| UNANCHORED | Внешний anchor отсутствует | 5 |

Exit 0 не означает, что скрытые ветки невозможны. В отчёте всегда `fork_exclusion = NOT_PROVABLE`. Любой FORK в предъявленном наборе запрещает запись/продвижение. Exit 1 также запрещает продвижение. В R1.4 `promotion_eligible = false` для всех результатов.

## 6. Переход на новую keyring chain
Новая chain создаётся только при потере/компрометации RECOVERY, потере всех ключей или изменении неизменяемой политики genesis. Она не стирает и не переписывает старую цепочку.

### 6.1 Parent link
Genesis новой chain содержит `parent_chain`:
`{chain_id, keyring_anchor, history_anchor, transition_kind, continuity, authorization_key_id}`.
Оба parent anchors должны быть внешними значениями, которые владелец уже хранит; нельзя брать их только из репозитория.

`transition_kind`: RECOVERY_LOST / RECOVERY_COMPROMISED / OWNER_COMPROMISED / ALL_KEYS_LOST / POLICY_RESET.  
`continuity`: CRYPTOGRAPHIC / OWNER_ATTESTED / DISCONTINUITY.

### 6.2 Подтверждение перехода
- RECOVERY_LOST: действующий старый OWNER подписывает transition statement в namespace `fox-chain-transition-v1@fox`; новый genesis подписывается всеми новыми OWNER и RECOVERY.
- OWNER_COMPROMISED: действующий старый RECOVERY threshold подписывает transition statement; новый genesis подписывается всеми новыми OWNER и RECOVERY.
- RECOVERY_COMPROMISED: старый OWNER подтверждает переход; украденный RECOVERY не участвует.
- ALL_KEYS_LOST: старой подписи нет. Новая цепочка получает `continuity = DISCONTINUITY`, не заявляет криптографическую преемственность. Старая история остаётся read-only, подтверждаемой только старым сохранённым anchor.
- POLICY_RESET: требуется отдельное решение владельца и независимый аудит; переход не может быть автоматическим.

Transition statement включает старые chain_id, keyring anchor и history anchor, новые chain_id и genesis hash, transition_kind и nonce. Подписи старой authority и новых genesis keys проверяются отдельно. Повтор nonce запрещён в пределах истории новой chain.

### 6.3 История при переходе
History seq монотонен и никогда не переиспользуется внутри `history_lineage_id`. При CRYPTOGRAPHIC/OWNER_ATTESTED переходе, когда старый history anchor сохранён и проверен, lineage_id сохраняется, а seq продолжается с предыдущего + 1. Если старый history anchor утрачен или недоступен, новая история получает новый случайный history_lineage_id, seq=1 и continuity=DISCONTINUITY; запрещено заявлять глобальную непрерывность. Первая запись новой chain:
- получает seq = предыдущий seq + 1;
- prev = SHA-256 последней старой записи;
- содержит `chain_transition` с точными parent anchors, новой chain_id, transition_kind, continuity и hash transition statement;
- подписывается новым OWNER; для CRYPTOGRAPHIC transition также прикладывается требуемая подпись старой authority.
Если старая история недоступна, новая история начинается с явной отметки DISCONTINUITY и не утверждает непрерывность. Нельзя подделывать отсутствующий prev или назначать старой истории новый anchor задним числом.

## 7. History v2 и отзыв
Файлы: `history/r<seq>.json` и `history/r<seq>.json.sig`. Объект содержит как минимум:
`format, chain_id, seq, prev, action, actor, signer, audit_id, package_sha256, keyring_epoch, keyring_sha256, verdict, data`.
`audit_id` имеет фиксированный формат и уникален навсегда в проекте. Аннулированный audit_id нельзя использовать повторно.

- R-1: signer key должен быть active по head keyring; `valid_from_seq <= seq`; `revoked_from_seq == null || seq < revoked_from_seq`; role = actor; referenced keyring version принадлежит canonical anchored chain и содержит этот key.
- R-2: retroactive revoke делает все записи с seq >= revoked_from_seq недействительными при каждой будущей проверке.
- R-3: seq и prev подписаны; история непрерывна; head совпадает с отдельным external history anchor.
- R-4: новый ключ не может подписывать seq до valid_from_seq.
- R-5: при неизвестном времени компрометации отзыв ставится с первого подозрительного seq. Недействительные записи не удаляются и не переписываются.
- R-6: seq никогда не переиспользуется. Повторное решение получает новый seq и новый audit_id; оно содержит `supersedes` с исходным audit_id, seq и package_sha256. Старое решение сохраняется со статусом INVALIDATED.
- R-7: RECOVERY не подписывает обычные history decisions. AUDITOR может подписывать только verdict records и не может менять keyring или разрешать promotion.
- R-8: любая запись новой chain следует правилам перехода из раздела 6.3.

## 8. Повторное использование и binding
Подписанный объект MUST связывать: format, chain_id, seq/epoch, prev, audit_id, package_sha256, actor, signer, namespace и referenced keyring hash. Подпись другого namespace, типа объекта, chain_id, seq или actor не может быть переиспользована. Principal и public key должны совпасть с заякоренным keyring. Unknown fields запрещены в protocol v2.

## 9. Независимая проверка
Независимый verifier MUST выполнить в этом порядке:
1. Получить external keyring anchor и history anchor вне репозитория.
2. Проверить синтаксис anchor и цепочку chain_id/epoch/hash/prev до головы.
3. Проверить все подписи keyring по полномочиям предыдущей версии; для genesis — все genesis proof-of-possession.
4. Собрать собственный allowed_signers для каждой подписи из правильной версии keyring.
5. Проверить SSHSIG штатным `ssh-keygen -Y verify` с ожидаемыми principal и namespace.
6. Независимо вычислить SHA-256 каждого точного файла стандартной утилитой.
7. Проверить history prev/seq, keyring references, validity/revocation и history anchor.
8. Проверить доступные соседи и вывести `fork_exclusion = NOT_PROVABLE`.
9. Сверить отчёт основного verifier и независимый отчёт. Любое расхождение — INVALID/FAIL.
10. Зафиксировать версии ОС, OpenSSH, Python и verifier commit SHA в отчёте.

Отчёт — только диагностический артефакт, не новый root of trust. Ручное чтение JSON не заменяет машинную проверку.

## 10. Экспорт и секреты
Экспорт — deny-by-default. Только явно перечисленные allowlisted paths/types могут попасть в архив. Неизвестный тип, неизвестное расширение, файл с секретным именем, private key block, OpenSSH private key, seed-like secret, symlink, nested archive, неизвестный бинарный файл или нераспознанный формат блокирует включение. Сканер — дополнительный слой, не единственная защита.
Сканировать/проверять необходимо исходные файлы, метаданные media, вложенные архивы, временные файлы, staged files, Git history, CI logs и artifacts. Не логировать содержимое потенциального секрета. В сомнительном случае исключить файл и выдать BLOCKED/INCOMPLETE, не включать его.

## 11. Атомарность и параллельные операции
- Immutable keyring/history files создаются через временный файл в том же filesystem, flush + fsync, atomic rename; существующий version path не перезаписывается.
- Порядок операции: создать и проверить подписанный объект → атомарно сохранить → независимо проверить → получить явное подтверждение владельца → обновить external anchor последним шагом.
- Если процесс остановился до anchor update, новая версия считается неподтверждённым кандидатом; старый anchor остаётся действующим.
- Если anchor обновлён, но файл/подпись не доступны — FAIL-CLOSED; восстановить файл из проверенной копии, не менять anchor автоматически.
- Перед обновлением anchor выполнить compare-and-swap: ожидаемый старый anchor должен совпадать с текущим. Несовпадение означает concurrent update и блокирует операцию.
- Локальный lock не заменяет compare-and-swap между устройствами.
- Никогда не применять force push для ветки протокола; immutable history и keyring paths.

## 12. Хранение и церемония
OWNER и RECOVERY хранятся зашифрованными OpenSSH private files с разными passphrases. После генерации verifier MUST прочитать OpenSSH private-key container metadata и подтвердить non-empty passphrase encryption, cipher=aes256-ctr, KDF=bcrypt и rounds=100; пустой passphrase или незашифрованный private file — отказ. Ни одно место не должно содержать private key и его пароль вместе. RECOVERY предпочтительно создавать на отдельном офлайн-устройстве. Бумажная копия должна иметь формально описанный перенос: UTF-8 ASCII armor или точный base64 payload, пронумерованные строки, контроль длины, SHA-256, двойную независимую сверку. Нельзя объявлять удаление файла с iOS гарантированным secure erase.
Места L1/L2/L3, владельцы доступа, процедура проверки подлинности хранилища и замены скомпрометированной копии фиксируются в церемониальном журнале без публикации секретов. Если один RECOVERY — потеря требует новой церемонии; если два — threshold 2 из 2, если это установлено genesis.

Первоначальная церемония и любая chain transition требуют отдельного явного разрешения владельца. Текущая спецификация такого разрешения не даёт.

## 13. Ограничения и остаточные риски
R1.4 не устраняет компрометацию разблокированного iPhone, вредоносный экран/ввод, фишинг нового anchor, принуждение, одновременную кражу L1/L2, компрометацию независимого verifier, CI или runner, скрытый fork при неполном наборе источников, а также потерю всех копий. Один владелец в ролях OWNER и аудитор не создаёт реального separation of duties. Эти риски должны быть видны в каждом итоговом отчёте, а не скрыты за PASS.

## 14. Тесты и приёмка
Требуются K01–K20, S01–S08, K18-V01–V40 и мутационные тесты для каждого правила K-1…K-6, F-1…F-7, R-1…R-8, переходов chain, атомарности, allowlist и concurrency. Точные K18 vectors находятся в `K18_VECTOR_MATRIX.md`; переходы — в `STATE_TRANSITIONS.md`.

P1: все тесты имеют exact expected status и exit code; локально и CI результаты совпадают.  
P2: исходные R1.3.1 tests проходят без изменения тестовых файлов; baseline pinned к commit `ad2e65008c75b50afb36f07a6939f59fcfc34e47`.  
P3: K18: ноль случаев «наш код принимает, OpenSSH отвергает» на зафиксированной версии OpenSSH.  
P4: все неэквивалентные мутанты убиты; эквивалентность каждого оставшегося мутанта доказана и документирована.  
P5: нет private material в рабочем дереве, Git history, artifacts, logs, archives, temp dirs; export deny-by-default проверен.  
P6: реальные ключи не созданы, телефон не использован, promotion flag False, PR #24/#1 не изменены, новый PR Draft.  
P7: независимый аудит спецификации и реализации — CONDITIONAL или выше; все критические блокеры закрыты. Никакой P1–P7 не может считаться выполненным по прогнозу.

Только совместное выполнение P1–P7 означает LABORATORY_VERIFIED. Это не production approval. Эксплуатация требует нового независимого аудита и отдельного решения владельца.

## 15. Изменения файлов и этапы
R1.4 lab implementation после отдельного разрешения:
- новый `fmae_keys.py`;
- `fmae_integrity.py` — history v2 и anchors;
- legacy `fmae_sign.py` остаётся без изменения алгоритма до отдельной миграции;
- новый CLI с verify-keyring, verify-history, allowed-signers, report;
- deny-by-default exporter allowlist;
- K01–K20, S01–S08, K18 differential vectors, mutation tests;
- `STATE_TRANSITIONS.md`, `K18_VECTOR_MATRIX.md`, `INDEPENDENT_VERIFY.md`, `KEY_CEREMONY.md`.
Совместимость v1 не заявляется до фактического прохождения исходных тестов без изменений.

## 16. Решения, оставленные владельцу
До будущей церемонии владелец должен отдельно решить:
1. один RECOVERY (threshold 1) или два в разных местах (threshold 2);
2. где создаётся RECOVERY и кто/что является L2/L3;
3. реальный второй AUDITOR или verdict, переданный владельцем;
4. разрешение на первоначальную церемонию;
5. отдельное разрешение на a-Shell disposable test;
6. отдельное разрешение на любые действия baseline/production.
Отсутствие решения не блокирует лабораторные тесты с одноразовыми ключами, но блокирует реальные ключи и эксплуатацию.
