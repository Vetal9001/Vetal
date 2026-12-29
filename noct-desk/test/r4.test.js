// FM-SYS-001-R4 regression tests (auditor verdict on R3: R3-01/R3-02, R3-C1..C3). EMULATION: node:sqlite for D1,
// fake Telegram. Faults: 'batch' = whole batch refused; 'stmt' = one statement fails mid-batch -> ROLLBACK.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeDesk, CHANNEL } from './harness.js';
import { verifyLog } from '../src/desk.js';

const MIN = 60_000;
const audits = (t, action, id) => t.db.q('SELECT seq FROM audit_log WHERE action=? AND draft_id=?', action, id).length;
const ownerTexts = (t, id) => t.toOwner().map((x) => x.payload.text).filter((x) => x.includes(id));
const lateNotices = (t, id) => ownerTexts(t, id).filter((x) => /LATE send/.test(x));
const tick = () => new Promise((r) => setTimeout(r, 5));
async function crons(t, n) { for (let i = 0; i < n; i++) { await t.cron(); t.advance(MIN); } }

function hangingTelegram() {
  let release; let n = 500;
  const tg = (method, payload) => {
    if (String(payload.chat_id) === String(CHANNEL) && !release) return new Promise((r) => { release = r; });
    return { ok: true, result: { message_id: ++n } };
  };
  return { tg, release: (v) => release(v) };
}
// v1 is sent, Telegram hangs; after 11 min another cron declares it UNKNOWN. Returns the hung cron.
async function lateSetup(label) {
  const h = hangingTelegram();
  const t = makeDesk({ tg: h.tg });
  const id = await t.approveFlow(`NEW ${label}`);
  const hung = t.cron(); await tick();
  t.advance(11 * MIN); await t.cron();
  assert.equal(t.draft(id).status, 'UNKNOWN');
  return { t, h, id, hung };
}
async function reapproveV2(t, id) {
  t.env.PUBLISH_ENABLED = 'false';
  await t.send(t.ownerText(`/resolve ${id} pending`));
  await t.send(t.press(t.lastButtons()[0]));
  await t.send(t.press(t.lastButtons()[0]));
  t.env.PUBLISH_ENABLED = 'true';
  assert.equal(t.draft(id).status, 'APPROVED');
  assert.equal(t.draft(id).version, 2);
}
async function checkRecovered(t, id, msg) {
  const row = t.db.one('SELECT status, result FROM outbox WHERE id=?', `cron:${id}:1`);
  assert.equal(row.status, 'SENT', 'proof kept');
  assert.equal(row.result, String(msg), 'message_id kept');
  assert.equal(audits(t, 'late_proof', id), 1, 'exactly one late_proof audit row');
  assert.equal(audits(t, 'published', id), 0);
  assert.equal(lateNotices(t, id).length, 1, 'owner told exactly once');
  assert.match(lateNotices(t, id)[0], new RegExp(`message ${msg}`));
  assert.equal(t.channelPosts().length, 1, 'never resent');
  assert.equal(t.draft(id).status, 'UNKNOWN', 'owner resolves');
  assert.equal((await verifyLog(t.db)).ok, true, 'audit chain intact');
}

test('R4-01 (R3-C3.1, R3-02) late OK for the SAME version, late-proof batch refused -> fallback SENT -> next cron restores audit + notice', async () => {
  const { t, h, id, hung } = await lateSetup('r4 one');
  t.db.fail('batch', /late proof of an earlier send/, 1);
  h.release({ ok: true, result: { message_id: 4301 } }); await hung;
  assert.equal(t.db.one('SELECT status FROM outbox WHERE id=?', `cron:${id}:1`).status, 'SENT', 'fallback stored the proof');
  assert.equal(audits(t, 'late_proof', id), 0, 'batch was refused');
  await crons(t, 3);
  await checkRecovered(t, id, 4301);
});

