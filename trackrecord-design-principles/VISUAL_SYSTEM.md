# Trackrecord.info — Visual system (Release 1)

Single source of truth for every public page: homepage, executive profiles (`/people/`), statement pages (`/statements/`), Methodology.
When a page diverges from this document, the document wins. Update this file first, then `regenerate_all.py`.

**Hard core value — Simplicity:** every element, label, metric and link must earn its place for the investor or be deleted. Applied via The Algorithm: question every requirement, delete, then simplify what remains. Every rule below is downstream of this; when a new element is proposed, the default answer is *delete it*.

**Default rule:** everything in sections 1–7 auto-applies to new pages and components without asking. Only items in section 9 need Koen's decision.

---

## 0. Current rules — v1.6 (supersedes older version notes below)

Where an older section (v1.0–v1.5 notes) contradicts this list, this list wins.

**Profile scorecard (`/people/`)**
- One grey card (`bg-slate-100 rounded-3xl p-6 sm:p-8`): avatar + name, `[Company pill] [role]` (roles never carry parentheticals), headline `X/Y met or beat guidance` (or `No ranged outcomes yet`), stacked bar Below (red) · Within (grey) · Above (green), 2×2 white outcome boxes, divider (`border-t border-slate-200/80 pt-4 mt-5`), then the filters.
- The 4 white boxes (Below range · Within range · Above range · Pending) are `<button>` filter toggles with `aria-pressed`; the active box gets `ring-2` in its semantic colour (rose-600 / slate-900 / emerald-600 / amber-500). Clicking it again or `× Clear filters` resets. Profiles therefore have **no Outcome pill row** (the homepage keeps one).
- Filter controls: Metric row always visible (all metrics, wrapping, incl. Non-GAAP gross margin); `+ More filters` / `− Hide filters` drawer with Year, Quarter, People; `× Clear filters` visible whenever any filter (incl. an outcome box) is active. Unselected pills `bg-white text-slate-700`, selected `bg-slate-900 text-white` with ×.
- The profile owner is never a People filter pill on their own profile; in cards their name is a static, non-clickable pill. No co-forecasters → no People row.
- Below the card: `Forecasts` heading (`text-xl font-medium`), then the Forecast cards. No per-metric cards, role timeline or separate notices block.

**GAAP / Non-GAAP 1-to-1 consistency (site-wide)**
- Unless the `Non-GAAP gross margin` Metric pill is selected, both the scorecard and the Forecasts list show GAAP records only; with it selected both include the Non-GAAP records. Outcome filters match first-guidance records only, so the scorecard count always equals the scored cards shown.

**Company pills (site-wide)**
- The company always appears as the uniform 24px pill (`px-3 py-1 rounded-full text-xs font-medium leading-4`, `bg-slate-100 text-slate-600`) on Forecaster cards, Forecast cards (homepage + profiles) and `/statements/` pages. No plain-text `NVIDIA · …` headers. One pill colour for all companies (no colour per company). Person pills and inactive topic filters use the same light grey (`#f1f5f9`, text `#475569`). Selected filters remain dark; outcome badges retain their meaning colours.

**Forecast card & statement header (2 rows, same hierarchy as Forecaster cards: name first, then [company pill] + detail)**
- Row 1 (full width): metric title `text-xl font-medium text-slate-900` (`Revenue`, `Total net sales`, `GAAP gross margin`), one line wherever possible at 390px.
- Row 2 (`flex items-center justify-between gap-2 mt-1.5`): `[Company pill]` + period (`FY2027 · Q3`, `FY2024`; `text-sm font-normal text-slate-500`) left, outcome pill right.
- Then person pills, range bar, white Guidance / Result boxes, yellow `Definition change` notice when applicable (`bg-amber-50 ring-1 ring-amber-200/70 text-amber-900 rounded-xl px-3.5 py-2.5 text-xs`), `Inspect statement →`.

**Range bars: fixed centred scale (Option A)**
- Track centred on the guidance midpoint: **±10 percentage points** for margin (%) metrics, **±15% of the midpoint** for revenue / currency metrics. Guidance band `bg-slate-400/60` (min width 3%), result dot clamped to 2–98% (rose below, slate-900 within, emerald above). Pending ranged statements show the band without a dot. Bars are comparable across cards.

