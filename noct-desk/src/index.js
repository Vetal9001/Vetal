// NOCT Desk — Cloudflare Worker entry. Bindings: DB (D1). Secrets: BOT_TOKEN, WEBHOOK_SECRET, HMAC_KEY.
// Setup-only secret: SETUP_KEY. Vars: OWNER_USER_ID, CHANNEL_ID, PUBLISH_ENABLED ("true"/"false"), BOT_ENABLED, SETUP_MODE,
// WEBHOOK_URL (setup only: the cron registers the webhook itself while SETUP_MODE=true).
import { handleWebhook, cron, safeEqual, ALLOWED_UPDATES } from './desk.js';
import { MEDIA } from './media.js';
import { tgClient, mediaBytes } from './tg.js';
import { withD1Budget } from './d1_budget.js';

export { requestBody } from './tg.js';

async function fetchText(url) {
  const r = await fetch(url, { signal: AbortSignal.timeout(8000) });
  return r.ok ? r.text() : '';
}

function ctxFor(env, ctx) {
  const budget = withD1Budget(env.DB);
  return { env, db: budget.db, d1Budget: budget.count, tg: tgClient(env), now: () => Date.now(), waitUntil: (fn) => ctx.waitUntil(fn()), fetchText };
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === '/telegram') return handleWebhook(request, ctxFor(env, ctx));
    // One-time webhook registration, only while SETUP_MODE=true and with SETUP_KEY (a separate secret, deleted after setup).
    if (url.pathname === '/setup' && env.SETUP_MODE === 'true') {
      if (!(await safeEqual(url.searchParams.get('key') || '', env.SETUP_KEY))) return new Response('unauthorized', { status: 401 });
      const res = await tgClient(env)('setWebhook', {
        url: `${url.origin}/telegram`,
        secret_token: env.WEBHOOK_SECRET,
        allowed_updates: ALLOWED_UPDATES,
        max_connections: 5,
        drop_pending_updates: true,
      });
      return new Response(JSON.stringify({ ok: res.ok, description: res.description }), { headers: { 'content-type': 'application/json' } });
    }
    // Cover images of posts, by exact asset name. Telegram fetches them when a photo draft is published.
    if (url.pathname.startsWith('/media/')) {
      const name = url.pathname.slice(7);
      if (Object.hasOwn(MEDIA, name)) {
        return new Response(mediaBytes(name), { headers: { 'content-type': 'image/jpeg' } });
      }
      const stored = /^db-[A-Za-z0-9_-]{8,}\.(jpg|mp4)$/.exec(name);
      if (stored) {
        const row = await env.DB.prepare('SELECT data FROM media WHERE name=?').bind(name).first();
        // fetch() of a data: URL decodes natively: a clip of 1 MB must not spend the Worker's CPU time in a JS loop.
        if (row) {
          const type = stored[1] === 'mp4' ? 'video/mp4' : 'image/jpeg';
          return new Response(await (await fetch(`data:${type};base64,${row.data}`)).arrayBuffer(), { headers: { 'content-type': type } });
        }
      }
    }
    return new Response('not found', { status: 404 });
  },
  async scheduled(event, env, ctx) {
    if (env.BOT_ENABLED === 'false') return;
    ctx.waitUntil(cron(ctxFor(env, ctx)));
  },
};
