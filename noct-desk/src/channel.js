// Channel control and seasonal design for the owner's channel.
// Every change visible in the channel needs the owner's tap on a preview, or the auto mode the owner switched on.
// All changes go through the outbox (SAFE_REPEAT: setting the same title or photo twice gives the same result).
import { plainOf, pragueTime, pragueAt } from './compose.js';
import { summaryText } from './stats.js';
import { RUBRIC_HELP } from './rubrics.js';
import { SAFE, auditRow, auditStmt, outboxStmt, lastAudit, toOwner, nonceFor, doneStmt, sha256, SLOT_HOUR } from './desk.js';

const PENDING_TTL_MS = 72 * 3600_000;
const TITLE_MAX = 128;
const ABOUT_MAX = 255;
const LOOK_METHODS = { title: 'setChatTitle', about: 'setChatDescription', photo: 'setChatPhoto' };
const RIGHTS = {
  can_post_messages: 'публиковать', can_edit_messages: 'править и закреплять',
  can_delete_messages: 'удалять', can_change_info: 'менять оформление',
};

// from/to are inclusive MM-DD dates in Prague time; a range may cross New Year. Outside all ranges the base look applies.
export const THEMES = {
  base: { name: 'Обычный', mark: '🔻', photo: 'avatar-base.jpg' },
  newyear: { name: 'Новый год', mark: '🎄', photo: 'avatar-newyear.jpg', from: '12-22', to: '01-07', line: '🎄 Holiday files: some cases never close.' },
  winter: { name: 'Зима', mark: '❄️', photo: 'avatar-winter.jpg', from: '01-08', to: '02-29', line: '❄️ Winter files: cold nights, colder cases.' },
  halloween: { name: 'Хэллоуин', mark: '🎃', photo: 'avatar-halloween.jpg', from: '10-15', to: '11-02', line: '🎃 Halloween files: the real ones are worse.' },
};

export function pragueDate(ms) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Prague', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(ms));
}
export function seasonFor(ms) {
  const md = pragueDate(ms).slice(5);
  for (const [key, t] of Object.entries(THEMES)) {
    if (t.from && (t.from <= t.to ? md >= t.from && md <= t.to : md >= t.from || md <= t.to)) return key;
  }
  return 'base';
}

// The look of a theme is derived from the base title and description, so the owner's own wording survives every season.
export function lookOf(key, base) {
  const t = THEMES[key];
  const title = base.title || 'DARK TRACE';
  const about = base.about || '';
  if (key === 'base') return { title, about, photo: t.photo };
  const plain = title.startsWith(THEMES.base.mark) ? title.slice(THEMES.base.mark.length).trim() : title;
  const themed = `${t.mark} ${plain}`;
  const longAbout = about ? `${t.line}\n\n${about}` : t.line;
  return { title: themed.length <= TITLE_MAX ? themed : title, about: longAbout.length <= ABOUT_MAX ? longAbout : about, photo: t.photo };
}

// Only NOCT's signature gets the seasonal mark. The rest of the owner's text stays exactly as sent.
export function signSeason(text, key) {
  if (!THEMES[key] || key === 'base') return text;
  return text.replace(/— NOCT(?![\p{L}\p{N}])/u, `— NOCT ${THEMES[key].mark}`);
}

// ---------- settings ----------
export async function getSetting(db, key) {
  const r = await db.prepare('SELECT value FROM settings WHERE key=?').bind(key).first();
  return r ? r.value : null;
}
const setStmt = (db, key, value) =>
  db.prepare('INSERT INTO settings (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value').bind(key, value);
const parse = (s) => { try { return s ? JSON.parse(s) : null; } catch { return null; } };
export const currentTheme = async (db) => (await getSetting(db, 'theme')) || 'base';

// One pending action at a time, stored as kind|arg|nonce|expiry. A newer request makes the older buttons inactive.
const pendingStmt = (db, kind, arg, nonce, now) => setStmt(db, 'pending', [kind, arg, nonce, now + PENDING_TTL_MS].join('|'));
const okRow = (label, nonce) => [{ text: label, callback_data: `k:${nonce}` }, { text: 'Не сейчас', callback_data: `n:${nonce}` }];