test('R4-02 (R3-C3.2, R3-C1) late OK after the owner re-approved v2, batch refused -> v2 held before scheduling, never sent', async () => {
  const { t, h, id, hung } = await lateSetup('r4 two');
  await reapproveV2(t, id);
  t.db.fail('batch', /late proof of an earlier send/, 1);
  h.release({ ok: true, result: { message_id: 4302 } }); await hung;
  assert.equal(t.draft(id).status, 'APPROVED', 'state before recovery: v2 would be sent by the next cron');
  await crons(t, 4);
  await checkRecovered(t, id, 4302);
  assert.equal(t.db.q("SELECT id FROM outbox WHERE id=?", `cron:${id}:2`).length, 0, 'no v2 publication row created');
});

test('R4-03 (R3-C3.3) audit insert fails mid-batch -> whole batch rolled back -> fallback SENT -> recovered once', async () => {
  const { t, h, id, hung } = await lateSetup('r4 three');
  t.db.fail('stmt', /INSERT INTO audit_log/, 1);
  h.release({ ok: true, result: { message_id: 4303 } }); await hung;
  assert.equal(lateNotices(t, id).length, 0, 'rolled back: no notice');
  await crons(t, 3);
  await checkRecovered(t, id, 4303);
});

test('R4-04 (R3-C3.4) owner-notice insert fails mid-batch -> rollback (audit too) -> fallback SENT -> recovered once', async () => {
  const { t, h, id, hung } = await lateSetup('r4 four');
  t.db.fail('stmt', /INSERT OR IGNORE INTO outbox/, 1);
  h.release({ ok: true, result: { message_id: 4304 } }); await hung;
  assert.equal(audits(t, 'late_proof', id), 0, 'rolled back: no audit row');
  await crons(t, 3);
  await checkRecovered(t, id, 4304);
});

for (const mode of ['batch', 'read']) {
  test(`R4-05${mode === 'batch' ? 'a' : 'b'} (R3-C3.5) after fallback SENT, a second cron commits the recovery first (${mode} interleave), then more crons -> one audit row, one notice`, async () => {
    const { t, h, id, hung } = await lateSetup(`r4 five ${mode}`);
    t.db.fail('batch', /late proof of an earlier send/, 1);
    h.release({ ok: true, result: { message_id: 4305 } }); await hung;
    if (mode === 'batch') t.db.interleave(/late proof of an earlier send/, () => t.cron());   // other cron commits right before our batch
    else t.db.interleaveRead(/SELECT seq, hash FROM audit_log/, () => t.cron());            // ... or between our SELECT and audit-tail read
    await crons(t, 5);
    assert.equal((mode === 'batch' ? t.db.hooks : t.db.readHooks).length, 0, 'the interleave actually happened');
    await checkRecovered(t, id, 4305);
  });
}

test('R4-06 recovery batch itself fails 3 times -> retried each minute, then exactly one audit + notice', async () => {
  const { t, h, id, hung } = await lateSetup('r4 six');
  t.db.fail('batch', /late proof of an earlier send/, 4);                     // late batch + 3 recovery attempts
  h.release({ ok: true, result: { message_id: 4306 } }); await hung;
  await crons(t, 6);
  await checkRecovered(t, id, 4306);
});

test('R4-07 (R3-C1) unacknowledged old SENT + v2 PUBLISHING without ONCE -> late alarm, held UNKNOWN, nothing sent', async () => {
  const t = makeDesk();
  t.env.PUBLISH_ENABLED = 'false';
  const id = await t.approveFlow('NEW r4 seven');
  t.env.PUBLISH_ENABLED = 'true';
  t.db.raw.prepare("UPDATE drafts SET version=2, status='PUBLISHING' WHERE id=?").run(id);
  t.db.raw.prepare("INSERT INTO outbox (id, method, payload, class, status, attempts, draft_id, result, created_at, sending_at) VALUES (?,?,?,?,?,1,?,?,?,?)")
    .run(`cron:${id}:1`, 'sendMessage', '{}', 'ONCE', 'SENT', id, '111', '2026-12-20T08:00:00.000Z', '2026-12-20T08:00:00.000Z');
  await crons(t, 3);
  assert.equal(t.channelPosts().length, 0);
  assert.equal(t.draft(id).status, 'UNKNOWN');
  assert.equal(t.draft(id).published_msg, null);
  assert.equal(audits(t, 'late_proof', id), 1);
  assert.equal(lateNotices(t, id).length, 1);
  assert.match(lateNotices(t, id)[0], /message 111/);
  assert.equal((await verifyLog(t.db)).ok, true);
});

