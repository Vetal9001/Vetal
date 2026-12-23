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
  '',
  'Загадка с ответом: поставьте * перед верным вариантом, по желанию добавьте строку с = (пояснение):',
  '/poll How many sets of prints?',
  '6 or 7',
  '*8 or 9',
  '= It is on NOCT’s board at 0:24.',
  'Когда опрос выйдет, пришлю пост с ответом на одобрение: на следующий день в 18:00.',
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
// A "*" marks the right option and "=" lines explain it: they make the answer post and are not part of the poll.
export function pollDraft(rest) {
  const all = lines(rest);
  const why = all.filter((x) => x.startsWith('=')).map((x) => x.slice(1).trim()).filter(Boolean);
  const [q, ...marked] = all.filter((x) => !x.startsWith('='));
  const right = marked.filter((o) => o.startsWith('*'));
  const options = marked.map((o) => (o.startsWith('*') ? o.slice(1).trim() : o));
  if (!q || options.length < 2 || options.length > 10 || options.some((o) => !o)) return { error: 'Опрос: вопрос и от 2 до 10 вариантов, каждый с новой строки.' };
  if (q.length > 300 || options.some((o) => o.length > 100) || why.join('\n').length > 1000) return { error: 'Слишком длинно: вопрос до 300 знаков, вариант до 100, пояснение до 1000.' };
  if (right.length > 1) return { error: 'Отметьте * только один верный вариант.' };
  if (why.length && !right.length) return { error: 'Есть пояснение, но не отмечен верный вариант: поставьте * перед ним.' };
  return {
    body: [q, ...options].map(escapeHtml).join('\n'),
    answer: right.length ? answerPost(q, right[0].slice(1).trim(), why) : null,
  };
}

// The one fixed look of every answer post.
export function answerPost(question, answer, why = []) {
  return [
    '✅ <b>The answer</b>',
    escapeHtml(question),
    `<b>${escapeHtml(answer)}</b>`,
    why.length ? why.map(escapeHtml).join('\n') : null,
    '— NOCT #CaseFile #Answer',
  ].filter(Boolean).join('\n\n');
}
