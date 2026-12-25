// NOCT Desk core logic — FM-TG-SECURITY-001 v1.2
// Design: inbox (idempotent intake) -> processing (atomic D1 batch with marker) -> outbox (SAFE_REPEAT / ONCE).
// Every failure must end in an omission the owner can see, never in a duplicate or unapproved publication.

import { videoWatch } from './auto.js';
import { MAX_TEXT, MAX_CAPTION, publication, toHtml, escapeHtml as escapeText, trimWithEntities, pragueAt, pragueTime, plainOf } from './compose.js';
import { channelPlan, seasonTick, watchChannel, weeklySummary, signSeason, currentTheme } from './channel.js';
import { RUBRICS, RUBRIC_HELP, rubricPost, pollDraft } from './rubrics.js';

export const SAFE = 'SAFE_REPEAT';
export const ONCE = 'ONCE';
const MAX_ATTEMPTS = 5;
const LEASE_MS = 60_000;
const DRAFT_TTL_MS = 72 * 3600_000;
const UNKNOWN_AFTER_MS = 10 * 60_000;
const INBOX_KEEP_MS = 3 * 24 * 3600_000;
const DAILY_PUBLISH_LIMIT = 10;
export const SLOT_HOUR = 18; // Prague time of the "today" and "tomorrow" buttons
export const ALLOWED_UPDATES = ['message', 'callback_query', 'channel_post'];

// Keep each Worker invocation below the D1 Free limit (50); the hard wrapper enforces a 45-call ceiling.
const MAX_INBOX_SWEEP_PER_INVOCATION = 1;
const MAX_PUBLISH_PER_INVOCATION = 2;
const MAX_OUTBOX_PER_INVOCATION = 8;
// Calls that must be left before a new piece of work starts. A send needs claim + last audit row + batch + fallback: if
// the budget ran out after Telegram accepted a post, the proof could not be stored.
const D1_RESERVE = 8;
const room = (c) => !c.d1Budget || c.d1Budget.remaining >= D1_RESERVE;

// ---------- small helpers ----------
const enc = new TextEncoder();
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
export async function sha256(s) { return hex(await crypto.subtle.digest('SHA-256', enc.encode(s))); }
export async function hmac(key, s) {
  const k = await crypto.subtle.importKey('raw', enc.encode(key), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return hex(await crypto.subtle.sign('HMAC', k, enc.encode(s)));
}
// Constant-time comparison: compare SHA-256 digests of both values byte by byte without early exit.
export async function safeEqual(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || b.length === 0) return false;
  const [x, y] = await Promise.all([sha256(a), sha256(b)]);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x.charCodeAt(i) ^ y.charCodeAt(i);
  return diff === 0;
}
const iso = (ms) => new Date(ms).toISOString();

function owner(env) { return Number(env.OWNER_USER_ID); }
export async function nonceFor(env, uid, step) { return (await hmac(env.HMAC_KEY, `nonce:${uid}:${step}`)).slice(0, 12); }

// ---------- audit log (hash chain, explicit seq) ----------
export async function lastAudit(db) {
  return (await db.prepare('SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1').first()) || { seq: 0, hash: 'GENESIS' };
}
export async function auditRow(prev, seq, ts, actor, action, draftId, detail) {
  const d = detail ? JSON.stringify(detail) : '';
  const hash = await sha256([prev, seq, ts, actor, action, draftId || '', d].join('|'));
  return { seq, ts, actor, action, draftId: draftId || null, detail: d || null, prev, hash };
}
// Conditional audit insert: inserted only if `cond` SQL (with params) is true at that point in the batch.
export function auditStmt(db, r, cond = null, condParams = []) {
  const base = 'INSERT INTO audit_log (seq, ts, actor, action, draft_id, detail, prev_hash, hash) ';
  const vals = [r.seq, r.ts, r.actor, r.action, r.draftId, r.detail, r.prev, r.hash];
  if (!cond) return db.prepare(base + 'VALUES (?,?,?,?,?,?,?,?)').bind(...vals);
  return db.prepare(base + 'SELECT ?,?,?,?,?,?,?,? WHERE ' + cond).bind(...vals, ...condParams);
}
export function outboxStmt(db, id, method, payload, cls, now, draftId = null, cond = null, condParams = []) {
  const base = 'INSERT OR IGNORE INTO outbox (id, method, payload, class, status, attempts, draft_id, created_at) ';
  const vals = [id, method, JSON.stringify(payload), cls, 'PENDING', 0, draftId, iso(now)];
  if (!cond) return db.prepare(base + 'VALUES (?,?,?,?,?,?,?,?)').bind(...vals);
  return db.prepare(base + 'SELECT ?,?,?,?,?,?,?,? WHERE ' + cond).bind(...vals, ...condParams);
}
export const toOwner = (env, text, extra = {}) => ({ chat_id: owner(env), text, ...extra });


// Where a post will go, shown on every preview/confirm (FM-SYS-001 NDX-06). CHANNEL_LABEL is an optional plain var.
const target = (env) => `${env.CHANNEL_LABEL ? env.CHANNEL_LABEL + ' ' : ''}(id ${env.CHANNEL_ID})`;

function whoamiText(d) {
  const lines = [`Your Telegram user id: ${d.user_id}`];
  if (d.fwd_chat_id !== undefined) lines.push(`Forwarded from chat id: ${d.fwd_chat_id} (${d.fwd_type || 'unknown type'})`);
  else if (d.fwd_hidden) lines.push(`Forwarded message has no chat id (origin: ${d.fwd_hidden}). Forward a post from the channel itself.`);
  return lines.join('\n');
}

// Setup-only: make sure the webhook points at WEBHOOK_URL (used when /setup cannot be called from outside).
export async function ensureWebhook(c) {
  const { env, db } = c;
  if (env.SETUP_MODE !== 'true' || !env.WEBHOOK_URL || !c.tg || !env.BOT_TOKEN) return 'skip';
  const info = await c.tg('getWebhookInfo', {});
  const sameUrl = !!(info && info.ok && info.result && info.result.url === env.WEBHOOK_URL);
  const listed = sameUrl && info.result.allowed_updates;
  if (sameUrl && (!listed || ALLOWED_UPDATES.every((u) => listed.includes(u)))) return 'ok';
  const res = await c.tg('setWebhook', {
    url: env.WEBHOOK_URL,
    secret_token: env.WEBHOOK_SECRET,
    allowed_updates: ALLOWED_UPDATES,
    max_connections: 5,
    drop_pending_updates: !sameUrl,
  });
  const v = JSON.stringify({ ok: !!(res && res.ok), description: (res && res.description) || null, at: iso(c.now()) });
  await db.prepare("INSERT INTO settings (key, value) VALUES ('webhook_setup', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value").bind(v).run();
  return res && res.ok ? 'set' : 'failed';
}

