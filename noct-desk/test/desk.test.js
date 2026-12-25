// NOCT Desk local tests. EMULATION: node:sqlite stands in for D1, a fake client for Telegram.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeDesk, makeEnv, OWNER, CHANNEL } from './harness.js';
import { verifyLog, safeEqual, processUpdate } from '../src/desk.js';

const MIN = 60_000;

test('T01 forged or missing secret header -> 401, nothing stored', async () => {
  const t = makeDesk();
  assert.equal((await t.send(t.ownerText('x'), { secret: 'wrong' })).status, 401);
  assert.equal((await t.send(t.ownerText('x'), { secret: null })).status, 401);
  assert.equal(t.db.one('SELECT COUNT(*) n FROM inbox').n, 0);
});

test('T02 happy path: draft -> approve -> confirm -> one publication', async () => {
  const t = makeDesk();
  const id = await t.approveFlow('CASE FILE #001');
  assert.equal(t.draft(id).status, 'APPROVED');
  assert.equal(t.channelPosts().length, 0, 'nothing is published before cron');
  await t.cron();
  assert.equal(t.channelPosts().length, 1);
  assert.equal(t.channelPosts()[0].payload.text, 'CASE FILE #001');
  assert.equal(t.draft(id).status, 'PUBLISHED');
  assert.ok((await verifyLog(t.db)).ok);
});

test('F1 duplicate delivery of the same update -> one draft, one preview', async () => {
  const t = makeDesk();
  const u = t.ownerText('dup');
  await t.send(u); await t.send(u); await t.send(u);
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 1);
  assert.equal(t.toOwner().filter((x) => x.payload.text.startsWith('ЧЕРНОВИК')).length, 1);
});

test('F2 D1 write fails at intake -> 500, nothing stored; Telegram retry then succeeds', async () => {
  const t = makeDesk();
  const u = t.ownerText('f2');
  t.db.fail('run', /INSERT OR IGNORE INTO inbox/);
  assert.equal((await t.send(u)).status, 500);
  assert.equal(t.db.one('SELECT COUNT(*) n FROM inbox').n, 0);
  assert.equal((await t.send(u)).status, 200);
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 1);
});

test('F3 waitUntil lost after intake -> cron processes the NEW row', async () => {
  const t = makeDesk();
  t.noBackground();
  await t.send(t.ownerText('f3'));
  assert.equal(t.db.one('SELECT status FROM inbox').status, 'NEW');
  await t.cron();
  assert.equal(t.db.one('SELECT status FROM inbox').status, 'DONE');
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 1);
});

test('F4 worker dies after claim, before batch -> lease expires, cron reprocesses once', async () => {
  const t = makeDesk();
  t.noBackground();
  await t.send(t.ownerText('f4'));
  // simulate a claim by a worker that then dies
  t.db.raw.prepare("UPDATE inbox SET status='PROCESSING', lease_until=?, attempts=1").run(new Date(t.c.now() + 60_000).toISOString());
  await t.cron();
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 0, 'lease still valid: not touched');
  t.advance(61_000);
  await t.cron();
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 1);
  assert.equal(t.db.one('SELECT status FROM inbox').status, 'DONE');
});

test('F5 processing batch fails -> nothing applied, RETRY, then applied exactly once', async () => {
  const t = makeDesk();
  t.db.fail('batch', /INSERT OR IGNORE INTO drafts/);
  await t.send(t.ownerText('f5'));
  assert.equal(t.db.one('SELECT status FROM inbox').status, 'RETRY');
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 0);
  assert.equal(t.db.one('SELECT COUNT(*) n FROM outbox').n, 0);
  await t.cron();
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 1);
  assert.equal(t.toOwner().filter((x) => x.payload.text.startsWith('ЧЕРНОВИК')).length, 1);
});

test('F5b after 5 failed attempts -> DEAD and owner is told', async () => {
  const t = makeDesk();
  t.db.fail('batch', /INSERT OR IGNORE INTO drafts/, 5);
  await t.send(t.ownerText('dead'));
  for (let i = 0; i < 5; i++) await t.cron();
  assert.equal(t.db.one('SELECT status FROM inbox').status, 'DEAD');
  assert.ok(t.toOwner().some((x) => /Не получилось обработать/.test(x.payload.text)));
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 0);
});