**Statement pages (`/statements/`)**
- Single `← All forecasters` back link. Outcome-tinted card (`rounded-2xl p-5 sm:p-6`; Above `bg-emerald-50/70`, Below `bg-rose-50/70`, Pending `bg-amber-50/70`, Within/Unscored `bg-slate-50`) with the 2-row header, person pills linking to profiles, range bar, white Guidance/Result boxes, a full-width `Deviation from midpoint` box **only** for quantitatively scored results (never Pending or qualitative), a white quote box with quiet slate source links (`Original guidance filing ↗`, `Primary results filing ↗`), and the yellow Definition change box when applicable.
- Pending pages only: compact `Get notified when this resolves` card (`bg-white ring-1 ring-slate-300 rounded-2xl p-5 sm:p-6 mt-5`, Formspree `xjgznjrr`, hidden statement_id / company / period / metric / _subject).
- `Details` card (`bg-slate-50 rounded-2xl p-5 sm:p-6 mt-6`, heading `text-base font-medium text-slate-900`, `divide-y divide-slate-200/70` rows, slate-500 labels / slate-900 values). No green headings or emerald links.

**Fiscal years**
- Always 4 digits without a space: `FY2024`–`FY2027` (`NVIDIA · FY2027 · Q4`, `ASML · FY2026 · Q4`, `ASML · FY2024`). Verbatim quotes are never edited. Year filter pills remain calendar years of period end.

**Hero badge:** `v1.6 · People-first corporate guidance`.

---

## 1. Foundation

| Rule | Default | Never |
|------|---------|-------|
| Typeface | Inter only, `Inter:wght@400;500` | A second typeface |
| Weights | `font-normal` (400) for body; `font-medium` (500) for titles and key numbers. Exception: the forecaster's name on profile pages uses `font-bold` (700) | `font-semibold`, `font-bold`, `<strong>`, `font-mono` |
| Numbers | `tabular-nums` (Inter) for any aligned figures | Monospace fonts |
| Cards | Surface contrast: `bg-slate-100 rounded-3xl p-8` on white; nested `bg-white rounded-2xl` inside `bg-slate-100`. Exception: email-alert CTA cards (`Earnings alerts`, `Follow <name>`) use `bg-white ring-1 ring-slate-900 rounded-3xl` with `bg-slate-100` email inputs so they stand out cleanly from scorecards | Grey card borders (`border-slate-*`), grey rules between sections |
| Colour | Palette in section 2 only | `bg-sky-600` (or any unregistered colour) |
| Dates | `6 December 2025` (day, full month, year, English) | `2025-12-06`, `Dec 6`, bare unlabeled dates on cards |
| Case | Sentence case chrome; proper nouns capitalised | Title Case labels, ALL CAPS chrome |
| Radius | Logo `rounded-lg`, cards `rounded-2xl`/`rounded-3xl`, pills `rounded-full` | New radii |

Text tokens: ink `text-slate-900` · body `text-slate-800` · secondary `text-slate-600` · meta `text-slate-500` · quiet/footnote `text-xs text-slate-400` (left-aligned) · eyebrow `text-sm text-emerald-600` · external links `text-emerald-700 hover:text-emerald-800` + 14×14 arrow icon, `target="_blank" rel="noopener noreferrer"`.

---

## 2. Colour semantics

Colour is reserved for **outcomes and warnings**. Companies, people, metrics, quarters and years never get their own colour.

| State | Classes | Meaning |
|-------|---------|---------|
| Within range | `bg-emerald-600 text-white` | Result inside first guidance range |
| Above range | `bg-emerald-100 text-emerald-800` | Soft positive green; clearly distinct from `Within range` (`bg-emerald-600 text-white`) and active neutral filters (`bg-slate-900 text-white`) |
| Below range | `bg-rose-600 text-white` | Result under guidance range |
| Pending | `bg-amber-500 text-white` | Not yet reported |
| Unscored | `bg-white text-slate-600` | No scoreable range |
| Definition change (flag) | amber pill | Metric definition changed |
| Revised (last) (flag) | neutral pill (`bg-white text-slate-600`) | Last guidance of the period; not in headline score |
| Active filter pill | `bg-slate-900 text-white` + `×` | Selected neutral filter. Active `Within range` = emerald-600, active `Above range` = emerald-100/emerald-800, active `Below range` = rose-600 |
| Inactive filter / topic pill | `bg-white` or `bg-slate-100`, `text-slate-700` | Clickable topic |