// ---------- W: webhook intake ----------
export async function extract(upd, env) {
  const own = owner(env);
  const m = upd.message;
  if (m && m.chat && m.chat.type === 'private') {
    if (env.SETUP_MODE === 'true') {
      // Setup-only id lookup: /whoami gives the sender's user id; a message forwarded from a channel gives that channel's id.
      const fo = m.forward_origin;
      const fwd = (fo && fo.type === 'channel' && fo.chat) ? fo.chat : (m.forward_from_chat || null);
      if ((m.text || '').trim() === '/whoami' || fwd || fo) {
        const data = { chat_id: m.chat.id, user_id: m.from && m.from.id };
        if (fwd) { data.fwd_chat_id = fwd.id; data.fwd_type = fwd.type || null; }
        else if (fo) data.fwd_hidden = fo.type || 'unknown';
        return { kind: 'whoami', data };
      }
    }
    if (m.from && m.from.id === own && m.chat.id === own) {
      const data = { text: typeof m.text === 'string' ? m.text : null };
      if (Array.isArray(m.entities)) data.entities = m.entities;
      if (Array.isArray(m.photo) && m.photo.length) {
        data.photo = m.photo[m.photo.length - 1].file_id; // Telegram lists sizes from small to large
        data.text = typeof m.caption === 'string' ? m.caption : '';
        if (Array.isArray(m.caption_entities)) data.entities = m.caption_entities;
        if (m.media_group_id) data.album = true;
      }
      if (m.video) {
        data.video = m.video.file_id;
        data.text = typeof m.caption === 'string' ? m.caption : '';
        if (Array.isArray(m.caption_entities)) data.entities = m.caption_entities;
        if (m.media_group_id) data.album = true;
      }
      // A Telegram poll made in the chat with the bot is the same as typing /poll.
      if (m.poll) {
        const right = m.poll.correct_option_id; // present for a quiz
        data.text = ['/poll', m.poll.question, ...m.poll.options.map((o, i) => (i === right ? '*' : '') + o.text),
          ...(m.poll.explanation && Number.isInteger(right) ? [`= ${m.poll.explanation.replace(/\n/g, ' ')}`] : [])].join('\n');
      }
      return { kind: 'owner_msg', data };
    }
    return { kind: 'stranger', data: { h: (await hmac(env.HMAC_KEY, `user:${m.from && m.from.id}`)).slice(0, 16) } };
  }
  const cq = upd.callback_query;
  if (cq) {
    if (cq.from && cq.from.id === own && cq.message && cq.message.chat && cq.message.chat.id === own) {
      return { kind: 'callback', data: { cq_id: cq.id, mid: cq.message.message_id, data: typeof cq.data === 'string' ? cq.data : '' } };
    }
    return { kind: 'stranger', data: { h: (await hmac(env.HMAC_KEY, `user:${cq.from && cq.from.id}`)).slice(0, 16), cq_id: cq.id } };
  }
  const p = upd.channel_post;
  if (p && p.chat && String(p.chat.id) === String(env.CHANNEL_ID) && (p.new_chat_title || p.new_chat_photo || p.pinned_message)) {
    return { kind: 'service', data: { msg: p.message_id } };
  }
  return { kind: 'other', data: null }; // group/channel traffic: nothing stored
}

export async function handleWebhook(request, c) {
  const { env, db } = c;
  if (request.method !== 'POST') return new Response('method not allowed', { status: 405 });
  if (env.BOT_ENABLED === 'false') return new Response('ok');
  const got = request.headers.get('X-Telegram-Bot-Api-Secret-Token') || '';
  if (!(await safeEqual(got, env.WEBHOOK_SECRET))) return new Response('unauthorized', { status: 401 });
  const text = await request.text();
  if (text.length > 1_000_000) return new Response('too large', { status: 400 });
  let upd;
  try { upd = JSON.parse(text); } catch { return new Response('bad json', { status: 400 }); }
  if (!upd || !Number.isSafeInteger(upd.update_id)) return new Response('bad update', { status: 400 });
  const { kind, data } = await extract(upd, env);
  const now = c.now();
  try {
    await db.prepare('INSERT OR IGNORE INTO inbox (update_id, kind, data, status, attempts, received_at, outcome) VALUES (?,?,?,?,0,?,?)')
      .bind(upd.update_id, kind, data ? JSON.stringify(data) : null, kind === 'other' ? 'DONE' : 'NEW', iso(now), kind === 'other' ? 'noop' : null)
      .run();
  } catch (e) {
    return new Response('retry later', { status: 500 }); // nothing stored; Telegram retries
  }
  if (kind !== 'other') c.waitUntil(() => processUpdate(upd.update_id, c).then(() => drainOutbox(c, MAX_OUTBOX_PER_INVOCATION)).catch(() => {}));
  return new Response('ok');
}

// ---------- P: processing ----------
export async function processUpdate(uid, c) {
  const { db, env } = c;
  const now = c.now();
  const claim = await db.prepare(
    "UPDATE inbox SET status='PROCESSING', lease_until=?, attempts=attempts+1 WHERE update_id=? AND (status IN ('NEW','RETRY') OR (status='PROCESSING' AND lease_until < ?))"
  ).bind(iso(now + LEASE_MS), uid, iso(now)).run();
  if (!claim.meta || claim.meta.changes === 0) return 'not-claimed';
  const row = await db.prepare('SELECT * FROM inbox WHERE update_id=?').bind(uid).first();
  const data = row.data ? JSON.parse(row.data) : {};
  try {
    if (row.attempts > MAX_ATTEMPTS) {
      await db.batch([
        outboxStmt(db, `${uid}:dead`, 'sendMessage', toOwner(env, `Не получилось обработать сообщение (${uid}). Повторите действие.`), SAFE, now),
        db.prepare("UPDATE inbox SET status='DEAD', outcome='dead' WHERE update_id=?").bind(uid),
      ]);
      return 'dead';
    }
    const stmts = await planFor(row.kind, data, uid, c, now);
    await db.batch(stmts);
    return 'done';
  } catch (e) {
    try { await db.prepare("UPDATE inbox SET status='RETRY' WHERE update_id=? AND status='PROCESSING'").bind(uid).run(); } catch {}
    return 'retry';
  }
}

export const doneStmt = (db, uid, outcomeSql, params = []) =>
  db.prepare(`UPDATE inbox SET status='DONE', outcome=${outcomeSql} WHERE update_id=?`).bind(...params, uid);