// ---------- reading the channel ----------
async function ask(c, method, payload = {}) {
  try {
    const r = await c.tg(method, { chat_id: c.env.CHANNEL_ID, ...payload });
    return r && r.ok ? r.result : null;
  } catch { return null; }
}
const readLook = (chat) => ({ title: chat.title || '', about: chat.description || '', photo: (chat.photo && chat.photo.big_file_unique_id) || '' });

// Returns null when the rights could not be read.
async function missingRights(c) {
  const id = Number(String(c.env.BOT_TOKEN || '').split(':')[0]);
  const m = id ? await ask(c, 'getChatMember', { user_id: id }) : null;
  return m ? Object.keys(RIGHTS).filter((k) => !m[k]).map((k) => RIGHTS[k]) : null;
}

async function subscribers(c, now) {
  const n = await ask(c, 'getChatMemberCount');
  if (!Number.isInteger(n)) return 'нет данных';
  const ago = async (days) => {
    const v = await getSetting(c.db, `subs:${pragueDate(now - days * 86400_000)}`);
    return v === null ? null : n - Number(v);
  };
  const sign = (x) => (x > 0 ? `+${x}` : String(x));
  const [day, week] = [await ago(1), await ago(7)];
  const parts = [day === null ? null : `${sign(day)} за день`, week === null ? null : `${sign(week)} за неделю`].filter(Boolean);
  return `${n}${parts.length ? ` (${parts.join(', ')})` : ''}`;
}

// ---------- screens ----------
const HOME = [{ text: '← Назад', callback_data: 'm:home' }];

async function homeScreen(c, now) {
  const { db, env } = c;
  const [chat, subs, missing, theme, auto, paused] = [
    await ask(c, 'getChat'), await subscribers(c, now), await missingRights(c),
    await currentTheme(db), await getSetting(db, 'theme_auto'), await getSetting(db, 'paused'),
  ];
  const season = seasonFor(now);
  const on = env.PUBLISH_ENABLED === 'true' && paused !== '1';
  const lines = [
    chat ? chat.title : 'Канал: нет данных',
    '',
    `Подписчики: ${subs}`,
    `Дизайн: ${THEMES[theme].name}${season === theme ? '' : `, по календарю ${THEMES[season].name}`}`,
    `Смена по сезону: ${auto === '1' ? 'сама' : 'спрашиваю вас'}`,
    `Публикации: ${on ? 'включены' : 'на паузе'}`,
  ];
  if (missing === null) lines.push('Права бота: нет данных');
  else if (missing.length) lines.push(`Боту не хватает прав: ${missing.join(', ')}`);
  return {
    text: lines.join('\n'),
    keyboard: [
      [{ text: ALL_BUTTON, callback_data: 'm:all' }],
      [{ text: '🎨 Дизайн', callback_data: 'm:themes' }, { text: '📌 Посты', callback_data: 'm:posts' }],
      [{ text: '🗓 Очередь', callback_data: 'm:queue' }, { text: '📊 Сводка', callback_data: 'm:stats' }],
      [{ text: '🧩 Рубрики и опросы', callback_data: 'm:rubrics' }],
      [{ text: on ? '⏸ Пауза' : '▶️ Включить', callback_data: on ? 'm:pause' : 'm:resume' }, { text: '🔄 Обновить', callback_data: 'm:home' }],
    ],
  };
}

async function themesScreen(c) {
  const theme = await currentTheme(c.db);
  const auto = (await getSetting(c.db, 'theme_auto')) === '1';
  const when = (t) => (t.from ? `, ${t.from.slice(3)}.${t.from.slice(0, 2)}–${t.to.slice(3)}.${t.to.slice(0, 2)}` : '');
  return {
    text: 'Выберите дизайн. Сначала покажу, как будет, и ничего не изменю без вашего «Включить».',
    keyboard: [
      ...Object.entries(THEMES).map(([k, t]) => [{ text: `${k === theme ? '✓ ' : ''}${t.mark} ${t.name}${when(t)}`, callback_data: `m:theme-${k}` }]),
      [{ text: auto ? 'Снова спрашивать меня' : 'Менять по сезону самому', callback_data: auto ? 'm:auto-off' : 'm:auto-on' }],
      HOME,
    ],
  };
}

