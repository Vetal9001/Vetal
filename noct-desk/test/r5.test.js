// FM-SYS-001-R5 regression tests (F-R4-01, F-R4-02, 2b/5a exclusivity, refusal-proof loss). EMULATION: node:sqlite for D1,
// fake Telegram. Query-plan tests show which index SQLite picks; they do not measure Cloudflare rows_read.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { makeDesk, CHANNEL } from './harness.js';
import { verifyLog } from '../src/desk.js';
import { tgClient, TG_TIMEOUT_MS } from '../src/tg.js';

const MIN = 60_000;
const audits = (t, action, id) => t.db.q('SELECT seq FROM audit_log WHERE action=? AND draft_id=?', action, id).length;
const lastReply = (t) => t.toOwner().at(-1).payload.text;
async function crons(t, n) { for (let i = 0; i < n; i++) { await t.cron(); t.advance(MIN); } }

// A draft that is UNKNOWN although Telegram's proof (SENT row, message 4242) is stored.
async function unknownWithProof(label) {
  const t = makeDesk();
  t.env.PUBLISH_ENABLED = 'false';
  const id = await t.approveFlow(`NEW ${label}`);
  t.env.PUBLISH_ENABLED = 'true';
  t.db.raw.prepare("UPDATE drafts SET status='UNKNOWN' WHERE id=?").run(id);
  t.db.raw.prepare("INSERT INTO outbox (id, method, payload, class, status, attempts, draft_id, result, created_at, sending_at) VALUES (?,?,?,?,?,1,?,?,?,?)")
    .run(`cron:${id}:1`, 'sendMessage', '{}', 'ONCE', 'SENT', id, '4242', '2026-12-20T09:00:00.000Z', '2026-12-20T09:00:00.000Z');
  return { t, id };
}

test('R5-01 (F-R4-02) /resolve pending is REFUSED when Telegram proof exists -> no new version, nothing sent', async () => {
  const { t, id } = await unknownWithProof('r5 one');
  await t.send(t.ownerText(`/resolve ${id} pending`));
  assert.equal(t.draft(id).status, 'UNKNOWN');
  assert.equal(t.draft(id).version, 1);
  assert.match(lastReply(t), /will NOT be queued again/);
  assert.equal(audits(t, 'resolve_pending_refused', id), 1);
  await crons(t, 3);
  assert.equal(t.channelPosts().length, 0);
  assert.equal((await verifyLog(t.db)).ok, true);
});

test('R5-02 replayed /resolve pending (same update_id) with proof -> still one refusal', async () => {
  const { t, id } = await unknownWithProof('r5 two');
  const u = t.ownerText(`/resolve ${id} pending`);
  await t.send(u); await t.send(u); await t.send(u);
  assert.equal(audits(t, 'resolve_pending_refused', id), 1);
});

test('R5-03 (AA-04) /resolve published stores the proven message id, not a typed one', async () => {
  const { t, id } = await unknownWithProof('r5 three');
  await t.send(t.ownerText(`/resolve ${id} published 999`));
  assert.equal(t.draft(id).status, 'PUBLISHED');
  assert.equal(t.draft(id).published_msg, 4242);
});

test('R5-04 /resolve published <id> without proof stores the typed message id; without it stays NULL', async () => {
  const t = makeDesk();
  for (const [label, arg, want] of [['a', ' 77', 77], ['b', '', null]]) {
    t.env.PUBLISH_ENABLED = 'false';
    const id = await t.approveFlow(`NEW r5 four ${label}`);
    t.env.PUBLISH_ENABLED = 'true';
    t.db.raw.prepare("UPDATE drafts SET status='UNKNOWN' WHERE id=?").run(id);
    await t.send(t.ownerText(`/resolve ${id} published${arg}`));
    assert.equal(t.draft(id).status, 'PUBLISHED');
    assert.equal(t.draft(id).published_msg, want);
  }
});

test('R5-05 input validation: bad message id or id with "pending" changes nothing', async () => {
  const { t, id } = await unknownWithProof('r5 five');
  for (const bad of ['published 0', 'published -3', 'published 1e9', 'pending 5', 'published 12345678901234567890']) {
    await t.send(t.ownerText(`/resolve ${id} ${bad}`));
    assert.equal(t.draft(id).status, 'UNKNOWN', bad);
  }
  assert.equal(t.db.q('SELECT COUNT(*) n FROM drafts')[0].n, 1, 'a malformed command never becomes a draft');
});

