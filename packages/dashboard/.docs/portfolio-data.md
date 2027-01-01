# Data contracts and allocation

[Dashboard architecture](../ARCHITECTURE.md)

## Change a field from producer to consumer

1. Locate the normalized output in the [pipeline](../../pipeline/ARCHITECTURE.md).
   Keep broker-specific parsing, transaction reconciliation, fees, FX and
   valuation there. A missing quote should remain visible as a data quality
   issue. A screen or monthly skill should never invent a replacement.
2. Register the URL in [endpoints.ts](../src/domains/portfolio/shared/apis/endpoints.ts).
   The registry uses Vite's base URL so the same code works under a demo subpath.
3. Pair a domain type with a Yup schema. For a position, check
   [RawPosition](../src/domains/portfolio/shared/types/rawPosition.type.ts)
   and [its schema](../src/domains/portfolio/shared/apis/schemas/portfolioCsvSchemas/rawPositionSchema.ts).
   Declare nullable numbers and calendar dates explicitly. Unknown columns
   are stripped during validation.
4. Use [parseCsv](../src/shared/csv/csvData/parseCsv.ts) in the owning query
   options. [loadCsv](../src/shared/csv/csvData/loadCsv.ts) deduplicates
   in-flight requests and rejects HTML and malformed CSV. TanStack Query owns
   the cache. Use [query keys](../src/domains/portfolio/shared/apis/queryKeys.ts)
   that include all inputs affecting the returned data. Normalize unordered
   selections before building keys.
5. Exercise the raw row, schema output, derived model and visible result
   with synthetic fixtures. Keep CSV validation enabled when checking the
   contract. The exact value `DEBUG=false` skips Yup tests while retaining
   casts and field mapping, including for worker CSVs. JSON validation is
   independent. See [CSV validation](../README.md#csv-validation).

## Account categories and asset classes

These dimensions answer separate questions. The account category describes
the container. The asset class describes how its value is allocated. Changing
one does not automatically populate the other.

- **Account category.** Coordinate the producer's account metadata with
  [ALL_ACCOUNT_CATEGORIES](../src/domains/portfolio/shared/types/accountCategory.type.ts)
  and its [schema](../src/domains/portfolio/shared/apis/schemas/portfolioCsvSchemas/accountCategorySchema.ts).
  Missing or blank metadata maps to `null`. Unknown nonempty values fail
  validation. Review [category ordering](../src/domains/portfolio/shared/constants/accountCategories/categoryOrder.ts),
  [wealth chart tones](../src/domains/portfolio/features/wealth/components/AccountTypeHistoryChart/constants/accountTones.ts)
  and [quantity visibility](../src/domains/portfolio/features/holdings/features/positions/helpers/transformers/shouldShowPositionQuantity.ts).
  Keep provider names out of these decisions.
- **Asset class.** Inspect the dated workbook mapping and the
  [allocation producer](../../pipeline/src/application/positions_allocation_report.py).
  The interactive allocation reads `positions_classe_by_isin.csv` alongside
  the other axes through [allocation query options](../src/domains/portfolio/shared/apis/queries/portfolioSourceQueries/portfolioAllocationQueryOptions.ts).
  Checking only the aggregate `positions_classe.csv` misses account-level
  issues. Preserve account, account type and the producer's instrument key,
  which can be synthetic for assets without an ISIN. Empty keys are filtered out.
- **New metadata.** The [allocation row schema](../src/domains/portfolio/shared/apis/schemas/portfolioCsvSchemas/allocationByIsinRowSchema.ts)
  treats columns outside its metadata set as allocation amounts. Update the
  metadata set for new identifiers to avoid interpreting text as numbers.

## Diagnose a missing slice

Trace one synthetic position through [scope preparation](../src/domains/portfolio/features/diversification/features/allocation/helpers/transformers/prepareAllocationScope.ts).
Test the full portfolio and a restricted account selection. Check the
[applicability policy](../src/domains/portfolio/shared/helpers/transformers/isAssetAnalysisApplicablePosition.ts)
for checking, savings and brokerage cash. Then inspect
[groupAllocationTail](../src/domains/portfolio/shared/helpers/transformers/groupAllocationTail.ts),
which feeds both pie and trend models. Small positive allocations can be
grouped. Pinned labels such as `commodities` stay visible. Review
[allocation colors](../src/domains/portfolio/shared/constants/portfolioCategoryTones/allocationTones.ts)
and the [small-slice regression test](../src/domains/portfolio/shared/helpers/transformers/groupAllocationTail.test.ts).
Verify that the grouped and visible amounts sum to the same scoped total.