async function postsScreen(c) {
  const rows = (await c.db.prepare("SELECT body, published_msg FROM drafts WHERE status='PUBLISHED' AND published_msg IS NOT NULL ORDER BY published_msg DESC LIMIT 6").all()).results;
  const label = (b) => b.replace(/<[^>]+>/g, '').split('\n')[0].slice(0, 40);
  return {
    text: rows.length ? 'Последние посты, которые вышли через бота:' : 'Через бота постов ещё не было.',
    keyboard: [
      ...rows.map((r) => [{ text: label(r.body), callback_data: `m:post-${r.published_msg}` }]),
      ...(rows.length ? [[{ text: 'Снять закреп', callback_data: 'm:unpin' }]] : []),
      HOME,
    ],
  };
}

async function postScreen(c, msg) {
  const r = await c.db.prepare("SELECT body FROM drafts WHERE published_msg=? AND status='PUBLISHED'").bind(msg).first();
  if (!r) return { text: 'Этого поста уже нет в списке.', keyboard: [HOME] };
  return {
    text: plainOf(r.body).slice(0, 600) || 'фото без подписи',
    keyboard: [[{ text: '📌 Закрепить', callback_data: `m:pin-${msg}` }, { text: '🗑 Удалить', callback_data: `m:del-${msg}` }], [{ text: '← К постам', callback_data: 'm:posts' }]],
  };
}

// Posts approved for later. Cancelling one only takes it off the queue; nothing has been sent yet.
async function queueScreen(c) {
  const rows = (await c.db.prepare("SELECT id, body, publish_at FROM drafts WHERE status='APPROVED' ORDER BY publish_at LIMIT 8").all()).results;
  if (!rows.length) return { text: 'Очередь пуста.', keyboard: [HOME] };
  const line = (r, i) => `${i + 1}. ${pragueTime(r.publish_at)}  ${plainOf(r.body).split('\n')[0].slice(0, 60) || 'фото без подписи'}`;
  return {
    text: `В очереди (время по Праге):\n\n${rows.map(line).join('\n')}`,
    keyboard: [...rows.map((r, i) => [{ text: `✖ Отменить ${i + 1}`, callback_data: `m:drop-${r.id.toLowerCase()}` }]), HOME],
  };
}

async function baseLook(c) {
  const saved = parse(await getSetting(c.db, 'base_look'));
  if (saved) return saved;
  const chat = await ask(c, 'getChat');
  return chat ? readLook(chat) : null;
}

function themePreview(env, key, look, nonce, intro) {
  return toOwner(env, undefined, {
    photo: `${new URL(env.WEBHOOK_URL).origin}/media/${look.photo}`,
    caption: `${intro}\n\nНазвание: ${look.title}\n\nОписание: ${look.about || 'пустое'}\n\nАватар: на картинке.`,
    reply_markup: { inline_keyboard: [okRow('Включить', nonce)] },
  });
}

// Outbox rows that put a theme on the channel. `cond` keeps them out unless the owner's tap was accepted.
function applyStmts(db, env, id, key, look, now, cond, cp) {
  const chat_id = env.CHANNEL_ID;
  return [
    outboxStmt(db, `${id}:photo`, 'setChatPhoto', { chat_id, photo: `asset:${look.photo}` }, SAFE, now, null, cond, cp),
    outboxStmt(db, `${id}:title`, 'setChatTitle', { chat_id, title: look.title }, SAFE, now, null, cond, cp),
    outboxStmt(db, `${id}:about`, 'setChatDescription', { chat_id, description: look.about }, SAFE, now, null, cond, cp),
  ];
}

// ---------- everything that waits, in one screen ----------
export const ALL_BUTTON = '📋 Все на одобрение';
const ALL_MAX = 10;
const DRAFT_DAYS = 3; // same 72 h life as desk.js DRAFT_TTL_MS
const slotFrom = (now) => pragueAt(now, pragueAt(now, 0, SLOT_HOUR) > now ? 0 : 1, SLOT_HOUR);
const titleOf = (r) => (r.kind === 'poll' ? `Опрос: ${plainOf(r.body).split('\n')[0]}` : plainOf(r.body).split('\n')[0]).slice(0, 48) || 'фото без подписи';

// The set on screen is pinned by a hash of its ids: a tap never decides a draft the owner has not been shown.
async function waiting(c, now) {
  const rows = (await c.db.prepare(`SELECT id, kind, body, publish_at FROM drafts WHERE status='PENDING' AND created_at >= ? ORDER BY publish_at IS NULL, publish_at, created_at LIMIT ${ALL_MAX}`)
    .bind(new Date(now - DRAFT_DAYS * 86400_000).toISOString()).all()).results;
  // A post without a future time goes to the next evening slot, the same rule as the single button.
  const list = rows.map((r) => ({ ...r, at: new Date(r.publish_at && Date.parse(r.publish_at) > now ? Date.parse(r.publish_at) : slotFrom(now)).toISOString() }));
  const key = (await sha256(list.map((r) => `${r.id}@${r.at}`).join(','))).slice(0, 10);
  return { list, key };
}