test('F6 SAFE message send fails (network) -> retried, delivered', async () => {
  let fail = 1;
  const t = makeDesk({ tg: (m, p, calls) => { if (m === 'sendMessage' && fail-- > 0) throw new Error('net'); return { ok: true, result: { message_id: calls.length } }; } });
  await t.send(t.ownerText('f6'));
  assert.equal(t.db.one("SELECT status FROM outbox WHERE id LIKE '%:preview'").status, 'PENDING');
  await t.cron();
  assert.equal(t.db.one("SELECT status FROM outbox WHERE id LIKE '%:preview'").status, 'SENT');
});

test('F7 publication call dies (timeout) -> UNKNOWN after 10 min, never resent; /resolve closes it', async () => {
  let channelCalls = 0;
  const t = makeDesk({ tg: (m, p, calls) => { if (String(p.chat_id) === String(CHANNEL) && !m.startsWith('get')) { channelCalls++; throw new Error('timeout'); } return { ok: true, result: { message_id: calls.length } }; } });
  const id = await t.approveFlow('f7');
  await t.cron();
  assert.equal(channelCalls, 1);
  assert.equal(t.draft(id).status, 'PUBLISHING');
  for (let i = 0; i < 5; i++) { t.advance(MIN); await t.cron(); }
  assert.equal(channelCalls, 1, 'no automatic resend while SENDING');
  t.advance(6 * MIN); await t.cron();
  assert.equal(t.draft(id).status, 'UNKNOWN');
  for (let i = 0; i < 5; i++) { t.advance(MIN); await t.cron(); }
  assert.equal(channelCalls, 1, 'no resend after UNKNOWN');
  assert.ok(t.toOwner().some((x) => /UNKNOWN/.test(x.payload.text)));
  await t.send(t.ownerText(`/resolve ${id} published`));
  assert.equal(t.draft(id).status, 'PUBLISHED');
});

test('F8 429 on publication -> waits retry_after, publishes once', async () => {
  let first = true;
  const t = makeDesk({ tg: (m, p, calls) => {
    if (String(p.chat_id) === String(CHANNEL) && first) { first = false; return { ok: false, error_code: 429, parameters: { retry_after: 30 } }; }
    return { ok: true, result: { message_id: calls.length } };
  } });
  const id = await t.approveFlow('f8');
  await t.cron();
  assert.equal(t.draft(id).status, 'PUBLISHING');
  t.advance(10_000); await t.cron();
  assert.equal(t.channelPosts().length, 1, 'not retried before retry_after');
  t.advance(25_000); await t.cron();
  assert.equal(t.channelPosts().length, 2, 'second call after retry_after');
  assert.equal(t.draft(id).status, 'PUBLISHED');
  t.advance(MIN); await t.cron();
  assert.equal(t.channelPosts().length, 2);
});

test('F9 update lost by Telegram (never delivered) -> no publication, draft waits', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('f9'));
  const [approve] = t.lastButtons();
  await t.send(t.press(approve));
  // confirm press is "lost": never delivered
  await t.cron();
  const d = t.db.one('SELECT * FROM drafts');
  assert.equal(d.status, 'PENDING_CONFIRM');
  assert.equal(t.channelPosts().length, 0);
});

test('F10 double press on Confirm -> one publication, second gets "Already done"', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('f10'));
  await t.send(t.press(t.lastButtons()[0]));
  const confirm = t.lastButtons()[0];
  await t.send(t.press(confirm));
  await t.send(t.press(confirm));
  await t.cron(); await t.cron();
  assert.equal(t.channelPosts().length, 1);
  assert.ok(t.calls.some((x) => x.method === 'answerCallbackQuery' && /Уже сделано/.test(x.payload.text)));
});

test('F11 two concurrent processors on one update -> one applies', async () => {
  const t = makeDesk();
  t.noBackground();
  await t.send(t.ownerText('f11'));
  const uid = t.db.one('SELECT update_id FROM inbox').update_id;
  const r = await Promise.all([processUpdate(uid, t.c), processUpdate(uid, t.c)]);
  assert.deepEqual(r.sort(), ['done', 'not-claimed']);
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 1);
});

test('F12 inbox rows are removed after 3 days', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('f12'));
  t.advance(3 * 24 * 3600_000 + MIN);
  await t.cron();
  assert.equal(t.db.one('SELECT COUNT(*) n FROM inbox').n, 0);
});

