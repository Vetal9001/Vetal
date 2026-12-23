// Desk 2.0: photo posts from the chat, formatting, scheduling, queue. EMULATION ONLY, like the other tests.
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeDesk, CHANNEL } from './harness.js';
import { verifyLog } from '../src/desk.js';
import { toHtml, pragueAt, pragueTime } from '../src/compose.js';

const OWNER = 1001;
const photoMsg = (t, extra = {}) => { const u = t.ownerText(undefined); Object.assign(u.message, { photo: [{ file_id: 'small' }, { file_id: 'BIG_id-1' }] }, extra); return u; };
const buttons = (t) => [...t.calls].reverse().find((x) => x.payload.reply_markup).payload.reply_markup.inline_keyboard.flat();
const inChannel = (t) => t.calls.filter((x) => String(x.payload.chat_id) === String(CHANNEL) && /^send/.test(x.method));
const press = (t, label) => t.send(t.press(buttons(t).find((b) => b.text.startsWith(label)).callback_data));
const run = async (t) => { t.advance(60_000); await t.cron(); };

test('toHtml keeps formatting, escapes text and nests overlaps', () => {
  assert.equal(toHtml('a<b & c', [{ type: 'bold', offset: 0, length: 3 }]), '<b>a&lt;b</b> &amp; c');
  assert.equal(toHtml('abcd', [{ type: 'bold', offset: 0, length: 3 }, { type: 'italic', offset: 1, length: 3 }]), '<b>a<i>bc</i></b><i>d</i>');
  assert.equal(toHtml('🗂 hi', [{ type: 'italic', offset: 3, length: 2 }]), '🗂 <i>hi</i>');
  assert.equal(toHtml('x', [{ type: 'text_link', offset: 0, length: 1, url: 'javascript:1' }]), 'x');
  assert.equal(toHtml('x', [{ type: 'expandable_blockquote', offset: 0, length: 1 }]), '<blockquote expandable>x</blockquote>');
});

test('Prague slots follow winter and summer time', () => {
  assert.equal(new Date(pragueAt(Date.parse('2026-12-23T07:00:00Z'), 0, 18)).toISOString(), '2026-12-23T17:00:00.000Z');
  assert.equal(new Date(pragueAt(Date.parse('2027-03-27T12:00:00Z'), 1, 18)).toISOString(), '2027-03-28T16:00:00.000Z');
  assert.equal(pragueTime('2026-12-23T17:00:00.000Z'), '23.12 18:00');
});

test('photo from the chat -> preview, then one sendPhoto with the same file and formatted caption', async () => {
  const t = makeDesk();
  await t.send(photoMsg(t, { caption: '  Big case', caption_entities: [{ type: 'bold', offset: 2, length: 3 }] }));
  const preview = t.calls.find((x) => x.method === 'sendPhoto' && x.payload.chat_id === OWNER);
  assert.equal(preview.payload.photo, 'BIG_id-1');
  assert.match(preview.payload.caption, /^<b>Big<\/b> case/);
  assert.equal(inChannel(t).length, 0);
  await press(t, 'Одобрить'); await press(t, 'Сейчас');
  await run(t); await run(t);
  assert.equal(inChannel(t).length, 1);
  assert.deepEqual([inChannel(t)[0].method, inChannel(t)[0].payload.photo, inChannel(t)[0].payload.parse_mode], ['sendPhoto', 'BIG_id-1', 'HTML']);
  assert.ok((await verifyLog(t.db)).ok);
});

test('albums and too long captions are refused', async () => {
  const t = makeDesk();
  await t.send(photoMsg(t, { media_group_id: '7' }));
  await t.send(photoMsg(t, { caption: 'x'.repeat(1025) }));
  assert.equal(t.db.q('SELECT COUNT(*) n FROM drafts')[0].n, 0);
});

test('"tomorrow 18:00" waits for its time; a queued post can be cancelled from the panel', async () => {
  const t = makeDesk(); // clock starts 2026-12-20 10:00 UTC
  for (const text of ['first', 'second']) {
    await t.send(t.ownerText(text));
    await press(t, 'Одобрить'); await press(t, 'Завтра');
  }
  await run(t);
  assert.equal(inChannel(t).length, 0);
  const [a, b] = t.db.q('SELECT id, publish_at, status FROM drafts ORDER BY id');
  assert.deepEqual([a.status, a.publish_at], ['APPROVED', '2026-12-21T17:00:00.000Z']);
  await t.send(t.press(`m:drop-${a.id}`));
  assert.equal(t.draft(a.id).status, 'REJECTED');
  t.setNow('2026-12-21T17:00:30Z'); await run(t); await run(t);
  assert.deepEqual(inChannel(t).map((x) => x.payload.text), ['second']);
  assert.equal(t.draft(b.id).status, 'PUBLISHED');
  assert.ok((await verifyLog(t.db)).ok);
});

test('a post deleted from the panel is not reported as a late send', async () => {
  const t = makeDesk();
  const id = await t.approveFlow('to be deleted');
  await run(t);
  t.db.raw.prepare("UPDATE drafts SET status='DELETED' WHERE id=?").run(id);
  const before = t.calls.length;
  await run(t); await run(t);
  assert.equal(t.calls.slice(before).filter((x) => /LATE/.test(String(x.payload.text))).length, 0);
  assert.equal(t.db.q("SELECT COUNT(*) n FROM audit_log WHERE action='late_proof'")[0].n, 0);
});