async function planFor(kind, data, uid, c, now) {
  const { db, env } = c;
  const prev = await lastAudit(db);
  const seq = prev.seq + 1;
  const ts = iso(now);

  const channel = await channelPlan(kind, data, uid, c, now);
  if (channel) return channel;

  if (kind === 'whoami') {
    return [
      outboxStmt(db, `${uid}:whoami`, 'sendMessage', { chat_id: data.chat_id, text: whoamiText(data) }, SAFE, now),
      auditStmt(db, await auditRow(prev.hash, seq, ts, 'system', 'whoami', null, null)),
      doneStmt(db, uid, "'applied'"),
    ];
  }

  if (kind === 'stranger') {
    const st = [
      auditStmt(db, await auditRow(prev.hash, seq, ts, 'system', 'reject_stranger', null, { h: data.h })),
      doneStmt(db, uid, "'rejected'"),
    ];
    if (data.cq_id) st.unshift(outboxStmt(db, `${uid}:ack`, 'answerCallbackQuery', { callback_query_id: data.cq_id }, SAFE, now));
    return st;
  }

  if (kind === 'owner_msg') {
    const text = (data.text || '').trim();
    const reply = (t) => outboxStmt(db, `${uid}:reply`, 'sendMessage', toOwner(env, t), SAFE, now);
    if (text === '/pause' || text === '/resume') {
      const v = text === '/pause' ? '1' : '0';
      return [
        db.prepare("UPDATE settings SET value=? WHERE key='paused'").bind(v),
        reply(text === '/pause' ? 'Пауза: ничего не публикуется.' : 'Публикации включены.'),
        auditStmt(db, await auditRow(prev.hash, seq, ts, 'owner', text.slice(1), null, null)),
        doneStmt(db, uid, "'applied'"),
      ];
    }
    if (text === '/status') {
      const r = await db.prepare(
        "SELECT (SELECT COUNT(*) FROM drafts WHERE status IN ('PENDING','PENDING_CONFIRM')) AS waiting, (SELECT COUNT(*) FROM drafts WHERE status='APPROVED') AS approved, (SELECT COUNT(*) FROM drafts WHERE status='PUBLISHING') AS publishing_now, (SELECT COUNT(*) FROM drafts WHERE status='UNKNOWN') AS unknown, (SELECT COUNT(*) FROM outbox WHERE status='PENDING') AS outbox, (SELECT value FROM settings WHERE key='paused') AS paused"
      ).first();
      const enabled = env.PUBLISH_ENABLED === 'true' && r.paused !== '1';
      return [
        reply(`Состояние\nждут решения: ${r.waiting}\nв очереди: ${r.approved}\nотправляются: ${r.publishing_now}\nнеясный итог: ${r.unknown}\nслужебных сообщений: ${r.outbox}\nпубликация: ${enabled ? 'включена' : 'выключена'}`),
        doneStmt(db, uid, "'applied'"),
      ];
    }
    if (text === '/reconcile') {
      // After a D1 restore: everything that might have been published after the restore point becomes UNKNOWN.
      return [
        db.prepare("UPDATE drafts SET status='UNKNOWN' WHERE status IN ('APPROVED','PUBLISHING')"),
        db.prepare("UPDATE outbox SET status='UNKNOWN' WHERE class='ONCE' AND status IN ('PENDING','SENDING')"),
        reply('Готово: посты из очереди и в отправке помечены как UNKNOWN (итог неясен). Проверьте канал и выполните /resolve для каждого.'),
        auditStmt(db, await auditRow(prev.hash, seq, ts, 'owner', 'reconcile', null, null)),
        doneStmt(db, uid, "'applied'"),
      ];
    }
    const res = text.match(/^\/resolve\s+(\S+)\s+(published|pending)(?:\s+([1-9]\d{0,15}))?$/);
    if (res) {
      const [, id, to, msgArg] = res;
      if (to === 'pending' && msgArg) return [reply('Номер сообщения указывают только с published. Ничего не изменено.'), doneStmt(db, uid, "'noop'")];
      // R5 (F-R4-02): if Telegram ever confirmed a publication of this draft (SENT row), it must not be queued again.
      const PROOF = "SELECT result FROM outbox WHERE draft_id=? AND class='ONCE' AND status='SENT' ORDER BY id DESC LIMIT 1";
      if (to === 'pending') {
        const proof = await db.prepare(PROOF).bind(id).first();
        if (proof) {
          return [
            reply(`Черновик ${id}: Telegram подтвердил публикацию (сообщение ${proof.result}). Повторно он НЕ пойдёт, чтобы не было дубля. Выполните /resolve ${id} published. Чтобы опубликовать текст ещё раз намеренно, пришлите его заново.`),
            auditStmt(db, await auditRow(prev.hash, seq, ts, 'owner', 'resolve_pending_refused', id, { msg: Number(proof.result) || null })),
            doneStmt(db, uid, "'rejected'"),
          ];
        }
      }
      const newStatus = to === 'published' ? 'PUBLISHED' : 'PENDING';
      const nonce = to === 'pending' ? await nonceFor(env, uid, 'resolve') : null;
      const mark = 'EXISTS (SELECT 1 FROM drafts WHERE id=? AND last_update_id=?)';
      // published: keep the Telegram message id (stored proof wins over the typed one) — closes AA-04 when an id exists.
      const noProof = "NOT EXISTS (SELECT 1 FROM outbox WHERE draft_id=? AND class='ONCE' AND status='SENT')";
      const st = [
        // pending: version+1, so a later re-approval gets a fresh outbox id (cron:<id>:<version>) instead of colliding
        // with the old UNKNOWN row and leaving the draft stuck in PUBLISHING (FM-SYS-001 finding NDX-01).
        db.prepare(`UPDATE drafts SET status=?, nonce=?, created_at=CASE WHEN ?='PENDING' THEN ? ELSE created_at END, version=CASE WHEN ?='PENDING' THEN version+1 ELSE version END, published_msg=CASE WHEN ?='PUBLISHED' THEN COALESCE((SELECT CAST(result AS INTEGER) FROM outbox WHERE draft_id=drafts.id AND class='ONCE' AND status='SENT' ORDER BY id DESC LIMIT 1), ?) ELSE published_msg END, last_update_id=? WHERE id=? AND status='UNKNOWN' AND (?!='PENDING' OR ${noProof})`)
          .bind(newStatus, nonce, newStatus, ts, newStatus, newStatus, msgArg ? Number(msgArg) : null, uid, id, newStatus, id),
        auditStmt(db, await auditRow(prev.hash, seq, ts, 'owner', `resolve_${to}`, id, null), mark, [id, uid]),
        outboxStmt(db, `${uid}:reply`, 'sendMessage', toOwner(env, `Черновик ${id}: статус ${newStatus}.`), SAFE, now, id, mark, [id, uid]),
        outboxStmt(db, `${uid}:reply`, 'sendMessage', toOwner(env, `Черновик ${id} не в статусе UNKNOWN. Ничего не изменено.`), SAFE, now, id, 'NOT ' + mark, [id, uid]),
        doneStmt(db, uid, `CASE WHEN ${mark} THEN 'applied' ELSE 'noop' END`, [id, uid]),
      ];
      if (nonce) {
        const d = await db.prepare('SELECT kind, body FROM drafts WHERE id=?').bind(id).first();
        if (d) st.splice(3, 0, previewStmt(db, env, `${uid}:preview`, id, nonce, d.kind, d.body, now, mark, [id, uid]));
      }
      return st;
    }
    const help = 'Пришлите текст поста, фото или видео с подписью: я покажу черновик. Жирный, курсив и цитаты сохраняются.\nРубрики и опросы: /templates. Сводка: /stats. Очередь: /queue\nКоманды: /panel /status /pause /resume /resolve <id> published [номер сообщения] | pending';
    if (text === '/templates') return [reply(RUBRIC_HELP), doneStmt(db, uid, "'noop'")];
    const cmd = /^\/(case|fact|update|poll)(?=\s|$)/.exec(text);
    if (!data.photo && !data.video && (!text || (text.startsWith('/') && !cmd))) return [reply(help), doneStmt(db, uid, "'noop'")];
    if (data.album) return [reply('Пришлите одно фото или видео: альбомы пока не поддерживаются.'), doneStmt(db, uid, "'noop'")];
    let made = null;
    if (cmd && cmd[1] === 'poll') {
      made = data.photo || data.video ? { error: 'Опрос без фото и видео: пришлите только текст.' } : pollDraft(text.slice(cmd[0].length));
    } else if (cmd && RUBRICS[cmd[1]]) made = rubricPost(cmd[1], text.slice(cmd[0].length));
    if (made && made.error) return [reply(made.error), doneStmt(db, uid, "'noop'")];
    const clean = trimWithEntities(data.text || '', data.entities);
    if (made) clean.text = plainOf(made.html || made.body);
    const max = data.photo || data.video ? MAX_CAPTION : MAX_TEXT;
    if (clean.text.length > max) {
      return [reply(`Слишком длинно: ${clean.text.length} знаков, можно ${max}${data.photo || data.video ? ' (подпись)' : ''}. Ничего не сохранено.`), doneStmt(db, uid, "'noop'")];
    }
    // New draft. Deterministic id and nonce: a re-run of this update cannot create a second draft.
    const id = `d${uid}`;
    const nonce = await nonceFor(env, uid, 'new');
    const kindNew = data.video ? `tgvideo:${data.video}` : data.photo ? `tgphoto:${data.photo}` : made && made.body ? 'poll' : 'html';
    let signed = '';
    if (kindNew === 'poll') signed = made.body;
    else if (clean.text) signed = signSeason(made ? made.html : toHtml(clean.text, clean.entities), await currentTheme(db));
    return [
      db.prepare("INSERT OR IGNORE INTO drafts (id, kind, body, target, status, version, nonce, created_at, last_update_id) VALUES (?,?,?,?,?,1,?,?,?)")
        .bind(id, kindNew, signed, 'channel', 'PENDING', nonce, ts, uid),
      previewStmt(db, env, `${uid}:preview`, id, nonce, kindNew, signed, now),
      // The answer waits (HELD) until its poll is really in the channel; then it gets its own preview and approval.
      ...(made && made.answer ? [
        db.prepare("INSERT OR IGNORE INTO drafts (id, kind, body, target, status, version, created_at) VALUES (?,'html',?,'channel','HELD',1,?)")
          .bind(`${id}a`, signSeason(made.answer, await currentTheme(db)), ts),
        outboxStmt(db, `${uid}:held`, 'sendMessage', toOwner(env, `Ответ сохранён. Когда опрос выйдет, пришлю пост с ответом: одобрите, и он выйдет на следующий день в ${SLOT_HOUR}:00.`), SAFE, now),
      ] : []),
      auditStmt(db, await auditRow(prev.hash, seq, ts, 'owner', 'draft_created', id, { len: clean.text.length })),
      doneStmt(db, uid, "'applied'"),
    ];
  }

  if (kind === 'callback') {
    const ack = (t, cond, p) => outboxStmt(db, `${uid}:ack`, 'answerCallbackQuery', { callback_query_id: data.cq_id, text: t }, SAFE, now, null, cond, p);
    const m = /^([acrxstp]):([A-Za-z0-9]+):([0-9a-f]{12})$/.exec(data.data || '');
    if (!m) return [ack('Кнопка не работает'), doneStmt(db, uid, "'rejected'")];
    const [, op, id, nonce] = m;
    const minCreated = iso(now - DRAFT_TTL_MS);
    const mark = 'EXISTS (SELECT 1 FROM drafts WHERE id=? AND last_update_id=?)';
    const mp = [id, uid];
    let transition, okText, extra = [];
    if (op === 'a') {
      const n2 = await nonceFor(env, uid, 'confirm');
      transition = db.prepare("UPDATE drafts SET status='PENDING_CONFIRM', nonce=?, last_update_id=? WHERE id=? AND status='PENDING' AND nonce=? AND created_at >= ?")
        .bind(n2, uid, id, nonce, minCreated);
      okText = 'Когда опубликовать?';
      const button = (textOf, o) => ({ text: textOf, callback_data: `${o}:${id}:${n2}` });
      const later = [];
      if (pragueAt(now, 0, SLOT_HOUR) > now) later.push(button(`Сегодня ${SLOT_HOUR}:00`, 's'));
      later.push(button(`Завтра ${SLOT_HOUR}:00`, 't'));
      extra.push(outboxStmt(db, `${uid}:confirm`, 'sendMessage', toOwner(env, `Опубликовать черновик ${id} в ${target(env)}?\nВремя по Праге. Пост из очереди можно отменить в /panel.`, {
        reply_markup: { inline_keyboard: [[button('Сейчас', 'c'), button('Отмена', 'x')], later] },
      }), SAFE, now, id, mark, mp));
    } else if (op === 'c' || op === 's' || op === 't') {
      const at = op === 'c' ? now : pragueAt(now, op === 's' ? 0 : 1, SLOT_HOUR);
      transition = db.prepare("UPDATE drafts SET status='APPROVED', nonce=NULL, publish_at=?, decided_at=?, last_update_id=? WHERE id=? AND status='PENDING_CONFIRM' AND nonce=? AND created_at >= ?")
        .bind(iso(Math.max(at, now)), iso(now), uid, id, nonce, minCreated);
      okText = op === 'c' ? 'Публикую в течение минуты' : `В очереди: ${pragueTime(iso(at))}`;
      if (op !== 'c') extra.push(outboxStmt(db, `${uid}:queued`, 'sendMessage', toOwner(env, `Черновик ${id} выйдет ${pragueTime(iso(at))} по Праге. Отменить: /panel, «Очередь».`), SAFE, now, id, mark, mp));
    } else if (op === 'p') {
      const d = await db.prepare('SELECT publish_at FROM drafts WHERE id=?').bind(id).first();
      let at = d && d.publish_at ? Date.parse(d.publish_at) : now;
      // Approved after the planned time: the next evening slot, never an unannounced "right now".
      if (at <= now) at = pragueAt(now, pragueAt(now, 0, SLOT_HOUR) > now ? 0 : 1, SLOT_HOUR);
      transition = db.prepare("UPDATE drafts SET status='APPROVED', nonce=NULL, publish_at=?, decided_at=?, last_update_id=? WHERE id=? AND status='PENDING' AND nonce=? AND created_at >= ?")
        .bind(iso(at), iso(now), uid, id, nonce, minCreated);
      okText = `В очереди: ${pragueTime(iso(at))}`;
    } else if (op === 'r') {
      transition = db.prepare("UPDATE drafts SET status='REJECTED', nonce=NULL, decided_at=?, last_update_id=? WHERE id=? AND status IN ('PENDING','PENDING_CONFIRM') AND nonce=?")
        .bind(iso(now), uid, id, nonce);
      okText = 'Отклонено';
    } else { // x: cancel confirmation -> back to PENDING with a fresh nonce
      const n3 = await nonceFor(env, uid, 'cancel');
      transition = db.prepare("UPDATE drafts SET status='PENDING', nonce=?, last_update_id=? WHERE id=? AND status='PENDING_CONFIRM' AND nonce=? AND created_at >= ?")
        .bind(n3, uid, id, nonce, minCreated);
      okText = 'Отменено';
      const d = await db.prepare('SELECT kind, body FROM drafts WHERE id=?').bind(id).first();
      if (d) extra.push(previewStmt(db, env, `${uid}:preview`, id, n3, d.kind, d.body, now, mark, mp));
    }
    const action = { a: 'approve_step1', c: 'approve_confirm', p: 'approve_confirm', s: 'approve_confirm', t: 'approve_confirm', r: 'reject', x: 'confirm_cancel' }[op];
    return [
      transition,
      ack(okText, mark, mp),
      ack('Уже сделано или устарело', 'NOT ' + mark, mp),
      ...extra,
      auditStmt(db, await auditRow(prev.hash, seq, ts, 'owner', action, id, null), mark, mp),
      doneStmt(db, uid, `CASE WHEN ${mark} THEN 'applied' ELSE 'noop' END`, mp),
    ];
  }
  return [doneStmt(db, uid, "'noop'")];
}

