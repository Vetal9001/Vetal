// Drives test-d1/real.js. Usage: HARNESS_URL=... HARNESS_KEY=... node test-d1/drive.mjs out.json
import { writeFileSync } from 'node:fs';
const { HARNESS_URL: base, HARNESS_KEY: key } = process.env;
const call = async (path, body = {}) => {
  const r = await fetch(base + path, { method: 'POST', headers: { 'x-harness-key': key, 'content-type': 'application/json' }, body: JSON.stringify(body) });
  const text = await r.text();
  try { return JSON.parse(text); } catch { return { http: r.status, text: text.slice(0, 200) }; }
};
const out = { startedUtc: new Date().toISOString(), rounds: [], checks: {} };
const save = () => writeFileSync(process.argv[2], JSON.stringify(out, null, 1));
const OWNER = 1001;
const msg = (id, text) => ({ update_id: id, message: { message_id: id, date: 0, chat: { id: OWNER, type: 'private' }, from: { id: OWNER }, text } });

await call('/wipe');
out.checks.idle = await call('/cron');
out.checks.batchAtomicity = await call('/batchfail');
for (const n of [45, 50, 51, 60]) out.checks[`rawCalls${n}`] = await call('/limit', { n });
// concurrency rounds
let i = 0;
for (let rep = 0; rep < Number(process.env.REPS || 3); rep++) {
  for (const scenario of ['D1', 'D2', 'D3', 'D4', 'D5', 'D8']) {
    for (const n of [2, 5, 10]) {
      const id = `r${i++}`;
      await call('/wipe');
      const s = await call('/setup', { scenario, id });
      const crons = await Promise.all(Array.from({ length: n }, () => call('/cron', { delay: scenario === 'D4' ? 200 : 0 })));
      const c = await call('/check', { scenario, id });
      out.rounds.push({ scenario, n, id, ok: c.ok === true, why: c.why || c, setup: s.ok === true,
        maxCalls: Math.max(...crons.map((x) => x.calls || 0)), errors: crons.filter((x) => x.error || x.http).map((x) => x.error || x.http),
        batchErrors: crons.reduce((a, x) => a + (x.batchErrors || 0), 0), read: crons.reduce((a, x) => a + (x.read || 0), 0), written: crons.reduce((a, x) => a + (x.written || 0), 0) });
      save();
    }
  }
}
// last: its drafts do not have harness ids, so the harness refuses any request after it until the database is reset
// same update three times, concurrently
await call('/wipe');
await Promise.all([1, 2, 3].map(() => call('/webhook', { update: msg(555, 'NEW duplicate') })));
await call('/cron');
out.checks.duplicateUpdate = await call('/state');
out.finishedUtc = new Date().toISOString();
save();
console.log(`rounds ${out.rounds.length}, ok ${out.rounds.filter((r) => r.ok).length}`);
