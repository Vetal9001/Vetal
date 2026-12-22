-- Extra tables for the TEST database only (in addition to ../schema.sql). Never apply to the production D1.
CREATE TABLE IF NOT EXISTS stub_calls (rowid INTEGER PRIMARY KEY, method TEXT, chat TEXT, text TEXT, msg INTEGER);
CREATE TABLE IF NOT EXISTS results (i INTEGER PRIMARY KEY, day TEXT, scenario TEXT, n INTEGER, ok INTEGER, why TEXT, crashed INTEGER, batch_errors INTEGER, read INTEGER, written INTEGER);
-- R5 isolation + dead-man switch. The marker makes wiping possible ONLY in a database created for the harness.
CREATE TABLE IF NOT EXISTS harness_marker (value TEXT PRIMARY KEY);
INSERT OR IGNORE INTO harness_marker (value) VALUES ('NOCT-DESK-TEST-DB');
CREATE TABLE IF NOT EXISTS control (key TEXT PRIMARY KEY, value TEXT NOT NULL);
