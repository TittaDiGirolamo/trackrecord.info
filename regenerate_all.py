#!/usr/bin/env python3
"""Lean static site generator for Trackrecord.info (Release 1 — People-first corporate guidance)."""

from __future__ import annotations

import html
import json
import statistics
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
DATA_DIR = REPO_ROOT / "data"
PEOPLE_PATH = DATA_DIR / "people.jsonl"
GUIDANCE_PATH = DATA_DIR / "guidance_v1.jsonl"

VALID_OUTCOMES = {
    "Within range",
    "Above range",
    "Below range",
    "Pending",
    "Unscored (point)",
    "Unscored (qualitative)",
}
RANGED_OUTCOMES = {"Within range", "Above range", "Below range"}
VALID_VERSIONS = {"first", "last"}
VALID_LABELS = {"Backfilled", "Pre-committed"}
VALID_ATTRIBUTION = {"Company Outlook (CFO + CEO)", "Individual statement"}
X_URL = "https://x.com/titta_girolamo"

EXT_ICON = (
    '<svg class="w-3.5 h-3.5 ml-1 inline-block shrink-0" viewBox="0 0 16 16" fill="none" '
    'stroke="currentColor" stroke-width="1.5" aria-hidden="true">'
    '<path d="M6 3h7v7M13 3L6 10" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)

PLAUSIBLE_SNIPPET = """  <script async src="https://plausible.io/js/pa-MQu87Y2WzO-sB_YzB2L-N.js"></script>
  <script>
    window.plausible=window.plausible||function(){(plausible.q=plausible.q||[]).push(arguments)},plausible.init=plausible.init||function(i){plausible.o=i||{}};
    plausible.init()
  </script>"""


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def load_jsonl(path: Path) -> list[dict]:
    items: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            items.append(json.loads(line))
    return items


def validate_data(people: list[dict], records: list[dict]) -> dict[str, dict]:
    """Lightweight schema check (~25 lines) enforcing all locked v1 rules."""
    people_map: dict[str, dict] = {}
    for p in people:
        pid = p["person_id"]
        assert pid not in people_map, f"Duplicate person_id: {pid}"
        assert p.get("name") and p.get("roles"), f"Incomplete person record: {pid}"
        people_map[pid] = p

    seen_ids: set[str] = set()
    all_ids = {r["record_id"] for r in records}
    for r in records:
        rid = r["record_id"]
        assert rid not in seen_ids, f"Duplicate record_id: {rid}"
        seen_ids.add(rid)
        assert isinstance(r.get("person_ids"), list) and len(r["person_ids"]) >= 1, f"Empty person_ids on {rid}"
        assert all(pid in people_map for pid in r["person_ids"]), f"Unknown person_id on {rid}"
        assert r["outcome"] in VALID_OUTCOMES, f"Invalid outcome on {rid}: {r['outcome']}"
        assert r["guidance_version"] in VALID_VERSIONS, f"Invalid guidance_version on {rid}"
        assert r["label"] in VALID_LABELS, f"Invalid label on {rid}"
        assert r["attribution_type"] in VALID_ATTRIBUTION, f"Invalid attribution_type on {rid}"
        if r["guidance_version"] == "last":
            assert r.get("supersedes_id") in all_ids, f"Missing supersedes_id on {rid}"
        if r["outcome"] in RANGED_OUTCOMES:
            assert r["guidance_low"] is not None and r["guidance_high"] is not None, f"Missing range on {rid}"
            assert r["actual_value"] is not None, f"Missing actual_value on {rid}"
        if r["guidance_low"] is None:
            assert r["outcome"].startswith("Unscored") or r["outcome"] == "Pending", f"Non-ranged scored on {rid}"
    return people_map


def outcome_pill(outcome: str) -> str:
    styles = {
        "Within range": "bg-emerald-600 text-white",
        "Above range": "bg-sky-600 text-white",
        "Below range": "bg-rose-600 text-white",
        "Pending": "bg-amber-500 text-white",
        "Unscored (point)": "bg-slate-200 text-slate-700",
        "Unscored (qualitative)": "bg-slate-200 text-slate-700",
    }
    cls = styles.get(outcome, "bg-slate-200 text-slate-700")
    return f'<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal {cls}">{esc(outcome)}</span>'


def label_pill(label: str) -> str:
    cls = "bg-emerald-50 text-emerald-700" if label == "Pre-committed" else "bg-slate-100 text-slate-600"
    return f'<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal {cls}">{esc(label)}</span>'


def format_median(values: list[float], unit: str | None) -> str:
    if not values:
        return "—"
    med = statistics.median(values)
    sign = "+" if med > 0 else ""
    if unit == "percent":
        return f"{sign}{med:.2f}%"
    if unit == "bps":
        return f"{sign}{round(med):,} bps"
    return f"{sign}{med:.2f}"


def compute_person_stats(person_records: list[dict]) -> dict:
    """Headline counts + median deviations from first-guidance ranged resolved records only."""
    first_records = [r for r in person_records if r["guidance_version"] == "first"]
    ranged_resolved = [r for r in first_records if r["outcome"] in RANGED_OUTCOMES]
    counts = {
        "Within range": sum(1 for r in ranged_resolved if r["outcome"] == "Within range"),
        "Above range": sum(1 for r in ranged_resolved if r["outcome"] == "Above range"),
        "Below range": sum(1 for r in ranged_resolved if r["outcome"] == "Below range"),
        "Pending": sum(1 for r in first_records if r["outcome"] == "Pending"),
        "Unscored": sum(1 for r in first_records if r["outcome"].startswith("Unscored")),
        "Total ranged": len(ranged_resolved),
        "Total first": len(first_records),
        "Total all": len(person_records),
        "Revisions": sum(1 for r in person_records if r["guidance_version"] == "last"),
    }

    by_metric: dict[str, dict] = {}
    for r in ranged_resolved:
        key = r["metric_label"]
        entry = by_metric.setdefault(
            key,
            {
                "metric_label": key,
                "within": 0,
                "above": 0,
                "below": 0,
                "devs": [],
                "dev_unit": r["deviation_unit"],
            },
        )
        if r["outcome"] == "Within range":
            entry["within"] += 1
        elif r["outcome"] == "Above range":
            entry["above"] += 1
        elif r["outcome"] == "Below range":
            entry["below"] += 1
        if r["deviation_numeric"] is not None:
            entry["devs"].append(float(r["deviation_numeric"]))

    metric_rows = []
    for entry in by_metric.values():
        total = entry["within"] + entry["above"] + entry["below"]
        metric_rows.append(
            {
                "metric_label": entry["metric_label"],
                "within": entry["within"],
                "above": entry["above"],
                "below": entry["below"],
                "total": total,
                "median": format_median(entry["devs"], entry["dev_unit"]),
            }
        )
    return {"counts": counts, "metrics": metric_rows}


def render_shell(
    *,
    title: str,
    description: str,
    canonical_path: str,
    body_html: str,
    active_nav: str = "",
    extra_head: str = "",
    extra_scripts: str = "",
) -> str:
    nav_items = [
        ("/", "People", "people"),
        ("/methodology.html", "Methodology", "methodology"),
        ("/archive/wc2026/", "Archive", "archive"),
    ]
    desktop_links = []
    mobile_links = []
    for href, label, key in nav_items:
        cls = "text-slate-900" if active_nav == key else "text-slate-600 hover:text-slate-900"
        desktop_links.append(f'<a href="{href}" class="font-normal {cls} transition-colors">{label}</a>')
        mobile_links.append(f'<a href="{href}" class="block py-2 font-normal {cls} transition-colors">{label}</a>')

    return f"""<!DOCTYPE html>
<html lang="en" class="overflow-x-hidden">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="https://trackrecord.info{canonical_path}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="https://trackrecord.info{canonical_path}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:site_name" content="Trackrecord.info">
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500&display=swap');
    body, h1, h2, h3, h4, a, button, input, p, span, div, td, th, li {{
      font-family: 'Inter', system-ui, -apple-system, sans-serif;
    }}
    .honeypot {{
      position: absolute;
      left: -9999px;
      width: 1px;
      height: 1px;
      overflow: hidden;
    }}
  </style>
{PLAUSIBLE_SNIPPET}
{extra_head}
</head>
<body class="bg-white text-slate-800 font-normal antialiased">
  <header class="max-w-5xl mx-auto px-6 py-6">
    <div class="flex items-center justify-between">
      <a href="/" class="flex items-center gap-2.5">
        <span class="w-7 h-7 bg-slate-900 rounded-lg inline-flex items-center justify-center text-white text-xs font-medium">TR</span>
        <span class="text-lg font-normal tracking-tight text-slate-900">Trackrecord.info</span>
      </a>
      <nav class="hidden md:flex items-center gap-7 text-sm" aria-label="Primary">
        {"".join(desktop_links)}
        <a href="{esc(X_URL)}" target="_blank" rel="noopener noreferrer" class="font-normal text-slate-600 hover:text-slate-900 transition-colors inline-flex items-center">Follow on X{EXT_ICON}</a>
      </nav>
      <button id="mobile-menu-btn" type="button" class="md:hidden p-2 rounded-lg text-slate-600 hover:text-slate-900" aria-label="Toggle menu" aria-expanded="false">
        <svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
          <path d="M4 7h16M4 12h16M4 17h16" stroke-linecap="round"/>
        </svg>
      </button>
    </div>
    <div id="mobile-menu" class="hidden md:hidden mt-4 pt-2 space-y-1 text-sm">
      {"".join(mobile_links)}
      <a href="{esc(X_URL)}" target="_blank" rel="noopener noreferrer" class="block py-2 font-normal text-slate-600 hover:text-slate-900 transition-colors">Follow on X</a>
    </div>
  </header>

  <main class="max-w-5xl mx-auto px-6 pb-20">
{body_html}
  </main>

  <footer class="max-w-5xl mx-auto px-6 py-10 text-xs text-slate-400 space-y-2">
    <p>Data source: <span class="font-mono">data/people.jsonl</span> and <span class="font-mono">data/guidance_v1.jsonl</span> (primary company filings and official earnings releases).</p>
    <p class="flex flex-wrap gap-x-5 gap-y-1">
      <a href="/methodology.html" class="text-slate-500 hover:text-slate-900 transition-colors">Methodology</a>
      <a href="/archive/wc2026/" class="text-slate-500 hover:text-slate-900 transition-colors">World Cup 2026 archive</a>
      <a href="{esc(X_URL)}" target="_blank" rel="noopener noreferrer" class="text-slate-500 hover:text-slate-900 transition-colors">Follow on X</a>
    </p>
  </footer>

  <script>
    (function () {{
      var btn = document.getElementById('mobile-menu-btn');
      var menu = document.getElementById('mobile-menu');
      if (btn && menu) {{
        btn.addEventListener('click', function () {{
          var open = menu.classList.toggle('hidden');
          btn.setAttribute('aria-expanded', String(!open));
        }});
      }}
    }})();
  </script>
{extra_scripts}
</body>
</html>
"""


def build_homepage(people: list[dict], records: list[dict]) -> str:
    # Deduplicated site-wide and per-company totals by record_id
    by_company_records: dict[str, dict[str, dict]] = defaultdict(dict)
    all_unique: dict[str, dict] = {}
    for r in records:
        all_unique[r["record_id"]] = r
        by_company_records[r["company_slug"]][r["record_id"]] = r

    def summarize_unique(rec_map: dict[str, dict]) -> dict[str, int]:
        vals = list(rec_map.values())
        return {
            "total": len(vals),
            "resolved": sum(1 for r in vals if r["outcome"] != "Pending"),
            "pending": sum(1 for r in vals if r["outcome"] == "Pending"),
            "first_ranged": sum(
                1 for r in vals if r["guidance_version"] == "first" and r["outcome"] in RANGED_OUTCOMES
            ),
        }

    summary_data = {"all": summarize_unique(all_unique)}
    companies_ordered = []
    seen_co = set()
    for p in people:
        cslug = p["current_company_slug"]
        if cslug not in seen_co:
            seen_co.add(cslug)
            companies_ordered.append((cslug, p["current_company"]))
            summary_data[cslug] = summarize_unique(by_company_records[cslug])

    cards_html = []
    for p in people:
        pid = p["person_id"]
        p_recs = [r for r in records if pid in r["person_ids"]]
        stats = compute_person_stats(p_recs)
        c = stats["counts"]
        company_slugs = sorted({r["company_slug"] for r in p_recs} | {p["current_company_slug"]})
        metric_lines = []
        for m in stats["metrics"]:
            metric_lines.append(
                f'<div class="flex items-baseline justify-between gap-3 text-sm">'
                f'<span class="text-slate-600">{esc(m["metric_label"])}</span>'
                f'<span class="font-mono text-slate-900">{m["within"]}/{m["total"]} within · med {esc(m["median"])}</span>'
                f'</div>'
            )
        if not metric_lines:
            metric_lines.append(
                '<p class="text-sm text-slate-500">No ranged resolved first-guidance records yet (see qualitative/revision records on profile).</p>'
            )

        cards_html.append(f"""      <a href="/people/{esc(pid)}.html" data-companies="{esc(','.join(company_slugs))}" class="person-card block p-6 rounded-2xl bg-slate-50 hover:bg-slate-100/80 transition-colors space-y-5">
        <div class="flex items-start justify-between gap-4">
          <div>
            <h2 class="text-xl font-medium tracking-tight text-slate-900">{esc(p["name"])}</h2>
            <p class="mt-1 text-sm font-normal text-slate-600">{esc(p["current_role"])}</p>
          </div>
          <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-emerald-50 text-emerald-700 shrink-0">{esc(p["current_company"])}</span>
        </div>

        <div class="flex flex-wrap gap-2">
          <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-emerald-600 text-white">{c["Within range"]} within range</span>
          <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-sky-600 text-white">{c["Above range"]} above range</span>
          <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-rose-600 text-white">{c["Below range"]} below range</span>
          {f'<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-amber-500 text-white">{c["Pending"]} pending</span>' if c["Pending"] else ''}
          {f'<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-slate-200 text-slate-700">{c["Unscored"]} unscored</span>' if c["Unscored"] else ''}
        </div>

        <div class="space-y-1.5 pt-1">
          {"".join(metric_lines)}
        </div>

        <p class="text-xs text-slate-400 font-mono">
          {c["Total first"]} first-guidance records{f' · {c["Revisions"]} revision(s)' if c["Revisions"] else ''} · View profile →
        </p>
      </a>""")

    filter_buttons = [
        '<button type="button" data-filter="all" class="company-filter-btn px-3.5 py-1.5 rounded-full text-sm font-normal bg-slate-900 text-white transition-colors">All companies</button>'
    ]
    for cslug, cname in companies_ordered:
        filter_buttons.append(
            f'<button type="button" data-filter="{esc(cslug)}" class="company-filter-btn px-3.5 py-1.5 rounded-full text-sm font-normal bg-slate-100 text-slate-600 hover:text-slate-900 transition-colors">{esc(cname)}</button>'
        )

    tot = summary_data["all"]
    body = f"""    <section class="pt-10 pb-12 max-w-3xl space-y-5">
      <div class="inline-flex items-center gap-x-2 px-3 py-1 rounded-full text-xs font-normal bg-slate-50 text-slate-600">
        <span class="w-2 h-2 bg-emerald-500 rounded-full"></span>
        <span>People-first corporate guidance tracker</span>
      </div>
      <h1 class="text-4xl md:text-5xl font-medium tracking-tight leading-tight text-slate-900">
        Verify executive guidance against reported results
      </h1>
      <p class="text-lg font-normal text-slate-600 leading-relaxed">
        Trackrecord.info logs official financial guidance issued by named executives and compares every forecast against reported outcomes from primary filings — showing whether results landed within, above, or below management's stated range.
      </p>
      <div class="flex flex-wrap items-center gap-6 pt-1 text-sm">
        <a href="/methodology.html" class="font-normal text-emerald-700 hover:text-emerald-800 transition-colors">Read methodology →</a>
        <span id="site-totals" class="font-mono text-slate-500">
          {len(people)} executives · {tot["total"]} unique records ({tot["resolved"]} resolved, {tot["pending"]} pending)
        </span>
      </div>
    </section>

    <section class="space-y-6">
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p class="text-sm font-normal text-emerald-600 mb-1">Tracked executives</p>
          <h2 class="text-2xl md:text-3xl font-medium tracking-tight text-slate-900">People</h2>
        </div>
        <div class="flex flex-wrap items-center gap-2" role="group" aria-label="Filter by company">
          {"".join(filter_buttons)}
        </div>
      </div>

      <div class="grid md:grid-cols-2 gap-5" id="people-grid">
{"".join(cards_html)}
      </div>

      <p class="text-xs text-slate-400">
        Headline profile counts reflect first-guidance ranged outcomes only; revised guidance is shown alongside on each profile. Site and company totals deduplicate shared Company Outlook records by record ID so no quarter is counted twice.
      </p>
    </section>"""

    script = f"""  <script>
    (function () {{
      var SUMMARY = {json.dumps(summary_data)};
      var buttons = document.querySelectorAll('.company-filter-btn');
      var cards = document.querySelectorAll('.person-card');
      var totalsEl = document.getElementById('site-totals');

      function applyFilter(slug) {{
        var visiblePeople = 0;
        cards.forEach(function (card) {{
          var companies = (card.getAttribute('data-companies') || '').split(',');
          var show = slug === 'all' || companies.indexOf(slug) !== -1;
          card.classList.toggle('hidden', !show);
          if (show) visiblePeople += 1;
        }});
        buttons.forEach(function (btn) {{
          var active = btn.getAttribute('data-filter') === slug;
          btn.className = active
            ? 'company-filter-btn px-3.5 py-1.5 rounded-full text-sm font-normal bg-slate-900 text-white transition-colors'
            : 'company-filter-btn px-3.5 py-1.5 rounded-full text-sm font-normal bg-slate-100 text-slate-600 hover:text-slate-900 transition-colors';
        }});
        var s = SUMMARY[slug] || SUMMARY.all;
        if (totalsEl) {{
          totalsEl.textContent = visiblePeople + ' executive' + (visiblePeople === 1 ? '' : 's') +
            ' · ' + s.total + ' unique records (' + s.resolved + ' resolved, ' + s.pending + ' pending)';
        }}
      }}

      buttons.forEach(function (btn) {{
        btn.addEventListener('click', function () {{
          applyFilter(btn.getAttribute('data-filter'));
        }});
      }});
    }})();
  </script>"""

    return render_shell(
        title="Trackrecord.info • Verify executive guidance against reported results",
        description="People-first corporate guidance tracker comparing official financial ranges issued by named executives against reported outcomes from primary filings.",
        canonical_path="/",
        body_html=body,
        active_nav="people",
        extra_scripts=script,
    )


def build_person_page(person: dict, records: list[dict], all_by_id: dict[str, dict]) -> str:
    pid = person["person_id"]
    p_recs = sorted(
        [r for r in records if pid in r["person_ids"]],
        key=lambda r: (r["guidance_date"], r["record_id"]),
        reverse=True,
    )
    stats = compute_person_stats(p_recs)
    c = stats["counts"]

    # Map first_id -> list of last revision records
    revisions_for: dict[str, list[dict]] = defaultdict(list)
    for r in p_recs:
        if r["guidance_version"] == "last" and r.get("supersedes_id"):
            revisions_for[r["supersedes_id"]].append(r)

    # Role timeline
    role_items = []
    for role in person["roles"]:
        span = f"{role['start_date']} to {role['end_date'] or 'present'}"
        role_items.append(
            f'<li class="flex flex-wrap items-baseline justify-between gap-2 text-sm">'
            f'<span class="text-slate-900">{esc(role["role"])} · {esc(role["company"])}</span>'
            f'<span class="font-mono text-slate-500">{esc(span)}</span>'
            f'</li>'
        )

    # Definition change & reporting-scope callouts
    def_flags = [r for r in p_recs if r.get("definition_change", {}).get("flag")]
    scope_notes = []
    for r in p_recs:
        if "discontinued reporting quarterly Net bookings" in (r.get("note") or ""):
            scope_notes.append(
                "ASML Q1 2026 reporting-scope note: starting Q1 2026, ASML discontinued reporting quarterly Net bookings in the earnings summary table (not a core guidance metric, logged for reporting-scope tracking)."
            )
            break

    flags_html = ""
    if def_flags or scope_notes:
        items = []
        for r in def_flags:
            items.append(
                f'<p class="text-sm text-slate-800"><span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-amber-500 text-white mr-2">Definition change</span>'
                f'<a href="/statements/{esc(r["record_id"])}.html" class="text-emerald-700 hover:text-emerald-800">{esc(r["period"])} {esc(r["metric_label"])}</a>: {esc(r["definition_change"]["note"])}</p>'
            )
        for s in scope_notes:
            items.append(
                f'<p class="text-sm text-slate-800"><span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-slate-200 text-slate-700 mr-2">Reporting scope</span>{esc(s)}</p>'
            )
        flags_html = f"""    <section class="mt-8 p-6 rounded-2xl bg-amber-50 space-y-3">
      <p class="text-sm font-normal text-amber-800">Definition and reporting-scope notices</p>
      {"".join(items)}
    </section>"""

    # Metric summary cards
    metric_cards = []
    for m in stats["metrics"]:
        metric_cards.append(f"""        <div class="p-5 rounded-2xl bg-slate-50 space-y-2">
          <p class="text-sm font-normal text-slate-600">{esc(m["metric_label"])}</p>
          <p class="text-2xl font-medium tracking-tight text-slate-900">{m["within"]}/{m["total"]} within range</p>
          <p class="text-sm font-mono text-slate-500">Above: {m["above"]} · Below: {m["below"]} · Median: {esc(m["median"])}</p>
        </div>""")

    # Group records by attribution_type so Company Outlook and Individual statement are visibly distinct
    def render_record_rows(group_recs: list[dict]) -> str:
        rows = []
        for r in group_recs:
            ver_badge = (
                '<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-slate-200 text-slate-700">Revised (last)</span>'
                if r["guidance_version"] == "last"
                else '<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-slate-100 text-slate-600">First</span>'
            )
            def_badge = (
                ' <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-amber-500 text-white">Definition change</span>'
                if r.get("definition_change", {}).get("flag")
                else ""
            )
            rev_link = ""
            if r["guidance_version"] == "last" and r.get("supersedes_id"):
                rev_link = f'<div class="mt-1 text-xs text-slate-400">Revises <a href="/statements/{esc(r["supersedes_id"])}.html" class="text-emerald-700 hover:text-emerald-800 font-mono">{esc(r["supersedes_id"])}</a></div>'
            elif r["record_id"] in revisions_for:
                links = ", ".join(
                    f'<a href="/statements/{esc(rev["record_id"])}.html" class="text-emerald-700 hover:text-emerald-800 font-mono">{esc(rev["period"])} last</a>'
                    for rev in revisions_for[r["record_id"]]
                )
                rev_link = f'<div class="mt-1 text-xs text-slate-400">Later revised: {links}</div>'

            rows.append(f"""          <tr class="hover:bg-slate-50/80 transition-colors">
            <td class="py-3.5 pr-4 align-top whitespace-nowrap">
              <a href="/statements/{esc(r["record_id"])}.html" class="text-slate-900 hover:text-emerald-700 transition-colors">{esc(r["period"])}</a>
              <div class="text-xs font-mono text-slate-400">{esc(r["guidance_date"])}</div>
            </td>
            <td class="py-3.5 pr-4 align-top">
              <a href="/statements/{esc(r["record_id"])}.html" class="text-slate-900 hover:text-emerald-700 transition-colors">{esc(r["metric_label"])}</a>
              <div class="mt-1 flex flex-wrap gap-1.5">{ver_badge} {label_pill(r["label"])}{def_badge}</div>
              {rev_link}
            </td>
            <td class="py-3.5 pr-4 align-top text-sm text-slate-800">
              <div>{esc(r["guidance_text"])}</div>
              <div class="text-xs font-mono text-slate-400">Band: {esc(r["band_width"])}</div>
            </td>
            <td class="py-3.5 pr-4 align-top text-sm font-mono text-slate-900 whitespace-nowrap">{esc(r["actual_text"])}</td>
            <td class="py-3.5 pr-4 align-top text-sm font-mono text-slate-600 whitespace-nowrap">{esc(r["deviation_text"])}</td>
            <td class="py-3.5 align-top whitespace-nowrap">{outcome_pill(r["outcome"])}</td>
          </tr>""")
        return "\n".join(rows)

    outlook_recs = [r for r in p_recs if r["attribution_type"] == "Company Outlook (CFO + CEO)"]
    indiv_recs = [r for r in p_recs if r["attribution_type"] == "Individual statement"]

    tables_html = []
    for heading, caption, group in [
        (
            "Company Outlook (CFO + CEO)",
            "Official quarterly and annual outlook tables attributed to the CFO and CEO locked on the issue date.",
            outlook_recs,
        ),
        (
            "Individual statements",
            "Quantitative guidance given individually in Q&A, interviews, or prepared remarks.",
            indiv_recs,
        ),
    ]:
        if not group:
            continue
        tables_html.append(f"""    <section class="mt-12 space-y-4">
      <div>
        <p class="text-sm font-normal text-emerald-600 mb-1">Attribution group</p>
        <h2 class="text-2xl font-medium tracking-tight text-slate-900">{esc(heading)}</h2>
        <p class="mt-1 text-sm font-normal text-slate-600">{esc(caption)}</p>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead>
            <tr class="text-xs font-mono text-slate-400">
              <th class="pb-3 pr-4 font-normal">Period</th>
              <th class="pb-3 pr-4 font-normal">Metric</th>
              <th class="pb-3 pr-4 font-normal">Guidance</th>
              <th class="pb-3 pr-4 font-normal">Actual</th>
              <th class="pb-3 pr-4 font-normal">Deviation</th>
              <th class="pb-3 font-normal">Outcome</th>
            </tr>
          </thead>
          <tbody>
{render_record_rows(group)}
          </tbody>
        </table>
      </div>
    </section>""")

    body = f"""    <nav class="pt-4 text-sm text-slate-500">
      <a href="/" class="hover:text-slate-900 transition-colors">← All people</a>
    </nav>

    <section class="pt-6 space-y-5 max-w-3xl">
      <div class="flex flex-wrap items-center gap-2">
        <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-emerald-50 text-emerald-700">{esc(person["current_company"])}</span>
        <span class="text-xs font-mono text-slate-400">Roster added: {esc(person["roster_added_date"])}</span>
      </div>
      <h1 class="text-4xl md:text-5xl font-medium tracking-tight leading-tight text-slate-900">{esc(person["name"])}</h1>
      <p class="text-lg font-normal text-slate-600">{esc(person["current_role"])}</p>

      <div class="flex flex-wrap gap-2 pt-1">
        <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-emerald-600 text-white">{c["Within range"]} within range</span>
        <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-sky-600 text-white">{c["Above range"]} above range</span>
        <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-rose-600 text-white">{c["Below range"]} below range</span>
        {f'<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-amber-500 text-white">{c["Pending"]} pending</span>' if c["Pending"] else ''}
        {f'<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-slate-200 text-slate-700">{c["Unscored"]} unscored</span>' if c["Unscored"] else ''}
      </div>
    </section>

    <section class="mt-10 grid md:grid-cols-3 gap-4">
      {"".join(metric_cards) if metric_cards else '<div class="p-5 rounded-2xl bg-slate-50 md:col-span-3 text-sm text-slate-600">No ranged resolved first-guidance records yet; see the guidance table below for qualitative and revision records.</div>'}
    </section>
    <p class="mt-3 text-xs text-slate-400">
      Headline counts and medians include first-guidance ranged outcomes only. Revised (last) guidance and unscored point/qualitative guidance are listed below as context.
    </p>

{flags_html}

    <section class="mt-10 p-6 rounded-2xl bg-slate-50 space-y-3 max-w-3xl">
      <p class="text-sm font-normal text-emerald-600">Role timeline</p>
      <ul class="space-y-2">
        {"".join(role_items)}
      </ul>
    </section>

{"".join(tables_html)}

    <section class="mt-14 p-7 rounded-3xl bg-slate-50 max-w-2xl space-y-4" id="follow-person">
      <div>
        <p class="text-sm font-normal text-emerald-600 mb-1">Email alerts</p>
        <h2 class="text-2xl font-medium tracking-tight text-slate-900">Follow {esc(person["name"])}</h2>
        <p class="mt-1 text-sm font-normal text-slate-600">
          Get notified when new quarterly or annual guidance is logged or resolved for {esc(person["name"])}. No spam, no investment advice.
        </p>
      </div>
      <form id="follow-form" action="https://formspree.io/f/xjgznjrr" method="POST" class="flex flex-col sm:flex-row gap-3">
        <input type="email" name="email" required placeholder="you@domain.com" aria-label="Email address" class="flex-1 px-4 py-2.5 rounded-xl bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-600">
        <input type="hidden" name="person_id" value="{esc(pid)}">
        <input type="hidden" name="person_name" value="{esc(person["name"])}">
        <input type="hidden" name="source_page" id="field-source-page" value="/people/{esc(pid)}.html">
        <input type="hidden" name="utm_source" id="field-utm-source" value="">
        <input type="hidden" name="utm_medium" id="field-utm-medium" value="">
        <input type="hidden" name="utm_campaign" id="field-utm-campaign" value="">
        <input type="text" name="_gotcha" tabindex="-1" autocomplete="off" class="honeypot" aria-hidden="true">
        <button type="submit" id="follow-submit" class="px-5 py-2.5 rounded-xl bg-slate-900 text-white text-sm font-normal hover:bg-slate-800 transition-colors shrink-0">
          Follow this person
        </button>
      </form>
      <p id="follow-status" class="text-sm text-emerald-700 hidden" role="status"></p>
    </section>"""

    script = """  <script>
    (function () {
      var params = new URLSearchParams(window.location.search);
      var setVal = function (id, val) {
        var el = document.getElementById(id);
        if (el && val) el.value = val;
      };
      setVal('field-source-page', window.location.href);
      setVal('field-utm-source', params.get('utm_source') || '');
      setVal('field-utm-medium', params.get('utm_medium') || '');
      setVal('field-utm-campaign', params.get('utm_campaign') || '');

      var form = document.getElementById('follow-form');
      var btn = document.getElementById('follow-submit');
      var status = document.getElementById('follow-status');
      if (!form || !btn || !status) return;

      form.addEventListener('submit', async function (e) {
        e.preventDefault();
        btn.disabled = true;
        var orig = btn.textContent;
        btn.textContent = 'Sending...';
        status.classList.add('hidden');
        try {
          var res = await fetch(form.action, {
            method: 'POST',
            body: new FormData(form),
            headers: { 'Accept': 'application/json' }
          });
          if (res.ok) {
            status.textContent = 'Subscribed. You will receive updates for this executive.';
            status.className = 'text-sm text-emerald-700';
            form.reset();
          } else {
            status.textContent = 'Submission failed. Please try again.';
            status.className = 'text-sm text-rose-600';
          }
        } catch (err) {
          status.textContent = 'Connection error. Please try again.';
          status.className = 'text-sm text-rose-600';
        } finally {
          btn.disabled = false;
          btn.textContent = orig;
        }
      });
    })();
  </script>"""

    return render_shell(
        title=f"{person['name']} • Corporate guidance track record • Trackrecord.info",
        description=f"Verified financial guidance track record for {person['name']} ({person['current_company']}), scored against primary filings.",
        canonical_path=f"/people/{pid}.html",
        body_html=body,
        active_nav="people",
        extra_scripts=script,
    )


def build_statement_page(record: dict, all_by_id: dict[str, dict], superseded_by: dict[str, list[str]]) -> str:
    rid = record["record_id"]
    exec_cards = []
    for ex in record["executives_at_issue"]:
        exec_cards.append(
            f'<a href="/people/{esc(ex["person_id"])}.html" class="block p-4 rounded-2xl bg-slate-50 hover:bg-slate-100 transition-colors">'
            f'<p class="text-base font-medium text-slate-900">{esc(ex["name"])}</p>'
            f'<p class="text-sm font-normal text-slate-600">{esc(ex["role_at_issue"])} · {esc(record["company"])}</p>'
            f'<p class="mt-1 text-xs font-normal text-slate-400">{esc(ex["attribution_basis"])}</p>'
            f'</a>'
        )

    revision_note = ""
    if record["guidance_version"] == "last" and record.get("supersedes_id"):
        sid = record["supersedes_id"]
        revision_note = (
            f'<div class="p-4 rounded-2xl bg-slate-50 text-sm text-slate-800">'
            f'Revision context: this is the <strong>last</strong> formal guidance for {esc(record["period"])}, superseding '
            f'<a href="/statements/{esc(sid)}.html" class="text-emerald-700 hover:text-emerald-800 font-mono">{esc(sid)}</a>. '
            f'Only first guidance counts in headline profile scores.</div>'
        )
    elif rid in superseded_by:
        links = ", ".join(
            f'<a href="/statements/{esc(cid)}.html" class="text-emerald-700 hover:text-emerald-800 font-mono">{esc(cid)}</a>'
            for cid in superseded_by[rid]
        )
        revision_note = (
            f'<div class="p-4 rounded-2xl bg-slate-50 text-sm text-slate-800">'
            f'Revision context: this is the <strong>first</strong> formal guidance for {esc(record["period"])} (counted in headline scores). '
            f'Later revised by: {links}.</div>'
        )

    def_html = ""
    if record.get("definition_change", {}).get("flag"):
        def_html = f"""    <section class="mt-8 p-6 rounded-2xl bg-amber-50 space-y-2">
      <p class="text-sm font-normal text-amber-800">Definition change</p>
      <p class="text-sm font-normal text-slate-800 leading-relaxed">{esc(record["definition_change"]["note"])}</p>
    </section>"""

    mid_q_html = ""
    if record.get("mid_quarter_disclosure"):
        mid_q_html = f"""    <section class="mt-8 p-6 rounded-2xl bg-slate-50 space-y-2">
      <p class="text-sm font-normal text-emerald-600">Mid-period disclosure</p>
      <p class="text-sm font-normal text-slate-800 leading-relaxed">{esc(record["mid_quarter_disclosure"])}</p>
    </section>"""

    actual_source_html = (
        f'<a href="{esc(record["actual_url"])}" target="_blank" rel="noopener noreferrer" '
        f'class="text-sm font-normal text-emerald-700 hover:text-emerald-800 transition-colors inline-flex items-center">'
        f'Primary results filing{EXT_ICON}</a>'
        if record.get("actual_url")
        else '<span class="text-sm font-mono text-slate-400">Awaiting results release</span>'
    )

    primary_person = record["person_ids"][0]
    body = f"""    <nav class="pt-4 text-sm text-slate-500 flex flex-wrap gap-3">
      <a href="/" class="hover:text-slate-900 transition-colors">← All people</a>
      <span>·</span>
      <a href="/people/{esc(primary_person)}.html" class="hover:text-slate-900 transition-colors">{esc(record["executives_at_issue"][0]["name"])}</a>
    </nav>

    <section class="pt-6 max-w-3xl space-y-4">
      <div class="flex flex-wrap items-center gap-2">
        {outcome_pill(record["outcome"])}
        {label_pill(record["label"])}
        <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-emerald-50 text-emerald-700">{esc(record["company"])}</span>
        <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-normal bg-slate-100 text-slate-600">{esc(record["attribution_type"])}</span>
      </div>
      <h1 class="text-3xl md:text-4xl font-medium tracking-tight leading-tight text-slate-900">
        {esc(record["company"])} {esc(record["period"])} · {esc(record["metric_label"])}
      </h1>
      <p class="text-sm font-mono text-slate-500">
        Issued: {esc(record["guidance_date"])} · Period end: {esc(record["period_end_date"])} · Resolved: {esc(record["actual_date"] or "Pending")}
      </p>
      <p class="text-xs font-mono text-slate-400">{esc(rid)}</p>
    </section>

    <section class="mt-8 grid sm:grid-cols-3 gap-4 max-w-3xl">
      <div class="p-5 rounded-2xl bg-slate-50 space-y-1">
        <p class="text-xs font-mono text-slate-500">Stated guidance ({esc(record["guidance_version"])})</p>
        <p class="text-xl font-medium text-slate-900">{esc(record["guidance_text"])}</p>
        <p class="text-xs font-mono text-slate-400">Band width: {esc(record["band_width"])}</p>
      </div>
      <div class="p-5 rounded-2xl bg-slate-50 space-y-1">
        <p class="text-xs font-mono text-slate-500">Reported actual</p>
        <p class="text-xl font-medium text-slate-900">{esc(record["actual_text"])}</p>
        <p class="text-xs font-mono text-slate-400">{esc(record["actual_date"] or "Pending release")}</p>
      </div>
      <div class="p-5 rounded-2xl bg-slate-50 space-y-1">
        <p class="text-xs font-mono text-slate-500">Deviation from midpoint</p>
        <p class="text-xl font-medium text-slate-900">{esc(record["deviation_text"])}</p>
        <p class="text-xs font-mono text-slate-400">{esc(record["outcome"])}</p>
      </div>
    </section>

    <section class="mt-8 max-w-3xl space-y-6">
      {revision_note}

      <div class="space-y-2">
        <p class="text-sm font-normal text-emerald-600">Verbatim guidance quote</p>
        <blockquote class="p-5 rounded-2xl bg-slate-50 text-slate-800 leading-relaxed">
          “{esc(record["guidance_quote"])}”
        </blockquote>
      </div>

      <div class="space-y-2">
        <p class="text-sm font-normal text-emerald-600">Primary sources</p>
        <div class="flex flex-wrap gap-6">
          <a href="{esc(record["guide_url"])}" target="_blank" rel="noopener noreferrer" class="text-sm font-normal text-emerald-700 hover:text-emerald-800 transition-colors inline-flex items-center">
            Original guidance filing{EXT_ICON}
          </a>
          {actual_source_html}
        </div>
      </div>

      {f'<div class="space-y-2"><p class="text-sm font-normal text-emerald-600">Verification note</p><p class="text-sm font-normal text-slate-800 leading-relaxed">{esc(record["note"])}</p></div>' if record.get("note") else ''}
    </section>

{def_html}
{mid_q_html}

    <section class="mt-10 max-w-3xl space-y-3">
      <p class="text-sm font-normal text-emerald-600">Attributed executives (locked at issue date)</p>
      <div class="grid sm:grid-cols-2 gap-4">
        {"".join(exec_cards)}
      </div>
    </section>"""

    plausible_event = f"""  <script>
    window.addEventListener('DOMContentLoaded', function () {{
      if (typeof window.plausible === 'function') {{
        window.plausible('statement_opened', {{
          props: {{
            record_id: {json.dumps(rid)},
            company: {json.dumps(record["company"])},
            person_id: {json.dumps(primary_person)}
          }}
        }});
      }}
    }});
  </script>"""

    return render_shell(
        title=f"{record['company']} {record['period']} {record['metric_label']} • Trackrecord.info",
        description=f"{record['company']} {record['period']} {record['metric_label']}: stated {record['guidance_text']}, actual {record['actual_text']} ({record['outcome']}).",
        canonical_path=f"/statements/{rid}.html",
        body_html=body,
        active_nav="people",
        extra_scripts=plausible_event,
    )


def build_methodology_page() -> str:
    sections = [
        (
            "1. Scope & primary sources",
            "Trackrecord.info tracks official financial guidance issued by named executives at major public companies and compares each forecast against the audited or reported actual outcome. Every record is sourced from primary filings: official earnings press releases, CFO commentary, SEC/regulatory filings (such as Form 8-K and Form 6-K), or verbatim earnings-call transcripts.",
        ),
        (
            "2. People-first attribution",
            "Every record is anchored to one or more named executives (person_ids >= 1, with no arbitrary upper cap) along with their company and role on the issue date. Official quarterly or annual outlook tables are tagged Company Outlook (CFO + CEO) and attributed to the executive owners of the outlook. Guidance given only in Q&A, interviews, or individual remarks is tagged Individual statement and attributed only to the speaker. Attribution is locked to the issue date and never shifts after a leadership change. In the data model, each company-period-metric forecast is stored once (one unique record_id) and linked to each attributed executive; site-wide and company-filtered totals deduplicate by record_id so no forecast is counted twice.",
        ),
        (
            "3. Mandatory core metrics & anti-selection-bias",
            "For every tracked executive roster, mandatory core metrics are logged for every consecutive period without exception (for example, quarterly revenue, GAAP gross margin, and non-GAAP gross margin at NVIDIA; quarterly and annual total net sales and US GAAP gross margin at ASML). GAAP is always kept as a mandatory anchor metric whenever a company guides both GAAP and non-GAAP. Additional statements are logged only when they specify an explicit figure or range and a fixed period.",
        ),
        (
            "4. First and last guidance per period",
            "For each period and metric we record the first formal guidance (guidance_version: first). Only a new quantitative figure or range issued before the period closes is recorded as last guidance (guidance_version: last, linked via supersedes_id). Only first guidance counts in headline profile scores; last guidance is displayed alongside as revision context so management cannot erase an initial miss by nudging guidance late in the period. A mid-period filing such as a Form 8-K that warns of a charge without issuing a revised range is logged under mid_quarter_disclosure and does not replace the original guidance.",
        ),
        (
            "5. Outcome rules (strict range boundaries)",
            "Every resolved ranged record has exactly one factual outcome relative to management's stated range: Within range, Above range, or Below range. Open periods are marked Pending. We do not use a soft near-miss or tolerance band outside management's range, because widening a guidance band would reward management twice. Instead, every record displays the exact deviation from the midpoint (in % for amounts, in basis points for margins) right next to the company's stated band width (for example ±2%, ±3%, or ±50 bps). External shocks are never excluded from the outcome; they are documented factually in the verification note.",
        ),
        (
            "6. Point and qualitative guidance",
            "When management issues a point estimate without a formal band (such as 'around 57%') or a qualitative directional statement (such as 'similar to 2023'), we log the statement verbatim and show the actual outcome and deviation where measurable, but assign Unscored (point) or Unscored (qualitative). These records are never forced into an arbitrary range and do not enter the ranged Within/Above/Below counts.",
        ),
        (
            "7. Profile summaries",
            "Executive profiles lead with outcome counts per metric (for example, 5/8 within range) and the median deviation from midpoint. We never lead with raw averages alone, so a single extreme quarter cannot distort an executive's long-term pattern.",
        ),
        (
            "8. Backfilled vs. pre-committed records (no Brier score)",
            "Periods added after their results were already public are permanently labeled Backfilled. Guidance logged before the results release is labeled Pre-committed. We do not publish Brier scores or probabilistic calibration scores on range-based corporate guidance, because management states numerical ranges rather than probability distributions, and we never apply probabilistic scores to backfilled periods.",
        ),
        (
            "9. Accounting definitions & the yardstick rule",
            "Outcomes are scored on the as-reported accounting definition under which the guidance was issued. Resolved records are never rescored retroactively if a company later recasts comparative figures. When a company changes a non-GAAP or accounting definition, or discontinues a previously tracked reporting metric, the affected records and executive profiles carry a visible Definition change or Reporting scope notice explaining what changed. Resolved records are immutable except for documented factual corrections.",
        ),
        (
            "10. Limitations",
            "Guidance outcomes describe how reported results compared with management's stated ranges. They do not measure stock returns, business quality, or strategy, and they are not investment advice.",
        ),
    ]

    blocks = []
    for heading, text in sections:
        blocks.append(f"""      <article class="space-y-2">
        <h2 class="text-xl font-medium tracking-tight text-slate-900">{esc(heading)}</h2>
        <p class="text-base font-normal text-slate-800 leading-relaxed">{esc(text)}</p>
      </article>""")

    body = f"""    <section class="pt-10 pb-8 max-w-3xl space-y-4">
      <p class="text-sm font-normal text-emerald-600">Methodology · v1.0</p>
      <h1 class="text-4xl md:text-5xl font-medium tracking-tight leading-tight text-slate-900">
        How we track corporate guidance
      </h1>
      <p class="text-lg font-normal text-slate-600 leading-relaxed">
        Clear, auditable rules for attributing official financial guidance to named executives and scoring each forecast against primary filings.
      </p>
    </section>

    <section class="max-w-3xl space-y-9 pt-2">
{"".join(blocks)}
    </section>"""

    return render_shell(
        title="Methodology • Trackrecord.info",
        description="How Trackrecord.info attributes and scores corporate financial guidance issued by named executives against primary filings.",
        canonical_path="/methodology.html",
        body_html=body,
        active_nav="methodology",
    )


def main() -> None:
    people = load_jsonl(PEOPLE_PATH)
    records = load_jsonl(GUIDANCE_PATH)
    validate_data(people, records)

    all_by_id = {r["record_id"]: r for r in records}
    superseded_by: dict[str, list[str]] = defaultdict(list)
    for r in records:
        if r.get("supersedes_id"):
            superseded_by[r["supersedes_id"]].append(r["record_id"])

    people_dir = REPO_ROOT / "people"
    statements_dir = REPO_ROOT / "statements"
    people_dir.mkdir(exist_ok=True)
    statements_dir.mkdir(exist_ok=True)

    # Remove any stale HTML in people/ or statements/ before regenerating
    expected_people = {f"{p['person_id']}.html" for p in people}
    expected_statements = {f"{r['record_id']}.html" for r in records}
    for f in people_dir.glob("*.html"):
        if f.name not in expected_people:
            f.unlink()
    for f in statements_dir.glob("*.html"):
        if f.name not in expected_statements:
            f.unlink()

    (REPO_ROOT / "index.html").write_text(build_homepage(people, records), encoding="utf-8")
    (REPO_ROOT / "methodology.html").write_text(build_methodology_page(), encoding="utf-8")

    for p in people:
        (people_dir / f"{p['person_id']}.html").write_text(
            build_person_page(p, records, all_by_id), encoding="utf-8"
        )

    for r in records:
        (statements_dir / f"{r['record_id']}.html").write_text(
            build_statement_page(r, all_by_id, superseded_by), encoding="utf-8"
        )

    print(
        f"Generated index.html, methodology.html, {len(people)} people pages, and {len(records)} statement pages."
    )


if __name__ == "__main__":
    main()
