// Turning what the owner sends into a channel post, and Prague clock times for scheduling.

export const MAX_TEXT = 3500; // text post, below Telegram's 4096
export const MAX_CAPTION = 1024; // Telegram caption limit, counted on the visible text

export const escapeHtml = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
export const plainOf = (html) => html.replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');

const TAGS = {
  bold: ['<b>', '</b>'], italic: ['<i>', '</i>'], underline: ['<u>', '</u>'], strikethrough: ['<s>', '</s>'],
  spoiler: ['<tg-spoiler>', '</tg-spoiler>'], code: ['<code>', '</code>'], pre: ['<pre>', '</pre>'],
  blockquote: ['<blockquote>', '</blockquote>'], expandable_blockquote: ['<blockquote expandable>', '</blockquote>'],
};

// Telegram entity offsets are UTF-16 units, the same units as JavaScript string indexes.
export function toHtml(text, entities = []) {
  const list = [];
  for (const e of entities) {
    let tag = TAGS[e.type];
    if (e.type === 'text_link' && /^(https?|tg):\/\//i.test(e.url || '')) tag = [`<a href="${escapeHtml(e.url).replace(/"/g, '&quot;')}">`, '</a>'];
    if (tag && e.length > 0 && e.offset >= 0 && e.offset + e.length <= text.length) list.push({ from: e.offset, to: e.offset + e.length, tag });
  }
  list.sort((a, b) => a.from - b.from || b.to - a.to);
  const cuts = [...new Set([0, text.length, ...list.flatMap((e) => [e.from, e.to])])].sort((a, b) => a - b);
  let out = '';
  const open = [];
  for (let i = 0; i < cuts.length; i++) {
    const at = cuts[i];
    // Close what ends here. A tag above it in the stack is closed too and reopened, so the HTML stays nested.
    const first = open.findIndex((e) => e.to <= at);
    if (first >= 0) {
      const above = open.splice(first);
      for (const e of [...above].reverse()) out += e.tag[1];
      for (const e of above) if (e.to > at) { out += e.tag[0]; open.push(e); }
    }
    for (const e of list) if (e.from === at) { out += e.tag[0]; open.push(e); }
    if (at < text.length) out += escapeHtml(text.slice(at, cuts[i + 1]));
  }
  return out;
}

// Same as String.trim() on the text, keeping the entities aligned with it.
export function trimWithEntities(text, entities = []) {
  const start = text.length - text.trimStart().length;
  const out = text.trim();
  const moved = entities.map((e) => {
    const from = Math.max(0, e.offset - start);
    const to = Math.min(out.length, e.offset + e.length - start);
    return { ...e, offset: from, length: to - from };
  });
  return { text: out, entities: moved };
}

// Draft kinds: 'post' plain text (old rows), 'html' formatted text, 'photo:<asset>' a picture shipped with the Worker,
// 'tgphoto:<file_id>' a picture the owner sent to the bot (Telegram keeps the file, so no deploy is needed),
// 'poll' escaped lines: the question, then the options. Channel polls are always anonymous.
// 'video:<asset>' a stored clip (media table, /media/db-*.mp4), 'tgvideo:<file_id>' a video the owner sent to the bot.
export function publication(env, kind, body) {
  const chat_id = env.CHANNEL_ID;
  const caption = body ? { caption: body, parse_mode: 'HTML' } : {};
  if (kind.startsWith('photo:')) return { method: 'sendPhoto', payload: { chat_id, photo: `${new URL(env.WEBHOOK_URL).origin}/media/${kind.slice(6)}`, ...caption } };
  if (kind.startsWith('tgphoto:')) return { method: 'sendPhoto', payload: { chat_id, photo: kind.slice(8), ...caption } };
  if (kind.startsWith('video:')) return { method: 'sendVideo', payload: { chat_id, video: `${new URL(env.WEBHOOK_URL).origin}/media/${kind.slice(6)}`, supports_streaming: true, ...caption } };
  if (kind.startsWith('tgvideo:')) return { method: 'sendVideo', payload: { chat_id, video: kind.slice(8), supports_streaming: true, ...caption } };
  if (kind === 'poll') {
    const [question, ...options] = plainOf(body).split('\n');
    return { method: 'sendPoll', payload: { chat_id, question, options: options.map((text) => ({ text })), is_anonymous: true } };
  }
  return { method: 'sendMessage', payload: { chat_id, text: body, ...(kind === 'html' ? { parse_mode: 'HTML' } : {}) } };
}

const PRAGUE = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Prague', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
function parts(ms) {
  return Object.fromEntries(PRAGUE.formatToParts(new Date(ms)).map((p) => [p.type, p.value]));
}

// UTC milliseconds of hour:00 Prague, `days` after the Prague date of `now`.
export function pragueAt(now, days, hour) {
  const p = parts(now);
  const wall = Date.UTC(Number(p.year), Number(p.month) - 1, Number(p.day) + days, hour);
  const q = parts(wall);
  const offset = Date.UTC(Number(q.year), Number(q.month) - 1, Number(q.day), Number(q.hour), Number(q.minute)) - wall;
  return wall - offset;
}

export function pragueTime(iso) {
  const p = parts(Date.parse(iso));
  return `${p.day}.${p.month} ${p.hour}:${p.minute}`;
}
