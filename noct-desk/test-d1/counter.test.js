// NF-01 tests for the D1 query counter, and measurements of real desk invocations. EMULATION: node:sqlite, fake Telegram.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { countQueries, QueryLimitError, FREE_QUERIES_PER_INVOCATION } from './counter.js';
import { readFileSync } from 'node:fs';
import { makeDesk, makeEnv, FakeD1 } from '../test/harness.js';
import { round } from './worker.js';
import { cron } from '../src/desk.js';
import { withD1Budget, D1BudgetExceeded, D1_QUERY_BUDGET } from '../src/d1_budget.js';

const fresh = (opts) => countQueries(new FakeD1(), opts);
const INS = "INSERT INTO settings (key, value) VALUES (?, '1')";
const shape = (c) => [c.single, c.batch, c.batchStatements, c.total];

test('one batch with several statements is one query', async () => {
  const { db, count } = fresh();
  await db.batch(['a', 'b', 'c', 'd'].map((k) => db.prepare(INS).bind(k)));
  assert.deepEqual(shape(count), [0, 1, 4, 1]);
});

test('single calls count one each, preparing and binding count nothing', async () => {
  const { db, count } = fresh();
  db.prepare('SELECT 1').bind();
  assert.equal(count.total, 0);
  await db.prepare('SELECT 1').first(); await db.prepare('SELECT 1').all(); await db.prepare(INS).bind('x').run();
  assert.deepEqual(shape(count), [3, 0, 0, 3]);
});

test('a mix of batches and single calls', async () => {
  const { db, count } = fresh();
  await db.prepare('SELECT 1').first();
  await db.batch([db.prepare(INS).bind('a'), db.prepare(INS).bind('b')]);
  await db.prepare('SELECT 1').all();
  await db.batch([db.prepare(INS).bind('c')]);
  assert.deepEqual(shape(count), [2, 2, 3, 4]);
});

test('repeating the same statement object counts every call', async () => {
  const { db, count } = fresh();
  const s = db.prepare('SELECT 1');
  for (let i = 0; i < 5; i++) await s.first();
  assert.equal(count.total, 5);
});

test('a failed call and a failed batch stay counted', async () => {
  const { db, count } = fresh();
  await assert.rejects(db.prepare('SELECT * FROM no_such_table').first());
  await assert.rejects(db.batch([db.prepare(INS).bind('a'), db.prepare(INS).bind('a')]));
  assert.deepEqual(shape(count), [1, 1, 2, 2]);
  assert.equal(count.errors, 2);
});

test('the call that would exceed the limit is refused and never reaches the database', async () => {
  const inner = new FakeD1();
  const { db, count } = countQueries(inner, { limit: 2 });
  await db.prepare(INS).bind('a').run();
  await db.batch([db.prepare(INS).bind('b'), db.prepare(INS).bind('c')]);
  await assert.rejects(db.prepare(INS).bind('d').run(), QueryLimitError);
  await assert.rejects(db.batch([db.prepare(INS).bind('e')]), QueryLimitError);
  assert.equal(count.total, 2);
  assert.equal(count.refused, 2);
  assert.equal(inner.q("SELECT COUNT(*) n FROM settings WHERE key IN ('d','e')")[0].n, 0);
});

// ---- measurements: one counter per invocation ----
async function approved(n) {
  const t = makeDesk();
  t.env.PUBLISH_ENABLED = 'false';
  for (let i = 0; i < n; i++) await t.approveFlow(`NEW m${i}`);
  t.env.PUBLISH_ENABLED = 'true';
  return t;
}
async function measure(t, label, limit) {
  const { db, count } = countQueries(t.db, { limit });
  let error = null;
  try { await cron({ ...t.c, db }); } catch (e) { error = e.constructor.name; }
  console.log(`# D1COUNT ${JSON.stringify({ label, total: count.total, single: count.single, batch: count.batch, batchStatements: count.batchStatements, refused: count.refused, error })}`);
  return { count, error, t };
}