// The preview looks like the post itself. A text post gets a header line; a photo keeps its caption untouched.
function previewStmt(db, env, oid, id, nonce, kind, body, now, cond = null, condParams = [], planned = null) {
  // A planned post is approved with one tap that names its time; any other draft asks for the time after Approve.
  const yes = planned ? { text: `Выпустить ${pragueTime(planned)}`, callback_data: `p:${id}:${nonce}` } : { text: 'Одобрить', callback_data: `a:${id}:${nonce}` };
  const keys = { reply_markup: { inline_keyboard: [[yes, { text: 'Отклонить', callback_data: `r:${id}:${nonce}` }]] } };
  const post = publication(env, kind, body);
  if (post.method !== 'sendMessage') return outboxStmt(db, oid, post.method, toOwner(env, undefined, { ...post.payload, chat_id: owner(env), ...keys }), SAFE, now, id, cond, condParams);
  const header = `ЧЕРНОВИК ${id} -> ${target(env)}`;
  const text = kind === 'html' ? `${escapeText(header)}\n\n${body}` : `${header}\n\n${body}`;
  return outboxStmt(db, oid, 'sendMessage', toOwner(env, text, { ...(kind === 'html' ? { parse_mode: 'HTML' } : {}), ...keys }), SAFE, now, id, cond, condParams);
}

