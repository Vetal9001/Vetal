// Channel control and seasonal design. EMULATION: node:sqlite stands in for D1, a fake channel for Telegram.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeDesk, makeEnv, OWNER, CHANNEL } from './harness.js';
import { verifyLog } from '../src/desk.js';
import { seasonFor, lookOf, signSeason, THEMES } from '../src/channel.js';

const BASE = '🔻 DARK TRACE | Case Files';

// A fake channel that keeps its look, so tests check the resulting state and not only the calls.
function fakeChannel(over = {}) {
  const ch = { title: BASE, description: 'Real mysteries.', photo: 'p0', members: 2, deleted: [], pinned: null, down: false, refuse: null, ...over };
  let msg = 700;
  const tg = (m, p) => {
    if (ch.down) throw new Error('network');
    if (ch.refuse && m === ch.refuse) return { ok: false, error_code: 400, description: 'Bad Request: not enough rights' };
    if (m === 'getChat') return { ok: true, result: { title: ch.title, description: ch.description, photo: { big_file_unique_id: ch.photo } } };
    if (m === 'getChatMemberCount') return { ok: true, result: ch.members };
    if (m === 'getChatMember') return { ok: true, result: { status: 'administrator', can_post_messages: true, can_edit_messages: true, can_delete_messages: false, can_change_info: true } };
    if (m === 'setChatTitle') {
      if (p.title === ch.title) return { ok: false, error_code: 400, description: 'Bad Request: chat title is not modified' };
      ch.title = p.title;
    }
    if (m === 'setChatDescription') ch.description = p.description;
    if (m === 'setChatPhoto') ch.photo = p.photo;
    if (m === 'pinChatMessage') ch.pinned = p.message_id;
    if (m === 'deleteMessage') ch.deleted.push(p.message_id);
    return { ok: true, result: { message_id: ++msg } };
  };
  return { ch, tg };
}
function desk(over = {}, chOver = {}) {
  const f = fakeChannel(chOver);
  const t = makeDesk({ env: makeEnv({ WEBHOOK_URL: 'https://desk.example/telegram', BOT_TOKEN: '55:x', ...over }), tg: f.tg });
  const last = () => [...t.calls].reverse().find((x) => x.payload.reply_markup && x.payload.reply_markup.inline_keyboard.length && String(x.payload.chat_id) === String(OWNER));
  const button = (label) => {
    const b = last().payload.reply_markup.inline_keyboard.flat().find((x) => x.text.includes(label));
    assert.ok(b, `button ${label}`);
    return b.callback_data;
  };
  return { ...t, t, ch: f.ch, last, button, tap: (label) => t.send(t.press(button(label))) };
}

test('S1 calendar: ranges are inclusive, cross New Year and use Prague dates', () => {
  const at = (s) => seasonFor(Date.parse(s));
  assert.equal(at('2026-12-21T12:00:00Z'), 'base');
  assert.equal(at('2026-12-21T23:30:00Z'), 'newyear', '00:30 on 22 December in Prague');
  assert.equal(at('2027-01-07T12:00:00Z'), 'newyear');
  assert.equal(at('2027-01-08T12:00:00Z'), 'winter');
  assert.equal(at('2028-02-29T12:00:00Z'), 'winter');
  assert.equal(at('2027-03-01T12:00:00Z'), 'base');
  assert.equal(at('2027-10-31T12:00:00Z'), 'halloween');
});

test('S2 look: limits of Telegram respected, base returns the exact original', () => {
  const long = { title: 'T'.repeat(127), about: 'a'.repeat(250) };
  for (const k of Object.keys(THEMES)) {
    const l = lookOf(k, long);
    assert.ok(l.title.length <= 128 && l.about.length <= 255, k);
  }
  const b = { title: BASE, about: 'x' };
  assert.equal(lookOf('winter', b).title, '❄️ DARK TRACE | Case Files');
  assert.deepEqual(lookOf('base', b), { title: BASE, about: 'x', photo: 'avatar-base.jpg' });
});

test('S3 signature gets the seasonal mark, other text is untouched', () => {
  assert.equal(signSeason('Hook\n\n— NOCT #Case', 'winter'), 'Hook\n\n— NOCT ❄️ #Case');
  for (const s of ['no signature', '— NOCTURNE']) assert.equal(signSeason(s, 'winter'), s);
  assert.equal(signSeason('— NOCT', 'base'), '— NOCT');
});

