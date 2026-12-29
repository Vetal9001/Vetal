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

const plan = (t, id, publishAt) => t.db.raw.prepare("INSERT INTO drafts (id, kind, body, target, status, version, created_at, publish_at) VALUES (?,'html','planned text','channel','PLANNED',1,?,?)").run(id, new Date(t.c.now()).toISOString(), publishAt);

test('a planned post: one preview, one tap, goes out at its time (approved within a week)', async () => {
  const t = makeDesk();
  plan(t, 'w1', '2026-12-26T17:00:00.000Z');
  await run(t); await run(t);
  assert.equal(t.draft('w1').status, 'PENDING');
  assert.equal(t.calls.filter((x) => /planned text/.test(String(x.payload.text))).length, 1);
  assert.match(buttons(t)[0].text, /^Выпустить 26\.12 18:00$/);
  t.setNow('2026-12-25T10:00:00Z'); await run(t); // five days later: still approvable
  await press(t, 'Выпустить');
  assert.deepEqual([t.draft('w1').status, t.draft('w1').publish_at], ['APPROVED', '2026-12-26T17:00:00.000Z']);
  assert.equal(inChannel(t).length, 0);
  t.setNow('2026-12-26T17:00:30Z'); await run(t); await run(t);
  assert.equal(inChannel(t).length, 1);
  assert.ok((await verifyLog(t.db)).ok);
});

test('a planned post that is never approved never goes out', async () => {
  const t = makeDesk();
  plan(t, 'w2', '2026-12-21T17:00:00.000Z');
  await run(t);
  t.setNow('2026-12-25T17:00:00Z'); await run(t); await run(t);
  assert.equal(t.draft('w2').status, 'EXPIRED');
  assert.equal(inChannel(t).length, 0);
});

test('a new YouTube video becomes a preview, not a publication; old videos are ignored', async () => {
  const entry = (id, title) => `<entry><yt:videoId>${id}</yt:videoId><title>${title}</title></entry>`;
  let feed = entry('AAAAAAAAAAA', 'old');
  const t = makeDesk();
  t.c.env.YOUTUBE_CHANNEL_ID = 'UCx';
  t.c.fetchText = async () => feed;
  t.setNow('2026-12-20T10:07:00Z'); await t.cron();
  assert.equal(t.db.q('SELECT COUNT(*) n FROM drafts')[0].n, 0);
  feed = entry('BBBB-BB_BBB', 'Tent &amp; snow #Shorts') + feed;
  t.setNow('2026-12-20T10:37:00Z'); await t.cron();
  t.setNow('2026-12-20T11:07:00Z'); await t.cron();
  const d = t.db.q('SELECT status, body FROM drafts');
  assert.deepEqual([d.length, d[0].status], [1, 'PENDING']);
  assert.match(d[0].body, /Tent &amp; snow\nhttps:\/\/www\.youtube\.com\/shorts\/BBBB-BB_BBB$/);
  assert.equal(inChannel(t).length, 0);
});

test('/media serves a stored picture by its exact name only', async () => {
  const { default: worker } = await import('../src/index.js');
  const t = makeDesk();
  t.db.raw.prepare("INSERT INTO media VALUES ('db-abcdefgh.jpg', ?, 'x')").run(btoa('img'));
  const get = (n) => worker.fetch(new Request('https://d/media/' + n), { DB: t.db }, { waitUntil() {} });
  assert.equal(await (await get('db-abcdefgh.jpg')).text(), 'img');
  assert.equal((await get('db-zzzzzzzz.jpg')).status, 404);
});

test('a rubric command becomes a formatted post with its tags and the season mark', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('/case\nThe man on the beach\nNo name <at all>.\nAn unused ticket.\n#SomertonMan'));
  const d = t.db.q('SELECT kind, body FROM drafts')[0];
  assert.equal(d.kind, 'html');
  assert.equal(d.body, '🗂 <b>The man on the beach</b>\n\nNo name &lt;at all&gt;.\n\n<blockquote expandable>An unused ticket.</blockquote>\n\n— NOCT #CaseFile #SomertonMan');
  await t.send(t.ownerText('/fact\nonly a title'));
  await t.send(t.ownerText('/casex'));
  assert.equal(t.db.q('SELECT COUNT(*) n FROM drafts')[0].n, 1);
});