// ---------- O: outbox ----------
async function publishEnabled(c) {
  if (c.env.PUBLISH_ENABLED !== 'true') return false;
  const p = await c.db.prepare("SELECT value FROM settings WHERE key='paused'").first();
  return !p || p.value !== '1';
}

const CURRENT_ONCE = "EXISTS (SELECT 1 FROM drafts d WHERE d.id=outbox.draft_id AND d.status='PUBLISHING' AND outbox.id = 'cron:' || d.id || ':' || d.version)";

export async function drainOutbox(c, limit = 20) {
  const { db } = c;
  const now = c.now();
  // Keep the bound a fixed numeric literal: the FakeD1 emulator does not parse a bound LIMIT consistently.
  const safeLimit = Math.max(1, Math.min(20, Math.trunc(Number(limit) || 20)));
  // R3 (R2-P1-03): a ONCE row is sent only while it is the publication row of the draft's CURRENT version and the draft
  // is PUBLISHING. Rows of older versions are never sent (they are closed by cron step 5c).
  const rows = (await db.prepare(`SELECT * FROM outbox WHERE status='PENDING' AND (not_before IS NULL OR not_before <= ?) AND (class!='ONCE' OR ${CURRENT_ONCE}) ORDER BY created_at, id LIMIT ${safeLimit}`)
    .bind(iso(now)).all()).results;
  const canPublish = await publishEnabled(c);
  for (const r of rows) {
    const visible = r.class === ONCE || String(JSON.parse(r.payload).chat_id) === String(c.env.CHANNEL_ID);
    if (visible && !canPublish) continue; // a pause holds every change in the channel, not only posts
    if (!room(c)) break; // stays PENDING for the next run
    const claim = await db.prepare(`UPDATE outbox SET status='SENDING', attempts=attempts+1, sending_at=? WHERE id=? AND status='PENDING' AND (class!='ONCE' OR ${CURRENT_ONCE})`)
      .bind(iso(c.now()), r.id).run();
    if (claim.meta.changes === 0) continue;
    let res, thrown = false;
    try { res = await c.tg(r.method, JSON.parse(r.payload)); } catch (e) { thrown = true; }
    if (r.class === SAFE) {
      const same = !thrown && res && !res.ok && /not modified/i.test(String(res.description)); // already in the wanted state
      if ((!thrown && res && res.ok) || same) {
        await db.prepare("UPDATE outbox SET status='SENT' WHERE id=?").bind(r.id).run();
        if (r.method === 'deleteMessage') await db.prepare("UPDATE drafts SET status='DELETED' WHERE published_msg=? AND status='PUBLISHED'").bind(JSON.parse(r.payload).message_id).run();
      } else {
        const failed = r.attempts + 1 >= MAX_ATTEMPTS;
        const nb = !thrown && res && res.error_code === 429 ? iso(c.now() + 1000 * ((res.parameters && res.parameters.retry_after) || 1)) : null;
        await db.prepare('UPDATE outbox SET status=?, not_before=?, result=? WHERE id=?')
          .bind(failed ? 'FAILED' : 'PENDING', nb, thrown ? 'network' : String(res && res.description), r.id).run();
        if (failed && visible && !r.id.endsWith(':svc')) {
          await outboxStmt(db, `fail:${r.id}`, 'sendMessage', toOwner(c.env, `Не получилось изменить канал (${r.method}): ${thrown ? 'нет связи с Telegram' : String((res && res.description) || 'ошибка').slice(0, 200)}`), SAFE, c.now()).run();
        }
      }
      continue;
    }
    // ONCE (publication). Never retried automatically unless Telegram explicitly refused with 429.
    if (thrown) continue; // stays SENDING -> UNKNOWN sweep
    const prev = await lastAudit(db);
    const ts = iso(c.now());
    // R3: the draft is changed only if it is still PUBLISHING this same version. If Telegram answers after the row was
    // declared UNKNOWN (late answer), the proof is kept, the owner is told the message id, and a draft that was already
    // re-approved for a new version is held as UNKNOWN so the same post does not go out twice.
    const cur = "EXISTS (SELECT 1 FROM drafts WHERE id=? AND status='PUBLISHING' AND 'cron:' || id || ':' || version = ?)";
    const cp = [r.draft_id, r.id];
    if (res && res.ok) {
      const msg = res.result && res.result.message_id;
      try {
        await db.batch([
          auditStmt(db, await auditRow(prev.hash, prev.seq + 1, ts, 'bot', 'published', r.draft_id, { msg }), cur, cp),
          auditStmt(db, await auditRow(prev.hash, prev.seq + 1, ts, 'bot', 'late_proof', r.draft_id, { msg, row: r.id }), 'NOT ' + cur, cp),
          outboxStmt(db, `late:${r.id}`, 'sendMessage', toOwner(c.env, `Draft ${r.draft_id}: Telegram confirmed a LATE send (${r.id}, message ${msg}) after it was marked UNKNOWN. It is published. Check the channel; a newer approval of this draft is held as UNKNOWN. Then /resolve ${r.draft_id} published or /resolve ${r.draft_id} pending.`), SAFE, c.now(), r.draft_id, 'NOT ' + cur, cp),
          db.prepare(`UPDATE drafts SET status='UNKNOWN', error='late proof of an earlier send' WHERE id=? AND status IN ('APPROVED','PUBLISHING') AND NOT ${cur}`).bind(r.draft_id, ...cp),
          db.prepare(`UPDATE drafts SET status='PUBLISHED', published_msg=? WHERE id=? AND status='PUBLISHING' AND 'cron:' || id || ':' || version = ?`).bind(msg, r.draft_id, r.id),
          db.prepare("UPDATE outbox SET status='SENT', result=? WHERE id=? AND status IN ('SENDING','UNKNOWN')").bind(String(msg), r.id),
        ]);
      } catch {
        // FM-SYS-001 NDX-03: Telegram confirmed the post but the batch failed (e.g. audit seq race).
        // Keep the proof with one single-row write; cron step 5a finishes draft + audit. Never resent either way.
        try {
          await db.prepare("UPDATE outbox SET status='SENT', result=? WHERE id=? AND status IN ('SENDING','UNKNOWN')")
            .bind(String(msg), r.id).run();
        } catch { /* stays SENDING -> UNKNOWN: we cannot prove what happened, so no retry */ }
      }
    } else if (res && res.error_code === 429) {
      const wait = 1000 * ((res.parameters && res.parameters.retry_after) || 5);
      await db.prepare("UPDATE outbox SET status='PENDING', not_before=? WHERE id=? AND status='SENDING'").bind(iso(c.now() + wait), r.id).run();
    } else {
      const desc = String((res && res.description) || 'error').slice(0, 200);
      try {
        // R4 (audit R3-C2): publish_failed only for the draft's current version still PUBLISHING. A refusal that arrives
        // after the row was declared UNKNOWN (or for an older version) is late_failure: it says that THIS attempt was refused,
        // and it never marks a newer version FAILED. Audit + notice first, state changes last (R2-02 order).
        await db.batch([
          auditStmt(db, await auditRow(prev.hash, prev.seq + 1, ts, 'bot', 'publish_failed', r.draft_id, { error: desc }), cur, cp),
          auditStmt(db, await auditRow(prev.hash, prev.seq + 1, ts, 'bot', 'late_failure', r.draft_id, { error: desc, row: r.id }), 'NOT ' + cur, cp),
          outboxStmt(db, `fail:${r.id}`, 'sendMessage', toOwner(c.env, `Publication of ${r.draft_id} FAILED: ${desc}`), SAFE, c.now(), r.draft_id, cur, cp),
          outboxStmt(db, `fail:${r.id}`, 'sendMessage', toOwner(c.env, `Draft ${r.draft_id}: Telegram REFUSED a late send attempt (${r.id}) that had been marked UNKNOWN: ${desc}. That attempt did not publish. The draft's current state is unchanged.`), SAFE, c.now(), r.draft_id, 'NOT ' + cur, cp),
          db.prepare(`UPDATE drafts SET status='FAILED', error=? WHERE id=? AND status='PUBLISHING' AND 'cron:' || id || ':' || version = ?`).bind(desc, r.draft_id, r.id),
          db.prepare("UPDATE outbox SET status='FAILED', result=? WHERE id=? AND status IN ('SENDING','UNKNOWN')").bind(desc, r.id),
        ]);
      } catch {
        // R5: keep Telegram's refusal with one single-row write (mirrors the SENT fallback). The draft stays PUBLISHING and
        // step 5b then reports it as "Telegram refused", instead of a less precise UNKNOWN after 10 minutes.
        try { await db.prepare("UPDATE outbox SET status='FAILED', result=? WHERE id=? AND status='SENDING'").bind(desc, r.id).run(); } catch { /* stays SENDING -> UNKNOWN */ }
      }
    }
  }
}

