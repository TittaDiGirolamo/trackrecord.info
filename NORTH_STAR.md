# Trackrecord.info — North Star Metric

**Version:** 1.0  
**Date:** 2026-07-29  
**Status:** Active  
**Aligned with:** Problem & Vision Document v1.5 and 90-Day Action Plan v1.0

---

## 1. Purpose

This document defines the single primary metric that measures whether Trackrecord.info is delivering its core value, and the process for tracking initiatives that are expected to improve it.

The goal is clarity and focus: one outcome metric that reflects real user value, plus a lightweight system for linking product work to that outcome.

We optimize for **sustained** weekly completed accountability lookups over the long run. Short-term spikes that come at the expense of long-term credibility, data integrity, or user trust are considered negative.

---

## 2. North Star Metric

**Weekly completed accountability lookups**

### Definition

A **completed accountability lookup** is a single browser session in which a user:

1. Selects or searches for a public figure (forecaster)
2. Views that figure’s accuracy profile page
3. Opens **at least one resolved prediction** detail page that displays the full evidence trail (original statement + source, resolution criteria, primary evidence, and final status)

Only sessions that complete this full sequence count.

The North Star is the **number of unique sessions** that complete this sequence in a given calendar week.

### Why this metric

This is the closest measurable proxy for the core user outcome described in the product vision:

> A user arrives with the question “Has this person been right before?”, leaves with a concrete, citable, evidence-backed answer, and experiences the interaction as fast, neutral, and trustworthy.

It directly maps to the MVP happy path:

Search / select figure → Profile → Resolved prediction with evidence trail → Clarity

Secondary metrics (page views, time on site, shares, etc.) are useful diagnostics but are not the North Star.

---

## 3. How the metric is measured

### Analytics events (required)

The following client-side events must be instrumented:

| Event                        | Trigger                                      | Required properties                          |
|-----------------------------|----------------------------------------------|----------------------------------------------|
| `figure_selected`           | User searches or clicks a figure             | `figure_id` (or slug)                        |
| `profile_viewed`            | Accuracy profile page loads                  | `figure_id`                                  |
| `prediction_detail_viewed`  | Prediction detail page loads                 | `prediction_id`, `figure_id`, `status`       |

Only events where `status = "resolved"` count toward the North Star.

### Counting rules

- Count **unique sessions** that fire the sequence above within the same session.
- A session may view multiple resolved predictions; it still counts as one completed lookup.
- Direct landings on a resolved prediction page (e.g. via share link) do **not** count unless the user also views the corresponding profile in the same session.
- Pending predictions never count.

### Tooling

Current implementation uses **Plausible Analytics**.

The weekly number is the primary score reviewed by the project.

---

## 4. Tracking initiatives that move the North Star

Every product, content, or process initiative must state an explicit hypothesis about how it will affect completed accountability lookups **before work begins**.

We care about sustained impact. The larger and more structural an initiative is, the more carefully its long-term effect on the North Star must be articulated.

### Size-based requirements

| Initiative size | Examples | Required documentation |
|-----------------|----------|------------------------|
| **Tiny / tactical** | Copy tweaks, small UI fixes, single extractor improvement | One-sentence rationale linking it to the North Star (or a funnel step) is enough. |
| **Medium** | New profile features, improved resolution workflow, topic expansion within current scope | Clear hypothesis + expected near-term effect + target funnel step. |
| **Large / structural** | New domains, major methodology changes, automation of core processes, significant UX redesigns | Explicit long-run hypothesis (6–18 months), including second-order effects, risks to data quality or trust, and how the initiative compounds over time. |

### Initiative tracking table

The table below is the single source of truth for active and recently completed initiatives. Update it in place.