test('S01 stranger DM -> rejected, no draft, raw user id not stored', async () => {
  const t = makeDesk();
  await t.send({ update_id: 1, message: { message_id: 1, chat: { id: 555, type: 'private' }, from: { id: 555 }, text: 'hi' } });
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 0);
  assert.equal(t.db.one('SELECT outcome FROM inbox').outcome, 'rejected');
  const dump = JSON.stringify(t.db.q('SELECT * FROM inbox')) + JSON.stringify(t.db.q('SELECT * FROM audit_log'));
  assert.ok(!dump.includes('555'), 'user id must not appear in storage');
  assert.ok(!dump.includes('"hi"'), 'stranger text must not be stored');
  assert.equal(t.calls.filter((x) => x.method === 'sendMessage').length, 0, 'no reply to strangers');
});

test('S02 non-owner presses a valid button -> no transition', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('s02'));
  const [approve] = t.lastButtons();
  await t.send(t.press(approve, { from: 666 }));
  assert.equal(t.db.one('SELECT status FROM drafts').status, 'PENDING');
});

test('S03 old button after Cancel -> noop', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('s03'));
  await t.send(t.press(t.lastButtons()[0]));
  const [confirm, cancel] = t.lastButtons();
  await t.send(t.press(cancel));
  await t.send(t.press(confirm));
  assert.equal(t.db.one('SELECT status FROM drafts').status, 'PENDING');
  await t.cron();
  assert.equal(t.channelPosts().length, 0);
});

test('S04 button older than 72 h -> noop, draft EXPIRED', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('s04'));
  const [approve] = t.lastButtons();
  t.advance(73 * 3600_000);
  await t.send(t.press(approve));
  await t.cron();
  assert.equal(t.db.one('SELECT status FROM drafts').status, 'EXPIRED');
});

test('S05 forged callback_data -> rejected', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('s05'));
  const id = t.db.one('SELECT id FROM drafts').id;
  await t.send(t.press(`c:${id}:000000000000`));
  await t.send(t.press(`c:${id}:'; DROP TABLE drafts;--`));
  assert.equal(t.db.one('SELECT status FROM drafts').status, 'PENDING');
});

test('K01 PUBLISH_ENABLED=false -> nothing published; true -> published', async () => {
  const env = makeEnv({ PUBLISH_ENABLED: 'false' });
  const t = makeDesk({ env });
  await t.approveFlow('k01');
  for (let i = 0; i < 3; i++) { t.advance(MIN); await t.cron(); }
  assert.equal(t.channelPosts().length, 0);
  env.PUBLISH_ENABLED = 'true';
  await t.cron();
  assert.equal(t.channelPosts().length, 1);
});

test('K02 /pause blocks, /resume releases', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('/pause'));
  await t.approveFlow('k02');
  await t.cron();
  assert.equal(t.channelPosts().length, 0);
  await t.send(t.ownerText('/resume'));
  await t.cron();
  assert.equal(t.channelPosts().length, 1);
});

test('K03 BOT_ENABLED=false -> webhook does nothing', async () => {
  const t = makeDesk({ env: makeEnv({ BOT_ENABLED: 'false' }) });
  assert.equal((await t.send(t.ownerText('k03'))).status, 200);
  assert.equal(t.db.one('SELECT COUNT(*) n FROM inbox').n, 0);
});

test('K04 daily limit 10 -> 11th not published, desk paused, owner told', async () => {
  const t = makeDesk();
  for (let i = 0; i < 11; i++) await t.approveFlow(`post ${i}`);
  for (let i = 0; i < 6; i++) { await t.cron(); t.advance(MIN); }
  assert.equal(t.channelPosts().length, 10);
  assert.equal(t.db.one("SELECT value FROM settings WHERE key='paused'").value, '1');
  assert.ok(t.toOwner().some((x) => /дневной предел/.test(x.payload.text)));
});

test('R01 restore rolled a published draft back to APPROVED -> /reconcile prevents a second publication', async () => {
  const env = makeEnv();
  const t = makeDesk({ env });
  const id = await t.approveFlow('r01');
  await t.cron();
  assert.equal(t.channelPosts().length, 1);
  // emulate Time Travel restore to a point before the publication
  t.db.raw.exec(`UPDATE drafts SET status='APPROVED', published_msg=NULL WHERE id='${id}'; DELETE FROM outbox WHERE class='ONCE';`);
  env.PUBLISH_ENABLED = 'false'; // step 1 of the restore procedure
  await t.send(t.ownerText('/reconcile'));
  env.PUBLISH_ENABLED = 'true';
  for (let i = 0; i < 3; i++) { t.advance(MIN); await t.cron(); }
  assert.equal(t.channelPosts().length, 1, 'no second publication');
  assert.equal(t.draft(id).status, 'UNKNOWN');
});

