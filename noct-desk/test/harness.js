// Local test harness. EMULATION ONLY: D1 is emulated with node:sqlite, Telegram with a fake client.
// Passing tests here do NOT prove behaviour on Cloudflare D1 or the real Telegram Bot API.
import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
import { handleWebhook, processUpdate, drainOutbox, cron } from '../src/desk.js';

class Stmt {
  constructor(d1, sql, params = []) { this.d1 = d1; this.sql = sql; this.params = params; }
  bind(...p) { return new Stmt(this.d1, this.sql, p); }
  _exec() {
    this.d1._maybeFail('run', this.sql);
    const r = this.d1.raw.prepare(this.sql).run(...this.params);
    return { meta: { changes: Number(r.changes) } };
  }
  async run() {
    const h = (this.d1.runHooks || []).find((x) => x.match.test(this.sql));
    if (h) { this.d1.runHooks = this.d1.runHooks.filter((x) => x !== h); await h.fn(); }
    return this._exec();
  }
  async first() {
    const h = (this.d1.readHooks || []).find((x) => x.match.test(this.sql));
    if (h) { this.d1.readHooks = this.d1.readHooks.filter((x) => x !== h); await h.fn(); }
    this.d1._maybeFail('read', this.sql); return this.d1.raw.prepare(this.sql).get(...this.params) ?? null;
  }
  async all() { this.d1._maybeFail('read', this.sql); return { results: this.d1.raw.prepare(this.sql).all(...this.params) }; }
}

export class FakeD1 {
  constructor() {
    this.raw = new DatabaseSync(':memory:');
    this.raw.exec(readFileSync(new URL('../schema.sql', import.meta.url), 'utf8'));
    this.faults = []; // {op:'run'|'read'|'batch'|'stmt', match:RegExp, times:n}
  }
  prepare(sql) { return new Stmt(this, sql); }
  fail(op, match = /.*/, times = 1) { this.faults.push({ op, match, times }); }
  _maybeFail(op, sql) {
    const f = this.faults.find((x) => x.op === op && x.times > 0 && x.match.test(sql));
    if (f) { f.times--; throw new Error(`injected ${op} fault`); }
  }
  // Test hook: run `fn` (e.g. a whole second cron) right before the next matching batch commits. This forces the
  // worst interleaving of two concurrent workers: both have read the same state, the other one commits first.
  // Same, but right before the next matching single-row read (e.g. the audit tail read): the other worker commits
  // between this worker's state SELECT and its audit-seq read, so no PRIMARY KEY conflict can mask a duplicate.
  interleaveRead(match, fn) { this.readHooks = [...(this.readHooks || []), { match, fn }]; }
  // Right before the next matching single-row write. A hook that never resolves models a process killed at that point.
  interleaveRun(match, fn) { this.runHooks = [...(this.runHooks || []), { match, fn }]; }
  interleave(match, fn) { this.hooks = [...(this.hooks || []), { match, fn }]; }
  async batch(stmts) {
    const sql = stmts.map((s) => s.sql).join(';');
    const h = (this.hooks || []).find((x) => x.match.test(sql));
    if (h) { this.hooks = this.hooks.filter((x) => x !== h); await h.fn(); }
    this._maybeFail('batch', stmts.map((s) => s.sql).join(';'));
    this.raw.exec('BEGIN');
    try {
      const out = stmts.map((s) => { this._maybeFail('stmt', s.sql); return s._exec(); }); // 'stmt': fault mid-batch -> ROLLBACK
      this.raw.exec('COMMIT');
      return out;
    } catch (e) { this.raw.exec('ROLLBACK'); throw e; }
  }
  q(sql, ...p) { return this.raw.prepare(sql).all(...p); }
  one(sql, ...p) { return this.raw.prepare(sql).get(...p); }
}

export const OWNER = 1001;
export const CHANNEL = -100777;
export const SECRET = 'test_secret_ABC-123';

export function makeEnv(over = {}) {
  return { OWNER_USER_ID: String(OWNER), CHANNEL_ID: String(CHANNEL), PUBLISH_ENABLED: 'true', BOT_ENABLED: 'true', SETUP_MODE: 'false', WEBHOOK_SECRET: SECRET, HMAC_KEY: 'hmac-test-key', ...over };
}

export function makeDesk({ env = makeEnv(), tg } = {}) {
  let background = true;
  const db = new FakeD1();
  let clock = Date.parse('2026-12-20T10:00:00Z');
  const calls = [];
  let msgId = 500;
  const behaviour = tg || (() => ({ ok: true, result: { message_id: ++msgId } }));
  const pending = [];
  const c = {
    env, db,
    now: () => clock,
    waitUntil: (fn) => { if (background) pending.push(fn()); },
    tg: async (method, payload) => { calls.push({ method, payload }); return behaviour(method, payload, calls); },
  };
  let uid = 9000;
  const api = {
    c, db, env, calls,
    advance(ms) { clock += ms; },
    setNow(iso) { clock = Date.parse(iso); },
    async flush() { while (pending.length) await pending.shift(); },
    dropPending() { pending.length = 0; },
    noBackground() { background = false; },
    withBackground() { background = true; },
    nextUid() { return ++uid; },
    async send(update, { secret = SECRET, flush = true } = {}) {
      const req = new Request('https://desk.example/telegram', {
        method: 'POST',
        headers: secret === null ? {} : { 'X-Telegram-Bot-Api-Secret-Token': secret },
        body: JSON.stringify(update),
      });
      const res = await handleWebhook(req, c);
      if (flush) await api.flush();
      return res;
    },
    ownerText(text, id = api.nextUid()) {
      return { update_id: id, message: { message_id: id, date: 0, chat: { id: OWNER, type: 'private' }, from: { id: OWNER }, text } };
    },
    press(data, { from = OWNER, id = api.nextUid() } = {}) {
      return { update_id: id, callback_query: { id: `cq${id}`, from: { id: from }, data, message: { message_id: 1, chat: { id: from } } } };
    },
    channelPosts() { return calls.filter((x) => x.method === 'sendMessage' && String(x.payload.chat_id) === String(CHANNEL)); },
    toOwner() { return calls.filter((x) => x.method === 'sendMessage' && String(x.payload.chat_id) === String(OWNER)); },
    lastButtons() {
      const m = [...api.toOwner()].reverse().find((x) => x.payload.reply_markup);
      return m ? m.payload.reply_markup.inline_keyboard[0].map((b) => b.callback_data) : [];
    },
    async cron() { return cron(c); },
    processUpdate: (id) => processUpdate(id, c),
    drain: () => drainOutbox(c),
    draft(id) { return db.one('SELECT * FROM drafts WHERE id=?', id); },
    // helper: create draft and go through approve + confirm
    async approveFlow(text = 'CASE FILE #001 test post') {
      await api.send(api.ownerText(text));
      const d = db.one('SELECT id FROM drafts ORDER BY created_at DESC, rowid DESC LIMIT 1');
      await api.send(api.press(api.lastButtons()[0]));
      await api.send(api.press(api.lastButtons()[0]));
      return d.id;
    },
  };
  return api;
}
