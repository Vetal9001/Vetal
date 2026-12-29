// R5-12 (FQ-02): Telegram refuses the post and the database then fails to record it. EMULATION ONLY (node:sqlite, fake
// Telegram). "Process killed" is a hook that never resolves: the invocation is abandoned, the next cron starts fresh.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeDesk, CHANNEL } from './harness.js';
import { verifyLog } from '../src/desk.js';

const MIN = 60_000;
const BATCH = /status='FAILED'/;
const FALLBACK = /UPDATE outbox SET status='FAILED', result=\? WHERE id=\? AND status='SENDING'/;
const audits = (t, action, id) => t.db.q('SELECT seq FROM audit_log WHERE action=? AND draft_id=?', action, id).length;
const never = () => new Promise(() => {});

async function refusedDesk(label) {
  const t = makeDesk({ tg: (m, p) => (String(p.chat_id) === String(CHANNEL) ? { ok: false, error_code: 400, description: 'Bad Request: chat not found' } : { ok: true, result: { message_id: 1 } }) });
  const id = await t.approveFlow(`NEW ${label}`);
  return { t, id, row: () => t.db.one('SELECT status FROM outbox WHERE id=?', `cron:${id}:1`).status };
}

const scenarios = {
  'batch and fallback write both fail': (t) => { t.db.fail('batch', BATCH, 1); t.db.fail('run', FALLBACK, 1); },
  'process killed before the batch': (t) => { t.db.interleave(BATCH, never); },
  'batch fails, process killed before the fallback': (t) => { t.db.fail('batch', BATCH, 1); t.db.interleaveRun(FALLBACK, never); },
};

for (const [name, inject] of Object.entries(scenarios)) {
  test(`R5-12 ${name} -> stays SENDING, then UNKNOWN once; never resent, never PUBLISHED or FAILED`, async () => {
    const { t, id, row } = await refusedDesk(`r5-12 ${name}`);
    inject(t);
    const killed = t.cron(); // may never resolve
    await Promise.race([killed, new Promise((r) => setTimeout(r, 50))]);
    assert.equal(row(), 'SENDING');
    assert.equal(t.draft(id).status, 'PUBLISHING');
    for (let i = 0; i < 9; i++) { t.advance(MIN); await t.cron(); }
    assert.equal(t.draft(id).status, 'PUBLISHING', 'not declared before the 10 minute bound');
    t.advance(2 * MIN); await t.cron();
    for (let i = 0; i < 5; i++) { t.advance(MIN); await t.cron(); }
    assert.equal(row(), 'UNKNOWN');
    assert.equal(t.draft(id).status, 'UNKNOWN');
    assert.equal(t.channelPosts().length, 1, 'exactly one send attempt');
    const told = t.toOwner().map((x) => x.payload.text).filter((x) => /state UNKNOWN/.test(x));
    assert.equal(told.length, 1);
    assert.match(told[0], /may or may not have been published/);
    assert.deepEqual(['scheduled', 'unknown', 'published', 'publish_failed'].map((a) => audits(t, a, id)), [1, 1, 0, 0]);
    assert.equal((await verifyLog(t.db)).ok, true);
  });
}

test('R5-12 the sweep itself fails once -> retried next minute, still one notice', async () => {
  const { t, id } = await refusedDesk('r5-12 sweep');
  t.db.fail('batch', BATCH, 1); t.db.fail('run', FALLBACK, 1); t.db.fail('batch', /status='UNKNOWN'/, 1);
  for (let i = 0; i < 16; i++) { await t.cron(); t.advance(MIN); }
  assert.equal(t.draft(id).status, 'UNKNOWN');
  assert.equal(audits(t, 'unknown', id), 1);
  assert.equal(t.channelPosts().length, 1);
});

test('R5-12 manual reconciliation: /resolve pending is the only path to a second attempt, and it needs a new approval', async () => {
  const { t, id } = await refusedDesk('r5-12 manual');
  t.db.fail('batch', BATCH, 1); t.db.fail('run', FALLBACK, 1);
  for (let i = 0; i < 13; i++) { await t.cron(); t.advance(MIN); }
  await t.send(t.ownerText(`/resolve ${id} pending`));
  for (let i = 0; i < 3; i++) { await t.cron(); t.advance(MIN); }
  assert.equal(t.draft(id).status, 'PENDING');
  assert.equal(t.draft(id).version, 2);
  assert.equal(t.channelPosts().length, 1, 'nothing sent without a new approval');
  assert.equal(audits(t, 'resolve_pending', id), 1);
  assert.equal((await verifyLog(t.db)).ok, true);
});
