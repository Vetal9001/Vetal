// Channel summary for the owner. Subscribers come from the Bot API; views only exist on the public page t.me/s/<name>;
// poll votes are read from a silent forward to the owner, which is deleted right away.
import { plainOf, pragueTime } from './compose.js';

const POSTS_SHOWN = 6;

export function parseViews(html, name) {
  const out = [];
  const marks = [...String(html).matchAll(new RegExp(`data-post="${name}/(\\d+)"`, 'gi'))];
  marks.forEach((m, i) => {
    const block = html.slice(m.index, marks[i + 1] ? marks[i + 1].index : html.length);
    const views = /tgme_widget_message_views">([^<]+)</.exec(block);
    if (!views) return; // service lines have no counter
    const text = /class="tgme_widget_message_(?:text|poll_question)[^>]*>([\s\S]*?)<\/div>/.exec(block);
    const first = text ? plainOf(text[1].replace(/<br\s*\/?>/g, '\n')).replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n))).trim().split('\n')[0] : '';
    out.push({ msg: Number(m[1]), views: views[1].trim(), title: first.slice(0, 40) || 'без текста' });
  });
  return out;
}

async function call(c, method, payload) {
  try {
    const r = await c.tg(method, payload);
    return r && r.ok ? r.result : null;
  } catch { return null; }
}

async function viewLines(c) {
  const chat = await call(c, 'getChat', { chat_id: c.env.CHANNEL_ID });
  if (!chat || !chat.username || !c.fetchText) return ['Просмотры: нет данных'];
  let posts = [];
  try { posts = parseViews(await c.fetchText(`https://t.me/s/${chat.username}`), chat.username); } catch { /* shown as no data */ }
  if (!posts.length) return ['Просмотры: нет данных'];
  return ['Просмотры последних постов:', ...posts.slice(-POSTS_SHOWN).reverse().map((p) => `• ${p.views} — ${p.title}`)];
}

async function pollLines(c) {
  const row = await c.db.prepare("SELECT published_msg FROM drafts WHERE kind='poll' AND status='PUBLISHED' AND published_msg IS NOT NULL ORDER BY published_msg DESC LIMIT 1").first();
  if (!row) return [];
  const chat_id = Number(c.env.OWNER_USER_ID);
  const copy = await call(c, 'forwardMessage', { chat_id, from_chat_id: c.env.CHANNEL_ID, message_id: row.published_msg, disable_notification: true });
  if (!copy || !copy.poll) return ['', 'Опрос: нет данных'];
  await call(c, 'deleteMessage', { chat_id, message_id: copy.message_id });
  const { question, options, total_voter_count: total } = copy.poll;
  return ['', `Опрос «${question}», голосов: ${total}`,
    ...options.map((o) => `• ${total ? Math.round((100 * o.voter_count) / total) : 0}% — ${o.text}`)];
}

export async function summaryText(c, subscribers) {
  const q = await c.db.prepare("SELECT COUNT(*) AS n, MIN(publish_at) AS next FROM drafts WHERE status='APPROVED'").first();
  return [
    '📊 Сводка по каналу',
    '',
    `Подписчики: ${subscribers}`,
    '',
    ...(await viewLines(c)),
    ...(await pollLines(c)),
    '',
    q.n ? `В очереди: ${q.n}, ближайший ${pragueTime(q.next)}` : 'Очередь пуста.',
  ].join('\n');
}
