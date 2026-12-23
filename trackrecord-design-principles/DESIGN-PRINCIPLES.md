# Trackrecord Design Principles

**Last Updated**: 23 December 2026  
**Version**: 2.7  
**Status**: Active

## Overall Philosophy
Build calm, trustworthy experiences that respect user time and attention, support evidence-based decisions, and uphold ethical standards across all devices and contexts.

## Hard core values (non-negotiable)

1. **Simplicity** — every element, label, metric and link must earn its place for the investor or be deleted. Applied via The Algorithm: question every requirement, delete, then simplify what remains. When in doubt, remove it.
2. **Neutrality** — we show what was promised and what was reported; no opinions, rankings or loaded language.
3. **Traceability** — every number links to a primary filing and to the named executive who issued it.

Simplicity in practice (v1.2): one unified forecaster scorecard and one unified statement scorecard across the whole site, two text levels per card, calm white boxes instead of coloured ones, one quiet grey action-link style.

Simplicity in practice (v1.6): one consolidated profile scorecard whose outcome boxes are the filters, counts that always equal the cards shown (GAAP by default, Non-GAAP only when chosen), one company pill style everywhere, one 2-row card header, range bars on one fixed comparable scale, and statement pages built from the same card language. See VISUAL_SYSTEM.md section 0.

Every principle below serves these three values; a feature that adds noise fails review even if it is technically correct.

## Core Design Principles

### 1. Mobile First
Design experiences starting from the smallest screens and most constrained environments, then progressively enhance for larger devices. This ensures core functionality (navigation, key actions, content consumption) works seamlessly on mobile.

**Why it matters**: It forces prioritization and improves accessibility and performance across all platforms.

**Application**: Use responsive layouts, touch-friendly targets, simplified navigation (e.g., bottom tabs or drawers on mobile), and test core journeys on real devices early.

### 2. Transparency & Openness
Make data, processes, predictions, decisions, and system behaviors visible and verifiable by default. Provide clear methodology, sources, and outcomes so users can understand and trust the product.

**Why it matters**: Builds long-term credibility and accountability (core to Trackrecord.info’s mission).

**Application**: Surface accuracy metrics, data sources, real-time collaboration indicators, version history, and AI decision rationales prominently. Link to documentation or raw data where appropriate.

### 3. Clarity, Simplicity & Focused Calm (Remove All Non-Essentials)
Simplicity is a hard core value (see above), not a nice-to-have. Examples from v1.1: one headline score per executive (GAAP only, no double-weighted gross margin), no methodology jargon on cards, no duplicate links in the hero.

Ruthlessly eliminate clutter, decorative elements, and unnecessary features. Use generous whitespace, clear hierarchy, and calm neutral palettes so users can focus on content and tasks without cognitive overload.

**Why it matters**: Reduces distraction and supports deep work (echoing Notion’s calm aesthetic and Google’s homepage simplicity).

**Application**: 
- Default to minimal UI chrome, progressive disclosure, scannable layouts (big metrics, clean tables/cards), and intentional use of color/typography only for hierarchy or status.
- **Typography**: Use **Inter** as the primary typeface across all UI text (with system font fallback: `-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`). Leverage its variable font capabilities for precise weight and optical size control. This ensures consistent, highly legible, and performant rendering on all devices while maintaining a calm, modern aesthetic.

### 4. Adaptive, Inclusive & Accessible
Designs must adapt fluidly to different devices, screen sizes, orientations, user preferences (light/dark mode, dynamic color), abilities, and contexts. Prioritize high contrast, logical reading order, keyboard navigation, and screen-reader compatibility.

**Why it matters**: Ensures broad usability and aligns with Google’s responsive/adaptive approach and Trackrecord’s accessibility focus.

**Application**: Leverage system-level adaptations, test with diverse users/devices, and provide customization options without breaking core usability.

### 5. Data-Driven & Evidence-Based
Base visual and interaction decisions on verifiable metrics, user data, testing, and evidence rather than assumptions. Make data visible and actionable where relevant.

**Why it matters**: Directly from Trackrecord.info’s accountability ethos; ensures designs solve real problems.

**Application**: Use analytics, A/B tests, and performance metrics to iterate. Surface key data (e.g., accuracy scores) clearly in the UI.

### 6. Speed, Performance & Restraint
Optimize for perceived and actual speed through lightweight assets, efficient animations, predictable layouts, and minimal resource usage. Restrain from heavy effects that slow experiences.

**Why it matters**: Aligns with Google’s performance emphasis and supports calm, usable interfaces.

**Application**: Compress assets, use skeleton loaders thoughtfully, lazy-load content, and measure Core Web Vitals.

### 7. Ethical Design & Dark Patterns
Actively avoid manipulative patterns (e.g., deceptive defaults, hidden costs, addictive loops). Prioritize user autonomy, informed consent, privacy, and long-term well-being in all design decisions.

**Why it matters**: Ensures responsible innovation, especially for products involving data, predictions, or AI.

**Application**: Use clear language, opt-in mechanisms, transparent data practices, and regular ethical audits. Design for user empowerment rather than engagement at all costs.

## Applying these principles
Concrete, locked Release 1 rules live in [VISUAL_SYSTEM.md](./VISUAL_SYSTEM.md). Its rules apply by default; only the items under *Default vs. exception* need Koen's decision. In short: Inter 400/500 only, colour reserved for outcomes, single-line pills, scorecards instead of tables, pure-CSS visuals, unit-safe medians.