async function allScreen(c, now) {
  const { list, key } = await waiting(c, now);
  if (!list.length) return { text: 'Сейчас одобрять нечего.', keyboard: [HOME] };
  const lines = list.map((r, i) => `${i + 1}. ${pragueTime(r.at)}  ${titleOf(r)}`);
  return {
    text: `Ждут вашего решения: ${list.length} (время по Праге)\n\n${lines.join('\n')}`,
    keyboard: [
      [{ text: `✅ Принять все (${list.length})`, callback_data: `m:allok-${key}` }],
      [{ text: `✖ Отклонить все (${list.length})`, callback_data: `m:allno-${key}` }],
      HOME,
    ],
  };
}

// ---------- owner input ----------
// Returns the statements for this update, or null when it is not about channel control.
export async function channelPlan(kind, data, uid, c, now) {
  const { db, env } = c;
  const prev = await lastAudit(db);
  const audit = (action, detail, cond, cp) => auditRow(prev.hash, prev.seq + 1, new Date(now).toISOString(), 'owner', action, null, detail).then((r) => auditStmt(db, r, cond, cp));

  // "Channel photo changed", "message pinned" and similar lines clutter the channel.
  if (kind === 'service') {
    return [
      outboxStmt(db, `${uid}:svc`, 'deleteMessage', { chat_id: env.CHANNEL_ID, message_id: data.msg }, SAFE, now),
      doneStmt(db, uid, "'applied'"),
    ];
  }

  if (kind === 'owner_msg') {
    const text = (data.text || '').trim();
    const word = text === ALL_BUTTON ? [text, 'all'] : /^\/(start|panel|menu|stats|queue|all)$/.exec(text);
    if (!word) return null;
    const s = word[1] === 'all' ? await allScreen(c, now)
      : word[1] === 'stats' ? { text: await summaryText(c, await subscribers(c, now)), keyboard: [HOME] }
      : word[1] === 'queue' ? await queueScreen(c) : await homeScreen(c, now);
    return [
      outboxStmt(db, `${uid}:panel`, 'sendMessage', toOwner(env, s.text, { reply_markup: { inline_keyboard: s.keyboard } }), SAFE, now),
      doneStmt(db, uid, "'applied'"),
    ];
  }
  if (kind !== 'callback') return null;

  const ack = (text, cond, cp) => outboxStmt(db, `${uid}:ack`, 'answerCallbackQuery', { callback_query_id: data.cq_id, ...(text ? { text } : {}) }, SAFE, now, null, cond, cp);
  const show = (s) => outboxStmt(db, `${uid}:screen`, 'editMessageText',
    { chat_id: Number(env.OWNER_USER_ID), message_id: data.mid, text: s.text, reply_markup: { inline_keyboard: s.keyboard } }, SAFE, now);
  const dropButtons = (cond, cp) => outboxStmt(db, `${uid}:strip`, 'editMessageReplyMarkup',
    { chat_id: Number(env.OWNER_USER_ID), message_id: data.mid, reply_markup: { inline_keyboard: [] } }, SAFE, now, null, cond, cp);

  const menu = /^m:([a-z]+)(?:-([a-z0-9]+))?$/.exec(data.data || '');
  if (menu) {
    const [, op, arg] = menu;
    const confirm = async (action, value, question, button) => {
      const nonce = await nonceFor(env, uid, 'pending');
      return [
        pendingStmt(db, action, value, nonce, now), ack(),
        outboxStmt(db, `${uid}:ask`, 'sendMessage', toOwner(env, question, { reply_markup: { inline_keyboard: [okRow(button, nonce)] } }), SAFE, now),
        doneStmt(db, uid, "'applied'"),
      ];
    };
    const screen = async (s, extra = []) => [...extra, ack(), show(s), doneStmt(db, uid, "'applied'")];
    if (op === 'home') return screen(await homeScreen(c, now));
    if (op === 'themes') return screen(await themesScreen(c));
    if (op === 'posts') return screen(await postsScreen(c));
    if (op === 'all') return screen(await allScreen(c, now));
    if (op === 'allok' || op === 'allno' || op === 'allx') {
      const { list, key } = await waiting(c, now);
      if (!list.length || key !== arg) return screen(await allScreen(c, now), []);
      if (op === 'allno') {
        return screen({
          text: `Отклонить все ${list.length}? Они не выйдут.`,
          keyboard: [[{ text: `Да, отклонить ${list.length}`, callback_data: `m:allx-${key}` }], [{ text: '← Не отклонять', callback_data: 'm:all' }]],
        });
      }
      const yes = op === 'allok';
      const ts = new Date(now).toISOString();
      const mark = `EXISTS (SELECT 1 FROM drafts WHERE last_update_id=? AND id IN (${list.map(() => '?').join(',')}))`;
      const mp = [uid, ...list.map((r) => r.id)];
      const change = (r) => (yes
        ? db.prepare("UPDATE drafts SET status='APPROVED', nonce=NULL, publish_at=?, decided_at=?, last_update_id=? WHERE id=? AND status='PENDING'").bind(r.at, ts, uid, r.id)
        : db.prepare("UPDATE drafts SET status='REJECTED', nonce=NULL, decided_at=?, last_update_id=? WHERE id=? AND status='PENDING'").bind(ts, uid, r.id));
      const done = yes
        ? `Принято: ${list.length}. Выйдут сами:\n\n${list.map((r) => `${pragueTime(r.at)}  ${titleOf(r)}`).join('\n')}\n\nОтменить: /panel, «Очередь».`
        : `Отклонено: ${list.length}. Эти посты не выйдут.`;
      return [
        ...list.map(change),
        ack(yes ? 'Принято' : 'Отклонено', mark, mp),
        show({ text: done, keyboard: [HOME] }),
        await audit(yes ? 'approve_all' : 'reject_all', { ids: list.map((r) => r.id) }, mark, mp),
        doneStmt(db, uid, `CASE WHEN ${mark} THEN 'applied' ELSE 'noop' END`, mp),
      ];
    }
    if (op === 'queue') return screen(await queueScreen(c));
    if (op === 'stats') return screen({ text: await summaryText(c, await subscribers(c, now)), keyboard: [HOME] });
    if (op === 'rubrics') return screen({ text: RUBRIC_HELP, keyboard: [HOME] });
    if (op === 'drop' && /^[a-z0-9]+$/.test(arg || '')) {
      const mark = 'EXISTS (SELECT 1 FROM drafts WHERE id=? AND last_update_id=?)';
      const mp = [arg, uid];
      return [
        db.prepare("UPDATE drafts SET status='REJECTED', decided_at=?, last_update_id=? WHERE id=? AND status='APPROVED'").bind(new Date(now).toISOString(), uid, arg),
        ack('Отменено, пост не выйдет', mark, mp),
        outboxStmt(db, `${uid}:ack`, 'answerCallbackQuery', { callback_query_id: data.cq_id, text: 'Этого поста уже нет в очереди' }, SAFE, now, null, 'NOT ' + mark, mp),
        dropButtons(mark, mp),
        await audit('queue_cancel', { id: arg }, mark, mp),
        doneStmt(db, uid, `CASE WHEN ${mark} THEN 'applied' ELSE 'noop' END`, mp),
      ];
    }
    if (op === 'post' && /^\d+$/.test(arg)) return screen(await postScreen(c, Number(arg)));
    if (op === 'pause' || op === 'resume') {
      return [
        setStmt(db, 'paused', op === 'pause' ? '1' : '0'),
        ack(op === 'pause' ? 'Пауза: в канале ничего не изменится' : 'Публикации включены'),
        outboxStmt(db, `${uid}:reply`, 'sendMessage', toOwner(env, op === 'pause' ? 'Пауза включена. Новые посты и смена дизайна ждут. /panel, чтобы вернуть.' : 'Публикации включены.'), SAFE, now),
        await audit(op, null), doneStmt(db, uid, "'applied'"),
      ];
    }
    if (op === 'theme' && Object.hasOwn(THEMES, arg)) {
      const base = await baseLook(c);
      if (!base) return [ack('Telegram не отдал данные канала. Попробуйте ещё раз.'), doneStmt(db, uid, "'noop'")];
      const nonce = await nonceFor(env, uid, 'pending');
      return [
        pendingStmt(db, 'theme', arg, nonce, now), ack(),
        outboxStmt(db, `${uid}:ask`, 'sendPhoto', themePreview(env, arg, lookOf(arg, base), nonce, `Дизайн «${THEMES[arg].name}»`), SAFE, now),
        doneStmt(db, uid, "'applied'"),
      ];
    }
    if (op === 'auto' && arg === 'on') return confirm('auto', '1', 'Менять дизайн по календарю без вопросов? Начну с текущего сезона. Меняются аватар, название и описание, о каждой смене напишу.', 'Да, менять');
    if (op === 'auto' && arg === 'off') return [setStmt(db, 'theme_auto', '0'), ack('Буду спрашивать вас'), await audit('theme_auto', { on: false }), doneStmt(db, uid, "'applied'")];
    if (op === 'pin' && /^\d+$/.test(arg)) return confirm('pin', arg, `Закрепить пост №${arg}? Подписчики не получат уведомление.`, 'Закрепить');
    if (op === 'del' && /^\d+$/.test(arg)) return confirm('del', arg, `Удалить пост №${arg} из канала? Вернуть его нельзя.`, 'Удалить');
    if (op === 'unpin') return confirm('unpin', '', 'Снять последний закреплённый пост? Сам пост останется.', 'Снять');
    return [ack('Кнопка не работает'), doneStmt(db, uid, "'rejected'")];
  }

  const tap = /^([kn]):([0-9a-f]{12})$/.exec(data.data || '');
  if (!tap) return null;
  const [action, arg, nonce, exp] = ((await getSetting(db, 'pending')) || '').split('|');
  if (nonce !== tap[2] || Number(exp) < now) return [ack('Кнопка устарела. Откройте /panel'), dropButtons(), doneStmt(db, uid, "'noop'")];
  // The pending row is taken with its exact value, and everything below runs only if this update took it.
  const mark = "EXISTS (SELECT 1 FROM settings WHERE key='pending' AND value=?)";
  const mp = [`taken:${uid}`];
  const take = db.prepare("UPDATE settings SET value=? WHERE key='pending' AND value=?").bind(mp[0], [action, arg, nonce, exp].join('|'));
  const finish = doneStmt(db, uid, `CASE WHEN ${mark} THEN 'applied' ELSE 'noop' END`, mp);
  if (tap[1] === 'n') return [take, ack('Хорошо, не трогаю'), dropButtons(mark, mp), await audit('declined', { action, arg }, mark, mp), finish];

  const setIf = (key, value) => db.prepare(`INSERT INTO settings (key, value) SELECT ?,? WHERE ${mark} ON CONFLICT(key) DO UPDATE SET value=excluded.value`).bind(key, value, ...mp);
  const toChannel = (method, payload) => outboxStmt(db, `${uid}:do`, method, { chat_id: env.CHANNEL_ID, ...payload }, SAFE, now, null, mark, mp);
  let work;
  if (action === 'theme') {
    const base = await baseLook(c);
    if (!base) return [ack('Telegram не отдал данные канала. Попробуйте ещё раз.'), doneStmt(db, uid, "'noop'")];
    work = [setIf('base_look', JSON.stringify(base)), setIf('theme', arg), ...applyStmts(db, env, String(uid), arg, lookOf(arg, base), now, mark, mp)];
  } else if (action === 'auto') work = [setIf('theme_auto', arg), setIf('season_seen', '')]; // the current season is applied too
  else if (action === 'pin') work = [toChannel('pinChatMessage', { message_id: Number(arg), disable_notification: true })];
  else if (action === 'unpin') work = [toChannel('unpinChatMessage', {})];
  else if (action === 'del') work = [toChannel('deleteMessage', { message_id: Number(arg) })];
  else return [ack('Кнопка не работает'), doneStmt(db, uid, "'rejected'")];
  return [take, ...work, ack('Делаю. Если что-то не выйдет, напишу.'), dropButtons(mark, mp), await audit(`channel_${action}`, { arg }, mark, mp), finish];
}

