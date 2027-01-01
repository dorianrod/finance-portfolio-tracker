# React ownership and state

[Dashboard architecture](../ARCHITECTURE.md)

## Choose the owner

- [main.tsx](../src/main.tsx) installs the query client and Jotai provider.
  [The app shell](../src/app/) coordinates navigation, loading boundaries and
  panels. Keep portfolio data access and calculations in the domain.
- Start in the [feature](../src/domains/portfolio/features/) responsible for
  the user outcome. A positions-only quantity policy belongs in holdings →
  positions. Code used by positions and fund look-through can live in
  holdings' shared scope. Move it to
  [portfolio shared](../src/domains/portfolio/shared/) when sibling features
  across the domain use it. Keep [global shared](../src/shared/) independent
  of portfolio concepts.
- Use `@/` for imports rooted in `src/`. Keep public domain contracts in
  `types/*.type.ts`, prefer erased type imports, and handle unknown input
  at the boundary. Name helper files after their exported function. Use
  `helpers/transformers/` for domain selection, `helpers/presenters/` for
  presentation models and `helpers/formatters/` for display text.

## Trace a screen

1. [DashboardSources](../src/app/DashboardSources.feature.tsx) starts required
   batches in sibling Suspense boundaries. This lets navigation and filters
   stay mounted while data loads. Keep independently startable requests
   parallel. Read the nearby `@architecture-decision` comments before
   changing the loading lifecycle.
2. [AllocationPage](../src/domains/portfolio/features/diversification/features/allocation/pages/AllocationPage.feature.tsx)
   requires the [same cached source batch](../src/domains/portfolio/shared/apis/queries/useGetPortfolioSourcesQuery.ts)
   when mounted independently. A missing source must stay distinguishable
   from a portfolio with no holdings.
3. [useAllocationScope](../src/domains/portfolio/features/diversification/features/allocation/services/useAllocationScope.ts)
   combines source data with Jotai filters. Keep source snapshots in TanStack
   Query and user selections in [stores](../src/domains/portfolio/shared/stores/).
   Derive filtered results from these inputs. Duplicating results in atoms
   introduces a second cache to invalidate.
4. Put business aggregation in the feature or a pure helper. Build an
   explicit state for loading, unavailable, empty, error and ready outcomes
   when a screen has competing states. Test their precedence.

## Presentation

Follow the [component role rules](../../../.agents/skills/generic-react-best-practices/rules/arch-component-roles.md).

| Module          | Responsibility                                                                                                                       |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| `*.feature.tsx` | Read queries or atoms, invoke actions and prepare business models.                                                                   |
| `*.state.tsx`   | Exhaustively render a resolved discriminated union without hooks. See [DashboardLoadState](../src/app/DashboardLoadState.state.tsx). |
| `*.view.tsx`    | Render display-ready props, handle accessibility and local visual interactions.                                                      |

Keep external renderers such as table cells named and at module scope.
For charts, prepare grouped values and typed labels before passing them
to the view. Keep numbers numeric through aggregation. Format display
values with the [shared hooks](../src/shared/helpers/formatters/) and put
UI copy in the flat [English catalog](../src/i18n/locales/en.json). Preserve
the distinction between an unavailable amount and a measured zero.

Start with [shared UI primitives](../src/shared/ui/). For new visual tokens,
use the Tailwind CSS theme in [index.css](../src/index.css) and the existing
[chart and page theme](../src/shared/theme/). Prefer semantic utilities such
as `bg-canvas` and `text-content-muted`. When a primitive changes, update
its [Storybook examples](../src/shared/ui/storybook/stories/) using fictional
data. Check both themes, keyboard operation, focus and accessible names.
See the [interaction tests](../src/shared/ui/AccessibilityPrimitives.view.test.tsx).
