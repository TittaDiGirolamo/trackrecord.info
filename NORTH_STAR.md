# Trackrecord.info — North Star Metric

**Version:** 2.0  
**Date:** 2026-12-25  
**Status:** Active (Q1 2027)  
**Decision date:** 2027-03-31 (go/no-go)

---

## 1. Purpose

This document defines how Trackrecord.info measures whether the corporate guidance site is reaching external investors, and the thresholds used for the go/no-go decision at the end of March 2027.

Version 1.0 (2026-07-29) defined the North Star for the earlier football-prediction site as weekly completed accountability lookups. After the pivot to executive guidance, the working North Star became **monthly returning external visitors who open at least one statement**.

---

## 2. Why the previous North Star was replaced

The previous North Star, monthly returning external visitors, cannot be measured with the current analytics setup. Plausible identifies visitors with a hash that is salted daily and rotates every 24 hours, so the same visitor cannot be recognised across days or weeks. A monthly returning-visitor count is therefore not available from Plausible.

It is replaced by a measurable two-step funnel for Q1 2027.

---

## 3. Q1 2027 funnel

### (a) Primary metric

**Weekly unique external `statement_opened` events** in Plausible, with the operator's own IP excluded.

A `statement_opened` event is recorded when a visitor opens a statement page.

### (b) Demand and return proxy

- Unique external **`signup` conversions**, counted from Formspree submissions together with the Plausible `signup` event (fired on a successful Formspree submit).
- Visible **UTM click-backs** from the first Q4 earnings-alert email.

---

## 4. Go/no-go thresholds (31 March 2027)

| Step | Threshold |
|------|-----------|
| Primary | At least **50 unique external `statement_opened` events per week** during earnings weeks (Plausible, own IP excluded). |
| Demand and return proxy | At least **25 real external `signup` conversions** (Formspree + Plausible `signup`), plus visible UTM click-backs from the first Q4 earnings-alert email. |

---

## 5. Baseline (25 December 2026)

Effectively **0 external traffic** and **0 `signup` conversions** after the operator IP exclusion and the `signup` event went live.

Plausible figures recorded on 25 December 2026, before they can be treated as external demand:

| Metric | Last 7 days (18–24 Dec) | Last 30 days (25 Nov–24 Dec) |
|--------|-------------------------|------------------------------|
| Unique visitors | 8 | 24 |
| `statement_opened` (unique / total) | 2 / 15 | 2 / 15 |
| `signup` | 0 | 0 |
| Traffic sources | 100% Direct / None | 100% Direct / None |

These windows still include operator visits from before the IP exclusion and traffic to legacy World Cup pages. Formspree held about 2 real signups at the 13 December 2026 baseline. The clean external measurement starts from 25 December 2026.

---

## 6. Q1 2027 focus and stop-list

**Focus:** 80% distribution around the Q4 earnings season (January–February 2027), 20% product.

**Stop-list:**

- No companies #6–#20 before the five current companies (NVIDIA, ASML, Microsoft, Meta, SpaceX) show external traffic and signups.
- No further UI polish.
- No Tailwind CDN migration.
- No new scoring formulas.
- No SEC scrapers.

---

## 7. Review cadence

- **Weekly:** Review the primary metric first (unique external `statement_opened` events), then `signup` conversions and UTM click-backs.
- **31 March 2027:** Go/no-go decision against the thresholds in section 4.

---

*End of document*