Statement page scorecard tint: `bg-emerald-50` (within) · `bg-rose-50` (below) · `bg-amber-50` (pending) · `bg-slate-100` (above / unscored).

### Avatars (initials badges)
- Deterministic badge derived from `person_id` (colour + initials), **identical on homepage, `/people/` and `/statements/`**. One helper in `regenerate_all.py` generates it; never hand-code a badge.
- **Permanent rule:** avatars never use semantic outcome colours or look-alikes: `emerald`/`green`/`lime`, `rose`/`red`/`pink`, `amber`/`yellow`/`orange`, and never `sky`. Avatar palette = neutral/cool only (`blue`, `violet`, `indigo`, `cyan`, `fuchsia`, `purple`, `teal`, `slate`); the generator filters via `_AVATAR_EXCLUDED` and asserts every person gets a distinct colour. Collisions with outcome badges are impossible by default.

---

## 3. Pills and filtering

**Base:** `inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal whitespace-nowrap shrink-0`. Pills are always single-line; a pill row scrolls or wraps between pills, never inside one.

Interactive topic filters (homepage `Latest statements` + profile pages):
- **Opt-in:** nothing active by default = everything (or the default selection) shown. One click activates; `×` deactivates.
- **OR within a dimension** (NVIDIA + ASML = both), **AND across dimensions** (ASML + Gross margin = ASML gross margin only).
- Pills inside a card are clickable and mirror the top filter bar.
- Dimensions: company, person, role (CEO/CFO), metric, outcome, quarter (Q1–Q4/FY), year.
- **Year = calendar year of period end** (NVIDIA Q3 FY27 → 2026).
- Filter pills are grouped into compact **single-line horizontally scrollable rows** (`overflow-x-auto flex-nowrap no-scrollbar`), one row per dimension with a left muted label (`w-16 shrink-0 text-[11px] text-slate-400`):
  - Homepage primary rows: `Company`, `Metric`, `Outcome`, `Year` (all years together on one row).
  - Homepage secondary rows (behind `+ People, roles & quarters`): `People`, `Role`, `Quarter`.
  - Profile primary rows: `Outcome`, `Metric`, `Year`; secondary row (behind `+ Quarters`): `Quarter`.
- The expand toggle (`+ People, roles & quarters` / `+ Quarters`), `Clear filters`, and the matching-count line sit **below** the entire pill block (underneath both primary and expanded secondary rows).
- Search box filters client-side; supports `?search=`, `Escape` closes suggestions or clears, `Enter` opens first match. On focus (including when empty), it opens a compact dropdown (`bg-white rounded-2xl shadow-lg ring-1 ring-slate-200`) listing all tracked executives (person SVG icon + company hint) and key companies/metrics (tag SVG icon), filtering live as the user types.

---

## 4. Scorecards and data visualisation

No multi-column statement tables (they overflow 390px mobile). No JS chart libraries. Pure HTML/CSS only.

**Statement scorecard** (homepage + `/people/`; grid `grid md:grid-cols-2` or 3 cols on homepage desktop):
1. Ultra-short anchor title `<Company> · <Period>` (e.g. `NVIDIA · Q3 FY27`, `ASML · Q3 2026`) + outcome badge, followed by single-line topic pills carrying the metric (`GAAP gross margin` / `Non-GAAP gross margin` on profiles, `Gross margin` / `Revenue / Sales`), people, roles, quarter and year. Standalone `/statements/` pages keep full descriptive titles.
2. **Range bar** — on every resolved ranged record and on `/statements/` pages: track `h-2.5 bg-slate-200 rounded-full`, guidance band `bg-emerald-500/80`, actual dot `w-3.5 h-3.5 ring-2 ring-white` centred on the value (emerald-700 within, slate-900 above, rose-600 below). Omitted on Pending/Unscored.
3. **Guidance / Result boxes (v1.2, locked):** two equal-width white surface boxes `grid grid-cols-2 gap-2.5`, each `bg-white rounded-2xl px-3.5 py-3`, left-aligned — the exact surface of the forecaster outcome boxes. Label `text-xs font-normal text-slate-500` (`Guidance` / `Result`), value `text-sm font-medium text-slate-900 tabular-nums` (range; actual + exact deviation, or `Pending`). Never the word `Actual` alone, never a bare date. Identical on homepage `Latest statements` and `/people/`.
4. Bottom row: left optional flag pill (`Revised (last)` / `Definition change`), right `Inspect statement →` in the unified card action link style (below).

