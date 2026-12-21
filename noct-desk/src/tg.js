// Telegram Bot API client. Every call is bounded: after TG_TIMEOUT_MS the request is aborted and the publication row stays
// SENDING (-> UNKNOWN after 10 min). So the sender never processes an answer that arrives minutes later (FM-SYS-001 F-R4-02).
// It does NOT prove that Telegram did not post: the Bot API has no idempotency key.
export const TG_TIMEOUT_MS = 8000;

export function tgClient(env, fetchFn = fetch, timeoutMs = TG_TIMEOUT_MS) {
  return async (method, payload) => {
    const r = await fetchFn(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(timeoutMs),
    });
    return r.json();
  };
}
