// NOCT Desk — REAL Cloudflare D1 test harness (FM-SYS-001 R2-P1-02 / R3-C4). NOT DEPLOYED. Deploy only with the
// owner's separate permission, as a SEPARATE Worker bound to a SEPARATE test database. Never bind the production D1.
// No Telegram: a stub records every call. Each scheduled run executes ROUNDS_PER_RUN rounds; a round =
// wipe test tables -> set up one scenario -> run N cron() calls CONCURRENTLY in this isolate (they interleave at every
// D1 round trip; D1 itself serializes writes) -> check invariants -> store one result row. Writes and reads are counted
// from D1 meta; the run stops itself at the budget (see BUDGET).
import { cron, handleWebhook, verifyLog } from '../src/desk.js';

export const BUDGET = { writesPerDay: 25_000, readsPerDay: 1_500_000, writesHardStop: 30_000, readsHardStop: 2_000_000 };
export const PLAN = [  // [scenario, N, rounds]
  ...['D1', 'D2', 'D3', 'D4', 'D5', 'D8'].flatMap((s) => [2, 5, 10].map((n) => [s, n, 30])),
];  // D6 (double Confirm via webhook) and D7 (old-version matrix) stay emulation-only in v1 of this harness: see README.
const SCHEMA_TABLES = ['inbox', 'drafts', 'outbox', 'audit_log'];
const T0 = '2026-12-20T09:00:00.000Z';

// Wrap the real binding: count rows_read / rows_written from D1 meta; optional random delay widens race windows (D4).
export function meter(db, delayMs = 0) {
  const m = { read: 0, written: 0, batchErrors: 0 };
  const sleep = () => (delayMs ? new Promise((r) => setTimeout(r, Math.random() * delayMs)) : null);
  const add = (meta) => { if (meta) { m.read += meta.rows_read || 0; m.written += meta.rows_written || 0; } };
  const wrapStmt = (s) => ({
    raw: s,
    bind: (...p) => wrapStmt(s.bind(...p)),
    async first() { const r = await s.all(); add(r.meta); return r.results[0] || null; },
    async all() { const r = await s.all(); add(r.meta); return r; },
    async run() { const r = await s.run(); add(r.meta); return r; },
  });
  return {
    m,
    prepare: (sql) => wrapStmt(db.prepare(sql)),
    async batch(stmts) {
      await sleep();
      try { const out = await db.batch(stmts.map((x) => x.raw)); out.forEach((r) => add(r.meta)); return out; }
      catch (e) { m.batchErrors++; throw e; }
    },
  };
}

function ctxFor(env, db, stub) {
  return { env, db, now: () => Date.parse('2026-12-20T10:00:00Z'), waitUntil: (p) => stub.bg.push(p), tg: stub.tg };
}
function makeStub(db, env) {
  const calls = []; let n = 1000;
  const stub = {
    calls, bg: [],
    tg: async (method, payload) => {
      const id = ++n;
      calls.push({ method, payload });
      await db.prepare('INSERT INTO stub_calls (method, chat, text, msg) VALUES (?,?,?,?)').bind(method, String(payload.chat_id || ''), String(payload.text || '').slice(0, 200), id).run();
      return { ok: true, result: { message_id: id } };
    },
  };
  return stub;
}

async function wipe(db) {
  await db.batch([...SCHEMA_TABLES, 'stub_calls'].map((t) => db.prepare(`DELETE FROM ${t}`)).concat(
    db.prepare("INSERT OR REPLACE INTO settings (key, value) VALUES ('paused','0')")));
}
const draft = (db, id, status, version = 1) => db.prepare("INSERT INTO drafts (id, kind, body, target, status, version, created_at, publish_at, nonce) VALUES (?,'post',?,'channel',?,?,?,?,NULL)").bind(id, `NEW ${id}`, status, version, T0, T0);
const once = (db, id, v, status, result = null, sendingAt = T0, text = 'OLD') => db.prepare("INSERT INTO outbox (id, method, payload, class, status, attempts, draft_id, result, created_at, sending_at) VALUES (?,?,?,?,?,1,?,?,?,?)")
  .bind(`cron:${id}:${v}`, 'sendMessage', JSON.stringify({ chat_id: 'CHANNEL', text }), 'ONCE', status, id, result, T0, sendingAt);