**Unified card action links (v1.2, locked):** `View profile →` (homepage executive cards) and `Inspect statement →` (statement scorecards) share one style: right-aligned, `text-xs font-medium text-slate-500 hover:text-slate-900 transition-colors`. Never emerald — green is reserved for the score bar and brand accents.

**Unified forecaster scorecard (v1.2, locked):** homepage executive cards and `/people/` profile headers render the **same** scorecard body (one shared generator, `forecaster_scorecard_html`, mirrored by the live-filter JS). Only differences: the homepage card ends with a right-aligned `View profile →`; the profile header omits it and recomputes live from the filter pills.
- **Exactly two text levels.** Primary `text-slate-900`: executive name, headline ratio (`5/16`, `text-4xl font-medium tabular-nums`), box values (`text-base font-medium tabular-nums`). Secondary `text-xs font-normal text-slate-500`: role, `forecasts within range`, box labels, action link. No `slate-400`/`slate-600` mid-greys on the card.
- Stacked outcome bar `h-2`: `bg-emerald-600` (within) · `bg-slate-300` (above) · `bg-rose-600` (below).
- **Four white outcome boxes**, `grid grid-cols-2 gap-2.5`, each `bg-white rounded-2xl px-3.5 py-3`: `Within range` · `Above range` · `Below range` · `Pending`, each label preceded by a subtle `w-2 h-2 rounded-full` dot matching the bar (`bg-emerald-600`, `bg-slate-300`, `bg-rose-600`, `bg-amber-500`). Boxes are always white — never coloured backgrounds.
- **No** median boxes, no `10 above · 1 below` text line and no `N first-guidance records` line in the scorecard. Medians live only in the per-metric blocks on `/people/`, next to their metric.
- No resolved ranged records (e.g. Peter Wennink): headline reads `No ranged outcomes yet` (`text-xl font-medium text-slate-900`) instead of `0/0`, empty bar, four boxes still shown (zeros) — identical on homepage and profile.

**Live track record (profiles):** headline ratio, bar and the four outcome boxes recompute live from the active pills. Headline counts use **first guidance with a range only**; `last` revisions never count.

**GAAP-only headline score (v1.1):** the headline ratio, stacked bar, counts and outcome boxes on homepage executive cards **and** `/people/` headers exclude `non_gaap_gross_margin`, so gross margin is never double-weighted (NVIDIA: Revenue 8 + GAAP gross margin 8 = `5/16`). Homepage and profile headline must always show the same number. Non-GAAP stays in the data, on `/statements/`, as its own `Non-GAAP gross margin` metric pill and scorecards on profiles, and as a per-metric block labelled `· context, not in headline score`. Live filter: Non-GAAP records count only when the `Non-GAAP gross margin` pill is explicitly active. Label beside the ratio is always `forecasts within range` (`whitespace-nowrap`); never the jargon line `First-guidance ranged outcomes` on cards.

**Unit-safe median:** one prominent median when the selection has one unit (`%` or `bps`); per-metric medians when units are mixed. **Never combine % and bps into one median.**

**Names and roles:** executive names never truncate; company badge and plain-text role (never topic pills) sit below the name. (The v1.1 header median boxes were removed in v1.2 — see unified forecaster scorecard.)


