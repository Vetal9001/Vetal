// "Accept all / reject all". EMULATION ONLY, like the other tests.
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeDesk, CHANNEL } from './harness.js';
import { verifyLog } from '../src/desk.js';

const buttons = (t) => [...t.calls].reverse().find((x) => x.payload.reply_markup?.inline_keyboard).payload.reply_markup.inline_keyboard.flat();
const tap = (t, label) => t.send(t.press(buttons(t).find((b) => b.text.startsWith(label)).callback_data));
const run = async (t) => { t.advance(60_000); await t.cron(); };
const inChannel = (t) => t.calls.filter((x) => String(x.payload.chat_id) === String(CHANNEL) && /^send/.test(x.method));
const statuses = (t) => t.db.q('SELECT status FROM drafts ORDER BY created_at, id').map((r) => r.status);

test('accept all queues every waiting post at the next slot; nothing goes out before it', async () => {
  const t = makeDesk(); // 2026-12-20 10:00 UTC
  await t.send(t.ownerText('one')); await t.send(t.ownerText('two'));
  await t.send(t.ownerText('📋 Все на одобрение'));
  assert.equal(statuses(t).length, 2); // the button text does not become a draft
  await tap(t, '✅ Принять все (2)');
  assert.deepEqual(statuses(t), ['APPROVED', 'APPROVED']);
  assert.deepEqual(t.db.q('SELECT DISTINCT publish_at p FROM drafts').map((r) => r.p), ['2026-12-20T17:00:00.000Z']);
  await run(t);
  assert.equal(inChannel(t).length, 0);
  t.setNow('2026-12-20T17:00:30Z'); await run(t); await run(t);
  assert.equal(inChannel(t).length, 2);
  assert.ok((await verifyLog(t.db)).ok);
});

test('reject all asks first', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('one')); await t.send(t.ownerText('two'));
  await t.send(t.ownerText('/all'));
  await tap(t, '✖ Отклонить все');
  assert.deepEqual(statuses(t), ['PENDING', 'PENDING']);
  await tap(t, 'Да, отклонить 2');
  assert.deepEqual(statuses(t), ['REJECTED', 'REJECTED']);
  assert.ok((await verifyLog(t.db)).ok);
});

test('a post that appeared after the list was shown is not decided by that tap', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('seen'));
  await t.send(t.ownerText('/all'));
  const old = buttons(t).find((b) => b.text.startsWith('✅')).callback_data;
  await t.send(t.ownerText('not seen'));
  await t.send(t.press(old));
  assert.deepEqual(statuses(t), ['PENDING', 'PENDING']);
  assert.ok(buttons(t).some((b) => b.text === '✅ Принять все (2)'));
});
