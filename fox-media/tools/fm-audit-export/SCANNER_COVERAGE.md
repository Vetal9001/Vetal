# Scanner coverage report (R1.3)

The scanner never claims perfect detection. This report says what it finds, what it does not, and how often it
stops an export by mistake, measured on a documented synthetic corpus and on real project files.

## Two layers
| Layer | Module | Methods |
|---|---|---|
| regex | `fmae_scan.SECRET_RULES`, `PII_RULES` | known token formats (cloud, git, AI, chat, payment, package, mail, telephony keys), private-key headers, URL credentials, keyword assignments, bearer headers, netrc; e-mail, phone, IBAN shape, card shape, GPS |
| independent | `fmae_detect.detect_line` | entropy of long tokens (with hash/UUID/identifier/media filters); check digits: Luhn + issuer prefix (cards), ISO 13616 mod 97 + country length (IBAN), date + mod 11 (Czech/Slovak birth numbers); structure: JWT header decodes to JSON with "alg", OpenSSH key body, PuTTY key file, PGP private key block |

Both layers run on every line the scanner sees (text files, and text extracted from PNG/JPEG/WEBP/EXIF/XMP/ICC/C2PA/
MP4/WAV/OOXML metadata). Any finding from either layer stops the export (BLOCKED_SECRET, exit 2; L165). A reviewed
false positive can only be accepted with an allowlist entry (path + rule [+ line]). Files that cannot be inspected
completely stay fail-closed exactly as before (UNVERIFIED excluded, PARTIAL/UNCHECKED never FULL).

## Corpus (tests/scan_corpus.py, synthetic, built at run time; reproduce: `python3 tests/scan_corpus.py`)
MUST_DETECT: 37 detected, 0 missed (regex layer alone: 28)
MUST_NOT_FLAG: 0 false positives, 21 clean
KNOWN_MISSES detected anyway: []
KNOWN_FALSE_POSITIVES no longer flagged: []

| ID | Group | Category | Detected | Layer(s) | Rule(s) | Regex layer alone |
|---|---|---|---|---|---|---|
| D01 | MUST_DETECT | cloud key | yes | regex | aws_access_key | yes |
| D02 | MUST_DETECT | git token | yes | independent, regex | github_token, high_entropy_token | yes |
| D03 | MUST_DETECT | git token | yes | independent, regex | github_token, high_entropy_token | yes |
| D04 | MUST_DETECT | AI API key | yes | independent, regex | high_entropy_token, openai_anthropic_key | yes |
| D05 | MUST_DETECT | AI API key | yes | independent, regex | high_entropy_token, openai_anthropic_key | yes |
| D06 | MUST_DETECT | cloud key | yes | independent, regex | google_api_key, high_entropy_token | yes |
| D07 | MUST_DETECT | chat token | yes | independent, regex | high_entropy_token, slack_token | yes |
| D08 | MUST_DETECT | payment API key | yes | independent, regex | high_entropy_token, stripe_key | yes |
| D09 | MUST_DETECT | bot token | yes | independent, regex | high_entropy_token, telegram_bot_token | yes |
| D10 | MUST_DETECT | JWT | yes | independent, regex | high_entropy_token, jwt, jwt_structure | yes |
| D11 | MUST_DETECT | private key | yes | regex | private_key_block | yes |
| D12 | MUST_DETECT | private key | yes | independent | openssh_private_key_body | no |
| D13 | MUST_DETECT | private key | yes | independent | pgp_private_key_block | no |
| D14 | MUST_DETECT | private key | yes | independent | putty_private_key | no |
| D15 | MUST_DETECT | URL credentials | yes | regex | email_address, url_with_credentials | yes |
| D16 | MUST_DETECT | hardcoded password | yes | regex | hardcoded_credential | yes |
| D17 | MUST_DETECT | bearer header | yes | regex | bearer_header | yes |
| D18 | MUST_DETECT | git token | yes | regex | gitlab_token | yes |
| D19 | MUST_DETECT | package token | yes | independent, regex | high_entropy_token, npm_token | yes |
| D20 | MUST_DETECT | package token | yes | independent, regex | high_entropy_token, pypi_token | yes |
| D21 | MUST_DETECT | AI API key | yes | independent, regex | high_entropy_token, huggingface_token | yes |
| D22 | MUST_DETECT | mail API key | yes | independent, regex | high_entropy_token, sendgrid_key | yes |
| D23 | MUST_DETECT | telephony key | yes | regex | twilio_key | yes |
| D24 | MUST_DETECT | cloud key | yes | independent, regex | azure_storage_key, high_entropy_token | yes |
| D25 | MUST_DETECT | netrc | yes | regex | netrc_password | yes |
| D26 | MUST_DETECT | unprefixed key (entropy) | yes | independent | high_entropy_token | no |
| D27 | MUST_DETECT | unquoted YAML key (entropy) | yes | independent | high_entropy_token | no |
| D28 | MUST_DETECT | unprefixed key (entropy) | yes | independent | high_entropy_token | no |
| D29 | MUST_DETECT | e-mail | yes | regex | email_address | yes |
| D30 | MUST_DETECT | phone | yes | regex | phone_number | yes |
| D31 | MUST_DETECT | IBAN | yes | independent, regex | iban, iban_checksum | yes |
| D32 | MUST_DETECT | IBAN | yes | independent, regex | iban, iban_checksum, payment_card | yes |
| D33 | MUST_DETECT | payment card | yes | independent, regex | payment_card, payment_card_luhn | yes |
| D34 | MUST_DETECT | payment card | yes | independent | payment_card_luhn | no |
| D35 | MUST_DETECT | payment card | yes | independent | payment_card_luhn | no |
| D36 | MUST_DETECT | national ID | yes | independent | birth_number_cz_sk | no |
| D37 | MUST_DETECT | GPS | yes | regex | gps_coordinates | yes |
| N01 | MUST_NOT_FLAG | SHA-256 hex | no | - | - | no |
| N02 | MUST_NOT_FLAG | git commit | no | - | - | no |
| N03 | MUST_NOT_FLAG | UUID | no | - | - | no |
| N04 | MUST_NOT_FLAG | data URI image | no | - | - | no |
| N05 | MUST_NOT_FLAG | lockfile SRI | no | - | - | no |
| N06 | MUST_NOT_FLAG | file name | no | - | - | no |
| N07 | MUST_NOT_FLAG | file name | no | - | - | no |
| N08 | MUST_NOT_FLAG | decimal | no | - | - | no |
| N09 | MUST_NOT_FLAG | nanosecond time | no | - | - | no |
| N10 | MUST_NOT_FLAG | placeholder | no | - | - | no |
| N11 | MUST_NOT_FLAG | placeholder | no | - | - | no |
| N12 | MUST_NOT_FLAG | doc e-mail | no | - | - | no |
| N14 | MUST_NOT_FLAG | card fails Luhn | no | - | - | no |
| N15 | MUST_NOT_FLAG | impossible birth date | no | - | - | no |
| N16 | MUST_NOT_FLAG | identifier | no | - | - | no |
| N17 | MUST_NOT_FLAG | prose | no | - | - | no |
| N18 | MUST_NOT_FLAG | Python code | no | - | - | no |
| N19 | MUST_NOT_FLAG | ISBN / order no. | no | - | - | no |
| N20 | MUST_NOT_FLAG | version | no | - | - | no |
| N21 | MUST_NOT_FLAG | JWT-like dotted names | no | - | - | no |
| N22 | MUST_NOT_FLAG | hex key without keyword | no | - | - | no |
| M01 | KNOWN_MISSES | low-entropy password in prose | no | - | - | no |
| M02 | KNOWN_MISSES | hex-encoded secret without keyword | no | - | - | no |
| M03 | KNOWN_MISSES | personal name | no | - | - | no |
| M04 | KNOWN_MISSES | postal address | no | - | - | no |
| M05 | KNOWN_MISSES | birth date | no | - | - | no |
| M06 | KNOWN_MISSES | secret split over two lines | no | - | - | no |
| M07 | KNOWN_MISSES | short random key | no | - | - | no |
| F01 | KNOWN_FALSE_POSITIVES | IBAN-shaped string with wrong check digits (regex layer) | yes | regex | iban | yes |
| F02 | KNOWN_FALSE_POSITIVES | base64 of English text (entropy layer) | yes | independent | high_entropy_token | no |


