-- NOCT Desk — D1 schema (FM-TG-SECURITY-001 v1.2)
-- Create the database with: wrangler d1 create noct-desk --jurisdiction=eu

CREATE TABLE IF NOT EXISTS inbox (
  update_id   INTEGER PRIMARY KEY,
  kind        TEXT NOT NULL,          -- owner_msg | callback | service | stranger | whoami | other
  data        TEXT,                   -- minimal fields only; NULL for other
  status      TEXT NOT NULL,          -- NEW | PROCESSING | DONE | RETRY | DEAD
  attempts    INTEGER NOT NULL DEFAULT 0,
  lease_until TEXT,
  received_at TEXT NOT NULL,
  outcome     TEXT                    -- applied | noop | rejected | dead
);

CREATE TABLE IF NOT EXISTS drafts (
  id             TEXT PRIMARY KEY,
  kind           TEXT NOT NULL,       -- post
  body           TEXT NOT NULL,
  target         TEXT NOT NULL,       -- channel
  publish_at     TEXT,
  status         TEXT NOT NULL,       -- PENDING | PENDING_CONFIRM | APPROVED | PUBLISHING | PUBLISHED | FAILED | UNKNOWN | REJECTED | EXPIRED | DELETED
  version        INTEGER NOT NULL DEFAULT 1,
  nonce          TEXT,
  created_at     TEXT NOT NULL,
  decided_at     TEXT,
  published_msg  INTEGER,
  error          TEXT,
  last_update_id INTEGER
);

CREATE TABLE IF NOT EXISTS outbox (
  id          TEXT PRIMARY KEY,
  method      TEXT NOT NULL,
  payload     TEXT NOT NULL,
  class       TEXT NOT NULL,          -- SAFE_REPEAT | ONCE
  status      TEXT NOT NULL,          -- PENDING | SENDING | SENT | FAILED | UNKNOWN
  attempts    INTEGER NOT NULL DEFAULT 0,
  not_before  TEXT,
  sending_at  TEXT,
  draft_id    TEXT,
  result      TEXT,
  created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
  seq       INTEGER PRIMARY KEY,
  ts        TEXT NOT NULL,
  actor     TEXT NOT NULL,
  action    TEXT NOT NULL,
  draft_id  TEXT,
  detail    TEXT,
  prev_hash TEXT NOT NULL,
  hash      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

INSERT OR IGNORE INTO settings (key, value) VALUES ('paused', '0');

-- R5 indexes (same statements as migrations/0002_indexes.sql)
CREATE INDEX IF NOT EXISTS outbox_pending   ON outbox(created_at, id) WHERE status='PENDING';
CREATE INDEX IF NOT EXISTS outbox_sending   ON outbox(sending_at) WHERE status='SENDING';
CREATE INDEX IF NOT EXISTS outbox_once_sent ON outbox(draft_id, id) WHERE class='ONCE' AND status='SENT';
CREATE INDEX IF NOT EXISTS outbox_once_time ON outbox(created_at) WHERE class='ONCE';
CREATE INDEX IF NOT EXISTS drafts_status    ON drafts(status, publish_at);
CREATE INDEX IF NOT EXISTS inbox_status     ON inbox(status, update_id);

-- Pictures of planned posts (same statement as migrations/0003_media.sql)
CREATE TABLE IF NOT EXISTS media (name TEXT PRIMARY KEY, data TEXT NOT NULL, created_at TEXT NOT NULL);