test('R5-06 2b re-checks inside the transaction: the draft is published with the same id between SELECT and batch -> nothing written', async () => {
  const { t, id } = await unknownWithProof('r5 six');
  t.db.interleave(/late proof of an earlier send/, () => t.db.raw.prepare("UPDATE drafts SET status='PUBLISHED', published_msg=4242 WHERE id=?").run(id));
  await t.cron();
  assert.equal((t.db.hooks || []).length, 0, 'interleave happened');
  assert.equal(audits(t, 'late_proof', id), 0);
  assert.equal(t.db.q('SELECT COUNT(*) n FROM outbox WHERE id=?', `late:cron:${id}:1`)[0].n, 0);
});

test('R5-07 2b vs 5a: draft returns to PUBLISHING of the proven version before the 2b batch -> only 5a finishes it', async () => {
  const { t, id } = await unknownWithProof('r5 seven');
  t.db.interleave(/late proof of an earlier send/, () => t.db.raw.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=?").run(id));
  await crons(t, 3);
  assert.equal(t.draft(id).status, 'PUBLISHED');
  assert.equal(t.draft(id).published_msg, 4242);
  assert.equal(audits(t, 'published', id), 1);
  assert.equal(audits(t, 'late_proof', id), 0);
  assert.equal(t.channelPosts().length, 0);
  assert.equal((await verifyLog(t.db)).ok, true);
});

test('R5-08 Telegram refuses but the failure batch is rejected -> refusal kept, owner told "refused", never resent', async () => {
  const t = makeDesk({ tg: (m, p) => (String(p.chat_id) === String(CHANNEL) ? { ok: false, error_code: 400, description: 'Bad Request: chat not found' } : { ok: true, result: { message_id: 1 } }) });
  const id = await t.approveFlow('NEW r5 eight');
  t.db.fail('batch', /status='FAILED'/, 1);
  await crons(t, 3);
  assert.equal(t.db.one('SELECT status FROM outbox WHERE id=?', `cron:${id}:1`).status, 'FAILED');
  assert.equal(t.draft(id).status, 'UNKNOWN');
  assert.match(t.toOwner().map((x) => x.payload.text).join('\n'), /Telegram refused the send of version 1 \(Bad Request: chat not found\)/);
  assert.equal(t.channelPosts().length, 1, 'one attempt only');
  assert.equal((await verifyLog(t.db)).ok, true);
});

test('R5-09 (F-R4-02) Telegram client aborts a hung request after the bound', async () => {
  assert.ok(TG_TIMEOUT_MS < 10 * MIN, 'must be far below the UNKNOWN threshold');
  const hung = (url, init) => new Promise((_, reject) => init.signal.addEventListener('abort', () => reject(init.signal.reason)));
  const keep = setTimeout(() => {}, 2000); // AbortSignal.timeout does not keep the event loop alive by itself
  await assert.rejects(tgClient({ BOT_TOKEN: 'x' }, hung, 30)('sendMessage', {}), { name: 'TimeoutError' });
  clearTimeout(keep);
});

// F-R4-01: record every SQL statement the desk prepares during a full scenario, then ask SQLite how it would run each.
test('R5-10 (F-R4-01) no cron/command query does an un-indexed scan of inbox, drafts or outbox', async () => {
  const t = makeDesk();
  const seen = new Set();
  const prepare = t.db.prepare.bind(t.db);
  t.db.prepare = (sql) => { seen.add(sql); return prepare(sql); };
  await t.approveFlow('NEW plan');
  await crons(t, 16);
  await t.send(t.ownerText('/status'));
  t.advance(24 * 60 * MIN); await crons(t, 2);
  const bad = [];
  for (const sql of seen) {
    if (/^\s*INSERT .*VALUES/is.test(sql)) continue;
    const plan = t.db.raw.prepare('EXPLAIN QUERY PLAN ' + sql).all(...Array((sql.match(/\?/g) || []).length).fill(null));
    for (const r of plan) if (/^SCAN (inbox|drafts|outbox|d|o|x|n)\b(?!.*USING)/.test(r.detail)) bad.push(`${r.detail} :: ${sql.slice(0, 90)}`);
  }
  assert.ok(seen.size > 20, `captured ${seen.size} statements`);
  assert.deepEqual(bad, []);
});

test('R5-11 the migration adds indexes to an existing database without touching data; running twice is safe', async () => {
  const sql = readFileSync(new URL('../migrations/0002_indexes.sql', import.meta.url), 'utf8');
  assert.doesNotMatch(sql.replace(/--.*$/gm, ''), /\b(DROP|DELETE|UPDATE|ALTER|INSERT)\b/i);
  const t = makeDesk();
  await t.approveFlow('NEW mig');
  const before = JSON.stringify(t.db.q('SELECT * FROM outbox ORDER BY id'));
  t.db.raw.exec(sql); t.db.raw.exec(sql);
  assert.equal(JSON.stringify(t.db.q('SELECT * FROM outbox ORDER BY id')), before);
});