test('S4 theme: preview changes nothing, the tap applies title, description and avatar once', async () => {
  const d = desk();
  await d.send(d.ownerText('/panel'));
  await d.tap('Дизайн'); await d.tap('Новый год');
  assert.equal(d.last().method, 'sendPhoto');
  assert.equal(d.last().payload.photo, 'https://desk.example/media/avatar-newyear.jpg');
  assert.equal(d.ch.title, BASE); assert.equal(d.ch.photo, 'p0');
  const yes = d.button('Включить');
  await d.send(d.press(yes)); await d.send(d.press(yes));
  assert.equal(d.ch.title, '🎄 DARK TRACE | Case Files');
  assert.match(d.ch.description, /^🎄[\s\S]*Real mysteries\.$/);
  assert.equal(d.ch.photo, 'asset:avatar-newyear.jpg');
  assert.equal(d.calls.filter((x) => x.method === 'setChatPhoto').length, 1, 'second tap does nothing');
  assert.ok((await verifyLog(d.db)).ok);
});

test('S5 going back to base restores the original wording', async () => {
  const d = desk();
  for (const name of ['Новый год', 'Зима', 'Обычный']) {
    await d.send(d.ownerText('/panel')); await d.tap('Дизайн'); await d.tap(name); await d.tap('Включить');
  }
  assert.equal(d.ch.title, BASE);
  assert.equal(d.ch.description, 'Real mysteries.');
  assert.equal(d.ch.photo, 'asset:avatar-base.jpg');
});

test('S6 "Не сейчас", an outdated button and an expired button change nothing', async () => {
  const d = desk();
  const open = async (n) => { await d.send(d.ownerText('/panel')); await d.tap('Дизайн'); await d.tap(n); };
  await open('Зима'); const old = d.button('Включить');
  await open('Хэллоуин');
  await d.send(d.press(old));
  await d.tap('Не сейчас');
  await open('Зима'); d.advance(73 * 3600_000); await d.tap('Включить');
  assert.equal(d.ch.title, BASE); assert.equal(d.ch.photo, 'p0');
});

test('S7 only the owner can use the panel', async () => {
  const d = desk();
  await d.send(d.ownerText('/panel')); await d.tap('Дизайн'); await d.tap('Зима');
  await d.send(d.press(d.button('Включить'), { from: 777 }));
  assert.equal(d.ch.title, BASE);
});

test('S8 season change: one offer from 09:00 Prague, applied only after the tap', async () => {
  const d = desk();
  const offers = () => d.calls.filter((x) => x.method === 'sendPhoto').length;
  d.setNow('2026-12-22T07:00:00Z'); await d.cron(); assert.equal(offers(), 0);
  d.setNow('2026-12-22T08:01:00Z'); await d.cron(); await d.cron();
  d.setNow('2026-12-23T09:00:00Z'); await d.cron();
  assert.equal(offers(), 1); assert.equal(d.ch.title, BASE);
  await d.tap('Включить');
  assert.match(d.ch.title, /^🎄/);
  d.setNow('2027-01-08T08:01:00Z'); await d.cron(); assert.equal(offers(), 2);
  assert.match(d.ch.title, /^🎄/, 'winter waits for the owner');
});

test('S9 auto mode: needs a confirmation, then seasons change without questions', async () => {
  const d = desk();
  d.setNow('2026-12-23T12:00:00Z');
  await d.send(d.ownerText('/panel')); await d.tap('Дизайн'); await d.tap('Менять по сезону');
  await d.cron(); assert.equal(d.ch.title, BASE, 'not on before the confirmation');
  await d.send(d.ownerText('/panel')); await d.tap('Дизайн'); await d.tap('Менять по сезону'); await d.tap('Да, менять');
  await d.cron(); assert.match(d.ch.title, /^🎄/);
  d.setNow('2027-01-08T08:01:00Z'); await d.cron(); assert.match(d.ch.title, /^❄️/);
  d.setNow('2027-03-01T08:01:00Z'); await d.cron(); assert.equal(d.ch.title, BASE);
  assert.ok((await verifyLog(d.db)).ok);
});

test('S10 pause holds design changes, resume releases them', async () => {
  const d = desk();
  await d.send(d.ownerText('/panel')); await d.tap('Пауза');
  await d.send(d.ownerText('/panel')); await d.tap('Дизайн'); await d.tap('Зима'); await d.tap('Включить');
  await d.cron(); assert.equal(d.ch.title, BASE);
  await d.send(d.ownerText('/resume')); await d.cron();
  assert.match(d.ch.title, /^❄️/);
});