// ---------- Cron ----------
export async function cron(c) {
  const { db, env } = c;
  const now = c.now();
  const out = {};
  // 0. setup-only webhook registration
  try { out.webhook = await ensureWebhook(c); } catch { out.webhook = 'error'; }
  // 1. inbox sweep (lost waitUntil, retries, expired leases)
  const stuck = (await db.prepare("SELECT update_id FROM inbox WHERE status IN ('NEW','RETRY') OR (status='PROCESSING' AND lease_until < ?) ORDER BY update_id LIMIT " + MAX_INBOX_SWEEP_PER_INVOCATION)
    .bind(iso(now)).all()).results;
  for (const s of stuck) if (room(c)) await processUpdate(s.update_id, c);
  out.swept = stuck.length;

  // 2. expire drafts older than 72 h
  await db.prepare("UPDATE drafts SET status='EXPIRED', nonce=NULL WHERE status IN ('PENDING','PENDING_CONFIRM') AND created_at < ?").bind(iso(now - DRAFT_TTL_MS)).run();

  // 2b. R4 (audit R3-01): Telegram proof (outbox SENT + message id) that no audit row and no owner notice acknowledge.
  // This happens when Telegram answered OK after the row was declared UNKNOWN and the late-proof batch failed, so only
  // the single-row fallback (SENT) was stored. Runs BEFORE scheduling, so a re-approved newer version is held before it
  // can be sent a second time. The owner notice id `late:<row>` is the marker: it is inserted LAST and every statement is
  // conditioned on it not existing yet, so a second worker writes nothing. Rows that cron step 5a finishes (draft still
  // PUBLISHING this version) and normal publications (draft PUBLISHED with this message id, or DELETED from the panel later) are excluded.
  const unacked = (await db.prepare("SELECT o.id AS oid, o.draft_id AS id, o.result AS msg FROM outbox o JOIN drafts d ON d.id=o.draft_id WHERE o.class='ONCE' AND o.status='SENT' AND NOT EXISTS (SELECT 1 FROM outbox n WHERE n.id = 'late:' || o.id) AND NOT (d.status='PUBLISHING' AND o.id = 'cron:' || d.id || ':' || d.version) AND NOT (d.status='PUBLISHED' AND IFNULL(d.published_msg, -1) = CAST(o.result AS INTEGER)) AND d.status != 'DELETED' LIMIT 5").all()).results;
  for (const u of unacked) {
    if (!room(c)) break;
    const prev = await lastAudit(db);
    // R5: the SELECT's exclusions are re-checked inside the transaction, so 2b can never act on a row that step 5a or a
    // normal publication handles by the time this batch commits.
    const fresh = "NOT EXISTS (SELECT 1 FROM outbox WHERE id=?) AND EXISTS (SELECT 1 FROM outbox WHERE id=? AND status='SENT') AND NOT EXISTS (SELECT 1 FROM drafts x WHERE x.id=? AND ((x.status='PUBLISHING' AND 'cron:' || x.id || ':' || x.version = ?) OR (x.status='PUBLISHED' AND x.published_msg = CAST(? AS INTEGER)) OR x.status='DELETED'))";
    const fp = [`late:${u.oid}`, u.oid, u.id, u.oid, u.msg];
    try {
      await db.batch([
        auditStmt(db, await auditRow(prev.hash, prev.seq + 1, iso(now), 'cron', 'late_proof', u.id, { msg: Number(u.msg) || null, row: u.oid, recovered: true }), fresh, fp),
        db.prepare(`UPDATE drafts SET status='UNKNOWN', error='late proof of an earlier send' WHERE id=? AND status IN ('APPROVED','PUBLISHING') AND 'cron:' || id || ':' || version != ? AND ${fresh}`).bind(u.id, u.oid, ...fp),
        outboxStmt(db, `late:${u.oid}`, 'sendMessage', toOwner(env, `Draft ${u.id}: Telegram confirmed a LATE send (${u.oid}, message ${u.msg}) after it was marked UNKNOWN. It is published. Check the channel; a newer approval of this draft is held as UNKNOWN. Then /resolve ${u.id} published or /resolve ${u.id} pending.`), SAFE, now, u.id, fresh, fp),
      ]);
    } catch { /* retried next minute */ }
  }
  out.late = unacked.length;

  // 2b2. A published poll releases its held answer, planned for the next day.
  await db.prepare("UPDATE drafts SET status='PLANNED', publish_at=? WHERE status='HELD' AND EXISTS (SELECT 1 FROM drafts p WHERE p.id || 'a' = drafts.id AND p.kind='poll' AND p.status='PUBLISHED')")
    .bind(iso(pragueAt(now, 1, SLOT_HOUR))).run();

  // 2c. Planned posts (prepared ahead, or a new video): show the owner a preview. A planned post keeps its publish_at,
  // and created_at is set to it, so the 72 h expiry counts from the planned time.
  if (room(c)) { try { out.video = await videoWatch(c); } catch { out.video = 'error'; } }
  if (room(c)) {
    const d = await db.prepare("SELECT id, kind, body, publish_at, created_at FROM drafts WHERE status='PLANNED' ORDER BY publish_at, created_at LIMIT 1").first();
    if (d) {
      const nonce = await nonceFor(env, d.id, 'plan');
      const mark = "EXISTS (SELECT 1 FROM drafts WHERE id=? AND status='PENDING' AND nonce=?)";
      const mp = [d.id, nonce];
      const prev = await lastAudit(db);
      const planned = d.publish_at && Date.parse(d.publish_at) > now ? d.publish_at : null;
      try {
        await db.batch([
          db.prepare("UPDATE drafts SET status='PENDING', nonce=?, created_at=? WHERE id=? AND status='PLANNED'").bind(nonce, planned || iso(now), d.id),
          previewStmt(db, env, `plan:${d.id}`, d.id, nonce, d.kind, d.body, now, mark, mp, planned),
          auditStmt(db, await auditRow(prev.hash, prev.seq + 1, iso(now), 'cron', 'draft_planned', d.id, null), mark, mp),
        ]);
      } catch { /* retried next minute */ }
    }
  }

  // 3. schedule approved drafts (ONCE rows), with daily limit
  if (await publishEnabled(c)) {
    const due = (await db.prepare("SELECT id, version FROM drafts WHERE status='APPROVED' AND publish_at <= ? ORDER BY publish_at LIMIT " + MAX_PUBLISH_PER_INVOCATION).bind(iso(now)).all()).results;
    for (const d of due) {
    if (!room(c)) break;
      const cnt = await db.prepare("SELECT COUNT(*) AS n FROM outbox WHERE class='ONCE' AND created_at >= ?").bind(iso(now - 24 * 3600_000)).first();
      if (cnt.n >= DAILY_PUBLISH_LIMIT) {
        await db.batch([
          db.prepare("UPDATE settings SET value='1' WHERE key='paused'"),
          outboxStmt(db, `limit:${iso(now).slice(0, 10)}`, 'sendMessage', toOwner(env, `Пауза: достигнут дневной предел, ${DAILY_PUBLISH_LIMIT} публикаций. Проверьте, нет ли сбоя, затем /resume.`), SAFE, now),
        ]);
        break;
      }
      const { kind, body } = await db.prepare('SELECT kind, body FROM drafts WHERE id=?').bind(d.id).first();
      const pub = publication(env, kind, body);
      const oid = `cron:${d.id}:${d.version}`;
      const existing = await db.prepare('SELECT status, result FROM outbox WHERE id=?').bind(oid).first();
      const prev = await lastAudit(db);
      try {
        if (!existing) {
          // Order matters (NDX-01/NDX-02): the ONCE row is inserted first; the draft moves to PUBLISHING and the audit row is
          // written only if THIS batch created the PENDING row for this version.
          const created = "EXISTS (SELECT 1 FROM outbox WHERE id=? AND status='PENDING' AND created_at=?)";
          await db.batch([
            outboxStmt(db, oid, pub.method, pub.payload, ONCE, now, d.id,
              "EXISTS (SELECT 1 FROM drafts WHERE id=? AND status='APPROVED' AND version=?) AND NOT EXISTS (SELECT 1 FROM outbox WHERE id=?)", [d.id, d.version, oid]),
            auditStmt(db, await auditRow(prev.hash, prev.seq + 1, iso(now), 'cron', 'scheduled', d.id, { v: d.version }),
              `EXISTS (SELECT 1 FROM drafts WHERE id=? AND status='APPROVED' AND version=?) AND ${created}`, [d.id, d.version, oid, iso(now)]),
            db.prepare(`UPDATE drafts SET status='PUBLISHING' WHERE id=? AND status='APPROVED' AND version=? AND ${created}`).bind(d.id, d.version, oid, iso(now)),
          ]);
        } else if (existing.status === 'PENDING') {
          // The publication row for this version is already queued: let it go out once; nothing new is created.
          await db.prepare("UPDATE drafts SET status='PUBLISHING' WHERE id=? AND status='APPROVED' AND version=? AND EXISTS (SELECT 1 FROM outbox WHERE id=? AND status='PENDING')")
            .bind(d.id, d.version, oid).run();
        } else {
          // R2-03: a record for this version already exists (legacy data; impossible after the version bump). Never resend.
          // Tell the owner what that record actually says; do not claim that nothing was ever sent.
          const what = existing.status === 'SENT'
            ? `Telegram already confirmed an earlier send of this version (message ${existing.result}).`
            : existing.status === 'FAILED'
              ? `Telegram refused an earlier send of this version (${String(existing.result || 'error').slice(0, 120)}).`
              : 'An earlier send of this version has an UNKNOWN result: it may have been published.';
          const same = `EXISTS (SELECT 1 FROM drafts WHERE id=? AND status='APPROVED' AND version=?) AND EXISTS (SELECT 1 FROM outbox WHERE id=? AND status=?)`;
          const sp = [d.id, d.version, oid, existing.status];
          await db.batch([
            auditStmt(db, await auditRow(prev.hash, prev.seq + 1, iso(now), 'cron', 'collision_unknown', d.id, { v: d.version, record: existing.status }), same, sp),
            outboxStmt(db, `collide:${oid}`, 'sendMessage', toOwner(env, `Draft ${d.id} v${d.version}: ${what} Nothing new was sent now. Check the channel, then /resolve ${d.id} published or /resolve ${d.id} pending.`), SAFE, now, d.id, same, sp),
            db.prepare(`UPDATE drafts SET status='UNKNOWN', error='outbox id collision' WHERE id=? AND status='APPROVED' AND version=? AND EXISTS (SELECT 1 FROM outbox WHERE id=? AND status=?)`).bind(...sp),
          ]);
        }
      } catch { /* retried next minute */ }
    }
  }

  // 3a. seasonal design; 3b. watch the channel every 15 min
  if (room(c)) { try { out.season = await seasonTick(c); } catch { out.season = 'error'; } }
  if (room(c) && new Date(now).getUTCMinutes() % 15 === 5) { try { out.watch = await watchChannel(c); } catch { out.watch = 'error'; } }

  // The summary is not urgent: it starts only with plenty of the call budget left, so publishing is never squeezed.
  if (!c.d1Budget || c.d1Budget.remaining >= 2 * D1_RESERVE) { try { out.summary = await weeklySummary(c); } catch { out.summary = 'error'; } }

  // 4. send outbox
  await drainOutbox(c, MAX_OUTBOX_PER_INVOCATION);

  // 5. SENDING ONCE rows older than 10 min -> UNKNOWN (no automatic resend)
  const lost = (await db.prepare("SELECT id, draft_id FROM outbox WHERE class='ONCE' AND status='SENDING' AND sending_at < ?").bind(iso(now - UNKNOWN_AFTER_MS)).all()).results;
  for (const l of lost) {
    if (!room(c)) break;
    const prev = await lastAudit(db);
    try {
      // R2-02 pattern: audit + notice first, conditioned on the row still being SENDING inside the same transaction;
      // the state changes come last. A second worker finds nothing to do and writes nothing.
      const still = "EXISTS (SELECT 1 FROM outbox WHERE id=? AND status='SENDING')";
      await db.batch([
        auditStmt(db, await auditRow(prev.hash, prev.seq + 1, iso(now), 'cron', 'unknown', l.draft_id, null), still, [l.id]),
        outboxStmt(db, `unknown:${l.id}`, 'sendMessage', toOwner(env, `Draft ${l.draft_id}: publication state UNKNOWN for ${l.id} (no confirmed result from Telegram was recorded). It may or may not have been published. Check the channel, then send /resolve ${l.draft_id} published or /resolve ${l.draft_id} pending`), SAFE, now, l.draft_id, still, [l.id]),
        db.prepare(`UPDATE drafts SET status='UNKNOWN' WHERE id=? AND status='PUBLISHING' AND 'cron:' || id || ':' || version = ? AND ${still}`).bind(l.draft_id, l.id, l.id),
        db.prepare("UPDATE outbox SET status='UNKNOWN' WHERE id=? AND status='SENDING'").bind(l.id),
      ]);
    } catch {}
  }
  out.unknown = lost.length;

  // 5a. finish publications whose proof (SENT + message_id) was stored but whose draft/audit write failed (NDX-03)
  const proven = (await db.prepare("SELECT o.id AS oid, o.draft_id AS id, o.result AS msg FROM outbox o JOIN drafts d ON o.id = 'cron:' || d.id || ':' || d.version WHERE o.class='ONCE' AND o.status='SENT' AND d.status='PUBLISHING'").all()).results;
  for (const p of proven) {
    if (!room(c)) break;
    const prev = await lastAudit(db);
    try {
      const open = "EXISTS (SELECT 1 FROM drafts WHERE id=? AND status='PUBLISHING' AND 'cron:' || id || ':' || version = ?)";
      await db.batch([   // R2-02: audit only if this transaction performs the transition
        auditStmt(db, await auditRow(prev.hash, prev.seq + 1, iso(now), 'cron', 'published', p.id, { msg: Number(p.msg) || null, late: true }), open, [p.id, p.oid]),
        db.prepare("UPDATE drafts SET status='PUBLISHED', published_msg=? WHERE id=? AND status='PUBLISHING' AND 'cron:' || id || ':' || version = ?").bind(Number(p.msg) || null, p.id, p.oid),
      ]);
    } catch {}
  }
  out.proven = proven.length;

  // 5b. invariant guard (NDX-01, R2-01): PUBLISHING with no PENDING/SENDING/SENT publication row can never progress.
  // It becomes UNKNOWN. The owner is told what the record of THIS version says; absence of a record is not presented as
  // proof that nothing appeared in the channel, and an UNKNOWN/FAILED record is quoted as such. Never resolved automatically.
  const orphan = (await db.prepare("SELECT d.id AS id, d.version AS version, o.status AS rec, o.result AS res FROM drafts d LEFT JOIN outbox o ON o.id = 'cron:' || d.id || ':' || d.version WHERE d.status='PUBLISHING' AND NOT EXISTS (SELECT 1 FROM outbox x WHERE x.id = 'cron:' || d.id || ':' || d.version AND x.class='ONCE' AND x.status IN ('PENDING','SENDING','SENT'))").all()).results;
  for (const o of orphan) {
    if (!room(c)) break;
    const what = !o.rec
      ? `no send attempt is recorded for version ${o.version}. That is not proof that nothing appeared in the channel.`
      : o.rec === 'FAILED'
        ? `Telegram refused the send of version ${o.version} (${String(o.res || 'error').slice(0, 120)}).`
        : `the send of version ${o.version} has an UNKNOWN result: it may have been published.`;
    const open = "EXISTS (SELECT 1 FROM drafts WHERE id=? AND status='PUBLISHING')";
    const prev = await lastAudit(db);
    try {
      await db.batch([
        auditStmt(db, await auditRow(prev.hash, prev.seq + 1, iso(now), 'cron', 'orphan_unknown', o.id, { v: o.version, record: o.rec || 'none' }), open, [o.id]),
        outboxStmt(db, `orphan:${o.id}:v${o.version}`, 'sendMessage', toOwner(env, `Draft ${o.id}: stuck in sending state; ${what} Check the channel, then /resolve ${o.id} published or /resolve ${o.id} pending.`), SAFE, now, o.id, open, [o.id]),
        db.prepare("UPDATE drafts SET status='UNKNOWN', error='orphan PUBLISHING' WHERE id=? AND status='PUBLISHING'").bind(o.id),
      ]);
    } catch {}
  }
  out.orphan = orphan.length;

  // 5c. R3: a PENDING publication row of an OLDER version is never sent (see drainOutbox). Close it as FAILED with the
  // reason, so it does not sit in the queue. PENDING means Telegram never accepted it, so "never sent" is a fact here.
  await db.prepare(`UPDATE outbox SET status='FAILED', result='stale: not the current version of the draft; never sent' WHERE class='ONCE' AND status='PENDING' AND NOT EXISTS (SELECT 1 FROM drafts d WHERE d.id=outbox.draft_id AND outbox.id = 'cron:' || d.id || ':' || d.version)`).run();

  // 6. cleanup inbox older than 3 days (Telegram keeps updates <= 24 h; random update_id only after 7 idle days)
  await db.prepare("DELETE FROM inbox WHERE status IN ('DONE','DEAD') AND received_at < ?").bind(iso(now - INBOX_KEEP_MS)).run();

  // 7. checkpoint (00:05 UTC) and heartbeat (08:00 UTC = 09:00 Prague in winter); daily ids make them once per day
  const d = new Date(now);
  const day = iso(now).slice(0, 10);
  const ownerSet = Number.isSafeInteger(owner(env)) && owner(env) > 0; // no owner messages before OWNER_USER_ID is configured
  if (ownerSet && d.getUTCHours() === 0 && d.getUTCMinutes() >= 5) {
    const a = await lastAudit(db);
    await outboxStmt(db, `cp:${day}`, 'sendMessage', toOwner(env, `LOG CHECKPOINT ${day} seq=${a.seq} hash=${a.hash.slice(0, 16)}`), SAFE, now).run();
  }
  if (ownerSet && d.getUTCHours() === 8) {
    const r = await db.prepare("SELECT (SELECT COUNT(*) FROM inbox WHERE status!='DONE') AS i, (SELECT COUNT(*) FROM outbox WHERE status='PENDING') AS o, (SELECT COUNT(*) FROM drafts WHERE status='UNKNOWN') AS u").first();
    await outboxStmt(db, `hb:${day}`, 'sendMessage', toOwner(env, `Бот работает: входящих ${r.i}, исходящих ${r.o}, неясных ${r.u}`), SAFE, now).run();
  }
  // 8. webhook health every 15 min
  if (d.getUTCMinutes() % 15 === 0 && c.tg) {
    try {
      const w = await c.tg('getWebhookInfo', {});
      const r = w && w.result;
      if (r && ((r.last_error_date && now / 1000 - r.last_error_date < 900) || r.pending_update_count > 50)) {
        await outboxStmt(db, `whi:${iso(now).slice(0, 13)}`, 'sendMessage', toOwner(env, `Desk webhook warning: pending ${r.pending_update_count}, last error: ${r.last_error_message || '-'}`), SAFE, now).run();
      }
    } catch {}
  }
  if (stuck.length || unacked.length || lost.length || orphan.length) await drainOutbox(c, MAX_OUTBOX_PER_INVOCATION);
  return out;
}

// ---------- log verification ----------
export async function verifyLog(db, checkpoints = []) {
  const rows = (await db.prepare('SELECT * FROM audit_log ORDER BY seq').all()).results;
  let prev = rows.length ? rows[0].prev_hash : 'GENESIS';
  let expectSeq = rows.length ? rows[0].seq : 1;
  for (const r of rows) {
    if (r.seq !== expectSeq) return { ok: false, at: r.seq, reason: 'gap' };
    if (r.prev_hash !== prev) return { ok: false, at: r.seq, reason: 'prev_hash' };
    const h = await sha256([r.prev_hash, r.seq, r.ts, r.actor, r.action, r.draft_id || '', r.detail || ''].join('|'));
    if (h !== r.hash) return { ok: false, at: r.seq, reason: 'hash' };
    prev = r.hash; expectSeq++;
  }
  for (const cp of checkpoints) {
    const r = rows.find((x) => x.seq === cp.seq);
    if (!r || !r.hash.startsWith(cp.hash)) return { ok: false, at: cp.seq, reason: 'checkpoint' };
  }
  return { ok: true, count: rows.length };
}
