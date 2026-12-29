// Smoke test of the REAL-D1 harness logic on the node:sqlite emulation. Proves only that the harness code runs and that
// its checks pass on correct code and FAIL on a broken one. It is NOT the real-D1 test.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { FakeD1, makeEnv } from '../test/harness.js';
import { round, SCENARIOS, PLAN } from './worker.js';

const env = { ...makeEnv(), CHANNEL_ID: 'CHANNEL' };
for (const s of Object.keys(SCENARIOS)) {
  for (const n of [2, 5, 10]) {
    test(`harness ${s} N=${n} passes on v0.1.5 (emulation)`, async () => {
      const db = new FakeD1();
      db.raw.exec(readFileSync(new URL('./harness_schema.sql', import.meta.url), 'utf8'));
      for (let i = 0; i < 3; i++) {
        const r = await round(db, env, s, n, i);
        assert.equal(r.ok, true, r.why);
        assert.equal(r.crashed, 0);
      }
    });
  }
}
test('harness detects a duplicate (check is not vacuous)', async () => {
  const db = new FakeD1();
  db.raw.exec(readFileSync(new URL('./harness_schema.sql', import.meta.url), 'utf8'));
  const orig = SCENARIOS.D3.expect.audit;
  SCENARIOS.D3.expect.audit = { orphan_unknown: 2 };
  const r = await round(db, env, 'D3', 2, 0);
  SCENARIOS.D3.expect.audit = orig;
  assert.equal(r.ok, false);
});
test('plan size', () => { assert.equal(PLAN.reduce((a, [, , k]) => a + k, 0), 540); });
