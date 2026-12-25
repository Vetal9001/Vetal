// Test adapter for the production D1 invocation budget. Keep measurements and production enforcement on one implementation.
import {
  withD1Budget,
  D1BudgetExceeded,
  D1_FREE_QUERY_LIMIT,
  D1_QUERY_BUDGET,
} from '../src/d1_budget.js';

export const FREE_QUERIES_PER_INVOCATION = D1_FREE_QUERY_LIMIT;
export const DEFAULT_D1_QUERY_BUDGET = D1_QUERY_BUDGET;
export { D1BudgetExceeded as QueryLimitError };

export function countQueries(db, { limit = Infinity } = {}) {
  return withD1Budget(db, { limit });
}