test('production D1 wrapper defaults to a hard 45-call ceiling', async () => {
  const { db, count } = withD1Budget(new FakeD1());
  assert.equal(D1_QUERY_BUDGET, 45);
  for (let i = 0; i < D1_QUERY_BUDGET; i++) await db.prepare('SELECT 1').first();
  await assert.rejects(db.prepare('SELECT 1').first(), D1BudgetExceeded);
  assert.equal(count.total, D1_QUERY_BUDGET);
  assert.equal(count.refused, 1);
});

test('cron defers before any D1 call when fewer than eight calls remain', async () => {
  const t = makeDesk();
  const { db, count } = withD1Budget(t.db, { limit: 7 });
  const out = await cron({ ...t.c, db, d1Budget: count });
  assert.deepEqual(out, { deferred: 'd1_reserve', d1Remaining: 7, d1Reserve: 8 });
  assert.equal(count.total, 0);
  assert.equal(t.channelPosts().length, 0);
});

test('cron may start when exactly eight D1 calls remain', async () => {
  const t = makeDesk();
  const { db, count } = withD1Budget(t.db, { limit: 8 });
  try { await cron({ ...t.c, db, d1Budget: count }); } catch (error) {
    assert.ok(error instanceof D1BudgetExceeded, String(error));
  }
  assert.ok(count.total > 0, 'exactly eight remaining calls must not be deferred at entry');
});

test('mixed inbox and publication backlog stays under the production budget', async () => {
  const t = await approved(5);
  const doneBefore = t.db.q("SELECT COUNT(*) n FROM inbox WHERE status='DONE'")[0].n;
  t.noBackground();
  for (let i = 0; i < 20; i++) await t.send(t.ownerText(`NEW mixed ${i}`), { flush: false });
  t.dropPending();
  const { count, error } = await measure(t, 'mixed backlog 20 + 5 approved', D1_QUERY_BUDGET);
  assert.equal(error, null);
  assert.ok(count.total <= D1_QUERY_BUDGET, `used ${count.total} D1 calls`);
  assert.equal(t.db.q("SELECT COUNT(*) n FROM inbox WHERE status='DONE'")[0].n - doneBefore, 1);
  assert.ok(t.db.q("SELECT COUNT(*) n FROM drafts WHERE status='PUBLISHED'")[0].n <= 2);
});

test('measured: idle cron is far below the limit', async () => {
  const { count } = await measure(makeDesk(), 'idle cron');
  assert.ok(count.total < FREE_QUERIES_PER_INVOCATION);
});

test('measured: cron with 1..5 approved drafts (max 2 published per invocation)', async () => {
  const totals = [];
  for (const n of [1, 2, 3, 4, 5]) totals.push((await measure(await approved(n), `publish ${n}`)).count.total);
  assert.deepEqual(totals, [...totals].sort((a, b) => a - b));
  assert.deepEqual(totals, [20, 28, 28, 28, 28]);
  assert.ok(totals.every((n) => n <= D1_QUERY_BUDGET));
  console.log(`# D1TOTALS ${JSON.stringify(totals)}`);
});

test('measured: with the limit enforced, repeated cron runs still publish every draft exactly once', async () => {
  const t = await approved(5);
  for (let i = 0; i < 20; i++) { await measure(t, `limited run ${i}`, D1_QUERY_BUDGET); t.advance(60_000); }
  const posts = t.channelPosts().map((p) => p.payload.text);
  assert.equal(posts.length, new Set(posts).size, 'no duplicate posts');
  const states = t.db.q('SELECT status, COUNT(*) n FROM drafts GROUP BY status');
  console.log(`# D1STATES ${JSON.stringify(states)} posts=${posts.length}`);
  assert.equal(t.db.q("SELECT COUNT(*) n FROM drafts WHERE status IN ('APPROVED','PUBLISHING')")[0].n, 0);
});

test('measured: cron that sweeps a backlog of 20 unprocessed updates', async () => {
  const t = makeDesk();
  t.noBackground();
  for (let i = 0; i < 20; i++) await t.send(t.ownerText(`NEW backlog ${i}`), { flush: false });
  t.dropPending();
  const { count } = await measure(t, 'backlog 20');
  assert.ok(count.total > 0);
});