test('R4-08 normal publications and step-5a cases are NOT treated as late proof (no false alarms)', async () => {
  const t = makeDesk();
  const id = await t.approveFlow('NEW r4 eight');          // normal publication
  const id2 = await t.approveFlow('NEW r4 eight b');
  t.db.fail('batch', /status='PUBLISHED'/, 2);             // id2: success batch + one 5a attempt fail -> 5a finishes
  await crons(t, 4);
  assert.equal(t.draft(id).status, 'PUBLISHED');
  assert.equal(t.draft(id2).status, 'PUBLISHED');
  assert.equal(lateNotices(t, id).length + lateNotices(t, id2).length, 0);
  assert.equal(t.db.q("SELECT seq FROM audit_log WHERE action='late_proof'").length, 0);
});

// R3-C2: late refusal
function refusingLate() {
  let release; let n = 500;
  const tg = (method, payload) => {
    if (String(payload.chat_id) === String(CHANNEL) && !release) return new Promise((r) => { release = r; });
    return { ok: true, result: { message_id: ++n } };
  };
  return { tg, release: (v) => release(v) };
}

test('R4-09 (R3-C2) late REFUSAL for the same version after UNKNOWN -> late_failure, no publish_failed, draft stays UNKNOWN', async () => {
  const h = refusingLate();
  const t = makeDesk({ tg: h.tg });
  const id = await t.approveFlow('NEW r4 nine');
  const hung = t.cron(); await tick();
  t.advance(11 * MIN); await t.cron();
  h.release({ ok: false, error_code: 400, description: 'Bad Request: chat not found' }); await hung;
  await crons(t, 2);
  assert.equal(audits(t, 'late_failure', id), 1);
  assert.equal(audits(t, 'publish_failed', id), 0);
  assert.equal(t.draft(id).status, 'UNKNOWN');
  const txt = ownerTexts(t, id).join('\n');
  assert.match(txt, /REFUSED a late send attempt/);
  assert.doesNotMatch(txt, /Publication of .* FAILED/);
  assert.equal(t.db.one('SELECT status FROM outbox WHERE id=?', `cron:${id}:1`).status, 'FAILED');
  assert.equal((await verifyLog(t.db)).ok, true);
});

test('R4-10 (R3-C2) late REFUSAL of v1 after v2 was re-approved -> v2 not marked FAILED, v2 published once', async () => {
  const h = refusingLate();
  const t = makeDesk({ tg: h.tg });
  const id = await t.approveFlow('NEW r4 ten');
  const hung = t.cron(); await tick();
  t.advance(11 * MIN); await t.cron();
  await reapproveV2(t, id);
  h.release({ ok: false, error_code: 400, description: 'Bad Request: old refusal' }); await hung;
  assert.equal(t.draft(id).status, 'APPROVED', 'v2 untouched by the old refusal');
  await crons(t, 3);
  assert.equal(audits(t, 'publish_failed', id), 0);
  assert.equal(audits(t, 'late_failure', id), 1);
  assert.equal(t.draft(id).status, 'PUBLISHED');
  assert.equal(t.channelPosts().length, 2, 'v1 call (refused, not published) + v2 call');
  assert.equal(audits(t, 'published', id), 1);
  assert.equal((await verifyLog(t.db)).ok, true);
});
