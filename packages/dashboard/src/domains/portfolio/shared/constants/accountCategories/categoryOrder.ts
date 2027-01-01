// Fixed, code-controlled account categories (see account_groups.csv
// "category" column / src/ports/account_groups.py on the pipeline side).
// Display order used for sorting and as a fallback when assigning colors
// to literal account "type" values that don't have a dedicated color.
export const CATEGORY_ORDER: ReadonlyMap<string, number> = new Map([
  ['brokerage', 0],
  ['commodities', 1],
  ['private_equity', 2],
  ['employer_savings', 3],
  ['retirement', 4],
  ['savings', 5],
  ['checking', 6],
])
