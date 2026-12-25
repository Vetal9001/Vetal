-- R5 (F-R4-01): indexes so that the every-minute cron does not read whole tables. Additive only: no data is changed or
-- deleted. NOT APPLIED to the live database. Apply only with the owner's permission:
--   wrangler d1 execute noct-desk --remote --file migrations/0002_indexes.sql
-- Partial indexes: they hold only the rows the cron looks for, so old SENT/DONE rows cost nothing to skip.
CREATE INDEX IF NOT EXISTS outbox_pending   ON outbox(created_at, id) WHERE status='PENDING';
CREATE INDEX IF NOT EXISTS outbox_sending   ON outbox(sending_at) WHERE status='SENDING';
CREATE INDEX IF NOT EXISTS outbox_once_sent ON outbox(draft_id, id) WHERE class='ONCE' AND status='SENT';
CREATE INDEX IF NOT EXISTS outbox_once_time ON outbox(created_at) WHERE class='ONCE';
CREATE INDEX IF NOT EXISTS drafts_status    ON drafts(status, publish_at);
CREATE INDEX IF NOT EXISTS inbox_status     ON inbox(status, update_id);