test('S11 pin and delete need a confirmation; a deleted post is marked DELETED', async () => {
  const d = desk();
  const id = await d.approveFlow('Case post'); await d.cron();
  const msg = d.draft(id).published_msg;
  const open = async () => { await d.send(d.ownerText('/panel')); await d.tap('Посты'); await d.tap('Case post'); };
  await open(); await d.tap('Закрепить'); assert.equal(d.ch.pinned, null);
  await d.tap('Закрепить'); assert.equal(d.ch.pinned, msg);
  await open(); await d.tap('Удалить'); assert.deepEqual(d.ch.deleted, []);
  await d.tap('Удалить'); assert.deepEqual(d.ch.deleted, [msg]);
  assert.equal(d.draft(id).status, 'DELETED');
});

test('S12 a refused change is reported to the owner', async () => {
  const d = desk({}, { refuse: 'setChatPhoto' });
  await d.send(d.ownerText('/panel')); await d.tap('Дизайн'); await d.tap('Зима'); await d.tap('Включить');
  for (let i = 0; i < 6; i++) { d.advance(60_000); await d.cron(); }
  assert.equal(d.toOwner().filter((x) => /Не получилось.*setChatPhoto/.test(x.payload.text)).length, 1);
});

test('S13 watch: a foreign change is reported once, own changes are not', async () => {
  const d = desk();
  d.setNow('2026-12-20T10:05:00Z'); await d.cron();
  await d.send(d.ownerText('/panel')); await d.tap('Дизайн'); await d.tap('Зима'); await d.tap('Включить');
  const alerts = () => d.toOwner().filter((x) => /не через бота/.test(x.payload.text)).length;
  d.setNow('2026-12-20T10:20:00Z'); await d.cron(); assert.equal(alerts(), 0);
  d.ch.title = 'HACKED';
  d.setNow('2026-12-20T10:35:00Z'); await d.cron(); assert.equal(alerts(), 1);
  d.setNow('2026-12-20T10:50:00Z'); await d.cron(); assert.equal(alerts(), 1);
});

test('S14 panel: subscribers trend, missing right, works when Telegram reads fail', async () => {
  const d = desk();
  d.setNow('2026-12-19T10:05:00Z'); await d.cron();
  d.ch.members = 5; d.setNow('2026-12-20T10:00:00Z');
  await d.send(d.ownerText('/panel'));
  assert.match(d.last().payload.text, /Подписчики: 5 \(\+3 за день\)/);
  assert.match(d.last().payload.text, /не хватает прав: удалять/);
  const k = desk({ BOT_TOKEN: '' }, { refuse: 'getChat' });
  await k.send(k.ownerText('/panel'));
  assert.match(k.last().payload.text, /Канал: нет данных/);
});

test('S15 service lines are removed; ordinary channel posts and other channels are left alone', async () => {
  const d = desk();
  const post = (id, extra, chat = CHANNEL) => ({ update_id: d.nextUid(), channel_post: { message_id: id, chat: { id: chat, type: 'channel' }, ...extra } });
  await d.send(post(11, { new_chat_photo: [{}] })); await d.send(post(12, { new_chat_title: 'x' }));
  await d.send(post(13, { text: 'a real post' })); await d.send(post(14, { new_chat_title: 'x' }, -1));
  assert.deepEqual(d.ch.deleted, [11, 12]);
});

test('S16 avatar upload is multipart with the file bytes; unknown asset is refused', async () => {
  const { requestBody } = await import('../src/index.js');
  const { MEDIA } = await import('../src/media.js');
  MEDIA['a.jpg'] = btoa('img');
  const r = requestBody({ chat_id: -1, photo: 'asset:a.jpg' });
  assert.ok(r.body instanceof FormData);
  assert.equal(r.body.get('chat_id'), '-1');
  assert.equal(await r.body.get('photo').text(), 'img');
  assert.throws(() => requestBody({ chat_id: -1, photo: 'asset:none.jpg' }));
  delete MEDIA['a.jpg'];
});

test('S17 cron and panel stay within the 50 D1 queries of a free Worker invocation', async () => {
  const d = desk();
  let n = 0;
  const prepare = d.db.prepare.bind(d.db);
  d.db.prepare = (s) => { n++; return prepare(s); };
  d.setNow('2026-12-22T08:05:00Z'); await d.cron();
  assert.ok(n <= 50, `cron ${n}`);
  n = 0; await d.tap('Включить'); assert.ok(n <= 50, `tap ${n}`);
});