test('R02 restore WITHOUT the procedure republishes (documents why step 1 + /reconcile are mandatory)', async () => {
  const t = makeDesk();
  const id = await t.approveFlow('r02');
  await t.cron();
  t.db.raw.exec(`UPDATE drafts SET status='APPROVED' WHERE id='${id}'; DELETE FROM outbox WHERE class='ONCE';`);
  await t.cron();
  assert.equal(t.channelPosts().length, 2, 'the hazard is real without the procedure');
});

test('L01 audit chain verifies; tampering and checkpoint mismatch are detected', async () => {
  const t = makeDesk();
  await t.approveFlow('l01');
  await t.cron();
  const ok = await verifyLog(t.db);
  assert.ok(ok.ok && ok.count >= 4);
  const cp = t.db.one('SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1');
  assert.ok((await verifyLog(t.db, [{ seq: cp.seq, hash: cp.hash.slice(0, 16) }])).ok);
  t.db.raw.exec("UPDATE audit_log SET actor='bot' WHERE seq=2");
  const bad = await verifyLog(t.db);
  assert.equal(bad.ok, false);
  assert.equal(bad.at, 2);
});

test('L02 full chain rewrite is NOT detected without an external checkpoint (documented limit)', async () => {
  const t = makeDesk();
  await t.approveFlow('l02');
  const cp = t.db.one('SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1');
  // attacker rewrites every row consistently
  const { sha256 } = await import('../src/desk.js');
  const rows = t.db.q('SELECT * FROM audit_log ORDER BY seq');
  let prev = 'GENESIS';
  for (const r of rows) {
    const actor = 'system';
    const h = await sha256([prev, r.seq, r.ts, actor, r.action, r.draft_id || '', r.detail || ''].join('|'));
    t.db.raw.prepare('UPDATE audit_log SET actor=?, prev_hash=?, hash=? WHERE seq=?').run(actor, prev, h, r.seq);
    prev = h;
  }
  assert.ok((await verifyLog(t.db)).ok, 'internal check alone passes');
  assert.equal((await verifyLog(t.db, [{ seq: cp.seq, hash: cp.hash.slice(0, 16) }])).ok, false, 'external checkpoint catches it');
});

test('L03 concurrent processing of two updates -> no fork in the chain', async () => {
  const t = makeDesk();
  t.noBackground();
  await t.send(t.ownerText('a'));
  await t.send(t.ownerText('b'));
  const ids = t.db.q('SELECT update_id FROM inbox ORDER BY update_id').map((r) => r.update_id);
  await Promise.all(ids.map((id) => processUpdate(id, t.c)));
  await t.cron();
  assert.equal(t.db.one('SELECT COUNT(*) n FROM drafts').n, 2);
  assert.ok((await verifyLog(t.db)).ok);
});

test('L04 daily checkpoint is sent once at 00:05 UTC', async () => {
  const t = makeDesk();
  await t.approveFlow('l04');
  t.setNow('2026-12-21T00:05:00Z'); await t.cron();
  t.setNow('2026-12-21T00:06:00Z'); await t.cron();
  assert.equal(t.toOwner().filter((x) => /LOG CHECKPOINT/.test(x.payload.text)).length, 1);
});

test('P01 Telegram rejects publication (400) -> FAILED, owner told, no retry', async () => {
  const t = makeDesk({ tg: (m, p, calls) => (String(p.chat_id) === String(CHANNEL) ? { ok: false, error_code: 400, description: 'Bad Request: chat not found' } : { ok: true, result: { message_id: calls.length } }) });
  const id = await t.approveFlow('p01');
  await t.cron(); t.advance(MIN); await t.cron();
  assert.equal(t.draft(id).status, 'FAILED');
  assert.equal(t.channelPosts().length, 1);
  assert.ok(t.toOwner().some((x) => /FAILED/.test(x.payload.text)));
});

