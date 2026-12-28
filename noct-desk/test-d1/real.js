// HTTP-driven harness for a SEPARATE test Worker + TEST database (owner approval 23.12). Every request is its own Worker
// invocation, so concurrent crons are concurrent invocations with their own D1 budget. No Telegram: tg is a stub.
// Refuses without HARNESS_KEY and without the harness marker. Never bind the production database.
import { cron, handleWebhook, verifyLog } from '../src/desk.js';
import { withD1Budget } from '../src/d1_budget.js';
import { SCENARIOS, check, meter, assertIsolated } from './worker.js';

const NOW = Date.parse('2026-12-20T10:00:00Z');
const WIPE = ['inbox', 'drafts', 'outbox', 'audit_log', 'stub_calls'];

function ctx(env, db, budget, bg) {
  let n = 1000 + Math.floor(Math.random() * 1e6);
  return {
    env, db, d1Budget: budget, now: () => NOW, waitUntil: (fn) => bg.push(typeof fn === 'function' ? fn() : fn),
    tg: async (method, payload) => {
      const id = ++n;
      // The stub's own write uses the raw binding so it does not distort the counted calls.
      await env.DB.prepare('INSERT INTO stub_calls (method, chat, text, msg) VALUES (?,?,?,?)').bind(method, String(payload.chat_id || ''), String(payload.text || '').slice(0, 200), id).run();
      return { ok: true, result: { message_id: id } };
    },
  };
}

async function measured(env, limit, delay, work) {
  const m = meter(env.DB, delay);
  const { db, count } = withD1Budget(m, { limit });
  const bg = [];
  let error = null, value = null;
  try { value = await work(ctx(env, db, count, bg)); await Promise.all(bg); } catch (e) { error = String(e && e.message); }
  return { calls: count.total, single: count.single, batch: count.batch, refused: count.refused, read: m.m.read, written: m.m.written, batchErrors: m.m.batchErrors, error, value };
}

export default {
  async fetch(request, env) {
    if (!env.HARNESS_KEY || request.headers.get('x-harness-key') !== env.HARNESS_KEY) return new Response('no', { status: 404 });
    const url = new URL(request.url);
    // /state only reads counts; every endpoint that writes needs a database that holds harness data only.
    const refused = url.pathname === '/state' ? null : await assertIsolated(env);
    if (refused) return Response.json({ refused }, { status: 409 });
    const a = request.method === 'POST' ? await request.json() : {};
    const db = env.DB;
    switch (url.pathname) {
      case '/wipe':
        await db.batch(WIPE.map((t) => db.prepare(`DELETE FROM ${t}`)).concat(db.prepare("INSERT OR REPLACE INTO settings (key, value) VALUES ('paused','0')")));
        return Response.json({ ok: true });
      case '/setup':
        await db.batch(SCENARIOS[a.scenario].setup(db, a.id));
        return Response.json({ ok: true });
      case '/cron':
        return Response.json(await measured(env, a.limit || 45, a.delay || 0, async (c) => cron(c)));
      case '/check': {
        const stub = null;
        return Response.json(await check(db, stub, SCENARIOS[a.scenario].expect, a.id));
      }
      case '/webhook': {
        const req = new Request('https://x/telegram', { method: 'POST', headers: { 'X-Telegram-Bot-Api-Secret-Token': env.WEBHOOK_SECRET }, body: JSON.stringify(a.update) });
        return Response.json(await measured(env, 45, 0, async (c) => (await handleWebhook(req, c)).status));
      }
      case '/batchfail': {
        // Second statement breaks the primary key: nothing of the batch may remain.
        const ins = () => db.prepare("INSERT INTO settings (key, value) VALUES ('atomic_probe','1')");
        let error = null;
        try { await db.batch([ins(), ins()]); } catch (e) { error = String(e.message); }
        const left = (await db.prepare("SELECT COUNT(*) n FROM settings WHERE key='atomic_probe'").first()).n;
        return Response.json({ error, left });
      }
      case '/limit': { // raw D1 calls in one invocation: where does the platform itself refuse?
        let done = 0, error = null;
        try { for (; done < a.n; done++) await db.prepare('SELECT 1').first(); } catch (e) { error = String(e.message); }
        return Response.json({ asked: a.n, done, error });
      }
      case '/state': {
        const q = async (sql) => (await db.prepare(sql).all()).results;
        return Response.json({
          drafts: await q('SELECT status, COUNT(*) n FROM drafts GROUP BY status'),
          outbox: await q('SELECT class, status, COUNT(*) n FROM outbox GROUP BY class, status'),
          stub: await q('SELECT chat, COUNT(*) n FROM stub_calls GROUP BY chat'),
          inbox: await q('SELECT status, COUNT(*) n FROM inbox GROUP BY status'),
          chain: (await verifyLog(db)).ok,
        });
      }
      default:
        return new Response('not found', { status: 404 });
    }
  },
};
