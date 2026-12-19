// FM-SYS-001-R2 regression tests (auditor findings R2-01..R2-04). EMULATION: node:sqlite for D1, fake Telegram.
// `interleave` forces the worst order of two concurrent cron runs; it does not prove real D1 behaviour.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeDesk, CHANNEL } from './harness.js';
import { verifyLog } from '../src/desk.js';

const MIN = 60_000;
const audits = (t, action, id) => t.db.q('SELECT seq FROM audit_log WHERE action=? AND draft_id=?', action, id).length;
const ownerTexts = (t) => t.toOwner().map((x) => x.payload.text);
const NOT_SENT = /nothing was sent|not sent|nothing sent/i;

async function approvedButHeld(t, text) {
  t.env.PUBLISH_ENABLED = 'false';
  const id = await t.approveFlow(text);
  t.env.PUBLISH_ENABLED = 'true';
  return id;
}
function putOnce(t, id, version, status, result = null) {
  t.db.raw.prepare("INSERT INTO outbox (id, method, payload, class, status, attempts, draft_id, result, created_at, sending_at) VALUES (?,?,?,?,?,1,?,?,?,?)")
    .run(`cron:${id}:${version}`, 'sendMessage', '{}', 'ONCE', status, id, result, '2026-12-20T09:00:00.000Z', '2026-12-20T09:00:00.000Z');
}

test('R2-01a PUBLISHING + outbox UNKNOWN -> draft UNKNOWN, owner told it MAY have been published, never "not sent"', async () => {
  const t = makeDesk();
  const id = await approvedButHeld(t, 'r2 one');
  t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
  putOnce(t, id, 1, 'UNKNOWN');
  await t.cron();
  assert.equal(t.draft(id).status, 'UNKNOWN');
  const msg = ownerTexts(t).filter((x) => x.includes(id)).pop() || '';
  assert.match(msg, /may have been published/i);
  assert.doesNotMatch(msg, NOT_SENT);
  assert.equal(t.channelPosts().length, 0);
  t.advance(MIN); await t.cron();
  assert.equal(t.draft(id).status, 'UNKNOWN', 'UNKNOWN is never resolved automatically');
});

test('R2-01b PUBLISHING + outbox FAILED (Telegram refused) -> UNKNOWN with the refusal quoted, no resend', async () => {
  const t = makeDesk();
  const id = await approvedButHeld(t, 'r2 one b');
  t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
  putOnce(t, id, 1, 'FAILED', 'Bad Request: chat not found');
  await t.cron();
  assert.equal(t.draft(id).status, 'UNKNOWN');
  assert.match(ownerTexts(t).filter((x) => x.includes(id)).pop(), /refused.*chat not found/i);
  assert.equal(t.channelPosts().length, 0);
});

test('R2-01c PUBLISHING with no publication record at all -> wording says no send attempt is recorded (not a proof of absence)', async () => {
  const t = makeDesk();
  const id = await approvedButHeld(t, 'r2 one c');
  t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
  await t.cron();
  const msg = ownerTexts(t).filter((x) => x.includes(id)).pop() || '';
  assert.match(msg, /no send attempt is recorded/i);
  assert.match(msg, /check the channel/i);
});

test('R2-02 SENT + PUBLISHING, two crons interleaved -> one "published" audit, chain intact, no resend', async () => {
  const t = makeDesk();
  const id = await approvedButHeld(t, 'r2 two');
  t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
  putOnce(t, id, 1, 'SENT', '777');
  t.db.interleave(/status='PUBLISHED'/, () => t.cron());
  await t.cron();
  assert.equal(t.draft(id).status, 'PUBLISHED');
  assert.equal(t.draft(id).published_msg, 777);
  assert.equal(audits(t, 'published', id), 1);
  assert.equal((await verifyLog(t.db)).ok, true);
  assert.equal(t.channelPosts().length, 0);
});

test('R2-03a collision with an existing UNKNOWN record -> no send, owner told it MAY have been published', async () => {
  const t = makeDesk();
  const id = await approvedButHeld(t, 'r2 three');
  putOnce(t, id, 1, 'UNKNOWN');
  await t.cron(); t.advance(MIN); await t.cron();
  assert.equal(t.channelPosts().length, 0);
  assert.equal(t.draft(id).status, 'UNKNOWN');
  const msg = ownerTexts(t).filter((x) => x.includes(id)).pop() || '';
  assert.match(msg, /may have been published/i);
  assert.doesNotMatch(msg, NOT_SENT);
});

test('R2-03b collision with an existing SENT record -> no send, owner told Telegram confirmed message N', async () => {
  const t = makeDesk();
  const id = await approvedButHeld(t, 'r2 three b');
  putOnce(t, id, 1, 'SENT', '4242');
  await t.cron(); t.advance(MIN); await t.cron();
  assert.equal(t.channelPosts().length, 0);
  const msg = ownerTexts(t).filter((x) => x.includes(id)).pop() || '';
  assert.match(msg, /confirmed.*4242/i);
  assert.doesNotMatch(msg, NOT_SENT);
});

