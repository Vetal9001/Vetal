// NOCT Desk — Cloudflare Worker entry. Bindings: DB (D1). Secrets: BOT_TOKEN, WEBHOOK_SECRET, HMAC_KEY.
// Setup-only secret: SETUP_KEY. Vars: OWNER_USER_ID, CHANNEL_ID, PUBLISH_ENABLED ("true"/"false"), BOT_ENABLED, SETUP_MODE,
// WEBHOOK_URL (setup only: the cron registers the webhook itself while SETUP_MODE=true).
import { handleWebhook, cron, safeEqual, ALLOWED_UPDATES } from './desk.js';
import { MEDIA } from './media.js';

function mediaBytes(name) {
  const bin = atob(MEDIA[name]);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

// setChatPhoto accepts only an uploaded file, so 'asset:<name>' is sent as multipart/form-data (Bot API, InputFile).
export function requestBody(payload) {
  if (typeof payload.photo !== 'string' || !payload.photo.startsWith('asset:')) {
    return { headers: { 'content-type': 'application/json' }, body: JSON.stringify(payload) };
  }
  const name = payload.photo.slice(6);
  if (!Object.hasOwn(MEDIA, name)) throw new Error(`no asset ${name}`);
  const form = new FormData();
  for (const [k, v] of Object.entries(payload)) if (k !== 'photo') form.set(k, String(v));
  form.set('photo', new Blob([mediaBytes(name)], { type: 'image/jpeg' }), name);
  return { body: form };
}

function tgClient(env) {
  return async (method, payload) => {
    const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
      method: 'POST',
      ...requestBody(payload),
      signal: AbortSignal.timeout(8000),
    });
    return r.json();
  };
}

function ctxFor(env, ctx) {
  return { env, db: env.DB, tg: tgClient(env), now: () => Date.now(), waitUntil: (fn) => ctx.waitUntil(fn()) };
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
    }
    return new Response('not found', { status: 404 });
  },
  async scheduled(event, env, ctx) {
    if (env.BOT_ENABLED === 'false') return;
    ctx.waitUntil(cron(ctxFor(env, ctx)));
  },
};
