// NF-01: count D1 query calls the way Cloudflare counts them against "queries per Worker invocation" (50 on Free).
// https://developers.cloudflare.com/d1/platform/limits/ : "a db.batch() call counts as a single query".
//   single  = one call of first() / all() / run() / raw() / exec()
//   batch   = one call of db.batch(), whatever the number of statements
//   total   = single + batch          <- this is what the limit applies to
//   batchStatements is an extra metric only and never part of total.
// A call that throws is still a call and stays counted. With { limit }, the call that would exceed it is refused
// before it reaches the database. One counter object = one invocation: create a new one per invocation.
export const FREE_QUERIES_PER_INVOCATION = 50;

export class QueryLimitError extends Error {}

export function countQueries(db, { limit = Infinity } = {}) {
  const c = { single: 0, batch: 0, batchStatements: 0, errors: 0, refused: 0, get total() { return this.single + this.batch; } };
  const call = async (kind, fn) => {
    if (c.total + 1 > limit) { c.refused++; throw new QueryLimitError(`D1 query limit ${limit} per invocation reached`); }
    c[kind]++;
    try { return await fn(); } catch (e) { c.errors++; throw e; }
  };
  const wrap = (s) => ({
    raw_: s,
    bind: (...p) => wrap(s.bind(...p)),
    first: (...a) => call('single', () => s.first(...a)),
    all: () => call('single', () => s.all()),
    run: () => call('single', () => s.run()),
    raw: (...a) => call('single', () => s.raw(...a)),
  });
  const counted = {
    prepare: (sql) => wrap(db.prepare(sql)),
    batch: (stmts) => call('batch', () => { c.batchStatements += stmts.length; return db.batch(stmts.map((x) => x.raw_)); }),
    exec: (sql) => call('single', () => db.exec(sql)),
  };
  return { db: counted, count: c };
}
