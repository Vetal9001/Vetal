# FM-AUDIT-EXPORT R1.4 — независимая проверка

**Статус:** лабораторная процедура; не выполнять на реальных ключах без отдельного разрешения владельца.

## 1. Входы
Независимый проверяющий получает:
- внешний keyring anchor от владельца, не из репозитория;
- внешний history anchor от владельца, не из репозитория;
- полный предъявленный каталог keyring и history;
- версию OpenSSH и verifier commit SHA;
- никаких private keys, паролей или recovery material.

Если anchor получен из того же репозитория, проверка считается UNANCHORED.

## 2. Порядок
1. Разобрать anchor строгим парсером; проверить chain_id, epoch/seq и lowercase SHA-256.
2. Найти точную версию головы. Считать SHA-256 исходных байтов стандартной утилитой и сравнить весь anchor.
3. Проверить каждую версию от genesis: canonical JSON, prev, epoch, immutable fields, revocation monotonicity, role permissions, proof-of-possession.
4. Для каждой подписи независимо построить allowed_signers из правильной версии keyring; не использовать файл из архива или репозитория.
5. Выполнить штатную проверку SSHSIG:
   `ssh-keygen -Y verify -f <generated-allowed-signers> -I <principal> -n <namespace> -s <signature-file> < <signed-file>`
6. Проверить SHA-256 всех точных файлов и все history prev/seq/keyring references.
7. Проверить все соседние версии, присутствующие во входном наборе. Любой fork — блокировка.
8. Сверить поля отчёта собственного verifier с независимым результатом.
9. Зафиксировать, что fork exclusion = NOT_PROVABLE даже при отсутствии соседей во входном наборе.

## 3. Что должно быть в отчёте
Для каждого keyring/history объекта:
- relative path, byte length, SHA-256;
- format, chain_id, epoch/seq, prev;
- signer principal, key_id, role, namespace;
- referenced keyring epoch/hash;
- OpenSSH version и результат ssh-keygen;
- состояние отзыва и valid_from_seq/revoked_from_seq;
- status, exit code, observed_fork, fork_exclusion;
- verifier commit SHA, OS image, Python version.

Отчёт не содержит приватных ключей, паролей, сырых seed или содержимого потенциального секрета. Диагностический отчёт не является новым якорем.

## 4. Минимальные команды (лабораторные фикстуры)
```sh
ssh -V
shasum -a 256 keyring/<chain_id>/v000001.json
ssh-keygen -Y verify -f ./generated.allowed_signers \
  -I owner-1.OWNER@fox -n fox-keyring-v2@fox \
  -s keyring/<chain_id>/v000001.json.owner-1.sig \
  < keyring/<chain_id>/v000001.json
```
Для каждой последующей версии allowed_signers строится по предыдущему keyring, а не по самой проверяемой версии. Для history используется keyring version, указанная в записи, с дополнительной проверкой статуса ключа по заякоренной голове.

## 5. Независимость
Проверка на том же iPhone, где хранятся ключи и anchor, не защищает от компрометации этого телефона. Предпочтителен второй компьютер/CI runner, которому владелец передал anchor по независимому каналу. Claude может подготовить диагностический отчёт, но не является доверенным аудитором и не получает authority key.
