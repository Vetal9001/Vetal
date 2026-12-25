// R5: the harness must refuse to touch a database that is not explicitly its own, and must count failed rounds.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { FakeD1, makeEnv } from '../test/harness.js';
import { runBatch, RESERVE, BUDGET, budgetFor } from './worker.js';

const NOW = Date.parse('2026-12-22T01:00:00Z');
const base = { ...makeEnv(), CHANNEL_ID: 'CHANNEL', HARNESS_ISOLATED: 'yes', ROUNDS_PER_RUN: '2' };
function testDb({ marker = true, allow = '2026-12-22T02:00:00Z' } = {}) {
  const db = new FakeD1();
  if (marker) db.raw.exec(readFileSync(new URL('./harness_schema.sql', import.meta.url), 'utf8'));
  if (marker && allow) db.raw.prepare("INSERT INTO control VALUES ('allow_until', ?)").run(allow);
  return db;
}
const prodLike = (db) => db.raw.exec("INSERT INTO drafts (id, kind, body, target, status, created_at) VALUES ('d566951455','post','real','channel','PUBLISHED','2026-12-19T00:00:00Z')");

test('ISO-1 production-like database (no marker) -> refused, data untouched', async () => {
  const db = testDb({ marker: false }); prodLike(db);
  const r = await runBatch({ ...base, DB: db }, NOW);
  assert.equal(r.ran, 0);
  assert.equal(db.one('SELECT COUNT(*) n FROM drafts').n, 1);
});
test('ISO-2 marker present but a foreign draft exists -> refused, data untouched', async () => {
  const db = testDb(); prodLike(db);
  const r = await runBatch({ ...base, DB: db }, NOW);
  assert.match(r.stopped, /not created by the harness/);
  assert.equal(db.one('SELECT COUNT(*) n FROM drafts').n, 1);
});
test('ISO-3 HARNESS_ISOLATED missing -> refused', async () => {
  const r = await runBatch({ ...base, HARNESS_ISOLATED: undefined, DB: testDb() }, NOW);
  assert.equal(r.ran, 0);
});
test('BUD-1 dead-man switch: missing or expired allow_until -> nothing runs', async () => {
  for (const allow of [null, '2026-12-22T00:59:00Z']) {
    const r = await runBatch({ ...base, DB: testDb({ allow }) }, NOW);
    assert.match(r.stopped, /dead-man/);
  }
});
test('BUD-2 a round that throws still counts against the budget', async () => {
  const db = testDb();
  db.fail('batch', /DELETE FROM inbox/, 1);
  await assert.rejects(runBatch({ ...base, DB: db }, NOW));
  const row = db.one('SELECT written, ok, why FROM results WHERE i=0');
  assert.equal(row.written, RESERVE.written);
  assert.equal(row.ok, 0);
});
test('BUD-3 daily budget stops before the next round; only a local config can raise it', async () => {
  const db = testDb();
  db.raw.prepare("INSERT INTO results (i, day, scenario, n, ok, why, crashed, batch_errors, read, written) VALUES (0,'2026-12-22','D1',2,1,'',0,0,0,?)").run(BUDGET.writesPerDay);
  assert.equal((await runBatch({ ...base, DB: db }, NOW)).stopped, 'daily budget');
  assert.equal(budgetFor({ BUDGET_SCALE: '10' }).writesPerDay, BUDGET.writesPerDay);
  assert.equal(budgetFor({ BUDGET_SCALE: '10', HARNESS_LOCAL: 'yes' }).writesPerDay, BUDGET.writesPerDay * 10);
});
test('LOCK-1 two overlapping runs: the second does nothing while the first holds the lock', async () => {
  const db = testDb();
  const [a, b] = await Promise.all([runBatch({ ...base, DB: db }, NOW), runBatch({ ...base, DB: db }, NOW)]);
  assert.deepEqual([a.ran, b.ran].sort(), [0, 2]);
  assert.equal(db.one('SELECT COUNT(*) n FROM results WHERE ok=1').n, 2);
});