test('D01 group/channel traffic stores no content', async () => {
  const t = makeDesk();
  await t.send({ update_id: 77, message: { message_id: 3, chat: { id: -100555, type: 'supergroup' }, from: { id: 42 }, text: 'secret comment' } });
  const row = t.db.one('SELECT * FROM inbox');
  assert.equal(row.data, null);
  assert.equal(row.kind, 'other');
});

test('C01 safeEqual', async () => {
  assert.ok(await safeEqual('abc', 'abc'));
  assert.ok(!(await safeEqual('abc', 'abd')));
  assert.ok(!(await safeEqual('', '')));
  assert.ok(!(await safeEqual('abc', 'abcd')));
});

// ---------- setup helpers (v0.1.1) ----------
test('U01 SETUP_MODE: forwarded channel post -> reply with user id and channel id', async () => {
  const k = makeDesk({ env: makeEnv({ SETUP_MODE: 'true', OWNER_USER_ID: 'REPLACE' }) });
  const id = k.nextUid();
  await k.send({ update_id: id, message: { message_id: 1, date: 0, chat: { id: 4242, type: 'private' }, from: { id: 4242 }, text: 'post',
    forward_origin: { type: 'channel', chat: { id: -1001234567890, type: 'channel', title: 'NOCT TEST' }, message_id: 7, date: 0 } } });
  const m = k.calls.find((x) => x.method === 'sendMessage' && x.payload.chat_id === 4242);
  assert.ok(m, 'reply sent');
  assert.match(m.payload.text, /user id: 4242/);
  assert.match(m.payload.text, /chat id: -1001234567890 \(channel\)/);
  const row = k.db.one('SELECT data FROM inbox WHERE update_id=?', id);
  assert.ok(!row.data.includes('NOCT TEST'), 'channel title not stored');
});

test('U02 SETUP_MODE off: forwarded post from owner is a normal draft, no id lookup', async () => {
  const k = makeDesk();
  await k.send({ ...k.ownerText('fwd text'), message: { ...k.ownerText('fwd text').message,
    forward_origin: { type: 'channel', chat: { id: -1009, type: 'channel' }, message_id: 1, date: 0 } } });
  assert.ok(!k.calls.some((x) => /Forwarded from chat id/.test(x.payload.text || '')));
  assert.equal(k.db.one('SELECT COUNT(*) AS n FROM drafts').n, 1);
});

test('U03 SETUP_MODE: cron registers webhook once when URL differs, then leaves it', async () => {
  let current = '';
  const k = makeDesk({
    env: makeEnv({ SETUP_MODE: 'true', WEBHOOK_URL: 'https://noct-desk.x.workers.dev/telegram', BOT_TOKEN: 'x' }),
    tg: (method, payload) => {
      if (method === 'getWebhookInfo') return { ok: true, result: { url: current, pending_update_count: 0 } };
      if (method === 'setWebhook') { current = payload.url; return { ok: true, result: true, description: 'Webhook was set' }; }
      return { ok: true, result: { message_id: 1 } };
    },
  });
  const r1 = await k.cron();
  assert.equal(r1.webhook, 'set');
  const sw = k.calls.find((x) => x.method === 'setWebhook');
  assert.equal(sw.payload.secret_token, k.env.WEBHOOK_SECRET);
  assert.deepEqual(sw.payload.allowed_updates, ['message', 'callback_query', 'channel_post']);
  k.advance(60_000);
  const r2 = await k.cron();
  assert.equal(r2.webhook, 'ok');
  assert.equal(k.calls.filter((x) => x.method === 'setWebhook').length, 1);
  assert.match(k.db.one("SELECT value FROM settings WHERE key='webhook_setup'").value, /"ok":true/);
});

test('U04 SETUP_MODE off: cron never touches the webhook', async () => {
  const k = makeDesk({ env: makeEnv({ WEBHOOK_URL: 'https://x/telegram', BOT_TOKEN: 'x' }) });
  const r = await k.cron();
  assert.equal(r.webhook, 'skip');
  assert.ok(!k.calls.some((x) => x.method === 'setWebhook'));
});

test('U05 OWNER_USER_ID not configured -> no checkpoint/heartbeat rows queued (found live 2026-12-19)', async () => {
  const k = makeDesk({ env: makeEnv({ OWNER_USER_ID: 'REPLACE', SETUP_MODE: 'true' }) });
  k.setNow('2026-12-20T00:30:00Z'); await k.cron();
  k.setNow('2026-12-20T08:00:00Z'); await k.cron();
  assert.equal(k.db.one("SELECT COUNT(*) AS n FROM outbox WHERE id LIKE 'cp:%' OR id LIKE 'hb:%'").n, 0);
});