test('measured: a backlog of 20 under the enforced limit drains over several runs without losing an update', async () => {
  const t = makeDesk();
  t.noBackground();
  for (let i = 0; i < 20; i++) await t.send(t.ownerText(`NEW backlog ${i}`), { flush: false });
  t.dropPending();
  let runs = 0, hit = 0;
  for (; runs < 30 && t.db.q("SELECT COUNT(*) n FROM inbox WHERE status!='DONE'")[0].n; runs++) {
    const { error } = await measure(t, `limited backlog ${runs}`, D1_QUERY_BUDGET);
    if (error) hit++;
    t.advance(120_000);
  }
  const states = t.db.q('SELECT status, COUNT(*) n FROM inbox GROUP BY status');
  console.log(`# D1BACKLOG ${JSON.stringify({ runs, runsThatHitTheLimit: hit, states, drafts: t.db.q('SELECT COUNT(*) n FROM drafts')[0].n })}`);
  assert.equal(t.db.q('SELECT COUNT(*) n FROM drafts')[0].n, 20);
  assert.equal(t.db.q("SELECT COUNT(*) n FROM inbox WHERE status='DEAD'")[0].n, 0);
});

test('measured: one harness round (the harness runs 3 per invocation) against the limit', async () => {
  const env = { ...makeEnv(), CHANNEL_ID: 'CHANNEL' };
  for (const n of [2, 5, 10]) {
    const raw = new FakeD1();
    raw.raw.exec(readFileSync(new URL('./harness_schema.sql', import.meta.url), 'utf8'));
    const { db, count } = countQueries(raw);
    const r = await round(db, env, 'D1', n, 0);
    assert.equal(r.ok, true, r.why);
    console.log(`# D1HARNESS ${JSON.stringify({ n, total: count.total, single: count.single, batch: count.batch, batchStatements: count.batchStatements })}`);
    if (n > 2) assert.ok(count.total > FREE_QUERIES_PER_INVOCATION, 'if this fails, the protocol statement about the harness is out of date');
  }
});

test('at any budget, a post that reached Telegram is recorded (nothing is published and then lost)', async () => {
  for (let limit = 1; limit <= D1_QUERY_BUDGET; limit++) { // includes budgets below the 8-call reserve
    const t = await approved(2);
    const b = withD1Budget(t.db, { limit });
    try { await cron({ ...t.c, db: b.db, d1Budget: b.count }); } catch (e) { assert.ok(e instanceof D1BudgetExceeded, String(e)); }
    const recorded = t.db.q("SELECT COUNT(*) n FROM outbox WHERE class='ONCE' AND status='SENT'")[0].n;
    assert.equal(recorded, t.channelPosts().length, `limit ${limit}`);
  }
});

test('with the production budget, a heavy mixed backlog drains: no refusal, no UNKNOWN, every post once', async () => {
  const t = await approved(6);
  t.noBackground();
  for (let i = 0; i < 25; i++) await t.send(t.ownerText(`NEW heavy ${i}`), { flush: false });
  t.dropPending();
  let refused = 0, max = 0;
  for (let i = 0; i < 80; i++) {
    const b = withD1Budget(t.db);
    await cron({ ...t.c, db: b.db, d1Budget: b.count });
    refused += b.count.refused;
    max = Math.max(max, b.count.total);
    t.advance(120_000);
  }
  const posts = t.channelPosts().map((p) => p.payload.text);
  console.log(`# D1HEAVY ${JSON.stringify({ posts: posts.length, max, refused })}`);
  assert.equal(refused, 0);
  assert.equal(posts.length, 6);
  assert.equal(new Set(posts).size, 6);
  assert.equal(t.db.q("SELECT COUNT(*) n FROM drafts WHERE status='UNKNOWN'")[0].n, 0);
  assert.equal(t.db.q("SELECT COUNT(*) n FROM inbox WHERE status!='DONE'")[0].n, 0);
  assert.equal(t.db.q("SELECT COUNT(*) n FROM outbox WHERE status='PENDING'")[0].n, 0);
});
