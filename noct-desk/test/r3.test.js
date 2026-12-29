// FM-SYS-001-R3 regression tests (auditor verdict on R2, items R2-P1-01 and R2-P1-03). EMULATION: node:sqlite for D1,
// fake Telegram. This is not a test of real Cloudflare D1 concurrency (see R2-P1-02 test plan).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeDesk, CHANNEL } from './harness.js';
import { verifyLog } from '../src/desk.js';

const MIN = 60_000;
const audits = (t, action, id) => t.db.q('SELECT seq FROM audit_log WHERE action=? AND draft_id=?', action, id).length;
const ownerTexts = (t, id) => t.toOwner().map((x) => x.payload.text).filter((x) => x.includes(id));
const tick = () => new Promise((r) => setTimeout(r, 5));

// Draft at version 2 (as after UNKNOWN -> /resolve pending -> re-approval), held APPROVED; body "NEW <id>".
async function draftV2(t, label) {
  t.env.PUBLISH_ENABLED = 'false';
  const id = await t.approveFlow(`NEW ${label}`);
  t.env.PUBLISH_ENABLED = 'true';
  t.db.raw.prepare('UPDATE drafts SET version=2 WHERE id=?').run(id);
  return id;
}
// Publication row of an OLDER version (v1). If it were ever sent, the channel would receive the text "OLD".
// R4: an old SENT row is ACKNOWLEDGED (its late-proof notice `late:<row>` exists) unless ack=false. Unacknowledged proof
// is covered by test/r4.test.js (the newer version is then held, audit R3-C1).
function oldRow(t, id, status, { ack = true } = {}) {
  if (status === 'SENT' && ack) {
    t.db.raw.prepare("INSERT INTO outbox (id, method, payload, class, status, attempts, draft_id, created_at) VALUES (?,?,?,?,?,1,?,?)")
      .run(`late:cron:${id}:1`, 'sendMessage', '{}', 'SAFE_REPEAT', 'SENT', id, '2026-12-20T08:01:00.000Z');
  }
  const result = status === 'SENT' ? '111' : status === 'FAILED' ? 'Bad Request: old refusal' : null;
  t.db.raw.prepare("INSERT INTO outbox (id, method, payload, class, status, attempts, draft_id, result, created_at, sending_at) VALUES (?,?,?,?,?,?,?,?,?,?)")
    .run(`cron:${id}:1`, 'sendMessage', JSON.stringify({ chat_id: String(CHANNEL), text: 'OLD' }), 'ONCE', status, status === 'PENDING' ? 0 : 1, id, result,
      '2026-12-20T08:00:00.000Z', status === 'PENDING' ? null : '2026-12-20T08:00:00.000Z');
}
const oldPosts = (t) => t.channelPosts().filter((x) => x.payload.text === 'OLD').length;
const newPosts = (t) => t.channelPosts().filter((x) => x.payload.text.startsWith('NEW')).length;
async function crons(t, n) { for (let i = 0; i < n; i++) { await t.cron(); t.advance(MIN); } }

test('R2-P1-01 old version ONCE SENT (acknowledged), current version PUBLISHING with no ONCE row -> orphan detected for the current version', async () => {
  const t = makeDesk();
  const id = await draftV2(t, 'p101');
  oldRow(t, id, 'SENT');
  t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
  await crons(t, 3);
  assert.equal(t.draft(id).status, 'UNKNOWN');
  assert.equal(t.draft(id).published_msg, null, 'message 111 of version 1 is never attributed to version 2');
  assert.equal(audits(t, 'orphan_unknown', id), 1);
  assert.equal(audits(t, 'published', id), 0);
  assert.match(ownerTexts(t, id).join('\n'), /no send attempt is recorded for version 2/);
  assert.equal(t.channelPosts().length, 0);
  assert.equal((await verifyLog(t.db)).ok, true);
});

export const OLD_STATES = ['SENT', 'UNKNOWN', 'FAILED', 'PENDING', 'SENDING'];