| Initiative | Size | Hypothesis (incl. long-run view for Medium+) | Target funnel step | Expected impact | Ship date | Result (1–2 weeks later) | Status |
|------------|------|---------------------------------------------|--------------------|-----------------|-----------|---------------------------|--------|
| Phase 0 — Measurement Validation & Freeze | Medium | Reliable measurement is a necessary condition for any subsequent claim about demand. Frozen counting rule: REQUIREMENTS_Phase0_Measurement.md v1.0.0 §4.1 — `profile_viewed` then `prediction_detail_viewed` with `status=resolved` in one Plausible visit. `figure_selected` is diagnostic only. | Official funnel last step: `prediction_detail_viewed (resolved)` on funnel `Completed Accountability Lookup` (sequential, other activity allowed) | Enables a trustworthy baseline. No demand claim until Pass. | Frozen 2026-08-31 20:31 Europe/Amsterdam | Pass 2026-08-31. 14-day baseline **closed 2026-09-14**: last-step unique **2** (1 = operator T-01). profile_viewed 6, conversion 33%. Direct 17 + AI 7. Google/X/GitHub **0**. Raw ~1 lookup/week; operator-adjusted ~0.5/week. Not a demand claim. Log: `audits/2026-09-02-baseline-readout.md`. | Pass |
| 14-day post-freeze baseline | Tiny | A frozen site plus a frozen metric produces a number we can compare later work against. | Official funnel last step | A weekly last-step unique count, not a growth target | Closed 2026-09-14 | **2** last-step uniques in 14 days. Discovery mix: Direct + Grok only. | Shipped |
| Phase 1 — live-path friction check | Tiny | If search → profile → resolved detail still hides a required block from REQUIREMENTS_Profile_Surface.md or REQUIREMENTS_Prediction_Detail_UI.md, the 6→2 baseline conversion is partly a product defect. If the trail is already visible on a phone, friction is not the dominant hole. No new requirements. | `profile_viewed` → resolved `prediction_detail_viewed` | Either one concrete required-block defect fixed, or Phase 1 closed as not the bottleneck | 2026-09-21 | 2026-09-21 phone walk (operator). Search “Sutton” showed Chris Sutton suggestion. Profile + pred-2026-06-10-sutton-japan-group: quote, original source, criteria, evidence block, False status, trail control all visible. Quote is not itself a link (original source is). Operator reports primary evidence URL opened FIFA knockout view, not group standings — evidence-target note, not a missing UI block. No required-block defect. Friction is not the dominant bottleneck. Operator session; not demand. | Shipped |
| Phase 2 — controlled visibility (actions 1–6) | Medium | Reaching people already interested in prediction accuracy or public accountability will produce completed lookups and reactions that can be read against the decision matrix. Cap 6 discrete factual actions. No CTA beyond “the record is public.” | Official funnel last step | At most a small move vs baseline (~0.5–1/week) plus qualitative notes; not a demand claim from one action | Action 1: 2026-09-21; action 2: 2026-09-27; action 3: 2026-10-06; action 4: 2026-10-15 | **4/6.** Action 1: 2026-09-21 ~20:02 Europe/Amsterdam, own X, no Sutton tag, detail URL only, https://x.com/titta_girolamo/status/2102096024957268221. Action 2: 2026-09-27 ~19:45 Europe/Amsterdam, one factual email to each of two homepage interest-form addresses, not CC'd. No second mail. Action 3: 2026-10-06 19:22 Europe/Amsterdam, own X, https://x.com/titta_girolamo/status/2107521827828301994. Deviation: tagged @WayneRooney; detail URL only, no profile URL. Direct detail landings do not count unless the Rooney profile is opened in the same visit. X venue locked until 2026-10-20. Action 4: by 2026-10-15, same factual note to two people already in the operator's network. Subject: "A public record, not a pitch". Rooney profile + England-winner detail. Names and addresses not in git. Counted as one action, not two. Early readout 2026-09-27 (21–27 Sep): last-step unique 2, profile_viewed 4, conversion 50%. Readout 2026-10-05, window 2026-09-28–2026-10-05: last-step unique **0**, profile_viewed **2**, conversion **0%**. Readout 2026-11-04 from operator Plausible screenshots, funnel `Completed Accountability Lookup`, timezone Europe/Amsterdam. Windows are not additive: 2026-10-20–2026-10-27 and 2026-10-27–2026-11-04 overlap on 2026-10-27; lengths 7 / 7 / 8 / 9 days. 2026-10-06–12: profile_viewed 4, last-step **1**, 25%. 2026-10-13–19: profile_viewed 3, last-step **1**, 33.3%. 2026-10-20–27: profile_viewed 4, last-step **3**, 75%. 2026-10-27–11-04: profile_viewed 3, last-step **3**, 100%. Later windows are above raw baseline (~1/week). n is small. Operator visits are not separable. Sources were not in the screenshots. Not a demand claim. **Closed at 4 of 4–6 on 2026-11-04.** Result: no clear demand claim; later windows above raw baseline; sources not shown; n small. Post-action measurement after Action 4 (by 2026-10-15) runs through 2026-11-04, more than two weeks. Actions 5–6 not executed. Log: `audits/2026-09-02-baseline-readout.md`. Decision: `audits/2026-11-04-phase3-decision-memo.md`. | No clear impact |
| Phase 3 — evidence review and decision | Medium | Apply the pre-registered matrix to the frozen baseline and the Phase 2 windows. Grey-zone numbers do not justify continue. | Official funnel last step | A written terminal state, not a new surface | 2026-11-04 | Matrix row matched: no meaningful sustained movement after Phase 2; qualitative feedback absent (0 of 8–12; documented). Required decision: maintenance mode or pause. Chosen terminal state: **maintenance mode**. Continue and small pivot not met. Kill triggers not met. Memo: `audits/2026-11-04-phase3-decision-memo.md`. | Shipped |