Totals: true positives 37/37 (regex layer alone would find 28/37), false positives 0/21 on the harmless set.
The 9 samples only the independent layer finds: D12–D14 (OpenSSH/PGP/PuTTY keys without the PEM header),
D26–D28 (unprefixed or unquoted keys), D34–D35 (card numbers without spaces), D36 (birth number). Checked by L164.

## Known misses (false negatives, stay documented; L163 fails if one starts being detected without updating this file)
M01 low-entropy password in prose · M02 hex-encoded secret without keyword (hex is skipped to avoid flagging hashes) ·
M03 personal names · M04 postal addresses · M05 birth dates · M06 secrets split over lines · M07 random keys shorter than
32 characters without a known prefix or keyword. Also outside the corpus: secrets inside binary payloads that are not
parsed (e.g. MP4 mdat, image pixels), encrypted or compressed blobs, images of text (no OCR), languages/formats of
national IDs other than CZ/SK.

## Known false positives (accepted: a stop is the safe direction)
F01 IBAN-shaped string with wrong check digits (regex layer keeps the shape rule) · F02 base64 of ordinary text
(entropy layer cannot tell it from a key).

## Real project files (read-only measurement, counts only)
$ python3 tests/scan_realdata.py <repository checkout> /mnt/project-files/fox-media
text files: 1178, lines: 341646
regex        email_address                13
regex        gps_coordinates              1
regex        hardcoded_credential         3
regex        iban                         2
regex        payment_card                 1
regex        phone_number                 1
independent-layer findings total: 0

The regex findings above are the same rules as before R1.3 (they come from test fixtures, documentation examples and
code in the scanned tree; exports of NOCT never contained them). The independent layer produced 0 findings on
1178 real text files. Caution: its filters were tuned on this same data (first runs flagged decimals, file names and
lockfile hashes), so this number shows the absence of false positives here, not a general false-positive rate.

## Mutation coverage
Each independent method has a mutant in the mutation run (entropy threshold, hash filter, Luhn, IBAN, birth number,
JWT alg check, structural markers, detector wiring); see the R1.3 audit package.