// ---------- cron ----------
// Once a day from 09:00 Prague (winter time): on a season change offer the new look, or apply it in auto mode.
export async function seasonTick(c) {
  const { db, env } = c;
  const now = c.now();
  if (new Date(now).getUTCHours() < 8 || !env.WEBHOOK_URL) return 'wait';
  const season = seasonFor(now);
  if ((await getSetting(db, 'season_seen')) === season) return 'same';
  const theme = await currentTheme(db);
  if (theme === season) { await setStmt(db, 'season_seen', season).run(); return 'already'; }
  const base = await baseLook(c);
  if (!base) return 'no-data'; // season_seen is unchanged, so the next run tries again
  const look = lookOf(season, base);
  const day = pragueDate(now);
  const prev = await lastAudit(db);
  const audit = async (action) => auditStmt(db, await auditRow(prev.hash, prev.seq + 1, new Date(now).toISOString(), 'cron', action, null, { season }));
  if ((await getSetting(db, 'theme_auto')) === '1') {
    await db.batch([
      setStmt(db, 'season_seen', season), setStmt(db, 'base_look', JSON.stringify(base)), setStmt(db, 'theme', season),
      ...applyStmts(db, env, `season:${day}`, season, look, now),
      outboxStmt(db, `season:${day}:note`, 'sendMessage', toOwner(env, `Новый сезон: включаю дизайн «${THEMES[season].name}». Вернуть другой можно в /panel.`), SAFE, now),
      await audit('season_auto'),
    ]);
    return 'applied';
  }
  const nonce = await nonceFor(env, `season:${day}`, season);
  await db.batch([
    setStmt(db, 'season_seen', season), pendingStmt(db, 'theme', season, nonce, now),
    outboxStmt(db, `season:${day}:ask`, 'sendPhoto', themePreview(env, season, look, nonce, `Сезон сменился. Предлагаю дизайн «${THEMES[season].name}»`), SAFE, now),
    await audit('season_offer'),
  ]);
  return 'offered';
}