// Each scenario: setup(db, id) and the expected invariants checked after the concurrent crons.
export const SCENARIOS = {
  D1: { setup: (db, id) => [draft(db, id, 'PUBLISHING'), once(db, id, 1, 'SENT', '777')], expect: { draft: 'PUBLISHED', audit: { published: 1 }, notices: 0, channel: 0 } },
  D2: { setup: (db, id) => [draft(db, id, 'PUBLISHING'), once(db, id, 1, 'SENDING')], expect: { draft: 'UNKNOWN', audit: { unknown: 1 }, notices: 1, channel: 0 } },
  D3: { setup: (db, id) => [draft(db, id, 'PUBLISHING')], expect: { draft: 'UNKNOWN', audit: { orphan_unknown: 1 }, notices: 1, channel: 0 } },
  D4: { delay: 200, setup: (db, id) => [draft(db, `${id}a`, 'PUBLISHING'), once(db, `${id}a`, 1, 'SENT', '777'), draft(db, `${id}b`, 'PUBLISHING'), once(db, `${id}b`, 1, 'SENDING'), draft(db, `${id}c`, 'PUBLISHING')],
    expect: { multi: true, auditTotal: 3, notices: 2, channel: 0 } },
  D5: { setup: (db, id) => [draft(db, id, 'APPROVED'), once(db, id, 1, 'UNKNOWN')], expect: { draft: 'UNKNOWN', audit: { collision_unknown: 1 }, notices: 1, channel: 0 } },
  D8: { setup: (db, id) => [draft(db, id, 'UNKNOWN'), once(db, id, 1, 'SENT', '4242')], expect: { draft: 'UNKNOWN', audit: { late_proof: 1 }, notices: 1, channel: 0 } },
};

export async function check(db, stub, exp, id) {
  const q = async (sql, ...p) => (await db.prepare(sql).bind(...p).all()).results;
  const res = { ok: true, why: [] };
  const fail = (w) => { res.ok = false; res.why.push(w); };
  const chain = await verifyLog(db);
  if (!chain.ok) fail('audit chain broken');
  const seqs = (await q('SELECT seq FROM audit_log ORDER BY seq')).map((r) => r.seq);
  if (seqs.some((s, i) => s !== i + 1)) fail('audit seq gap or repeat');
  const ch = (await q("SELECT COUNT(*) n FROM stub_calls WHERE chat='CHANNEL'"))[0].n; // stub_calls is in the database, so this also works across invocations
  if (ch !== exp.channel) fail(`channel calls ${ch} != ${exp.channel}`);
  const notices = (await q("SELECT COUNT(*) n FROM outbox WHERE class='SAFE_REPEAT'"))[0].n;
  if (notices !== exp.notices) fail(`owner notices ${notices} != ${exp.notices}`);
  if (exp.multi) {
    if (seqs.length !== exp.auditTotal) fail(`audit rows ${seqs.length} != ${exp.auditTotal}`);
  } else {
    const d = (await q('SELECT status FROM drafts WHERE id=?', id))[0];
    if (!d || d.status !== exp.draft) fail(`draft ${d && d.status} != ${exp.draft}`);
    for (const [a, n] of Object.entries(exp.audit)) {
      const c = (await q('SELECT COUNT(*) n FROM audit_log WHERE action=? AND draft_id=?', a, id))[0].n;
      if (c !== n) fail(`audit ${a} ${c} != ${n}`);
    }
  }
  return res;
}

export async function round(rawDb, env, scenario, n, roundNo) {
  const sc = SCENARIOS[scenario];
  const db = meter(rawDb, sc.delay || 0);
  const stub = makeStub(db, env);
  const c = ctxFor(env, db, stub);
  await wipe(db);
  const id = `r${roundNo}`;
  await db.batch(sc.setup(db, id));
  const settled = await Promise.allSettled(Array.from({ length: n }, () => cron(c)));
  await Promise.allSettled(stub.bg);
  const r = await check(db, stub, sc.expect, id);
  const crashed = settled.filter((s) => s.status === 'rejected').length;
  return { scenario, n, round: roundNo, ok: r.ok, why: r.why.join('; '), crashed, batchErrors: db.m.batchErrors, read: db.m.read, written: db.m.written };
}

