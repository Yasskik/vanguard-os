# Visual design and interaction contract
**Proposed identity; original brand, not a clone.** Goal: restrained institutional research desktop, dense meaningful data, readable charts.

## Tokens
| Token | Light | Dark | Purpose |
|---|---|---|---|
| brand | #781D35 | #781D35 | selected navigation/identity; pair with accessible foreground |
| brand-deep | #531426 | #531426 | deep burgundy accents |
| rose | #B7657D | #B7657D | secondary accent |
| bg | #F7F7FA | #10141C | canvas |
| surface | #FFFFFF | #1B2330 | panel |
| text | #15202B | #E9EDF5 | body |
| border | #C8CED7 | #526075 | divides |
| semantic | green #177653, adverse #B94B50, warning #B77A1B | theme-adjust for contrast | always include non-color cue |

Locally bundled sans-serif such as Inter, tabular digits, restrained typography. 4/8 px spacing system, focus outlines, compact table rows with configurable density, alignment and readable labels. Never require network fonts, imagery or icons. Test contrast; token values are not automatic compliance.

## Shell & wireframe
```
+-- VANGUARD OS -------- workspace | date | currency | data state ------+
| Overview | Companies | Data Desk | Financials | Banking | ...         |
+-----------+-----------------------------------------+-----------------+
| Universe  | Active tab: meaningful KPIs / charts    | Source & formula |
| Search    | Table | comparison | scenario controls  | Inspector        |
| Watchlist | Chart and table use SAME data revision  | Validation issue |
+-----------+-----------------------------------------+-----------------+
| Offline  | backup timestamp | long job status | actionable warnings    |
```
- Persistent context: entity, period, scenario, currency view and status; tabs retain scroll/filter state. Global search with keyboard shortcut. Panels collapse, tables resize, keyboard focus clear. Use no decorative badges or redundant labels.
- Empty invites next action. Error preserves entered draft, offers retry. Loading visible only for actual job; long task progress/cancel. Demo workspace clearly separate. Planned modules visibly disabled or excluded, never fake functionality.
- Source/metric inspector: raw source line, page, period, unit, formula and operands, validation, related Learn action. Every chart point and table value can disclose source/calculation.
- Chart system: historical line/stacked/grouped bars, working capital and earnings/cash bridges; bank funding/NPL/coverage trend; DCF sensitivity heatmap with invalid cells; portfolio NAV/returns/allocation/drawdown; macro date-series; screener scatter with sample counts. No 3D, undisclosed dual axes, interpolation of missing records, unlabeled line or currency. Numeric units and dates visible in tooltip/export. Divergent heatmap values text-labelled.
- Modal only for consequential decisions; ordinary errors inline. No silent deletion, overwriting or implicit policy change. Contextual Learn preserves active analysis state.
- Create chart/table components first, actual data wiring next. Reuse shared model, not disconnected dummy charts. Export theme legible grayscale and chart legends.
## UI acceptance
Inspect 1366x768, wider monitor, zoom 100–150%, high DPI, dark/light, keyboard, text wrapping/Arabic labels, empty/partial/invalid/stale/demo cases, slow imports and narrow panels. Compare mock to actual screenshot and source; every visible control must work or show reason unavailable. Capture actual screenshots for evidence, not fake generated screenshots.
## Report visual identity
A4 PDF cover, title/date/currency/as-of, author, thesis, charts/tables, sources, assumptions, warnings, model revision, page numbers. Keep source data editable via companion CSV/XLSX. Exported report immutable; no image-only financial tables if possible.