for (const s of OLD_STATES) {
  test(`R3-A[${s}] old v1 ${s} + current v2 PUBLISHING without ONCE -> v2 orphan -> UNKNOWN, nothing sent, one alarm`, async () => {
    const t = makeDesk();
    const id = await draftV2(t, `a-${s}`);
    oldRow(t, id, s);
    t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
    await crons(t, 3);
    assert.equal(t.channelPosts().length, 0, 'no send of any version');
    assert.equal(t.draft(id).status, 'UNKNOWN');
    assert.equal(t.draft(id).published_msg, null);
    assert.equal(audits(t, 'orphan_unknown', id), 1);
    assert.equal(ownerTexts(t, id).filter((x) => /stuck in sending state/.test(x)).length, 1);
    const old = t.db.one('SELECT status FROM outbox WHERE id=?', `cron:${id}:1`).status;
    assert.equal(old, { SENT: 'SENT', UNKNOWN: 'UNKNOWN', FAILED: 'FAILED', PENDING: 'FAILED', SENDING: 'UNKNOWN' }[s]);
    assert.equal((await verifyLog(t.db)).ok, true);
  });

  test(`R3-B[${s}] old v1 ${s} + current v2 APPROVED -> v2 published exactly once with its own message id`, async () => {
    const t = makeDesk();
    const id = await draftV2(t, `b-${s}`);
    oldRow(t, id, s);
    await crons(t, 4);
    assert.equal(oldPosts(t), 0, 'old version never sent');
    assert.equal(newPosts(t), 1);
    const d = t.draft(id);
    assert.equal(d.status, 'PUBLISHED');
    assert.notEqual(d.published_msg, 111);
    assert.equal(String(d.published_msg), t.db.one('SELECT result FROM outbox WHERE id=?', `cron:${id}:2`).result);
    assert.equal(audits(t, 'published', id), 1);
    assert.equal((await verifyLog(t.db)).ok, true);
  });

  test(`R3-C[${s}] old v1 ${s} + current v2 PUBLISHING with queued v2 row, desk paused then resumed -> one post (v2), correct id`, async () => {
    const t = makeDesk();
    const id = await draftV2(t, `c-${s}`);
    oldRow(t, id, s);
    t.db.raw.prepare("UPDATE settings SET value='1' WHERE key='paused'").run();
    t.db.raw.prepare("INSERT INTO outbox (id, method, payload, class, status, attempts, draft_id, created_at) VALUES (?,?,?,?,?,0,?,?)")
      .run(`cron:${id}:2`, 'sendMessage', JSON.stringify({ chat_id: String(CHANNEL), text: `NEW c-${s}` }), 'ONCE', 'PENDING', id, '2026-12-20T09:59:00.000Z');
    t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
    await crons(t, 2);
    assert.equal(t.draft(id).status, 'PUBLISHING', 'while paused: not finished with the old message id, not orphaned');
    assert.equal(t.channelPosts().length, 0);
    t.db.raw.prepare("UPDATE settings SET value='0' WHERE key='paused'").run();
    await crons(t, 3);
    assert.equal(oldPosts(t), 0);
    assert.equal(newPosts(t), 1);
    const d = t.draft(id);
    assert.equal(d.status, 'PUBLISHED');
    assert.notEqual(d.published_msg, 111);
    assert.equal(audits(t, 'published', id), 1);
    assert.equal((await verifyLog(t.db)).ok, true);
  });
}

// Telegram answers after the row was already declared UNKNOWN (hung request > 10 min).
function hangingTelegram() {
  let release; let n = 500;
  const tg = (method, payload) => {
    if (String(payload.chat_id) === String(CHANNEL) && !release) return new Promise((r) => { release = r; });
    return { ok: true, result: { message_id: ++n } };
  };
  return { tg, release: (v) => release(v) };
}

test('R3-L1 late Telegram success after UNKNOWN -> proof kept, owner told the message id, draft stays UNKNOWN, no resend', async () => {
  const h = hangingTelegram();
  const t = makeDesk({ tg: h.tg });
  const id = await t.approveFlow('NEW late one');
  const a = t.cron(); await tick();               // cron A is waiting for Telegram
  t.advance(11 * MIN); await t.cron();             // cron B declares the row UNKNOWN
  assert.equal(t.draft(id).status, 'UNKNOWN');
  h.release({ ok: true, result: { message_id: 4242 } }); await a;
  assert.equal(t.draft(id).status, 'UNKNOWN', 'not flipped silently; the owner resolves');
  assert.equal(t.db.one('SELECT status, result FROM outbox WHERE id=?', `cron:${id}:1`).result, '4242');
  assert.equal(t.db.one('SELECT status FROM outbox WHERE id=?', `cron:${id}:1`).status, 'SENT');
  assert.equal(audits(t, 'late_proof', id), 1);
  assert.equal(audits(t, 'published', id), 0);
  await crons(t, 3);
  assert.match(ownerTexts(t, id).join('\n'), /LATE send.*message 4242/);
  assert.equal(t.channelPosts().length, 1);
  assert.equal((await verifyLog(t.db)).ok, true);
});

test('R3-L2 late success of v1 arrives after the owner already re-approved v2 -> v2 held as UNKNOWN, still one post', async () => {
  const h = hangingTelegram();
  const t = makeDesk({ tg: h.tg });
  const id = await t.approveFlow('NEW late two');
  const a = t.cron(); await tick();
  t.advance(11 * MIN); await t.cron();
  assert.equal(t.draft(id).status, 'UNKNOWN');
  t.env.PUBLISH_ENABLED = 'false';
  await t.send(t.ownerText(`/resolve ${id} pending`));
  await t.send(t.press(t.lastButtons()[0]));
  await t.send(t.press(t.lastButtons()[0]));
  assert.equal(t.draft(id).status, 'APPROVED');
  assert.equal(t.draft(id).version, 2);
  h.release({ ok: true, result: { message_id: 4243 } }); await a;
  t.env.PUBLISH_ENABLED = 'true';
  await crons(t, 4);
  assert.equal(t.channelPosts().length, 1, 'the same post is not sent a second time as v2');
  assert.equal(t.draft(id).status, 'UNKNOWN');
  assert.match(ownerTexts(t, id).join('\n'), /LATE send.*message 4243/);
  assert.equal((await verifyLog(t.db)).ok, true);
});
