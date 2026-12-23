// Ready formats for regular posts, and polls. The owner types plain lines on a phone; the bot adds the formatting.
import { escapeHtml } from './compose.js';

export const RUBRICS = {
  case: { emoji: '🗂', name: 'Дело', tag: '#CaseFile' },
  fact: { emoji: '🔎', name: 'Проверка факта', tag: '#FactCheck' },
  update: { emoji: '🆕', name: 'Новое по делу', tag: '#Update' },
};

export const RUBRIC_HELP = [
  'Рубрики. Первая строка команда, дальше по строке:',
  '',
  ...Object.entries(RUBRICS).map(([k, r]) => `/${k} — ${r.emoji} ${r.name}`),
  '',
  'Пример (можно с фото, тогда это подпись):',
  '/case',
  'The man on Somerton beach          ← заголовок',
  'No name. No wallet. One torn page. ← крючок',
  'He carried an unused train ticket. ← под «раскрыть»',
  '#SomertonMan                       ← свои теги, не обязательно',
  '',
  'Опрос:',
  '/poll Which case next?',
  'Mary Celeste',
  'Lead Masks',
  'Можно и обычным опросом Telegram, прямо боту.',
].join('\n');

const lines = (s) => s.split('\n').map((x) => x.trim()).filter(Boolean);

// Returns { error } or { html }. The signature gets the seasonal mark later, like every other post.
export function rubricPost(key, rest) {
  const r = RUBRICS[key];
  const all = lines(rest);
  const tags = [];
  while (all.length && /^(#[\p{L}\p{N}_]+\s*)+$/u.test(all[all.length - 1])) tags.unshift(...all.pop().split(/\s+/));
  const [title, hook, ...more] = all.map(escapeHtml);
  if (!hook) return { error: `Нужно хотя бы две строки после /${key}: заголовок и крючок. /templates покажет пример.` };
  return {
    html: [
      `${r.emoji} <b>${title}</b>`,
      hook,
      more.length ? `<blockquote expandable>${more.join('\n')}</blockquote>` : null,
      `— NOCT ${[...new Set([r.tag, ...tags.map(escapeHtml)])].join(' ')}`,
    ].filter(Boolean).join('\n\n'),
  };
}

// A poll draft is stored as escaped lines: the question first, then the options. Telegram's limits are checked here.
export function pollDraft(rest) {
  const [q, ...options] = lines(rest);
  if (!q || options.length < 2 || options.length > 10) return { error: 'Опрос: вопрос и от 2 до 10 вариантов, каждый с новой строки.' };
  if (q.length > 300 || options.some((o) => o.length > 100)) return { error: 'Слишком длинно: вопрос до 300 знаков, вариант до 100.' };
  return { body: [q, ...options].map(escapeHtml).join('\n') };
}
