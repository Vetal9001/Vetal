// Automatic preparation. Nothing here publishes: every post still needs the owner's tap.
import { escapeHtml } from './compose.js';

export const FEED_URL = (channel) => `https://www.youtube.com/feeds/videos.xml?channel_id=${channel}`;

const decode = (s) => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');

export function parseFeed(xml) {
  return [...xml.matchAll(/<entry>([\s\S]*?)<\/entry>/g)].map(([, e]) => ({
    id: (/<yt:videoId>([A-Za-z0-9_-]{11})<\/yt:videoId>/.exec(e) || [])[1],
    title: decode((/<title>([\s\S]*?)<\/title>/.exec(e) || [])[1] || '').replace(/#\S+/g, '').replace(/\s+/g, ' ').trim(),
  })).filter((v) => v.id);
}

// Looks for a new video twice an hour and turns it into a planned draft. The first run only remembers what is there.
export async function videoWatch(c) {
  const { db, env } = c;
  const now = c.now();
  if (!env.YOUTUBE_CHANNEL_ID || !c.fetchText || new Date(now).getUTCMinutes() % 30 !== 7) return 'skip';
  const videos = parseFeed(await c.fetchText(FEED_URL(env.YOUTUBE_CHANNEL_ID)));
  if (!videos.length) return 'no-data';
  const row = await db.prepare("SELECT value FROM settings WHERE key='yt_seen'").first();
  const seen = row ? JSON.parse(row.value) : null;
  const fresh = seen ? videos.filter((v) => !seen.includes(v.id)) : [];
  const next = fresh[fresh.length - 1]; // oldest first, one per run
  const known = seen ? [...seen, ...(next ? [next.id] : [])] : videos.map((v) => v.id);
  const save = db.prepare("INSERT INTO settings (key, value) VALUES ('yt_seen', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value").bind(JSON.stringify(known.slice(-60)));
  if (!next) { if (!seen) await save.run(); return seen ? 'same' : 'first'; }
  const body = `▶️ <b>New on YouTube:</b> ${escapeHtml(next.title || 'a new case')}\nhttps://www.youtube.com/shorts/${next.id}`;
  const ts = new Date(now).toISOString();
  await db.batch([
    db.prepare("INSERT OR IGNORE INTO drafts (id, kind, body, target, status, version, created_at) VALUES (?,?,?,?,?,1,?)")
      .bind(`yt${next.id.replace(/[^A-Za-z0-9]/g, '')}${next.id.length}`, 'html', body, 'channel', 'PLANNED', ts),
    save,
  ]);
  return 'planned';
}
