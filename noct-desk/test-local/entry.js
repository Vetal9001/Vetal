// LOCAL integration entry (wrangler dev, workerd + local D1). Never deployed. Wraps the REAL src/index.js; only
// api.telegram.org is replaced by a stub that records every call in the local database.
import desk from '../src/index.js';
import { runBatch } from '../test-d1/worker.js';

let DB = null;
const realFetch = globalThis.fetch;
globalThis.fetch = async (url, init) => {
  const u = String(url);
  if (!u.startsWith('https://api.telegram.org/')) return realFetch(url, init);
  const method = u.split('/').pop();
  const p = JSON.parse(init.body);
  const mode = (await DB.prepare('SELECT value FROM stub_mode').first())?.value || 'ok';
  const chat = String(p.chat_id ?? '');
  const r = await DB.prepare('INSERT INTO stub_calls (method, chat, text, msg) VALUES (?,?,?,0)')
    .bind(method, chat, JSON.stringify(p)).run();
  if (mode === 'hang' && chat.startsWith('-')) {
    return new Promise((_, reject) => init.signal.addEventListener('abort', () => reject(init.signal.reason)));
  }
  return Response.json({ ok: true, result: { message_id: 1000 + r.meta.last_row_id } });
};

export default {
  async fetch(request, env, ctx) {
    DB = env.DB;
    const path = new URL(request.url).pathname;
    if (path === '/__cron') {
      const pending = [];
      await desk.scheduled({}, env, { waitUntil: (p) => pending.push(p) });
      await Promise.all(pending);
      return Response.json({ ok: true });
    }
    if (path === '/__harness') return Response.json(await runBatch(env));
    return desk.fetch(request, env, ctx);
  },
};