// The same summary once a week, Sunday from 19:00 Prague, after the evening post. The week is marked in the batch that queues the message.
export async function weeklySummary(c) {
  const { db, env } = c;
  const now = c.now();
  const day = pragueDate(now);
  if (new Date(`${day}T12:00:00Z`).getUTCDay() !== 0 || now < pragueAt(now, 0, 19)) return 'wait';
  if ((await getSetting(db, 'summary_week')) === day) return 'same';
  const text = await summaryText(c, await subscribers(c, now));
  await db.batch([setStmt(db, 'summary_week', day), outboxStmt(db, `summary:${day}`, 'sendMessage', toOwner(env, text), SAFE, now)]);
  return 'sent';
}

// Compares the channel with the last check and tells the owner about changes that did not go through this bot.
export async function watchChannel(c) {
  const { db, env } = c;
  const now = c.now();
  const chat = await ask(c, 'getChat');
  if (!chat) return 'no-data';
  const seen = readLook(chat);
  const old = parse(await getSetting(db, 'channel_seen'));
  const stmts = [setStmt(db, 'channel_seen', JSON.stringify({ ...seen, at: now }))];
  const members = await ask(c, 'getChatMemberCount');
  if (Number.isInteger(members)) stmts.push(setStmt(db, `subs:${pragueDate(now)}`, String(members)));
  const foreign = [];
  if (old) {
    for (const [field, method] of Object.entries(LOOK_METHODS)) {
      if (old[field] === seen[field]) continue;
      const own = await db.prepare("SELECT 1 AS y FROM outbox WHERE method=? AND status IN ('SENDING','SENT') AND sending_at >= ? LIMIT 1")
        .bind(method, new Date(old.at).toISOString()).first();
      if (!own) foreign.push(field);
    }
  }
  if (foreign.length) {
    const names = { title: 'название', about: 'описание', photo: 'аватар' };
    const detail = foreign.filter((f) => f !== 'photo').map((f) => `\n\nБыло: ${old[f] || 'пусто'}\nСтало: ${seen[f] || 'пусто'}`).join('');
    stmts.push(outboxStmt(db, `watch:${now}`, 'sendMessage', toOwner(env, `В канале изменили не через бота: ${foreign.map((f) => names[f]).join(', ')}. Если это не вы, проверьте администраторов канала.${detail}`), SAFE, now));
    // With the base look on, the owner's own new wording becomes the base for the next seasons.
    const base = parse(await getSetting(db, 'base_look'));
    if (base && (await currentTheme(db)) === 'base') stmts.push(setStmt(db, 'base_look', JSON.stringify(seen)));
  }
  await db.batch(stmts);
  return foreign.length ? 'changed' : 'ok';
}
