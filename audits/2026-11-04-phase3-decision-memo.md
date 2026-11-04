# Phase 3 decision memo — 2026-11-04

**Plan:** 90-DAY_DEMAND_VALIDATION_PLAN_v1.1.md  
**Period:** 2026-08-20 → 2026-11-18  
**Written:** 2026-11-04  
**Operator:** Titta  
**Status:** Terminal state recorded  

This memo applies the pre-registered decision matrix. It does not add a metric, a surface, or a scoring rule.

## 1. What had to exist by 2026-11-18

| Required item | State on 2026-11-04 |
|---|---|
| Frozen operational definition and weekly extraction method | Present. Counting rule v1.1. Funnel `Completed Accountability Lookup`. Timezone Europe/Amsterdam. |
| Baseline over ≥ 14 days after freeze | Closed 2026-09-14. Last-step unique **2** in 14 days. Raw ~1/week. Operator-adjusted ~0.5/week. |
| 8–12 pieces of structured qualitative feedback, or a documented reason for fewer | **0 recorded.** Reason in §4. |
| Decision memo applying the matrix | This document. |

## 2. Phase 2 close

Closed at **4 of 4–6** on 2026-11-04. The plan’s range is 4–6. Actions 5 and 6 were not executed.

| Action | Date | Venue | Note |
|---|---|---|---|
| 1 | 2026-09-21 | Own X | Detail URL only. 12 views, 0 replies at later readout. |
| 2 | 2026-09-27 | Two interest-form emails | Not CC'd. No second mail. No reply logged. |
| 3 | 2026-10-06 | Own X | Detail URL only. Tagged @WayneRooney (logged deviation). 6 views, 0 replies. X venue locked until 2026-10-20. |
| 4 | by 2026-10-15 | Two people already in the operator’s network | One action. Subject “A public record, not a pitch”. Names not in git. No reply logged. |

Exit measurement: Action 4 was the last action. The readout through 2026-11-04 is more than two weeks after 2026-10-15.

## 3. Numbers used

Source: `audits/2026-09-02-baseline-readout.md`. Official number is last-step unique on `Completed Accountability Lookup`.

| Window | Last-step unique | profile_viewed | Conversion |
|---|---|---|---|
| Baseline 2026-08-31 – 2026-09-14 | **2** | 6 | 33% |
| 2026-09-21 – 2026-09-27 | **2** | 4 | 50% |
| 2026-09-28 – 2026-10-05 | **0** | 2 | 0% |
| 2026-10-06 – 2026-10-12 | **1** | 4 | 25% |
| 2026-10-13 – 2026-10-19 | **1** | 3 | 33.3% |
| 2026-10-20 – 2026-10-27 | **3** | 4 | 75% |
| 2026-10-27 – 2026-11-04 | **3** | 3 | 100% |

Reading rules, carried forward:

- The last two windows overlap on 2026-10-27. Do not add them.
- Lengths are 7, 7, 8, and 9 days. Not equal weeks.
- Operator visits are not separable. 0 current visitors at the 2026-11-04 screenshots only says the operator was not on the site at that moment.
- Sources were not in the 2026-11-04 screenshots. Earlier snapshots showed Direct and AI Assistants, one Organic Search visitor, and no X row after Action 1.
- Phase 1 (2026-09-21) found no required-block defect on the live path. Friction is not the recorded bottleneck.

## 4. Qualitative feedback

Required: 8–12 pieces from people who completed the full path, or a documented reason for fewer.

Recorded pieces: **0**.

Reason fewer were obtained:

- Action 1 and Action 3 are public. Both had 0 replies at readout. Views were 12 and 6.
- Action 2 and Action 4 were private notes. No reply is logged in the repository. Absence of a log is not evidence of a reply.
- No feedback form response, no quoted reaction, and no completed-path interview is in the repository.

Feedback state for the matrix: **absent**.

## 5. Matrix application

Baseline used: raw ~1 last-step unique per week. Operator-adjusted ~0.5. The higher bar is the one that would be needed to claim movement; the lower bar is noted so a small rise is not hidden.

| Matrix row | Met? | Why |
|---|---|---|
| Sustained ≥ 3× baseline for ≥ 4 consecutive weeks, and supportive or neutral feedback → continue | No | No four consecutive weeks at ≥ 3. The 3s are two overlapping windows, not four weeks. Feedback is absent, not supportive. |
| Clear upward movement (≥ 2×) for ≥ 3 weeks, or one addressable bottleneck, and feedback that identifies a small pivot → small pivot | No | Two overlapping windows above baseline are not ≥ 2× sustained for ≥ 3 weeks once overlap and operator inseparability are applied. No feedback identifies a pivot. Phase 1 already closed the friction bottleneck. |
| No meaningful sustained movement after Phase 2, and weak, absent, or fundamental lack of interest → maintenance or pause | **Yes** | The rise is not a clear directional change that survives overlap, unequal windows, missing sources, and possible operator contamination. Feedback is absent. |
| Instrumentation not validated in 7 days → pause | No | Phase 0 Pass 2026-08-31, inside the recorded exception. |
| Time budget exceeded in ≥ 3 consecutive weeks → mid-point review | Not recorded | No overrun log. Not used. |

Grey-zone rule, applied: numbers alone that fall in a grey zone do not justify “continue”. These numbers are in that zone.

Kill triggers: none met. Phase 0 passed. Lookups after Phase 2 were not zero across a 4-week window. No initiative in this plan started without a NORTH_STAR row.

## 6. Chosen terminal state

**Maintenance mode.**

The matrix requires maintenance mode or pause. Maintenance is the recorded choice.

Reason: the archive, the checklists, the scoring pipeline, and the static Profile → Detail path already exist and were not found defective. Demand work did not produce a reason to continue current scope or to open a pivot. Pause would stop upkeep of a record the plan did not find broken. Maintenance keeps the record public and stops demand experiments.

What maintenance means here:

- No Phase 2 action 5 or 6.
- No new surface, including Callsheet, until a later plan says otherwise.
- Official scores, checklists, and the static archive stay as they are.
- A resolution still happens when a logged claim becomes due. That is upkeep, not a demand initiative.
- Weekly North Star extraction is no longer a demand-validation cadence. A readout is required only if a later plan reopens the question.

What this memo does not do:

- It does not claim the product is disproven. n is small.
- It does not claim the later 3s were demand.
- It does not authorise a pivot, a topic expansion, or an account system.

## 7. Table update

`NORTH_STAR.md` Phase 2 row: status `No clear impact`. Phase 3 row: status `Shipped`, terminal state maintenance mode.