**v1.3 — met or beat guidance & colour semantics (locked):**
- Headline = `(within + above)/(within + above + below)` resolved GAAP first-guidance ranged forecasts, label `met or beat guidance` (`text-sm font-normal text-slate-500`). Homepage, profile header and live filter JS compute it identically (NVIDIA 15/16, ASML 18/18 at release). Per-metric blocks read `X/Y met or beat` with `Below · Within · Above · Median`.
- Colours site-wide (badges, bars, dots, filter pills): Below range red `bg-rose-600` (badge `bg-rose-600 text-white`); Within range neutral grey `bg-slate-300` (badge `bg-slate-200 text-slate-700`); Above range green `bg-emerald-600` (badge `bg-emerald-600 text-white`); Pending amber `bg-amber-500`; Unscored `bg-white text-slate-600`. Statement pages tint Above `bg-emerald-50`, Below `bg-rose-50`, Pending `bg-amber-50`, Within neutral `bg-slate-100`.
- Stacked bar order left→right: Below (red) · Within (grey) · Above (green). White boxes 2×2: Below · Within / Above · Pending.
- Statement range bar: guidance band neutral `bg-slate-400/60`; actual dot `bg-rose-600` below, `bg-slate-900` within, `bg-emerald-600` above.
- `View profile →` and `Inspect statement →`: `text-sm font-normal text-slate-500 hover:text-slate-900`, right-aligned — identical to the `met or beat guidance` label. This supersedes the v1.2 `text-xs font-medium` link rule and the v1.2 within-green/above-grey colours.
- **Name line (v1.3b):** under the executive name, one `flex flex-wrap items-center gap-x-2 gap-y-1` line: `[Company pill] [Role]`, identical on homepage cards and profile headers (role wraps below the pill on narrow screens).
- **One secondary text style on forecaster scorecards:** role, `Overall track record (first guidance)` / `Filtered track record · …`, `met or beat guidance`, `View profile →` and `Inspect statement →` all use `text-sm font-normal text-slate-500`.
- **Bracketed tolerances:** Guidance shows tolerances in brackets exactly like Result deviations: `74.0% (±50 bps)`, `$108.0B (±2%)`, `€11.0B–€12.0B (±4.3%)` vs `74.8% (+80 bps)`. The bracketed part sits in a `whitespace-nowrap` span so it never splits.
- **Profile heading (v1.3c):** the eyebrow above the profile forecaster scorecard reads `Overall track record` (it replaces `Executive profile`); no label line inside the card, so it matches the homepage card. When filter pills are active the eyebrow switches to `Filtered track record · …` and resets when filters clear.
- **Link hierarchy (site-wide):** back/up links are left-aligned with `←` (`← All people` on profiles, statements and methodology); drill-down links are right-aligned with `→` (`View profile →`, `Inspect statement →`). Both use `text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors`.
- **Outcome-tinted statement scorecards:** Above `bg-emerald-50/70`, Below `bg-rose-50/70`, Pending `bg-amber-50/70`, Within and Unscored `bg-slate-50`; Guidance/Result boxes and topic pills stay `bg-white`. Forecaster scorecards stay neutral. Outcome filter pills are ordered Below · Within · Above.
- **Statement scorecard header (v1.3d):** the metric is the title (`text-base font-medium text-slate-900`: `Revenue`, `Total net sales`, `GAAP gross margin`, `Non-GAAP gross margin`, `Gross margin`; parentheticals dropped), with `<Company> · <Period>` underneath in `text-sm font-normal text-slate-500` (profiles append `· Company Outlook (CFO + CEO)` / `· Individual`). Outcome badge top-right, `shrink-0`, header row `flex items-start justify-between gap-2`.
- **Person-only inner pills:** statement scorecards carry only clickable person pills (`bg-white text-slate-700`); company, role, metric, quarter and year live only in the filter bar above the list.
- **Homepage default feed:** with no filter active, Latest statements shows the 3 most recent resolved GAAP `Revenue / Sales` statements (one per company first, then the next most recent), helper line `Showing 3 recent Revenue / Sales statements — tap any filter above to explore more`. `Gross margin` stays one tap away in the Metric filter.

**v1.4 — Forecasters & Forecasts, clean 1-line boxes, uniform pills (locked):**
- **Terminology & navigation:** site uses `Forecasters` and `Forecasts` (replacing `People`/`Tracked executives` and `Latest statements`/`Recently scored guidance`). Dedicated `/forecasters.html` lists all forecasters with search + company filter (`← Home`); homepage shows top 3 + right-aligned `All forecasters →`. Back links on profiles, statements and methodology read `← All forecasters` (`/forecasters.html`). Hero search placeholder is `Search a forecaster...` with no helper line underneath, and no explanatory paragraph below the homepage forecaster cards.
- **Inverted statement scorecard header:** top secondary line `<Company> · <Year> · <Quarter>` (`NVIDIA · FY27 · Q3`, `ASML · 2026 · Q3`, `ASML · FY2026`) in `text-sm font-normal text-slate-500`; metric title underneath in `text-xl font-medium text-slate-900 leading-snug` (exact match to forecaster names).
- **Clean 1-line Guidance / Result boxes:** Guidance shows only the clean low–high range (`51%–52%`, `73.5%–74.5%`, `$105.8B–$110.2B`, `€8.4B–€9.0B`); Result shows only the clean reported number (`54%`, `74.8%`, `$115.844B`, `Pending`) — no `bps` or parenthetical math on cards (full deviations stay on `/statements/*.html`).
- **Minimal filter bar:** only the `Metric` pill row shows by default, plus quiet gray `+ More filters` (expanding Company, Outcome, Year, People, Role, Quarter; auto-opens whenever a secondary filter or card person pill is active). No statement-count helper line; `Show all X matches` uses the same quiet gray link style.
- **Uniform pills, soft CTA ring, uniform footer:** every pill site-wide uses `inline-flex items-center px-3 py-1 rounded-full text-xs font-medium leading-4 whitespace-nowrap shrink-0`. CTA cards use `ring-1 ring-slate-300`. All footer text and links share `text-xs font-normal text-slate-500`.


