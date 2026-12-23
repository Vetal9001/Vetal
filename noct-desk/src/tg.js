// Telegram Bot API client. Every call is bounded: after TG_TIMEOUT_MS the request is aborted and the publication row stays
// SENDING (-> UNKNOWN after 10 min). So the sender never processes an answer that arrives minutes later (FM-SYS-001 F-R4-02).
// It does NOT prove that Telegram did not post: the Bot API has no idempotency key.
export const TG_TIMEOUT_MS = 8000;

import { MEDIA } from './media.js';

export function mediaBytes(name) {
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


export function tgClient(env, fetchFn = fetch, timeoutMs = TG_TIMEOUT_MS) {
  return async (method, payload) => {
    const r = await fetchFn(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
      method: 'POST',
      ...requestBody(payload),
      signal: AbortSignal.timeout(timeoutMs),
    });
    return r.json();
  };
}