test('R2-04a Telegram confirmed, outbox SENT, recovery batch fails 6 times -> eventually PUBLISHED once, never resent', async () => {
  const t = makeDesk();
  const id = await t.approveFlow('r2 four');
  t.db.fail('batch', /status='PUBLISHED'/, 7);   // main success batch + 6 recovery attempts
  for (let i = 0; i < 10; i++) { await t.cron(); t.advance(MIN); }
  assert.equal(t.channelPosts().length, 1);
  assert.equal(t.draft(id).status, 'PUBLISHED');
  assert.equal(audits(t, 'published', id), 1);
  assert.equal((await verifyLog(t.db)).ok, true);
  assert.ok(!ownerTexts(t).some((x) => x.includes(id) && /UNKNOWN|stuck/i.test(x)), 'no false UNKNOWN or orphan alarm');
});

test('R2-04b Telegram confirmed but even the proof write fails -> UNKNOWN after 10 min, never resent', async () => {
  const t = makeDesk();
  const id = await t.approveFlow('r2 four b');
  t.db.fail('batch', /status='PUBLISHED'/, 1);
  t.db.fail('run', /SET status='SENT', result=\? WHERE id=\? AND status( IN \('SENDING','UNKNOWN'\)|='SENDING')/, 1);   // R3: matches old and new SQL
  for (let i = 0; i < 13; i++) { await t.cron(); t.advance(MIN); }
  assert.equal(t.channelPosts().length, 1);
  assert.equal(t.draft(id).status, 'UNKNOWN');
});

test('R2-06 orphan handled by two interleaved crons -> one audit row, one owner message', async () => {
  const t = makeDesk();
  const id = await approvedButHeld(t, 'r2 six');
  t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
  t.db.interleave(/error='orphan/, () => t.cron());
  await t.cron();
  assert.equal(t.db.q("SELECT COUNT(*) n FROM audit_log WHERE draft_id=? AND action LIKE '%unknown%'", id)[0].n, 1);
  assert.equal(ownerTexts(t).filter((x) => x.includes(id) && /check the channel/i.test(x)).length, 1);
  assert.equal((await verifyLog(t.db)).ok, true);
});

test('R2-07 UNKNOWN sweep by two interleaved crons -> one "unknown" audit row, one owner message, no resend', async () => {
  const t = makeDesk({ tg: (m, p) => { if (String(p.chat_id) === String(CHANNEL)) throw new Error('timeout'); return { ok: true, result: { message_id: 1 } }; } });
  const id = await t.approveFlow('r2 seven');
  await t.cron();
  t.advance(11 * MIN);
  t.db.interleave(/SET status='UNKNOWN'/, () => t.cron());
  await t.cron();
  assert.equal(audits(t, 'unknown', id), 1);
  assert.equal(ownerTexts(t).filter((x) => x.includes(id) && /UNKNOWN/.test(x)).length, 1);
  assert.equal(t.channelPosts().length, 1);
  assert.equal((await verifyLog(t.db)).ok, true);
});

// Variants: the other cron commits between this cron's state SELECT and its audit-tail read (no PK conflict to hide a duplicate).
const TAIL = /SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1/;

test('R2-02b SENT + PUBLISHING, other cron commits before our audit read -> still one "published" audit', async () => {
  const t = makeDesk();
  const id = await approvedButHeld(t, 'r2 two b');
  t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
  putOnce(t, id, 1, 'SENT', '778');
  t.db.interleaveRead(TAIL, () => t.cron());
  await t.cron();
  assert.equal(t.draft(id).status, 'PUBLISHED');
  assert.equal(audits(t, 'published', id), 1);
  assert.equal((await verifyLog(t.db)).ok, true);
});

test('R2-06b orphan, other cron commits before our audit read -> one audit row', async () => {
  const t = makeDesk();
  const id = await approvedButHeld(t, 'r2 six b');
  t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
  t.db.interleaveRead(TAIL, () => t.cron());
  await t.cron();
  assert.equal(t.db.q("SELECT COUNT(*) n FROM audit_log WHERE draft_id=? AND action LIKE '%unknown%'", id)[0].n, 1);
  assert.equal((await verifyLog(t.db)).ok, true);
});

test('R2-07b UNKNOWN sweep, other cron commits before our audit read -> one "unknown" audit row, one message', async () => {
  const t = makeDesk({ tg: (m, p) => { if (String(p.chat_id) === String(CHANNEL)) throw new Error('timeout'); return { ok: true, result: { message_id: 1 } }; } });
  const id = await t.approveFlow('r2 seven b');
  await t.cron();
  t.advance(11 * MIN);
  t.db.interleaveRead(TAIL, () => t.cron());
  await t.cron();
  assert.equal(audits(t, 'unknown', id), 1);
  assert.equal(ownerTexts(t).filter((x) => x.includes(id) && /UNKNOWN/.test(x)).length, 1);
  assert.equal((await verifyLog(t.db)).ok, true);
});