test('a poll: preview is a real poll, one tap flow, one sendPoll to the channel', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('/poll Which case <next>?\nMary Celeste\nLead Masks'));
  assert.equal(t.calls.find((x) => x.method === 'sendPoll').payload.chat_id, OWNER);
  await press(t, 'Одобрить'); await press(t, 'Сейчас');
  await run(t); await run(t);
  const sent = inChannel(t);
  assert.equal(sent.length, 1);
  assert.deepEqual([sent[0].method, sent[0].payload.question, sent[0].payload.options, sent[0].payload.is_anonymous],
    ['sendPoll', 'Which case <next>?', [{ text: 'Mary Celeste' }, { text: 'Lead Masks' }], true]);
  assert.ok((await verifyLog(t.db)).ok);
});

test('a poll made in the chat works too; one option is refused', async () => {
  const t = makeDesk();
  const u = t.ownerText(undefined);
  u.message.poll = { question: 'Q?', options: [{ text: 'a' }, { text: 'b' }] };
  await t.send(u);
  await t.send(t.ownerText('/poll Q?\nonly'));
  assert.deepEqual(t.db.q('SELECT kind, body FROM drafts').map((d) => [d.kind, d.body]), [['poll', 'Q?\na\nb']]);
});

const page = '<div data-post="chan/1"></div><div data-post="chan/5"><div class="tgme_widget_message_text js-message_text" dir="auto"><b>Big case</b><br/>more</div><span class="tgme_widget_message_views">1.2K</span></div>';
const statsTg = (method) => ({
  getChat: { ok: true, result: { username: 'chan', title: 'T' } },
  getChatMemberCount: { ok: true, result: 12 },
  forwardMessage: { ok: true, result: { message_id: 77, poll: { question: 'Q?', total_voter_count: 4, options: [{ text: 'a', voter_count: 3 }, { text: 'b', voter_count: 1 }] } } },
}[method] || { ok: true, result: { message_id: 1 } });

test('weekly summary: once, on Sunday, with views and poll votes', async () => {
  const t = makeDesk({ tg: statsTg }); // 2026-12-20 is a Sunday
  t.setNow('2026-12-20T18:00:00Z');
  t.c.fetchText = async () => page;
  t.db.raw.prepare("INSERT INTO drafts (id, kind, body, target, status, version, created_at, published_msg) VALUES ('p1','poll','Q?\na\nb','channel','PUBLISHED',1,'2026-12-19T00:00:00.000Z',4)").run();
  await t.cron(); await run(t);
  const got = t.calls.filter((x) => /Сводка/.test(String(x.payload.text)));
  assert.equal(got.length, 1);
  for (const part of ['Подписчики: 12', '• 1.2K — Big case', 'голосов: 4', '• 75% — a']) assert.ok(got[0].payload.text.includes(part), part);
  assert.ok(t.calls.some((x) => x.method === 'deleteMessage' && x.payload.message_id === 77));
  t.setNow('2026-12-21T12:00:00Z'); await t.cron();
  assert.equal(t.calls.filter((x) => /Сводка/.test(String(x.payload.text))).length, 1);
});

test('the panel summary still answers when the public page is unreachable', async () => {
  const t = makeDesk({ tg: statsTg });
  t.c.fetchText = async () => { throw new Error('down'); };
  await t.send(t.press('m:stats'));
  const s = t.calls.find((x) => x.method === 'editMessageText');
  assert.match(s.payload.text, /Просмотры: нет данных/);
});