// R5 isolation (fail closed): the harness wipes tables, so it runs only against a database that was explicitly created for
// it (marker row from harness_schema.sql), with HARNESS_ISOLATED="yes", and that holds no non-harness drafts.
export const MARKER = 'NOCT-DESK-TEST-DB';
export async function assertIsolated(env) {
  if (env.HARNESS_ISOLATED !== 'yes') return 'HARNESS_ISOLATED is not "yes"';
  try {
    const m = await env.DB.prepare('SELECT value FROM harness_marker').first();
    if (!m || m.value !== MARKER) return 'marker row missing';
    const foreign = await env.DB.prepare("SELECT COUNT(*) AS n FROM drafts WHERE id NOT LIKE 'r%'").first();
    if (foreign.n > 0) return `${foreign.n} drafts were not created by the harness`;
  } catch (e) { return `isolation check failed: ${e.message}`; }
  return null;
}

// R5 global budget. Each round RESERVES its worst case in `results` before it runs, so a round that throws still counts
// and is not retried for free. Dead-man switch: rounds run only while control.allow_until is in the future; the operator's
// account monitor (tools/d1_budget_monitor.py) extends it only while the ACCOUNT totals are below their limits.
export const RESERVE = { read: 2000, written: 120 };
export function budgetFor(env) {
  const scale = env.HARNESS_LOCAL === 'yes' ? Number(env.BUDGET_SCALE || 1) : 1; // only the local config may raise it
  return Object.fromEntries(Object.entries(BUDGET).map(([k, v]) => [k, v * scale]));
}

export async function runBatch(env, nowMs = Date.now()) {
  const refused = await assertIsolated(env);
  if (refused) return { ran: 0, stopped: refused };
  const db = env.DB;
  const allow = await db.prepare("SELECT value FROM control WHERE key='allow_until'").first();
  if (!allow || !(Date.parse(allow.value) > nowMs)) return { ran: 0, stopped: 'no current allow_until (dead-man switch)' };
  // One run at a time: two overlapping cron events would otherwise wipe each other's tables mid-round.
  const lock = await db.prepare("INSERT INTO control (key, value) VALUES ('lock', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value WHERE control.value < ?")
    .bind(new Date(nowMs + 5 * 60_000).toISOString(), new Date(nowMs).toISOString()).run();
  if (lock.meta.changes === 0) return { ran: 0, stopped: 'another run holds the lock' };
  try { return await rounds(env, db, nowMs); } finally {
    await db.prepare("DELETE FROM control WHERE key='lock'").run();
  }
}

async function rounds(env, db, nowMs) {
  const day = new Date(nowMs).toISOString().slice(0, 10);
  const limits = budgetFor(env);
  const flat = PLAN.flatMap(([s, n, k]) => Array.from({ length: k }, () => [s, n]));
  let ran = 0;
  while (ran < Number(env.ROUNDS_PER_RUN || 3)) {
    const used = await db.prepare('SELECT COALESCE(SUM(read),0) r, COALESCE(SUM(written),0) w FROM results WHERE day=?').bind(day).first();
    if (used.w + RESERVE.written > limits.writesPerDay || used.r + RESERVE.read > limits.readsPerDay) return { ran, stopped: 'daily budget' };
    const i = (await db.prepare('SELECT COALESCE(MAX(i)+1,0) n FROM results').first()).n;
    if (i >= flat.length) return { ran, stopped: 'plan complete' };
    const [s, n] = flat[i];
    // PRIMARY KEY on i: a second, overlapping invocation fails here, before it wipes or runs anything.
    await db.prepare('INSERT INTO results (i, day, scenario, n, ok, why, crashed, batch_errors, read, written) VALUES (?,?,?,?,0,?,0,0,?,?)')
      .bind(i, day, s, n, 'reserved: round did not finish', RESERVE.read, RESERVE.written).run();
    const r = await round(db, env, s, n, i);
    await db.prepare('UPDATE results SET ok=?, why=?, crashed=?, batch_errors=?, read=?, written=? WHERE i=?')
      .bind(r.ok ? 1 : 0, r.why, r.crashed, r.batchErrors, r.read, r.written + 2, i).run();
    ran++;
    if (!r.ok) return { ran, stopped: `round ${i} failed: ${r.why}` };
  }
  return { ran, stopped: null };
}

export default {
  // Owner-approved runs only. Each scheduled event continues the plan where the last one stopped (progress in D1).
  async scheduled(event, env, ctx) {
    ctx.waitUntil(runBatch(env).then((r) => console.log(JSON.stringify(r))));
  },
};