## v1.5 — Consolidated profile scorecard (Dec 2026)

- One grey profile card (bg-slate-100 rounded-3xl): avatar + name, company pill + clean role, headline "X/Y met or beat guidance" + stacked bar, 2×2 white count boxes, divider (border-t border-slate-200/80 pt-4 mt-5), then the filters.
- Profile filter pills: unselected bg-white text-slate-700, selected bg-slate-900 text-white with ×; rows wrap so every metric is visible. Drawer (collapsed: + More filters, expanded: − Hide filters) holds Outcome, Year, Quarter, People.
- Removed from profiles: per-metric summary cards, the disclaimer line, the Role timeline and the standalone definition/reporting-scope section.
- Roles never carry parentheticals ("Founder & CEO", not "Founder & CEO (through …)"). Dates stay in the data.
- Definition changes are shown as a yellow notice inside the statement card (bg-amber-50 ring-1 ring-amber-200/70 text-amber-900 rounded-xl px-3.5 py-2.5 text-xs), below Guidance/Result and above "Inspect statement →".


## v1.6 — Clickable outcomes and GAAP consistency (Dec 2026)

- Profile scorecard: the four white boxes (Below / Within / Above / Pending) are button filter toggles (aria-pressed). Active box gets ring-2 in its semantic colour (rose-600, slate-900, emerald-600, amber-500); clicking again or Clear filters resets. The Outcome pill row is removed from profiles (kept on the homepage).
- 1-to-1 rule site-wide: unless a Non-GAAP metric pill is selected, both the scorecard and the Forecasts list show GAAP records only; with Non-GAAP selected both switch to include those records. An outcome filter only matches first-guidance records, so counts always equal the scored cards shown.
- Statement card header: row 1 = Company · Year · Quarter left, outcome pill right (flex items-center justify-between gap-2); row 2 = metric title (text-xl font-medium) at full card width (mt-1), so titles stay on one line on 390px.
- Filter controls read + More filters / − Hide filters / × Clear filters; × Clear filters also resets a clicked outcome box.
- Statement detail pages (/statements/*.html) use the card language: single ← All forecasters back link; outcome-tinted rounded-2xl card with row 1 company pill + period and outcome pill, row 2 full-width metric title, row 3 person pills linking to profiles, range bar, white Guidance/Result boxes, a full-width Deviation from midpoint box, a white quote box with quiet slate source links, and the yellow Definition change box when applicable. Below it a bg-slate-50 Details card with divide-y key-value rows (slate-500 labels, slate-900 values).
- Range bars use a fixed scale centred on the guidance midpoint (Option A): ±10 percentage points for margin metrics, ±15% of the midpoint for revenue/sales. Band min width 3%, result dot clamped to 2–98%. Pending ranged statements show the band without a dot.
- Fiscal years are always written FY2024 / FY2027 (4 digits, no space): NVIDIA · FY2027 · Q4, ASML · FY2026 · Q4, ASML · FY2024.
- Pending statement pages carry a compact "Get notified when this resolves" Formspree card (bg-white ring-1 ring-slate-300 rounded-2xl) between the statement card and Details; resolved/unscored pages do not.
- "Deviation from midpoint" only appears for quantitative scored results (Below/Within/Above or Unscored (point)), never for Pending or qualitative statements.
- Profiles never offer the profile owner as a People filter pill; their name in card pills is a static, non-clickable pill. The People row is hidden when there are no co-forecasters.

---

## 5. Page layouts

### Homepage (top → bottom)
1. Sticky 3-column nav, `max-w-7xl`: `T` logo (`w-7 h-7 bg-slate-700 rounded-lg`) + wordmark · links · `Follow` (`bg-slate-500 rounded-2xl`); mobile menu. No bottom border.
2. Full-bleed `bg-slate-100` hero: white version badge with pulsing green dot (`v1.6 · People-first corporate guidance`), title, search box + help line. **No loose record-count sentence** (removed in v1.2). **No `Read methodology →` link in the hero** — Methodology lives in the nav and footer only.
3. People grid: **max 3 cards visible** + `Show all N executives` / `Show top 3` (hidden while searching/filtering).
4. `Latest statements`: **3 varied default cards** from scored **GAAP** statements only (`non_gaap_gross_margin` excluded from the homepage feed to avoid back-to-back NVIDIA gross margin duplicates; kept intact on `/people/` and `/statements/`), with range bars + dimension-grouped topic pills.
5. `Earnings alerts`: distinct `bg-white ring-1 ring-slate-900 rounded-3xl` CTA card with one `bg-slate-100` email field + button, Formspree `xjgznjrr`, `source=homepage` + UTM. Always **below** the data, never a pop-up, never above the fold.
6. Footer (shared across all pages): copyright, nav links, data-source note, and subtle AI-assistance disclaimer (*"Data is extracted from primary filings with AI assistance and may contain errors. Verify against linked source filings."*). No mission/trust-principles block on the homepage.

### Executive profile (`/people/`)
`← All forecasters` · `Overall track record` eyebrow (switches to `Filtered track record · …`) · consolidated grey scorecard with clickable outcome boxes and embedded filters (see section 0) · `Forecasts` heading · Forecast cards (GAAP by default) · `Follow <name>` signup (Formspree) · roster footnote.

### Statement page (`/statements/`)
`← All forecasters` · outcome-tinted statement card (2-row header, person pills, fixed-scale range bar, Guidance/Result, Deviation only when scored, quote + quiet source links, Definition change when applicable) · `Get notified when this resolves` card on Pending pages only · `Details` card with Record ID and methodology link (see section 0).

---

## 6. Non-goals
No second typeface · no weight 600/700 · no mono · no grey borders/rules · no sky blue · no colour per company/person/metric · no statement tables · no chart libraries · no pop-ups · no centred footnotes · no unlabeled dates.

## 7. Ship checklist
- [ ] Inter 400/500 only, `tabular-nums` for numbers, no mono/bold
- [ ] Only colours from section 2; no `bg-sky-600`
- [ ] Pills single-line (`whitespace-nowrap shrink-0`)
- [ ] Statements as scorecards with range bar + Guidance/Result readout
- [ ] Avatars from the shared `person_id` helper
- [ ] Dates as `6 December 2025`, always labelled
- [ ] Works at 390px without horizontal scroll
- [ ] `python3 ci/verify_site.py` passes

---

## 7b. Next scheduled check

- One line under the intro of every email-alert block (homepage `Earnings alerts`, profile `Follow <name>`): `Next scheduled check: <Company> <Period> on 27 January 2027`.
- `text-sm font-normal text-slate-600`, company + period in `text-slate-900`, the date links to the official IR event page (`text-emerald-700`).
- Only dates confirmed on the company's own IR calendar go into `SCHEDULED_CHECKS` in `regenerate_all.py`. No confirmed date yet: show `date not yet announced`. Never estimates.
- Profiles use that person's pending quarterly guidance; the homepage uses the nearest confirmed check across all records. No pending guidance: no line.

## 8. Default vs. exception

**Default — apply without asking:** anything covered above, applied to new companies, people, metrics, quarters or statement pages; new filter values within existing dimensions; bug fixes that bring a page back in line with this file.

**Koen decides — exceptions only:**
- A new outcome/semantic state or new colour
- A new top-level homepage section, or removing/reordering one
- Copy, positioning, taglines, signup promise
- Any non-CSS visualisation (chart library, canvas, sparklines with JS)
- A new filter dimension or changing the default selection logic
- Changing scoring/median rules (first vs. last guidance, units)

*Living document. Last updated 22 December 2026 (Release 1 mobile UI polish, PR #11).*

## Shared header, profile summary and chart axis
- Header wordmark, navigation and X links: Inter, 16px, weight 400, `#475569`; the current navigation item is `#0f172a`. Mobile menu icons use a 1.5px stroke in the same colour.
- Profile summary: outlined rounded pill, transparent background, 1px `#64748b` border and 12px corner radius matching the visible corners of the 24px topic pills; summary numbers are bold (700).
- Chart x-axis: label every point when there are six or fewer. Longer series use equal intervals that include the first and last point; dense mobile charts stack the quarter above the year.