test('a poll with a marked answer: the answer is offered only after the poll is out, for the next day', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('/poll How many <sets>?\n6 or 7\n*8 or 9\n= At 0:24.'));
  const [poll, answer] = t.db.q('SELECT id, status, body FROM drafts ORDER BY id');
  assert.equal(poll.body, 'How many &lt;sets&gt;?\n6 or 7\n8 or 9');
  assert.deepEqual([answer.id, answer.status], [`${poll.id}a`, 'HELD']);
  assert.equal(answer.body, '✅ <b>The answer</b>\n\nHow many &lt;sets&gt;?\n\n<b>8 or 9</b>\n\nAt 0:24.\n\n— NOCT #CaseFile #Answer');
  await run(t);
  assert.equal(t.draft(answer.id).status, 'HELD');
  await press(t, 'Одобрить'); await press(t, 'Сейчас');
  await run(t); await run(t); await run(t);
  assert.deepEqual([t.draft(answer.id).status, t.draft(answer.id).publish_at], ['PENDING', '2026-12-21T17:00:00.000Z']);
  await press(t, 'Выпустить');
  assert.equal(inChannel(t).length, 1);
  t.setNow('2026-12-21T17:00:30Z'); await run(t); await run(t);
  assert.equal(inChannel(t).length, 2);
  assert.match(inChannel(t)[1].payload.text, /The answer/);
  assert.ok((await verifyLog(t.db)).ok);
});

test('a rejected poll never releases its answer; two marks are refused', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('/poll Q?\n*a\n*b'));
  assert.equal(t.db.q('SELECT COUNT(*) n FROM drafts')[0].n, 0);
  await t.send(t.ownerText('/poll Q?\n*a\nb'));
  await press(t, 'Отклонить');
  await run(t); await run(t);
  assert.deepEqual(t.db.q('SELECT status FROM drafts ORDER BY id').map((d) => d.status), ['REJECTED', 'HELD']);
});

test('/queue and /stats answer directly', async () => {
  const t = makeDesk({ tg: statsTg });
  t.c.fetchText = async () => page;
  await t.send(t.ownerText('/queue'));
  await t.send(t.ownerText('/stats'));
  const texts = t.toOwner().map((x) => x.payload.text);
  assert.ok(texts.some((x) => x === 'Очередь пуста.'));
  assert.ok(texts.some((x) => x.includes('Сводка по каналу')));
});

test('a video from the chat goes out as one sendVideo with its caption', async () => {
  const t = makeDesk();
  const u = t.ownerText(undefined);
  Object.assign(u.message, { video: { file_id: 'VID_1' }, caption: 'Watch' });
  await t.send(u);
  await press(t, 'Одобрить'); await press(t, 'Сейчас');
  await run(t); await run(t);
  assert.deepEqual(inChannel(t).map((x) => [x.method, x.payload.video, x.payload.caption]), [['sendVideo', 'VID_1', 'Watch']]);
});

test('/media serves a stored clip as video', async () => {
  const { default: worker } = await import('../src/index.js');
  const t = makeDesk();
  t.db.raw.prepare("INSERT INTO media VALUES ('db-clipclip.mp4', ?, 'x')").run(btoa('vid'));
  const r = await worker.fetch(new Request('https://d/media/db-clipclip.mp4'), { DB: t.db }, { waitUntil() {} });
  assert.deepEqual([r.headers.get('content-type'), await r.text()], ['video/mp4', 'vid']);
});

test('cancel from the queue works for ids with capitals, - and _ (new-video announcements)', async () => {
  const t = makeDesk();
  const ids = ['ytkeYg6drQCb811', 'tg-Case_07'];
  for (const id of ids) t.db.raw.prepare("INSERT INTO drafts (id,kind,body,target,status,version,created_at,publish_at) VALUES (?,'html','x','channel','APPROVED',1,'2026-12-20T10:00:00.000Z','2026-12-21T17:00:00.000Z')").run(id);
  await t.send(t.ownerText('/queue'));
  const buttons = t.toOwner().at(-1).payload.reply_markup.inline_keyboard.flat().map((b) => b.callback_data).filter((d) => d.startsWith('m:drop-'));
  assert.equal(buttons.length, ids.length);
  for (const b of buttons) await t.send(t.press(b));
  for (const id of ids) assert.equal(t.draft(id).status, 'REJECTED');
});