**Status values:** `Planned` · `In progress` · `Shipped` · `Moved the needle` · `No clear impact` · `Negative` · `Abandoned`

### Rules

- No initiative may be started without a hypothesis that matches its size (see table above).
- Tiny changes need only a short rationale. Medium and Large initiatives require a written hypothesis *before* work begins.
- Large / structural initiatives must explicitly address long-run effects (6–18 months) and any risks to data quality, resolution integrity, or user trust.
- After shipping, measure the North Star and the relevant funnel step for 1–2 weeks and record the result in the table.
- Completed rows should be archived after review so the learning remains visible in git history.
- When in doubt about size classification, treat the initiative as one level larger.

### Operating rule (current stage)

This project is still small. Formal automated enforcement is deliberately kept light.

The real standard is personal and documentary:

- Before starting any Medium or Large initiative, update the tracking table with a hypothesis appropriate to its size.
- Treat the written hypothesis as a public commitment (even if only to your future self).
- Review progress against the hypothesis during the regular weekly North Star check.
- Post-freeze weekly number: Plausible FUNNELS → `Completed Accountability Lookup` → last-step unique visitors, timezone Europe/Amsterdam. Running log: `audits/2026-09-02-baseline-readout.md`. 14-day baseline ends 2026-09-14.

The goal is better decisions and clearer learning, not process theatre.

### Supporting funnel metrics

These secondary metrics help diagnose *where* an initiative had (or failed to have) impact:

- Conversion: `figure_selected` → `profile_viewed`
- Conversion: `profile_viewed` → `prediction_detail_viewed` (resolved only)
- Overall completed lookup rate

---

## 5. Review cadence

- **Weekly:** Review the North Star number first. Then update the initiative table for any recently shipped work.
- Keep the active list short (ideally ≤ 4 initiatives at a time).
- The North Star number is the first item in any product or prioritization discussion.

---

## 6. Relationship to other documents

- **Problem & Vision Document v1.5** — defines the user outcome this metric measures.
- **90-Day Action Plan v1.0** — early targets and scope constraints.
- **90-DAY_DEMAND_VALIDATION_PLAN_v1.1.md** — active demand-validation plan (2026-08-20 → 2026-11-18). Phase 0 is a hard gate.
- **REQUIREMENTS_Phase0_Measurement.md v1.0.0** — measurement contract, validation protocol, and §14 acceptance list. Not a freeze until the Phase 0 row is Pass.
- **METHODOLOGY.md / SCORING.md / PROVENANCE.md** — govern data quality and resolution integrity (necessary conditions for the metric to be meaningful).

This document is the operational layer that connects product work to measurable user value.

---

*End of document*
