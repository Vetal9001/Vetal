// Per-Worker-invocation D1 query budget. Cloudflare Free allows 50 query API calls per invocation;
// keep a five-call safety margin and count db.batch() as one call (not its SQL statement count).
export const D1_FREE_QUERY_LIMIT = 50;
export const D1_QUERY_BUDGET = 45;

export class D1BudgetExceeded extends Error {
  constructor(limit) {
    super(`D1 query budget ${limit} per Worker invocation reached`);
    this.name = 'D1BudgetExceeded';
    this.limit = limit;
  }
}

export function withD1Budget(db, { limit = D1_QUERY_BUDGET, counter = null } = {}) {
  const count = counter || {
    single: 0,
    batch: 0,
    batchStatements: 0,
    errors: 0,
    refused: 0,
    get total() { return this.single + this.batch; },
    limit,
    get remaining() { return this.limit - this.total; },
  };

  const call = async (kind, fn, statementCount = 0) => {
    if (count.total + 1 > limit) {
      count.refused++;
      throw new D1BudgetExceeded(limit);
    }
    count[kind]++;
    if (kind === 'batch') count.batchStatements += statementCount;
    try {
      return await fn();
    } catch (error) {
      count.errors++;
      throw error;
    }
  };

  const wrapStatement = (statement) => ({
    raw_: statement,
    bind: (...params) => wrapStatement(statement.bind(...params)),
    first: (...args) => call('single', () => statement.first(...args)),
    all: (...args) => call('single', () => statement.all(...args)),
    run: (...args) => call('single', () => statement.run(...args)),
    raw: (...args) => call('single', () => statement.raw(...args)),
  });

  const wrapped = {
    prepare: (...args) => wrapStatement(db.prepare(...args)),
    batch: (statements) => call(
      'batch',
      () => db.batch(statements.map((statement) => statement.raw_ || statement)),
      statements.length,
    ),
    exec: (...args) => call('single', () => db.exec(...args)),
  };

  // Keep the same counter if a caller opens a D1 session.
  if (typeof db.withSession === 'function') {
    wrapped.withSession = (...args) => withD1Budget(db.withSession(...args), { limit, counter: count }).db;
  }

  return { db: wrapped, count };
}