test('P1 photo draft -> exactly one sendPhoto with caption; failure is not retried', async () => {
  for (const fail of [false, true]) {
    const t = makeDesk();
    t.c.env.WEBHOOK_URL = 'https://desk.example/telegram';
    const now = new Date(t.c.now()).toISOString();
    t.db.raw.prepare("INSERT INTO drafts (id, kind, body, target, status, version, created_at, publish_at) VALUES ('p1','photo:a.jpg','cap','channel','APPROVED',1,?,?)").run(now, now);
    const calls = [];
    const orig = t.c.tg;
    t.c.tg = async (m, p) => {
      if (m !== 'sendPhoto') return orig(m, p);
      calls.push(p);
      return fail ? { ok: false, error_code: 400, description: 'bad photo' } : { ok: true, result: { message_id: 77 } };
    };
    await t.cron(); await t.cron();
    assert.deepEqual(calls, [{ chat_id: t.c.env.CHANNEL_ID, photo: 'https://desk.example/media/a.jpg', caption: 'cap', parse_mode: 'HTML' }]);
    assert.equal(t.draft('p1').status, fail ? 'FAILED' : 'PUBLISHED');
    assert.ok((await verifyLog(t.db)).ok);
  }
});

test('P2 /media serves only listed assets', async () => {
  const { default: worker } = await import('../src/index.js');
  const { MEDIA } = await import('../src/media.js');
  MEDIA['x.jpg'] = btoa('img');
  const ctx = { waitUntil() {} };
  assert.equal(await (await worker.fetch(new Request('https://d/media/x.jpg'), {}, ctx)).text(), 'img');
  for (const n of ['y.jpg', 'toString', '']) assert.equal((await worker.fetch(new Request('https://d/media/' + n), {}, ctx)).status, 404);
  delete MEDIA['x.jpg'];
});

// ---------- FM-SYS-001 (2026-12-19): regression tests for findings NDX-01..NDX-03 ----------
test('X01 UNKNOWN -> /resolve pending -> re-approve -> published once with version 2 (NDX-01, was stuck PUBLISHING)', async () => {
  let fail = true; let n = 700;
  const t = makeDesk({ tg: (m, p) => {
    if (m === 'sendMessage' && String(p.chat_id) === String(CHANNEL) && fail) throw new Error('timeout');
    return { ok: true, result: { message_id: ++n } };
  } });
  const id = await t.approveFlow('post one');
  await t.cron(); t.advance(11 * 60_000); await t.cron();
  assert.equal(t.draft(id).status, 'UNKNOWN');
  await t.send(t.ownerText(`/resolve ${id} pending`));
  assert.equal(t.draft(id).version, 2);
  fail = false;
  await t.send(t.press(t.lastButtons()[0]));
  await t.send(t.press(t.lastButtons()[0]));
  t.advance(60_000); await t.cron(); t.advance(60_000); await t.cron();
  assert.equal(t.draft(id).status, 'PUBLISHED');
  assert.deepEqual(t.db.q("SELECT id, status FROM outbox WHERE class='ONCE' ORDER BY id").map((r) => `${r.id}=${r.status}`),
    [`cron:${id}:1=UNKNOWN`, `cron:${id}:2=SENT`]);
  assert.equal((await verifyLog(t.db)).ok, true);
});

test('X02 outbox id collision (legacy data) -> UNKNOWN + owner told, nothing sent', async () => {
  const t = makeDesk();
  t.env.PUBLISH_ENABLED = 'false';
  const id = await t.approveFlow('post two');
  t.db.raw.prepare("INSERT INTO outbox (id, method, payload, class, status, attempts, draft_id, created_at) VALUES (?,?,?,?,?,0,?,?)")
    .run(`cron:${id}:1`, 'sendMessage', '{}', 'ONCE', 'UNKNOWN', id, '2026-12-01T00:00:00.000Z');
  t.env.PUBLISH_ENABLED = 'true';
  await t.cron();
  assert.equal(t.draft(id).status, 'UNKNOWN');
  assert.equal(t.channelPosts().length, 0);
  assert.ok(t.toOwner().some((x) => /UNKNOWN result: it may have been published\. Nothing new was sent now/.test(x.payload.text))); // wording changed by R2-03
});

test('X03 orphan PUBLISHING (no publication row) -> UNKNOWN + owner told (NDX-01 guard for existing data)', async () => {
  const t = makeDesk();
  t.env.PUBLISH_ENABLED = 'false';
  const id = await t.approveFlow('post three');
  t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id);
  await t.cron();
  assert.equal(t.draft(id).status, 'UNKNOWN');
  assert.ok(t.toOwner().some((x) => /no send attempt is recorded/.test(x.payload.text))); // wording changed by R2-01
  assert.equal(t.channelPosts().length, 0);
  await t.cron();
  assert.equal(t.toOwner().filter((x) => /no send attempt is recorded/.test(x.payload.text)).length, 1);
});

test('X04 two Confirm presses processed concurrently -> one APPROVED transition, one publication', async () => {
  const t = makeDesk();
  await t.send(t.ownerText('post four'));
  await t.send(t.press(t.lastButtons()[0]));
  const confirm = t.lastButtons()[0];
  t.noBackground();
  const u1 = t.press(confirm); const u2 = t.press(confirm);
  await t.send(u1, { flush: false }); await t.send(u2, { flush: false });
  await Promise.all([t.processUpdate(u1.update_id), t.processUpdate(u2.update_id)]);
  t.withBackground();
  await t.cron(); t.advance(60_000); await t.cron();
  assert.equal(t.channelPosts().length, 1);
  assert.equal(t.db.q("SELECT COUNT(*) n FROM audit_log WHERE action='approve_confirm'")[0].n, 1);
});

test('X05 Telegram answers publication with non-JSON (proxy 502) -> treated as unknown, never resent', async () => {
  const t = makeDesk({ tg: (m, p) => {
    if (m === 'sendMessage' && String(p.chat_id) === String(CHANNEL)) throw new SyntaxError('Unexpected token <');
    return { ok: true, result: { message_id: 1 } };
  } });
  const id = await t.approveFlow('post five');
  for (let i = 0; i < 15; i++) { await t.cron(); t.advance(60_000); }
  assert.equal(t.channelPosts().length, 1);
  assert.equal(t.draft(id).status, 'UNKNOWN');
});

test('X06 overlapping cron runs -> one "scheduled" audit row, one publication (NDX-02)', async () => {
  const t = makeDesk();
  t.env.PUBLISH_ENABLED = 'false';
  const id = await t.approveFlow('post six');
  t.env.PUBLISH_ENABLED = 'true';
  await Promise.all([t.cron(), t.cron()]);
  assert.equal(t.channelPosts().length, 1);
  assert.equal(t.db.q("SELECT COUNT(*) n FROM audit_log WHERE action='scheduled' AND draft_id=?", id)[0].n, 1);
});

test('X07 preview and confirm name the target channel (NDX-06)', async () => {
  const t = makeDesk({ env: makeEnv({ CHANNEL_LABEL: 'NOCT TEST' }) });
  await t.send(t.ownerText('post seven'));
  assert.ok(t.toOwner().some((x) => /^ЧЕРНОВИК d\d+ -&gt; NOCT TEST \(id -100777\)|^ЧЕРНОВИК d\d+ -> NOCT TEST \(id -100777\)/.test(x.payload.text)));
  await t.send(t.press(t.lastButtons()[0]));
  assert.ok(t.toOwner().some((x) => /в NOCT TEST \(id -100777\)\?/.test(x.payload.text) && /можно отменить/.test(x.payload.text)));
});

test('X08 post accepted by Telegram but state batch fails -> proof kept, PUBLISHED by next cron, never resent (NDX-03)', async () => {
  const t = makeDesk();
  const id = await t.approveFlow('post eight');
  t.db.fail('batch', /status='PUBLISHED'/, 1);
  await t.cron();
  assert.equal(t.channelPosts().length, 1);
  assert.equal(t.db.one("SELECT status FROM outbox WHERE class='ONCE'").status, 'SENT');
  t.advance(60_000); await t.cron();
  assert.equal(t.draft(id).status, 'PUBLISHED');
  assert.ok(t.draft(id).published_msg > 0);
  for (let i = 0; i < 12; i++) { t.advance(60_000); await t.cron(); }
  assert.equal(t.channelPosts().length, 1);
  assert.equal((await verifyLog(t.db)).ok, true);
});
