#!/usr/bin/env python3
"""Lean static site generator for Trackrecord.info (Release 1 — People-first corporate guidance).

Aligned 1-to-1 with trackrecord-design-principles/DESIGN-PRINCIPLES.md and VISUAL_SYSTEM.md.
"""

from __future__ import annotations

import hashlib
import re
import html
import json
import urllib.parse
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from profile_time_series import render_time_series, qualifying_series, PROFILE_CSS, chart_browser_script, chart_data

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
GITHUB_URL = "https://github.com/TittaDiGirolamo/trackrecord.info"

# Palette from main (scripts/generate_forecaster_profiles.py) — excludes primary emerald
_AVATAR_PALETTE = [
    "bg-blue-600",
    "bg-violet-600",
    "bg-indigo-600",
    "bg-cyan-700",
    "bg-fuchsia-600",
    "bg-purple-600",
    "bg-teal-700",
    "bg-slate-600",
    "bg-zinc-600",
    "bg-stone-600",
    "bg-blue-800",
    "bg-indigo-800",
]
# Semantic outcome colours are never avatar colours (permanent rule, VISUAL_SYSTEM.md).
_AVATAR_EXCLUDED = ("rose", "red", "pink", "emerald", "green", "lime", "amber", "yellow", "orange", "sky")

EXT_ICON = (
    '<svg class="w-3.5 h-3.5 inline-block ml-1 -mt-0.5 shrink-0" fill="none" stroke="currentColor" '
    'viewBox="0 0 24 24" aria-hidden="true">'
    '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" '
    'd="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14"/></svg>'
)

PLAUSIBLE_SNIPPET = """  <script async src="https://plausible.io/js/pa-MQu87Y2WzO-sB_YzB2L-N.js"></script>
  <script>
    window.plausible=window.plausible||function(){(plausible.q=plausible.q||[]).push(arguments)},plausible.init=plausible.init||function(i){plausible.o=i||{}};
    plausible.init()
  </script>"""


# Confirmed earnings dates from official company IR calendars only. Never add an
# expected or estimated date here; companies without a confirmed date show
# "date not yet announced".
SCHEDULED_CHECKS = {
    ("ASML", "Q4 2026"): ("2027-01-27", "https://investor.asml.com/events/event-details/q4-and-full-year-2026-financial-results"),
}


def next_check_html(records: list[dict]) -> str:
    pend = [r for r in records if r.get("outcome") == "Pending" and r.get("period_type") == "quarterly"]
    if not pend:
        return ""
    best = None
    for r in pend:
        key = (r["company"], r["period"])
        d = SCHEDULED_CHECKS.get(key, (None, None))
        cand = (d[0] is None, d[0] or r.get("period_end_date") or "", r["company"], r["period"], d[1])
        if best is None or cand < best:
            best = cand
    unconfirmed, date, company, period, url = best
    label = f"{esc(company)} {esc(period)}"
    if unconfirmed:
        when = "date not yet announced"
    else:
        when = f'on <a href="{esc(url)}" target="_blank" rel="noopener" class="text-emerald-700 hover:text-emerald-800 transition-colors">{esc(format_date(date))}</a>'
    return f'<p class="mt-3 text-sm font-normal text-slate-600" data-next-check>Next scheduled check: <span class="text-slate-900">{label}</span> {when}</p>'


# Text-fragment deep link (#:~:text=) to the exact guidance quote in the guidance source.
# ASML annual outlook bullets carry no closing period in the source, while the stored
# quote adds one; the stored quote text itself is left unchanged.
QUOTE_FRAGMENT_DROP_FINAL_PERIOD = {
    "guid-asml-fy2024-sales-first",
    "guid-asml-fy2024-sales-last",
    "guid-asml-fy2025-sales-first",
    "guid-asml-fy2025-sales-last",
    "guid-asml-fy2025-gm-first",
    "guid-asml-fy2025-gm-last",
    "guid-asml-fy2026-sales-first",
    "guid-asml-fy2026-sales-last",
    "guid-asml-fy2026-gm-first",
    "guid-asml-fy2026-gm-last",
}


def guidance_quote_url(record: dict) -> str:
    """Return guide_url with a text fragment pointing at the full guidance quote."""
    url = record["guide_url"]
    quote = " ".join(str(record.get("guidance_quote") or "").split())
    if record["record_id"] in QUOTE_FRAGMENT_DROP_FINAL_PERIOD and quote.endswith("."):
        quote = quote[:-1]
    if not quote or "#" in url:
        return url
    fragment = urllib.parse.quote(quote, safe="").replace("-", "%2D")
    return f"{url}#:~:text={fragment}"


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def format_date(iso_str: str | None) -> str:
    """Format YYYY-MM-DD as '6 December 2025' per VISUAL_SYSTEM.md section 6."""
    if not iso_str:
        return "Pending"
    text = str(iso_str).strip()
    try:
        dt = datetime.strptime(text, "%Y-%m-%d")
        return f"{dt.day} {dt.strftime('%B %Y')}"
    except ValueError:
        return text


def initials_and_color(name: str) -> tuple[str, str]:
    if name in AVATAR_BY_NAME:
        return AVATAR_BY_NAME[name]
    parts = [p for p in name.replace(",", " ").split() if p]
    if len(parts) >= 2:
        initials = (parts[0][0] + parts[-1][0]).upper()
    elif parts:
        initials = parts[0][:2].upper()
    else:
        initials = "?"
    h = hashlib.md5(name.encode("utf-8")).hexdigest()
    idx = int(h[:8], 16) % len(_AVATAR_PALETTE)
    return initials, _AVATAR_PALETTE[idx]


def load_jsonl(path: Path) -> list[dict]:
    items: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            items.append(json.loads(line))
    return items


def validate_data(people: list[dict], records: list[dict]) -> dict[str, dict]:
    """Lightweight schema check enforcing all locked v1 rules."""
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
    """Shared pill family per VISUAL_SYSTEM.md section 2 — neutral slate/emerald/rose/amber only."""
    styles = {
        "Within range": "bg-slate-200 text-slate-700",
        "Above range": "bg-emerald-600 text-white",
        "Below range": "bg-rose-600 text-white",
        "Pending": "bg-amber-500 text-white",
        "Unscored (point)": "bg-slate-200 text-slate-700",
        "Unscored (qualitative)": "bg-slate-200 text-slate-700",
    }
    cls = styles.get(outcome, "bg-slate-200 text-slate-700")
    return f'<span class="{STATIC_PILL} {cls}">{esc(outcome)}</span>'


def scorecard_tint(outcome: str) -> str:
    """Status-tinted scorecard surface per VISUAL_SYSTEM.md section 1 & 6."""
    tints = {
        "Above range": "bg-emerald-50",
        "Below range": "bg-rose-50",
        "Pending": "bg-amber-50",
    }
    return tints.get(outcome, "bg-slate-100")


def label_pill(label: str) -> str:
    cls = "bg-emerald-50 text-emerald-700" if label == "Pre-committed" else "bg-slate-100 text-slate-600"
    return f'<span class="{STATIC_PILL} {cls}">{esc(label)}</span>'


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


def headline_records(person_records: list[dict]) -> list[dict]:
    """Headline scoring is GAAP-only: Non-GAAP gross margin stays as profile context, never double-weights gross margin."""
    return [r for r in person_records if r.get("metric") != "non_gaap_gross_margin"]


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
    footer_note: str = "",
) -> str:
    nav_items = [
        ("/forecasters.html", "Forecasters", "forecasters"),
        ("/methodology.html", "Methodology", "methodology"),
    ]
    desktop_links = []
    mobile_links = []
    for href, label, key in nav_items:
        cls = "font-normal text-slate-900" if active_nav == key else "font-normal text-slate-600 hover:text-slate-900 transition-colors"
        current = ' aria-current="page"' if active_nav == key else ""
        desktop_links.append(f'<a href="{href}" class="{cls}"{current}>{label}</a>')
        mobile_links.append(f'<a href="{href}" class="{cls} px-2 py-1"{current}>{label}</a>')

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
  <meta property="og:locale" content="en_US">
  <meta property="og:image" content="https://trackrecord.info/og-image.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="https://trackrecord.info/og-image.png">
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500&display=swap');
    body, h1, h2, h3, h4, h5, h6, a, button, input, p, span, div, td, th, li {{
      font-family: 'Inter', system-ui, -apple-system, sans-serif;
    }}
    html, body {{
      overflow-x: hidden;
      width: 100%;
      max-width: 100%;
    }}
    .honeypot {{
      position: absolute;
      left: -9999px;
      width: 1px;
      height: 1px;
      overflow: hidden;
    }}
    .no-scrollbar::-webkit-scrollbar {{
      display: none;
    }}
    .no-scrollbar {{
      -ms-overflow-style: none;
      scrollbar-width: none;
    }}
    .pill-scroll {{
      display: flex;
      flex-wrap: nowrap;
      align-items: center;
      gap: 6px;
      width: calc(100% + 6px);
      max-width: calc(100% + 6px);
      min-width: 0;
      overflow-x: auto;
      overflow-y: hidden;
      scrollbar-width: none;
      -ms-overflow-style: none;
      -webkit-overflow-scrolling: touch;
      overscroll-behavior-x: contain;
      padding: 3px;
      margin: -3px;
      box-sizing: border-box;
    }}
    .pill-scroll::-webkit-scrollbar {{ display: none; }}
    .pill-scroll > button {{ flex: 0 0 auto; white-space: nowrap; }}
    #stmt-filter.home-filters {{ display: flex; flex-direction: column; gap: 8px; }}
    #stmt-filter.home-filters > div, #stmt-filter.home-filters #stmt-extra > div {{ margin: 0; }}
    #stmt-filter.home-filters #stmt-extra:not(.hidden) {{ display: flex; flex-direction: column; gap: 8px; }}
    #stmt-filter.home-filters .topic-pill:focus-visible {{ outline: 2px solid #64748b; outline-offset: 2px; }}
    #forecasts.metric-filtered #stmt-grid .stmt-card-title {{ display: none; }}
    #forecasts.metric-filtered #stmt-grid .stmt-card-meta {{ margin-top: 0; }}
    #main-nav .site-logo {{ background-color: #334155; }}
    #main-nav .site-logo span {{ color: #ffffff; }}
    #main-nav a i {{ font-size: 16px; color: inherit; }}
    #main-nav a, #main-nav a span, #main-nav #mobile-menu-btn {{
      font-family: Inter, system-ui, -apple-system, sans-serif;
      font-size: 16px;
      font-weight: 400;
      line-height: 26px;
      letter-spacing: normal;
      color: #475569;
    }}
    #main-nav a:hover, #main-nav a[aria-current="page"],
    #main-nav a:hover span, #main-nav a[aria-current="page"] span {{ color: #0f172a; }}
    #main-nav #mobile-menu-btn:hover {{ color: #0f172a; }}
    #main-nav .menu-icon {{ display: block; width: 24px; height: 24px; }}
    #main-nav .menu-icon-close, #main-nav #mobile-menu-btn[aria-expanded="true"] .menu-icon-open {{ display: none; }}
    #main-nav #mobile-menu-btn[aria-expanded="true"] .menu-icon-close {{ display: block; }}
  </style>
{PLAUSIBLE_SNIPPET}
{extra_head}
</head>
<body class="bg-white text-slate-900 font-normal overflow-x-hidden max-w-full">
  <nav id="main-nav" class="bg-white sticky top-0 z-50">
    <div class="max-w-7xl mx-auto px-6">
      <div class="flex items-center justify-between h-16 md:h-20">
        <div class="flex items-center gap-x-2.5">
          <div class="site-logo w-7 h-7 bg-slate-700 rounded-lg flex items-center justify-center flex-shrink-0">
            <span class="text-white text-sm font-normal tracking-tight">T</span>
          </div>
          <a href="/" class="text-base font-normal text-slate-600">Trackrecord.info</a>
        </div>
        <div class="hidden md:flex items-center gap-x-8">
          {"".join(desktop_links)}
        </div>
        <div class="flex items-center gap-x-3">
          <a href="{esc(X_URL)}" target="_blank" rel="noopener noreferrer" class="hidden sm:flex items-center gap-x-2 font-normal text-slate-600 hover:text-slate-900 transition-colors">
            <i class="fa-brands fa-x-twitter"></i>
            <span>Follow</span>
          </a>
          <button id="mobile-menu-btn" type="button" class="md:hidden p-2 text-slate-600 hover:text-slate-900 focus:outline-none" aria-label="Toggle menu" aria-expanded="false">
            <svg class="menu-icon menu-icon-open" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg>
            <svg class="menu-icon menu-icon-close" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
          </button>
        </div>
      </div>
      <div id="mobile-menu" class="hidden md:hidden py-4">
        <div class="flex flex-col gap-y-4">
          {"".join(mobile_links)}
          <div class="pt-2 flex flex-col gap-y-3">
            <a href="{esc(X_URL)}" target="_blank" rel="noopener noreferrer" class="flex items-center gap-x-2 px-2 py-1 font-normal text-slate-600 hover:text-slate-900">
              <i class="fa-brands fa-x-twitter"></i> Follow on X
            </a>
          </div>
        </div>
      </div>
    </div>
  </nav>

  <main>
{body_html}
  </main>

  <footer class="bg-white">
    <div class="max-w-5xl mx-auto px-6 py-12 text-xs font-normal text-slate-500 space-y-4">
      <div class="flex flex-col md:flex-row justify-between items-start md:items-center gap-y-4">
        <div>
          © 2026 Trackrecord.info. Built in public.
        </div>
        <div class="flex flex-wrap items-center gap-x-6 gap-y-2">
          <a href="/forecasters.html" class="hover:text-slate-900 transition-colors">Forecasters</a>
          <a href="/methodology.html" class="hover:text-slate-900 transition-colors">Methodology</a>
          <a href="/archive/wc2026/" class="hover:text-slate-900 transition-colors">World Cup 2026 archive</a>
          <a href="{esc(GITHUB_URL)}" target="_blank" rel="noopener noreferrer" class="hover:text-slate-900 transition-colors">GitHub</a>
          <a href="{esc(X_URL)}" target="_blank" rel="noopener noreferrer" class="hover:text-slate-900 transition-colors">X</a>
        </div>
      </div>
      <p>
        Data source: <span class="tabular-nums">data/people.jsonl</span> and <span class="tabular-nums">data/guidance_v1.jsonl</span> (primary company filings and official earnings releases).
      </p>
      <p>
        Data is extracted from primary filings with AI assistance and may contain errors. Verify against linked source filings.
      </p>{footer_note}
    </div>
  </footer>

  <script>
    (function () {{
      var btn = document.getElementById('mobile-menu-btn');
      var menu = document.getElementById('mobile-menu');
      if (btn && menu) {{
        btn.addEventListener('click', function () {{
          var open = !menu.classList.contains('hidden');
          menu.classList.toggle('hidden', open);
          btn.setAttribute('aria-expanded', String(!open));
          var icon = btn.querySelector('i');
          if (icon) {{
            icon.className = open ? 'fa-solid fa-bars text-2xl' : 'fa-solid fa-xmark text-2xl';
          }}
        }});
        document.addEventListener('keydown', function (e) {{
          if (e.key === 'Escape' && !menu.classList.contains('hidden')) {{
            menu.classList.add('hidden');
            btn.setAttribute('aria-expanded', 'false');
            var icon = btn.querySelector('i');
            if (icon) icon.className = 'fa-solid fa-bars text-2xl';
          }}
        }});
      }}
    }})();
  </script>
{extra_scripts}
</body>
</html>
"""


def select_latest_statements(records: list[dict], n: int = 3) -> list[dict]:
    """Deterministic: resolved ranged records, newest actual_date first, first guidance before last, then record_id.
    First pass prefers one record per company for variety; second pass fills remaining slots in order."""
    pool = [r for r in records if r["outcome"] in RANGED_OUTCOMES and r.get("actual_date")]
    pool.sort(key=lambda r: r["record_id"])
    pool.sort(key=lambda r: 0 if r["guidance_version"] == "first" else 1)
    pool.sort(key=lambda r: r["actual_date"], reverse=True)
    chosen: list[dict] = []
    seen_co: set[str] = set()
    for r in pool:
        if len(chosen) >= n:
            break
        if r["company"] not in seen_co:
            chosen.append(r)
            seen_co.add(r["company"])
    for r in pool:
        if len(chosen) >= n:
            break
        if r not in chosen:
            chosen.append(r)
    return chosen



OUTCOME_SOLID = {
    "Within range": "bg-slate-200 text-slate-700",
    "Above range": "bg-emerald-600 text-white",
    "Below range": "bg-rose-600 text-white",
}
OUTCOME_BADGE = dict(OUTCOME_SOLID, **{"Pending": "bg-amber-500 text-white", "Unscored": "bg-white text-slate-600"})
STMT_TINT = {"Above range": "bg-emerald-50/70", "Within range": "bg-slate-50", "Below range": "bg-rose-50/70", "Pending": "bg-amber-50/70", "Unscored": "bg-slate-50"}
OUTCOME_DOT = {"Within range": "bg-slate-900", "Above range": "bg-emerald-600", "Below range": "bg-rose-600"}
STATIC_PILL = "inline-flex items-center px-3 py-1 rounded-full text-xs font-medium leading-4 whitespace-nowrap shrink-0"
STMT_PILL_BASE = "topic-pill " + STATIC_PILL + " gap-1 transition-colors"
HOME_CARD_DIMS = ["people"]
PROFILE_CARD_DIMS = ["people"]
AVATAR_BY_NAME: dict = {}


def assign_avatars(people: list[dict]) -> None:
    """One deterministic, distinct avatar badge per person_id, reused on every page."""
    palette = [c for c in _AVATAR_PALETTE if c.split("-")[1] not in _AVATAR_EXCLUDED]
    assert len(palette) >= len(people), "Avatar palette too small for distinct colours"
    used: set = set()
    for p in sorted(people, key=lambda x: x["person_id"]):
        idx = int(hashlib.md5(p["person_id"].encode("utf-8")).hexdigest()[:8], 16) % len(palette)
        while palette[idx] in used:
            idx = (idx + 1) % len(palette)
        used.add(palette[idx])
        parts = p["name"].split()
        initials = (parts[0][0] + parts[-1][0]).upper() if len(parts) >= 2 else p["name"][:2].upper()
        AVATAR_BY_NAME[p["name"]] = (initials, palette[idx])


def range_geometry(record: dict):
    """v1.6 fixed centered scale (Option A): track = midpoint ± 10 pp for % metrics, midpoint ± 15% for currency.
    Returns (band_left, band_width, dot_left or None). Dot clamped to [2, 98]; band min width 3%."""
    try:
        low = float(record["guidance_low"]); high = float(record["guidance_high"])
    except (TypeError, ValueError, KeyError):
        return None
    if high < low:
        low, high = high, low
    mid = (low + high) / 2
    if record.get("unit") == "percent":
        t_lo, span = mid - 10.0, 20.0
    else:
        if mid <= 0:
            return None
        t_lo, span = mid * 0.85, mid * 0.30

    def pct(v: float) -> float:
        return (v - t_lo) / span * 100

    bl, br = max(0.0, pct(low)), min(100.0, pct(high))
    bw = br - bl
    if bw < 3.0:
        bl, bw = 50.0 - 1.5, 3.0
    dot = None
    try:
        if record.get("actual_value") is not None and record["outcome"] != "Pending":
            dot = round(max(2.0, min(98.0, pct(float(record["actual_value"])))), 2)
    except (TypeError, ValueError):
        dot = None
    return round(bl, 2), round(bw, 2), dot


def norm_fy(s):
    """v1.6: fiscal years always 4-digit, no space: FY25 -> FY2025, FY 2024 -> FY2024."""
    if not isinstance(s, str):
        return s
    s = re.sub(r"\bFY\s+(20\d\d)\b", r"FY\1", s)
    return re.sub(r"\bFY(\d\d)\b", r"FY20\1", s)


def norm_period(p: str) -> str:
    p = norm_fy(p.strip())
    return re.sub(r"^(Q[1-4]) (20\d\d)$", r"\1 FY\2", p)


def bar_html(it: dict, cls: str = "") -> str:
    if it.get("bl") is None:
        return ""
    dot = ""
    if it.get("dl") is not None:
        dot = (f'<div class="w-3.5 h-3.5 rounded-full {OUTCOME_DOT[it["outcome"]]} absolute top-1/2 -translate-y-1/2 -translate-x-1/2 ring-2 ring-white shadow-sm" style="left: {it["dl"]}%;"></div>')
    return (f'<div class="{cls}relative h-3.5 flex items-center"><div class="bg-slate-200 h-2.5 rounded-full relative w-full">'
            f'<div class="bg-slate-400/60 h-2.5 rounded-full absolute top-0" style="left: {it["bl"]}%; width: {it["bw"]}%;"></div></div>{dot}</div>')


def metric_group(label: str) -> str:
    ml = label.lower()
    return "Revenue / Sales" if ("revenue" in ml or "sales" in ml) else "Gross margin"


def clean_role(role: str) -> str:
    """Strip parenthetical explanations from role titles (v1.5): 'Founder & CEO (through ...)' -> 'Founder & CEO'."""
    return re.sub(r"\s*\([^)]*\)", "", str(role or "")).strip()


def format_card_period(company: str, period: str) -> str:
    """'Q3 FY27' -> 'NVIDIA · FY27 · Q3'; 'FY 2026' -> 'ASML · FY2026'."""
    p_str = period.strip()
    if p_str.startswith("FY "):
        return f"{company} · FY{p_str[3:].strip()}"
    if " " in p_str:
        q, y = p_str.split(" ", 1)
        return f"{company} · {y} · {q}"
    return f"{company} · {p_str}"


def format_card_guidance(r: dict) -> str:
    """Clean 1-line Guidance range for statement cards (no bps or parenthetical math)."""
    low, high = r.get("guidance_low"), r.get("guidance_high")
    unit = r.get("unit")
    if low is not None and high is not None:
        if unit == "percent":
            return f"{low:g}%–{high:g}%"
        if unit == "USD_billions":
            return "$" + f"{low:.1f}B–" + "$" + f"{high:.1f}B"
        if unit == "EUR_billions":
            return f"€{low:.1f}B–€{high:.1f}B"
        return f"{low:g}–{high:g}"
    txt = str(r.get("guidance_text") or "").strip()
    return re.sub(r"\s*\([^)]*\)\s*$", "", txt).strip()


def statement_item(r: dict) -> dict:
    geo = range_geometry(r) if (r["outcome"] in RANGED_OUTCOMES or r["outcome"] == "Pending") else None
    period = r["period"]
    quarter = "FY" if period.startswith("FY") else period.split()[0]
    roles = []
    for ex in r["executives_at_issue"]:
        role = "CEO" if "CEO" in ex["role_at_issue"] else "CFO"
        if role not in roles:
            roles.append(role)
    if r["outcome"] == "Pending" or not r.get("actual_text"):
        result = "Pending"
    else:
        result = r["actual_text"]
    return {
        "id": r["record_id"],
        "title": format_card_period(r["company"], period),
        "period": format_card_period(r["company"], period)[len(r["company"]) + 3:],
        "mtitle": re.sub(r"\s*\([^)]*\)", "", r["metric_label"]).strip(),
        "company": r["company"],
        "people": [ex["name"] for ex in r["executives_at_issue"]],
        "roles": roles,
        "metric": "Non-GAAP gross margin" if r.get("metric") == "non_gaap_gross_margin" else metric_group(r["metric_label"]),
        "ng": r.get("metric") == "non_gaap_gross_margin",
        "metric_label": r["metric_label"],
        "quarter": quarter,
        # Filter by the fiscal year displayed on the card, not the calendar year of the period end.
        "year": re.search(r"\d{4}", norm_period(period)).group(0),
        "outcome": "Unscored" if r["outcome"].startswith("Unscored") else r["outcome"],
        "outcome_label": r["outcome"],
        "version": r["guidance_version"],
        "defchange": bool(r.get("definition_change", {}).get("flag")),
        "defnote": (r.get("definition_change") or {}).get("note", "") if (r.get("definition_change") or {}).get("flag") else "",
        "attr": r["attribution_type"],
        "guidance": format_card_guidance(r),
        "result": result,
        "unit": r.get("deviation_unit"),
        "devnum": r.get("deviation_numeric"),
        "ranged": geo is not None and r["outcome"] in RANGED_OUTCOMES,
        "bl": geo[0] if geo else None,
        "bw": geo[1] if geo else None,
        "dl": geo[2] if geo else None,
    }


def build_statement_items(records: list[dict]) -> list[dict]:
    pool = [r for r in records if r["outcome"] in RANGED_OUTCOMES and r["guidance_version"] == "first" and range_geometry(r)]
    pool.sort(key=lambda r: r["record_id"])
    pool.sort(key=lambda r: r["actual_date"], reverse=True)
    return [statement_item(r) for r in pool]


def select_varied_defaults(items: list[dict], n: int = 3) -> list[int]:
    from itertools import combinations
    for combo in combinations(range(min(len(items), 16)), n):
        sel = [items[i] for i in combo]
        if (len({(x["company"], x["metric"]) for x in sel}) == n and len({x["company"] for x in sel}) >= 2
                and {"Within range", "Above range"} <= {x["outcome"] for x in sel}):
            return list(combo)
    return list(range(min(n, len(items))))


def stacked_bar(w: int, a: int, b: int, h: str = "h-2") -> str:
    total = w + a + b
    segs = ""
    if total:
        for n, cls in ((b, "bg-rose-600"), (w, "bg-slate-300"), (a, "bg-emerald-600")):
            if n:
                segs += f'<div class="{cls} h-full" style="width: {round(n / total * 100, 2)}%;"></div>'
    return f'<div class="{h} rounded-full bg-slate-200 overflow-hidden flex" aria-hidden="true">{segs}</div>'


OUTCOME_BOXES = (("Below range", "bg-rose-600"), ("Within range", "bg-slate-300"), ("Above range", "bg-emerald-600"), ("Pending", "bg-amber-500"))


def forecaster_scorecard_html(w: int, a: int, b: int, pend: int, label: str = "") -> str:
    """Unified forecaster scorecard body (v1.3: met or beat = within + above): identical on homepage cards and profile headers."""
    total = w + a + b
    lbl = f'<p class="mb-2 text-sm font-normal text-slate-500">{esc(label)}</p>' if label else ""
    if total:
        head = (f'<div class="flex items-baseline gap-x-2"><span class="text-4xl font-medium tracking-tight text-slate-900 tabular-nums">{w + a}/{total}</span>'
                f'<span class="text-sm font-normal text-slate-500 whitespace-nowrap">met or beat guidance</span></div>')
    else:
        head = '<div class="flex items-baseline gap-x-2"><span class="text-xl font-medium tracking-tight text-slate-900">No ranged outcomes yet</span></div>'
    boxes = "".join(
        f'<div class="bg-white rounded-2xl px-3.5 py-3"><p class="flex items-center gap-x-1.5 text-xs font-normal text-slate-500">'
        f'<span class="w-2 h-2 rounded-full {dot}" aria-hidden="true"></span>{name}</p>'
        f'<p class="mt-0.5 text-base font-medium text-slate-900 tabular-nums">{n}</p></div>'
        for (name, dot), n in zip(OUTCOME_BOXES, (b, w, a, pend))
    )
    return f'{lbl}{head}<div class="mt-3">{stacked_bar(w, a, b, "h-2")}</div><div class="mt-4 grid grid-cols-2 gap-2.5">{boxes}</div>'


def track_summary_html(label: str, w: int, a: int, b: int, pend: int, uns: int, medians_html: str = "") -> str:
    return forecaster_scorecard_html(w, a, b, pend, label)


def median_readout_html(cells: list[tuple[str, str]], empty: str = "No resolved ranged first guidance yet") -> str:
    """Scorecard-style label-over-value readout (same family as Guidance / Result). One cell per unit; never mixes % and bps."""
    if not cells:
        return f'<p class="mt-4 text-sm font-normal text-slate-600">{esc(empty)}</p>'
    cols = "grid-cols-2" if len(cells) > 1 else "grid-cols-1 max-w-[12rem]"
    inner = "".join(
        f'<div class="bg-white rounded-2xl p-3.5"><p class="text-xs font-normal text-slate-500">{esc(lbl)}</p>'
        f'<p class="text-base font-medium text-slate-900 tabular-nums mt-0.5">{esc(val)}</p></div>'
        for lbl, val in cells
    )
    return f'<div class="mt-4 grid {cols} gap-3">{inner}</div>'


def short_metric_label(label: str) -> str:
    return re.sub(r"\s*\([^)]*\)", "", label).strip()


def result_html(value: str) -> str:
    """Keep a trailing deviation like '(+80 bps)' on one line so it wraps as a unit."""
    main, sep, rest = str(value).partition(" (")
    return f'{esc(main)} <span class="whitespace-nowrap">({esc(rest)}</span>' if sep else esc(value)


def render_statement_card(it: dict, card_dims: list[str], show_attr: bool = False, self_name: str = "") -> str:
    pills = []
    for d in card_dims:
        v = it[d]
        for x in (v if isinstance(v, list) else [v]):
            if d == "people" and self_name and x == self_name:
                pills.append(f'<span class="{STATIC_PILL} bg-slate-100 text-slate-600">{esc(x)}</span>')
                continue
            lbl = it["metric_label"] if (d == "metric" and show_attr and it["metric_label"].startswith(("GAAP ", "Non-GAAP "))) else x
            pills.append(f'<button type="button" data-dim="{d}" data-val="{esc(x)}" class="{STMT_PILL_BASE} bg-slate-100 hover:bg-slate-200 text-slate-600">{esc(lbl)}</button>')
    href = f'/statements/{esc(it["id"])}.html'
    bar = bar_html(it)
    flags = ""
    if it["version"] == "last":
        flags += f'<span class="{STATIC_PILL} bg-slate-100 text-slate-600">Revised (last)</span>'
    defbox = (f'<details class="group bg-amber-50 ring-1 ring-amber-200/70 text-amber-900 rounded-xl px-3.5 py-2 text-xs leading-relaxed"><summary class="list-none [&::-webkit-details-marker]:hidden cursor-pointer flex items-center justify-between gap-2 font-medium select-none"><span>Note: Definition change</span><svg class="w-3.5 h-3.5 shrink-0 transition-transform group-open:rotate-180" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 011.06.02L10 11.06l3.71-3.83a.75.75 0 111.08 1.04l-4.25 4.39a.75.75 0 01-1.08 0L5.21 8.27a.75.75 0 01.02-1.06z" clip-rule="evenodd"/></svg></summary><div class="pt-2 font-normal">'
              f'{esc(it["defnote"])}</div></details>') if it.get("defnote") else ""
    return (
        f'        <article class="stmt-card p-6 rounded-3xl {STMT_TINT[it["outcome"]]} flex flex-col justify-between gap-4">'
        f'<div class="space-y-4"><div>'
        f'<a href="{href}" class="stmt-card-title block text-xl font-medium text-slate-900 leading-snug hover:text-emerald-700 transition-colors">{esc(it["mtitle"])}</a>'
        f'<div class="stmt-card-meta flex items-center justify-between gap-2 mt-1.5">'
        f'<div class="flex items-center gap-2 min-w-0"><span class="{STATIC_PILL} company-pill bg-slate-100 text-slate-600">{esc(it["company"])}</span>'
        f'<span class="text-sm font-normal text-slate-500 whitespace-nowrap">{esc(it["period"])}</span></div>'
        f'<span class="{STATIC_PILL} {OUTCOME_BADGE[it["outcome"]]}">{esc(it["outcome_label"])}</span></div></div>'
        + (f'<div class="flex flex-wrap gap-1.5">{"".join(pills)}</div>' if pills else "") + f'{bar}'
        f'<div class="grid grid-cols-2 gap-2.5"><div class="bg-white rounded-2xl px-3 py-3 min-w-0"><p class="text-xs font-normal text-slate-500">Guidance</p>'
        f'<p class="mt-0.5 text-[13px] sm:text-sm font-medium tracking-tight text-slate-900 tabular-nums whitespace-nowrap">{esc(it["guidance"])}</p></div>'
        f'<div class="bg-white rounded-2xl px-3 py-3 min-w-0"><p class="text-xs font-normal text-slate-500">Result</p>'
        f'<p class="mt-0.5 text-[13px] sm:text-sm font-medium tracking-tight text-slate-900 tabular-nums whitespace-nowrap">{esc(it["result"])}</p></div></div>' + defbox + '</div>'
        f'<div class="flex items-center justify-between gap-3"><div class="flex flex-wrap gap-1.5">{flags}</div>'
        f'<a href="{href}" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors whitespace-nowrap">Inspect statement →</a></div></article>'
    )


def filter_bar_pill(dim: str, val: str, neutral: str = "bg-slate-100 hover:bg-slate-200 text-slate-600") -> str:
    return f'<button type="button" data-dim="{dim}" data-val="{esc(val)}" class="{STMT_PILL_BASE} {neutral}">{esc(val)}</button>'


def filter_dim_row(label: str, pills: list[str], wrap: bool = False, scroll: bool = False) -> str:
    if not pills:
        return ""
    inner = "flex flex-wrap items-center gap-1.5 py-0.5 min-w-0" if wrap else "flex items-center gap-1.5 overflow-x-auto flex-nowrap no-scrollbar py-0.5 min-w-0"
    if scroll:
        inner = "pill-scroll no-scrollbar"
    return (
        f'<div class="flex {"items-start" if wrap else "items-center"} gap-2">'
        f'<span class="w-16 shrink-0 text-[11px] font-normal text-slate-400{" pt-1.5" if wrap else ""}">{esc(label)}</span>'
        f'<div class="{inner}">{"".join(pills)}</div>'
        f'</div>'
    )


def data_script(payload: dict) -> str:
    data_json = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/json" id="stmt-data">{data_json}</script>'


def render_latest_section(records: list[dict]) -> str:
    gaap_records = [r for r in records if r.get("metric") != "non_gaap_gross_margin"]
    items = build_statement_items(gaap_records)
    years = sorted({x["year"] for x in items}, reverse=True)
    def home_row(label: str, pills: list[str], scroll: bool = False) -> str:
        cls = "pill-scroll no-scrollbar" if scroll else "flex flex-wrap items-center gap-1.5 py-0.5 min-w-0"
        return f'<div class="{cls}" role="group" aria-label="{esc(label)}">{"".join(pills)}</div>'

    revenue_pill = (
        f'<button type="button" data-dim="metric" data-val="Revenue / Sales" aria-pressed="true" '
        f'class="{STMT_PILL_BASE} bg-slate-900 text-white">Revenue / Sales <span aria-hidden="true">×</span></button>'
    )
    primary_rows = [
        home_row("Metric", [revenue_pill, filter_bar_pill("metric", "Gross margin")], scroll=True),
    ]
    people = []
    for x in items:
        for n in x["people"]:
            if n not in people:
                people.append(n)
    secondary_rows = [
        home_row("Company", [filter_bar_pill("company", c) for c in sorted({x["company"] for x in items})], scroll=True),
        home_row("Outcome", [filter_bar_pill("outcome", "Below range"), filter_bar_pill("outcome", "Within range"), filter_bar_pill("outcome", "Above range")]),
        home_row("Year", [filter_bar_pill("year", y) for y in years]),
        home_row("People", [filter_bar_pill("people", n) for n in sorted(people)], scroll=True),
        home_row("Role", [filter_bar_pill("roles", "CEO"), filter_bar_pill("roles", "CFO")]),
        home_row("Quarter", [filter_bar_pill("quarter", q) for q in ("Q1", "Q2", "Q3", "Q4", "FY")]),
    ]
    payload = {"items": items, "defaults": None, "card_dims": HOME_CARD_DIMS, "max_shown": 6, "show_attr": False, "home": True}
    revenue_items = [x for x in items if x["metric"] == "Revenue / Sales"]
    cards = "\n".join(render_statement_card(x, HOME_CARD_DIMS) for x in revenue_items[:6])
    return f"""      <div class="mb-6">
        <h2 class="text-2xl md:text-3xl font-medium tracking-tight text-slate-900">Forecasts <span id="stmt-count">({len(revenue_items)})</span></h2>
        <p class="mt-2 text-sm font-normal text-slate-500">Official GAAP revenue and margin guidance, compared against reported outcomes.</p>
      </div>
      <div id="stmt-filter" class="space-y-2 mb-3 home-filters">
        {"".join(primary_rows)}
        <div id="stmt-extra" class="hidden space-y-2">
          {"".join(secondary_rows)}
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-4 mb-6">
        <button type="button" id="stmt-extra-toggle" data-label="More filters" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors whitespace-nowrap" aria-expanded="false">+ More filters</button>
        <button type="button" id="stmt-clear" class="hidden text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors whitespace-nowrap">× Clear filters</button>
      </div>
      <div id="stmt-grid" class="grid md:grid-cols-3 gap-6">
{cards}
      </div>
      <div id="stmt-more-wrap" class="{'hidden ' if len(revenue_items) <= 6 else ''}mt-6 flex justify-end">
        <button type="button" id="stmt-more" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors whitespace-nowrap">Show all {len(revenue_items)} matches</button>
      </div>
      <p id="stmt-empty" class="hidden mt-4 text-sm font-normal text-slate-500">No forecasts match these filters. <button type="button" class="stmt-clear-inline text-slate-900 underline underline-offset-2 hover:text-emerald-700 transition-colors">Clear filters</button></p>
      {data_script(payload)}"""


STMT_JS = r"""  <script>
    (function () {
      var root = document.querySelector('[data-stmt-root]');
      var dataEl = document.getElementById('stmt-data');
      if (!root || !dataEl) return;
      var CFG = JSON.parse(dataEl.textContent);
      var ITEMS = CFG.items, DEFAULTS = CFG.defaults || null, CARD_DIMS = CFG.card_dims, MAX = CFG.max_shown || 0;
      var DIMS = ['company', 'people', 'roles', 'metric', 'quarter', 'year', 'outcome'];
      var PROFILE_SERIES = CFG.profile_series || null;
      if (PROFILE_SERIES) DIMS.push('series');
      var active = {};
      DIMS.forEach(function (d) { active[d] = []; });
      if (PROFILE_SERIES && PROFILE_SERIES.length) active.series = [PROFILE_SERIES[0]];
      if (CFG.home) active.metric = ['Revenue / Sales'];
      var showAll = false;
      var selectedStatement = null;
      var profilePage = root.closest('.profile-page');
      var byId = function (id) { return document.getElementById(id); };
      var grid = byId('stmt-grid'), note = byId('stmt-note'), moreWrap = byId('stmt-more-wrap'), moreBtn = byId('stmt-more');
      var empty = byId('stmt-empty'), clearBtn = byId('stmt-clear'), extraBtn = byId('stmt-extra-toggle'), extraRow = byId('stmt-extra');
      var tr = byId('tr-summary');
      var trDefault = tr ? tr.innerHTML : '';
      var eyebrow = byId('tr-eyebrow'), eyebrowDefault = eyebrow ? eyebrow.textContent : '';
      var STATIC = 'inline-flex items-center px-3 py-1 rounded-full text-xs font-medium leading-4 whitespace-nowrap shrink-0 ';
      var BASE = 'topic-pill ' + STATIC + 'gap-1 transition-colors ';
      var BADGE = { 'Within range': 'bg-slate-200 text-slate-700', 'Above range': 'bg-emerald-600 text-white', 'Below range': 'bg-rose-600 text-white', 'Pending': 'bg-amber-500 text-white', 'Unscored': 'bg-white text-slate-600' };
      var TINT = { 'Above range': 'bg-emerald-50/70', 'Within range': 'bg-slate-50', 'Below range': 'bg-rose-50/70', 'Pending': 'bg-amber-50/70', 'Unscored': 'bg-slate-50' };
      var DOT = { 'Within range': 'bg-slate-900', 'Above range': 'bg-emerald-600', 'Below range': 'bg-rose-600' };

      function esc(v) {
        return String(v).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; });
      }
      function isActive(d, v) { return active[d].indexOf(v) !== -1; }
      function activeCount() { var n = 0; DIMS.forEach(function (d) { n += active[d].length; }); return n; }
      function activeCls(d, v) {
        if (d === 'outcome' && v === 'Within range') return 'bg-slate-200 text-slate-700';
        if (d === 'outcome' && v === 'Above range') return 'bg-emerald-600 text-white';
        if (d === 'outcome' && v === 'Below range') return 'bg-rose-600 text-white';
        return 'bg-slate-900 text-white';
      }
      function pillHtml(d, v, neutral, lbl) {
        var on = isActive(d, v);
        return '<button type="button" data-dim="' + d + '" data-val="' + esc(v) + '" class="' + BASE + (on ? activeCls(d, v) : neutral) + '">' +
          esc(lbl || v) + (on ? ' <span aria-hidden="true">×</span>' : '') + '</button>';
      }
      function ngPicked() { return active.metric.indexOf('Non-GAAP gross margin') !== -1 || !!(PROFILE_SERIES && active.series.indexOf('non_gaap_gross_margin') !== -1); }
      function inScope(it) { return !it.ng || ngPicked(); }
      function matches(it) {
        if (!inScope(it)) return false;
        if (PROFILE_SERIES && active.series.length) {
          if (active.quarter.indexOf('FY') !== -1) {
            if (!it.annual || it.version !== 'first') return false;
          } else if (!it.chart) return false;
        }
        if (active.outcome.length && it.version !== 'first') return false;
        return DIMS.every(function (d) {
          if (!active[d].length) return true;
          var vals = Array.isArray(it[d]) ? it[d] : [it[d]];
          return active[d].some(function (a) { return vals.indexOf(a) !== -1; });
        });
      }
      function stacked(w, a, b, h) {
        var t = w + a + b, segs = '';
        if (t) {
          [[b, 'bg-rose-600'], [w, 'bg-slate-300'], [a, 'bg-emerald-600']].forEach(function (s) {
            if (s[0]) segs += '<div class="' + s[1] + ' h-full" style="width: ' + (Math.round(s[0] / t * 10000) / 100) + '%;"></div>';
          });
        }
        return '<div class="' + h + ' rounded-full bg-slate-200 overflow-hidden flex" aria-hidden="true">' + segs + '</div>';
      }
      function resultHtml(v) {
        var s = String(v), i = s.indexOf(' (');
        return i === -1 ? esc(s) : esc(s.slice(0, i)) + ' <span class="whitespace-nowrap">' + esc(s.slice(i + 1)) + '</span>';
      }
      function card(it) {
        var n = 'bg-slate-100 hover:bg-slate-200 text-slate-600', pills = [];
        CARD_DIMS.forEach(function (d) {
          var v = it[d];
          (Array.isArray(v) ? v : [v]).forEach(function (x) {
            var lbl = (d === 'metric' && CFG.show_attr && /^(GAAP |Non-GAAP )/.test(it.metric_label || '')) ? it.metric_label : x;
            if (d === 'people' && CFG.self && x === CFG.self) { pills.push('<span class="' + STATIC + 'bg-slate-100 text-slate-600">' + esc(x) + '</span>'); return; }
            pills.push(pillHtml(d, x, n, lbl));
          });
        });
        var href = '/statements/' + esc(it.id) + '.html';
        var bar = it.bl !== null && it.bl !== undefined
          ? '<div class="relative h-3.5 flex items-center"><div class="bg-slate-200 h-2.5 rounded-full relative w-full">' +
            '<div class="bg-slate-400/60 h-2.5 rounded-full absolute top-0" style="left: ' + it.bl + '%; width: ' + it.bw + '%;"></div></div>' +
            (it.dl !== null && it.dl !== undefined ? '<div class="w-3.5 h-3.5 rounded-full ' + DOT[it.outcome] + ' absolute top-1/2 -translate-y-1/2 -translate-x-1/2 ring-2 ring-white shadow-sm" style="left: ' + it.dl + '%;"></div>' : '') + '</div>'
          : '';
        var flags = (it.version === 'last' ? '<span class="' + STATIC + 'bg-slate-100 text-slate-600">Revised (last)</span>' : '') +
          '';
        var defbox = it.defnote ? '<details class="group bg-amber-50 ring-1 ring-amber-200/70 text-amber-900 rounded-xl px-3.5 py-2 text-xs leading-relaxed"><summary class="list-none [&::-webkit-details-marker]:hidden cursor-pointer flex items-center justify-between gap-2 font-medium select-none"><span>Note: Definition change</span><svg class="w-3.5 h-3.5 shrink-0 transition-transform group-open:rotate-180" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 011.06.02L10 11.06l3.71-3.83a.75.75 0 111.08 1.04l-4.25 4.39a.75.75 0 01-1.08 0L5.21 8.27a.75.75 0 01.02-1.06z" clip-rule="evenodd"/></svg></summary><div class="pt-2 font-normal">' + esc(it.defnote) + '</div></details>' : '';
        var badge = '<span class="' + STATIC + BADGE[it.outcome] + '">' + esc(it.outcome_label) + '</span>';
        if (PROFILE_SERIES && selectedStatement === it.id) {
          badge = '<div class="stmt-card-actions">' + badge +
            '<button type="button" class="pts-close" data-pts-close aria-label="Deselect quarter">×</button></div>';
        }
        return '<article class="stmt-card p-6 rounded-3xl ' + TINT[it.outcome] + ' flex flex-col justify-between gap-4"' +
          (PROFILE_SERIES ? ' data-statement-id="' + esc(it.id) + '"' : '') + '>' +
          '<div class="space-y-4"><div>' +
          '<a href="' + href + '" class="stmt-card-title block text-xl font-medium text-slate-900 leading-snug hover:text-emerald-700 transition-colors">' + esc(it.mtitle) + '</a>' +
          '<div class="stmt-card-meta flex items-center justify-between gap-2 mt-1.5">' +
          '<div class="flex items-center gap-2 min-w-0"><span class="' + STATIC + 'company-pill bg-slate-100 text-slate-600">' + esc(it.company) + '</span>' +
          '<span class="text-sm font-normal text-slate-500 whitespace-nowrap">' + esc(it.period) + '</span></div>' +
          badge + '</div></div>' +
          (pills.length ? '<div class="flex flex-wrap gap-1.5">' + pills.join('') + '</div>' : '') + bar +
          '<div class="grid grid-cols-2 gap-2.5"><div class="bg-white rounded-2xl px-3 py-3 min-w-0"><p class="text-xs font-normal text-slate-500">Guidance</p>' +
          '<p class="mt-0.5 text-[13px] sm:text-sm font-medium tracking-tight text-slate-900 tabular-nums whitespace-nowrap">' + esc(it.guidance) + '</p></div>' +
          '<div class="bg-white rounded-2xl px-3 py-3 min-w-0"><p class="text-xs font-normal text-slate-500">Result</p>' +
          '<p class="mt-0.5 text-[13px] sm:text-sm font-medium tracking-tight text-slate-900 tabular-nums whitespace-nowrap">' + esc(it.result) + '</p></div></div>' + defbox + '</div>' +
          '<div class="flex items-center justify-between gap-3"><div class="flex flex-wrap gap-1.5">' + flags + '</div>' +
          '<a href="' + href + '" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors whitespace-nowrap">Inspect statement →</a></div></article>';
      }
      function fmt(m, u) {
        var s = m > 0 ? '+' : '';
        if (u === 'percent') return s + m.toFixed(2) + '%';
        if (u === 'bps') return s + Math.round(m).toLocaleString('en-US') + ' bps';
        return s + m.toFixed(2);
      }
      function median(a) {
        var v = a.slice().sort(function (x, y) { return x - y; });
        var m = Math.floor(v.length / 2);
        return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
      }
      function updateTrack(list) {
        if (!tr) return;
        var filtered = !!list;
        if (!list && !CFG.outcome_boxes) { tr.innerHTML = trDefault; if (eyebrow) eyebrow.textContent = eyebrowDefault; return; }
        if (!list) list = ITEMS.filter(inScope);
        var first = list.filter(function (it) { return it.version === 'first' && inScope(it); });
        var ranged = first.filter(function (it) { return it.ranged; });
        var cnt = function (arr, o) { return arr.filter(function (it) { return it.outcome === o; }).length; };
        var w = cnt(ranged, 'Within range'), a = cnt(ranged, 'Above range'), b = cnt(ranged, 'Below range');
        var pend = cnt(first, 'Pending'), uns = cnt(first, 'Unscored');
        var labels = [];
        DIMS.forEach(function (d) { active[d].forEach(function (v) { labels.push(d === 'series' ? CFG.series_labels[v] : v); }); });
        var tot = w + a + b;
        var head = tot
          ? '<div class="flex items-baseline gap-x-2"><span class="text-4xl font-medium tracking-tight text-slate-900 tabular-nums">' + (w + a) + '/' + tot + '</span>' +
            '<span class="text-sm font-normal text-slate-500 whitespace-nowrap">met or beat guidance</span></div>'
          : '<div class="flex items-baseline gap-x-2"><span class="text-xl font-medium tracking-tight text-slate-900">No ranged outcomes yet</span></div>';
        var RING = { 'Below range': 'ring-rose-600', 'Within range': 'ring-slate-900', 'Above range': 'ring-emerald-600', 'Pending': 'ring-amber-500' };
        var boxes = [['Below range', 'bg-rose-600', b], ['Within range', 'bg-slate-300', w], ['Above range', 'bg-emerald-600', a], ['Pending', 'bg-amber-500', pend]].map(function (x) {
          var inner = '<p class="flex items-center gap-x-1.5 text-xs font-normal text-slate-500">' +
            '<span class="w-2 h-2 rounded-full ' + x[1] + '" aria-hidden="true"></span>' + x[0] + '</p>' +
            '<p class="mt-0.5 text-base font-medium text-slate-900 tabular-nums">' + x[2] + '</p>';
          if (!CFG.outcome_boxes) return '<div class="bg-white rounded-2xl px-3.5 py-3">' + inner + '</div>';
          var on = isActive('outcome', x[0]);
          return '<button type="button" data-outcome-box="' + x[0] + '" aria-pressed="' + on + '" aria-label="Filter by ' + x[0] + '" class="outcome-box text-left w-full bg-white rounded-2xl px-3.5 py-3 cursor-pointer transition-shadow ' +
            (on ? 'ring-2 ' + RING[x[0]] + ' shadow-sm' : 'ring-1 ring-transparent hover:ring-slate-300 hover:shadow-sm') + ' focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-900">' + inner + '</button>';
        }).join('');
        if (eyebrow) eyebrow.textContent = filtered ? 'Filtered track record · ' + labels.join(' · ') : eyebrowDefault;
        tr.innerHTML = head + '<div class="mt-3">' + stacked(w, a, b, 'h-2') + '</div>' +
          '<div class="mt-4 grid grid-cols-2 gap-2.5">' + boxes + '</div>';
      }
      function setExtra(open) {
        if (!extraRow || !extraBtn) return;
        extraRow.classList.toggle('hidden', !open);
        extraBtn.setAttribute('aria-expanded', String(open));
        extraBtn.textContent = open ? (PROFILE_SERIES ? '- Fewer filters' : '− Hide filters') : '+ More filters';
      }
      function render() {
        var n = activeCount();
        var list = n ? ITEMS.filter(matches) : (DEFAULTS ? DEFAULTS.map(function (i) { return ITEMS[i]; }) : ITEMS.filter(inScope));
        if (CFG.home && !n) list = ITEMS.filter(inScope);
        var shown = (MAX && (n || CFG.home) && !showAll) ? list.slice(0, MAX) : list;
        if (CFG.home) root.classList.toggle('metric-filtered', active.metric.length > 0);
        if (PROFILE_SERIES && selectedStatement !== null) {
          shown = ITEMS.filter(function (it) { return it.id === selectedStatement; });
        }
        if (profilePage) {
          profilePage.classList.toggle('metric-filtered', PROFILE_SERIES ? active.series.length > 0 : active.metric.length > 0);
        }
        grid.innerHTML = shown.map(card).join('');
        var countEl = byId('stmt-count');
        if (countEl) countEl.textContent = '(' + ((PROFILE_SERIES && selectedStatement !== null) ? shown.length : list.length) + ')';
        if (note) {
          if (CFG.home) {
            note.textContent = n
              ? list.length + ' matching statement' + (list.length === 1 ? '' : 's') + ' of ' + ITEMS.length + ' scored GAAP statements'
              : 'Showing 3 recent Revenue / Sales statements — tap any filter above to explore more';
          } else {
            note.textContent = n
              ? list.length + ' matching statement' + (list.length === 1 ? '' : 's') + ' of ' + ITEMS.length + ' statements'
              : 'Showing all ' + ITEMS.length + ' statements — tap any topic pill to filter';
          }
        }
        if (moreWrap && moreBtn) {
          moreWrap.classList.toggle('hidden', !(MAX && (n || CFG.home) && list.length > MAX));
          moreBtn.textContent = showAll ? 'Show top ' + MAX : 'Show all ' + list.length + ' matches';
        }
        if (empty) empty.classList.toggle('hidden', !(n && list.length === 0));
        var clearCount = n;
        if (PROFILE_SERIES) {
          clearCount = n - active.series.length;
          var chart = document.querySelector('[data-pts]');
          if (chart) {
            var selected = active.series.length ? PROFILE_SERIES.indexOf(active.series[0]) : -1;
            var annualView = active.quarter.indexOf('FY') !== -1;
            chart.hidden = selected < 0 || list.length === 0 || annualView;
            if (selected >= 0 && !annualView) {
              var seriesData = CFG.chart_data[selected];
              var visibleIds = list.map(function (it) { return it.id; });
              var subset = seriesData.rows.filter(function (row) { return visibleIds.indexOf(row.record_id) !== -1; });
              var panelToUpdate = chart.querySelector('[data-pts-panel="' + selected + '"]');
              var chartBox = panelToUpdate.querySelector('.pts-chart');
              var chartKey = subset.map(function (row) { return row.record_id; }).join('|');
              var fullKey = seriesData.rows.map(function (row) { return row.record_id; }).join('|');
              var chartSummary = document.querySelector('[data-pts-summary="' + selected + '"]');
              if (chartBox.getAttribute('data-chart-key') === null) {
                chartBox.setAttribute('data-chart-key', fullKey);
                chartBox.originalChart = chartBox.innerHTML;
                chartBox.originalSummary = chartSummary.innerHTML;
              }
              if (chartBox.getAttribute('data-chart-key') !== chartKey) {
                var filteredSeries = { label: seriesData.label, unit: seriesData.unit, rows: subset };
                if (chartKey === fullKey) {
                  chartBox.innerHTML = chartBox.originalChart;
                  chartSummary.innerHTML = chartBox.originalSummary;
                } else {
                  chartBox.innerHTML = subset.length ? window.ProfileChart.render(filteredSeries) : '';
                  chartSummary.innerHTML = window.ProfileChart.summary(filteredSeries);
                }
                chartBox.setAttribute('data-chart-key', chartKey);
              }
            }
            document.querySelectorAll('[data-pts-summary]').forEach(function (summary) {
              summary.hidden = Number(summary.getAttribute('data-pts-summary')) !== selected || annualView;
            });
            chart.querySelectorAll('[data-pts-panel]').forEach(function (panel) {
              var hide = Number(panel.getAttribute('data-pts-panel')) !== selected;
              panel.querySelectorAll('[data-point]').forEach(function (p) {
                p.setAttribute('aria-expanded', String(!hide && selectedStatement !== null && p.getAttribute('data-statement') === selectedStatement));
              });
              panel.hidden = hide;
            });
          }
        }
        if (CFG.home) clearCount = n - active.metric.length;
        if (clearBtn) clearBtn.classList.toggle('hidden', clearCount === 0);
        root.querySelectorAll('#stmt-filter .topic-pill').forEach(function (b) {
          var tmp = document.createElement('div');
          tmp.innerHTML = pillHtml(b.getAttribute('data-dim'), b.getAttribute('data-val'), CFG.filter_neutral || 'bg-slate-100 hover:bg-slate-200 text-slate-600', b.getAttribute('data-label'));
          b.className = tmp.firstChild.className;
          b.innerHTML = tmp.firstChild.innerHTML;
          if (PROFILE_SERIES || CFG.home) b.setAttribute('aria-pressed', String(isActive(b.getAttribute('data-dim'), b.getAttribute('data-val'))));
        });
        if (extraRow) {
          var any = false;
          extraRow.querySelectorAll('.topic-pill').forEach(function (b) { if (isActive(b.getAttribute('data-dim'), b.getAttribute('data-val'))) any = true; });
          if (any) setExtra(true);
        }
        updateTrack(n ? list : null);
      }
      function clearAll() { selectedStatement = null; DIMS.forEach(function (d) { if (!(PROFILE_SERIES && d === 'series') && !(CFG.home && d === 'metric')) active[d] = []; }); showAll = false; render(); }

      if (PROFILE_SERIES) {
        var profileChart = document.querySelector('[data-pts]');
        var deselectQuarter = function (restoreFocus) {
          var previous = selectedStatement;
          selectedStatement = null;
          render();
          if (restoreFocus && profileChart) {
            var points = profileChart.querySelectorAll('[data-point]');
            for (var i = 0; i < points.length; i++) {
              if (points[i].getAttribute('data-statement') === previous && points[i].getClientRects().length) {
                points[i].focus({preventScroll: true});
                break;
              }
            }
          }
        };
        var toggleQuarter = function (point) {
          var id = point.getAttribute('data-statement');
          if (selectedStatement === id) { deselectQuarter(false); return; }
          var item = ITEMS.filter(function (it) { return it.id === id; })[0];
          if (!item) return;
          // Remove only the extra filters that would hide the chosen forecast.
          DIMS.forEach(function (d) {
            if (d === 'series' || !active[d].length) return;
            var vals = Array.isArray(item[d]) ? item[d] : [item[d]];
            var compatible = active[d].some(function (v) { return vals.indexOf(v) !== -1; });
            if (d === 'outcome' && item.version !== 'first') compatible = false;
            if (!compatible) active[d] = [];
          });
          selectedStatement = id;
          render();
          setExtra(false);
        };
        if (profileChart) {
          profileChart.addEventListener('click', function (e) {
            var point = e.target.closest('[data-point]');
            if (point) toggleQuarter(point);
          });
          profileChart.addEventListener('keydown', function (e) {
            var point = e.target.closest('[data-point]');
            if (!point) return;
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              toggleQuarter(point);
            } else if (e.key === 'Escape' && selectedStatement !== null) {
              deselectQuarter(true);
            }
          });
        }
        grid.setAttribute('aria-live', 'polite');
        grid.addEventListener('keydown', function (e) {
          if (e.key === 'Escape' && selectedStatement !== null && e.target.closest('[data-pts-close]')) {
            deselectQuarter(true);
          }
        });
      }
      root.addEventListener('click', function (e) {
        if (PROFILE_SERIES && e.target.closest('[data-pts-close]')) {
          deselectQuarter(true);
          return;
        }
        var box = e.target.closest('.outcome-box');
        if (box) {
          selectedStatement = null;
          var ov = box.getAttribute('data-outcome-box');
          active.outcome = isActive('outcome', ov) ? [] : [ov];
          showAll = false;
          render();
          return;
        }
        var pill = e.target.closest('.topic-pill');
        if (pill) {
          var d = pill.getAttribute('data-dim'), v = pill.getAttribute('data-val');
          var i = active[d].indexOf(v);
          selectedStatement = null;
          if (PROFILE_SERIES && d === 'series') {
            active.series = i === -1 ? [v] : [];
            showAll = false;
            render();
            return;
          }
          if (CFG.home && d === 'metric') active.metric = i === -1 ? [v] : [];
          else if (i === -1) {
            if (profilePage && d === 'quarter') {
              active.quarter = active.quarter.filter(function (q) { return v === 'FY' ? false : q !== 'FY'; });
            }
            active[d].push(v);
          } else active[d].splice(i, 1);
          showAll = false;
          render();
          return;
        }
        if (e.target.closest('#stmt-clear') || e.target.closest('.stmt-clear-inline')) { clearAll(); return; }
        if (e.target.closest('#stmt-more')) { showAll = !showAll; render(); return; }
        if (e.target.closest('#stmt-extra-toggle')) { setExtra(extraRow.classList.contains('hidden')); }
      });
      render();
    })();
  </script>"""


def build_homepage(people: list[dict], records: list[dict]) -> str:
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
        stats = compute_person_stats(headline_records(p_recs))
        c = stats["counts"]
        company_slugs = sorted({r["company_slug"] for r in p_recs} | {p["current_company_slug"]})
        initials, avatar_bg = initials_and_color(p["name"])

        search_blob = p["name"].lower()
        cards_html.append(f"""        <a href="/people/{esc(pid)}.html" data-companies="{esc(','.join(company_slugs))}" data-search="{esc(search_blob)}" class="person-card group block bg-slate-100 rounded-3xl p-8 hover:bg-slate-50 transition-colors flex flex-col justify-between gap-6">
          <div class="space-y-6">
            <div class="flex flex-col items-start gap-3">
              <div class="w-12 h-12 {avatar_bg} rounded-2xl flex items-center justify-center text-white font-normal text-xl flex-shrink-0">{esc(initials)}</div>
              <div class="min-w-0 flex-1">
                <div class="font-medium text-xl text-slate-900 leading-snug">{esc(p["name"])}</div>
                <div class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
                  <span class="{STATIC_PILL} company-pill bg-slate-100 text-slate-600">{esc(p["current_company"])}</span>
                  <span class="text-sm font-normal text-slate-500">{esc(p["current_role"])}</span>
                </div>
              </div>
            </div>

            <div>
              {forecaster_scorecard_html(c["Within range"], c["Above range"], c["Below range"], c["Pending"])}
            </div>
          </div>

          <div class="flex justify-end">
            <span class="text-sm font-normal text-slate-500 group-hover:text-slate-900 transition-colors whitespace-nowrap">View profile →</span>
          </div>
        </a>""")

    filter_buttons = [
        f'<button type="button" data-filter="all" class="company-filter-btn {STATIC_PILL} bg-slate-900 text-white transition-colors">All companies</button>'
    ]
    for cslug, cname in companies_ordered:
        filter_buttons.append(
            f'<button type="button" data-filter="{esc(cslug)}" class="company-filter-btn {STATIC_PILL} bg-slate-100 text-slate-600 hover:bg-slate-200 transition-colors">{esc(cname)}</button>'
        )

    latest_html = render_latest_section(records)

    tot = summary_data["all"]
    body = f"""    <div class="bg-slate-100">
      <div class="max-w-5xl mx-auto px-6 pt-16 pb-12">
        <div class="max-w-3xl">
          <div class="{STATIC_PILL} gap-x-2 bg-white text-slate-600 mb-6">
            <span class="w-2 h-2 bg-emerald-500 rounded-full animate-pulse"></span>
            <span>People-first corporate guidance</span>
          </div>
          <h1 class="text-4xl md:text-5xl font-medium tracking-tight leading-tight mb-6 text-slate-900">
            Verify executive guidance against reported results
          </h1>
          <p class="max-w-xl text-lg font-normal text-slate-600 leading-relaxed mb-8">
            Trackrecord.info logs official revenue and margin guidance issued by named executives and compares it against reported GAAP outcomes from primary filings — showing whether results landed within, above, or below management's stated range.
          </p>
          <div class="relative max-w-xl" id="hero-search-wrapper">
            <i class="fa-solid fa-search absolute left-5 top-1/2 -translate-y-1/2 text-slate-400 text-lg pointer-events-none" aria-hidden="true"></i>
            <input type="search" id="hero-search" placeholder="Search people" class="w-full pl-14 pr-5 py-4 rounded-3xl text-lg font-normal text-slate-900 placeholder-slate-400 bg-white focus:outline-none focus:ring-2 focus:ring-emerald-500" autocomplete="off" aria-label="Search people" aria-expanded="false" aria-controls="hero-search-suggestions">
            <div id="hero-search-suggestions" role="listbox" class="hidden absolute left-0 right-0 top-full mt-2 bg-white rounded-2xl shadow-lg ring-1 ring-slate-200 py-2 z-30 overflow-hidden"></div>
          </div>
        </div>
      </div>
    </div>

    <div class="max-w-7xl mx-auto px-6 py-12" id="forecasters">
      <div class="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-8">
        <div class="md:shrink-0">
          <h2 class="text-2xl md:text-3xl font-medium tracking-tight text-slate-900">Forecasters <span id="forecasters-count">({len(people)})</span></h2>
          <p class="mt-2 text-sm font-normal text-slate-500">First-guidance GAAP ranged outcomes; Non-GAAP and revised guidance are shown on each profile.</p>
        </div>
        <div class="pill-scroll no-scrollbar home-company-filters" role="group" aria-label="Filter by company">
          {"".join(filter_buttons)}
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6" id="people-grid">
{"".join(cards_html)}
      </div>
      <div id="cap-toggle-wrap" class="mt-6 flex justify-end">
        <a href="/forecasters.html" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors whitespace-nowrap">All forecasters →</a>
      </div>
      <p id="search-empty" class="hidden mt-6 text-sm font-normal text-slate-500">No forecasters match your search. <button type="button" id="search-reset" class="text-slate-900 underline underline-offset-2 hover:text-emerald-700 transition-colors">Clear search</button></p>
    </div>

    <div class="max-w-7xl mx-auto px-6 py-12 metric-filtered" id="forecasts" data-stmt-root>
{latest_html}
    </div>

    <div class="max-w-7xl mx-auto px-6 py-12">
      <section class="bg-white ring-1 ring-slate-300 rounded-3xl p-8 md:p-10" id="earnings-alerts">
        <div class="text-sm font-normal text-emerald-600 mb-2">Earnings alerts</div>
        <h2 class="text-2xl font-normal text-slate-900">Get notified when new guidance is scored</h2>
        <p class="mt-2 text-sm text-slate-600 max-w-xl">Receive a short email when new quarterly guidance from tracked executives is logged and resolved. Primary filings only, no commentary.</p>
        {next_check_html(records)}
        <form id="home-follow-form" action="https://formspree.io/f/xjgznjrr" method="POST" class="mt-6 flex flex-col sm:flex-row gap-3 max-w-xl">
          <input type="email" name="email" required placeholder="you@domain.com" aria-label="Email address" class="flex-1 bg-slate-100 rounded-2xl px-4 py-3 text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-600">
          <input type="hidden" name="person_id" value="all">
          <input type="hidden" name="source" value="homepage">
          <input type="hidden" name="page" value="homepage">
          <input type="hidden" name="source_page" id="home-field-source-page" value="/">
          <input type="hidden" name="utm_source" id="home-field-utm-source" value="">
          <input type="hidden" name="utm_medium" id="home-field-utm-medium" value="">
          <input type="hidden" name="utm_campaign" id="home-field-utm-campaign" value="">
          <input type="text" name="_gotcha" tabindex="-1" autocomplete="off" class="honeypot" aria-hidden="true">
          <button type="submit" id="home-follow-submit" class="bg-slate-500 hover:bg-slate-400 text-white rounded-2xl px-6 py-3 text-sm font-normal transition-colors">Notify me</button>
        </form>
        <p id="home-follow-status" class="mt-3 text-sm font-normal hidden" role="status" aria-live="polite"></p>
      </section>
    </div>"""

    suggestions_data = [
        {"type": "person", "label": p["name"], "hint": p["current_company"], "value": p["name"], "terms": p["name"].lower()}
        for p in people
    ]

    script = f"""  <script>
    (function () {{
      var SUMMARY = {json.dumps(summary_data)};
      var SUGGESTIONS = {json.dumps(suggestions_data)};
      var buttons = document.querySelectorAll('.company-filter-btn');
      var cards = document.querySelectorAll('.person-card');
      var searchEl = document.getElementById('hero-search');
      var searchWrap = document.getElementById('hero-search-wrapper');
      var sugEl = document.getElementById('hero-search-suggestions');
      var peopleSection = document.getElementById('forecasters');
      var emptyEl = document.getElementById('search-empty');
      var resetEl = document.getElementById('search-reset');
      var currentSlug = 'all';
      var CAP = 3;
      var expanded = false;
      var capWrap = document.getElementById('cap-toggle-wrap');
      var capBtn = document.getElementById('cap-toggle');

      function applyFilter(slug) {{
        currentSlug = slug;
        var q = searchEl ? searchEl.value.trim().toLowerCase() : '';
        var terms = q ? q.split(/\\s+/) : [];
        var visiblePeople = 0;
        var matches = 0;
        var capped = slug === 'all' && terms.length === 0 && !expanded;
        cards.forEach(function (card) {{
          var companies = (card.getAttribute('data-companies') || '').split(',');
          var hay = card.getAttribute('data-search') || '';
          var show = (slug === 'all' || companies.indexOf(slug) !== -1) &&
            terms.every(function (t) {{ return hay.indexOf(t) !== -1; }});
          if (show) {{
            matches += 1;
            if (capped && matches > CAP) show = false;
          }}
          card.classList.toggle('hidden', !show);
          if (show) visiblePeople += 1;
        }});
        buttons.forEach(function (btn) {{
          var active = btn.getAttribute('data-filter') === slug;
          btn.className = active
            ? 'company-filter-btn inline-flex items-center px-3 py-1 rounded-full text-xs font-medium leading-4 whitespace-nowrap shrink-0 bg-slate-900 text-white transition-colors'
            : 'company-filter-btn inline-flex items-center px-3 py-1 rounded-full text-xs font-medium leading-4 whitespace-nowrap shrink-0 bg-slate-100 text-slate-600 hover:bg-slate-200 transition-colors';
        }});
        document.getElementById('forecasters-count').textContent = '(' + matches + ')';
        if (emptyEl) emptyEl.classList.toggle('hidden', visiblePeople !== 0);
        var unfiltered = slug === 'all' && terms.length === 0;
        if (capWrap) capWrap.classList.toggle('hidden', !(unfiltered && cards.length > CAP));
        if (capBtn) {{
          capBtn.textContent = expanded ? 'Show top ' + CAP : 'Show all ' + cards.length + ' executives';
          capBtn.setAttribute('aria-expanded', String(expanded));
        }}
        visiblePeople = matches;
      }}

      buttons.forEach(function (btn) {{
        btn.addEventListener('click', function () {{
          applyFilter(btn.getAttribute('data-filter'));
        }});
      }});
      if (capBtn) capBtn.addEventListener('click', function () {{
        expanded = !expanded;
        applyFilter(currentSlug);
      }});
      applyFilter('all');
      var ICON_PERSON = '<svg class="w-3.5 h-3.5 text-slate-400 shrink-0" fill="none" stroke="currentColor" stroke-width="1.75" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.5 20.118a7.5 7.5 0 0115 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.5-1.632z"/></svg>';
      var ICON_TOPIC = '<svg class="w-3.5 h-3.5 text-slate-400 shrink-0" fill="none" stroke="currentColor" stroke-width="1.75" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M9.568 3H5.25A2.25 2.25 0 003 5.25v4.318c0 .597.237 1.17.659 1.591l9.581 9.581c.699.699 1.78.872 2.607.33a18.095 18.095 0 005.223-5.223c.542-.827.369-1.908-.33-2.607L11.16 3.66A2.25 2.25 0 009.568 3z"/><path stroke-linecap="round" stroke-linejoin="round" d="M6 6h.008v.008H6V6z"/></svg>';
      function escHtml(v) {{
        return String(v).replace(/[&<>"]/g, function (c) {{ return {{ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }}[c]; }});
      }}
      function closeSuggestions() {{
        if (!sugEl) return;
        sugEl.classList.add('hidden');
        if (searchEl) searchEl.setAttribute('aria-expanded', 'false');
      }}
      function renderSuggestions() {{
        if (!sugEl || !searchEl) return;
        var q = searchEl.value.trim().toLowerCase();
        var terms = q ? q.split(/\\s+/) : [];
        var matches = SUGGESTIONS.filter(function (s) {{
          return terms.every(function (t) {{ return s.terms.indexOf(t) !== -1; }});
        }});
        if (!matches.length) {{ closeSuggestions(); return; }}
        sugEl.innerHTML = matches.map(function (s) {{
          var icon = s.type === 'person' ? ICON_PERSON : ICON_TOPIC;
          return '<button type="button" role="option" data-sug-val="' + escHtml(s.value) + '" class="w-full px-4 py-2 text-left text-sm font-normal text-slate-800 hover:bg-slate-50 flex items-center justify-between gap-3 transition-colors">' +
            '<span class="flex items-center gap-2.5 min-w-0">' + icon + '<span class="truncate">' + escHtml(s.label) + '</span></span>' +
            '<span class="text-xs text-slate-400 shrink-0">' + escHtml(s.hint) + '</span></button>';
        }}).join('');
        sugEl.classList.remove('hidden');
        searchEl.setAttribute('aria-expanded', 'true');
      }}
      if (searchEl) {{
        searchEl.addEventListener('focus', renderSuggestions);
        searchEl.addEventListener('input', function () {{
          applyFilter(currentSlug);
          renderSuggestions();
        }});
        searchEl.addEventListener('keydown', function (e) {{
          if (e.key === 'Enter') {{
            e.preventDefault();
            closeSuggestions();
            applyFilter(currentSlug);
            var first = Array.prototype.find.call(cards, function (c) {{ return !c.classList.contains('hidden'); }});
            if (first && searchEl.value.trim()) {{
              if (window.plausible) window.plausible('Search', {{ props: {{ query: searchEl.value.trim() }} }});
              window.location.href = first.getAttribute('href');
            }}
          }} else if (e.key === 'Escape') {{
            if (sugEl && !sugEl.classList.contains('hidden')) {{
              closeSuggestions();
            }} else {{
              searchEl.value = '';
              applyFilter(currentSlug);
            }}
          }}
        }});
        if (sugEl) {{
          sugEl.addEventListener('click', function (e) {{
            var opt = e.target.closest('[data-sug-val]');
            if (!opt) return;
            searchEl.value = opt.getAttribute('data-sug-val');
            applyFilter('all');
            closeSuggestions();
            if (peopleSection) peopleSection.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
          }});
        }}
        document.addEventListener('click', function (e) {{
          if (searchWrap && !searchWrap.contains(e.target)) closeSuggestions();
        }});
        var initQ = new URLSearchParams(window.location.search).get('search');
        if (initQ) {{ searchEl.value = initQ; applyFilter(currentSlug); }}
      }}
      (function () {{
        var params = new URLSearchParams(window.location.search);
        var setVal = function (id, val) {{ var el = document.getElementById(id); if (el && val) el.value = val; }};
        setVal('home-field-source-page', window.location.href);
        setVal('home-field-utm-source', params.get('utm_source') || '');
        setVal('home-field-utm-medium', params.get('utm_medium') || '');
        setVal('home-field-utm-campaign', params.get('utm_campaign') || '');
        var form = document.getElementById('home-follow-form');
        var btn = document.getElementById('home-follow-submit');
        var status = document.getElementById('home-follow-status');
        if (!form || !btn || !status) return;
        form.addEventListener('submit', async function (e) {{
          e.preventDefault();
          btn.disabled = true;
          var orig = btn.textContent;
          btn.textContent = 'Sending...';
          status.classList.add('hidden');
          try {{
            var res = await fetch(form.action, {{ method: 'POST', body: new FormData(form), headers: {{ 'Accept': 'application/json' }} }});
            if (res.ok) {{
              if (typeof window.plausible === 'function') window.plausible('signup', {{ props: {{ location: 'homepage' }} }});
              status.textContent = 'Subscribed. You will receive earnings alerts.';
              status.className = 'mt-3 text-sm font-normal text-emerald-700';
              form.reset();
            }} else {{
              status.textContent = 'Submission failed. Please try again.';
              status.className = 'mt-3 text-sm font-normal text-rose-600';
            }}
          }} catch (err) {{
            status.textContent = 'Connection error. Please try again.';
            status.className = 'mt-3 text-sm font-normal text-rose-600';
          }} finally {{
            btn.disabled = false;
            btn.textContent = orig;
          }}
        }});
      }})();
      if (resetEl) resetEl.addEventListener('click', function () {{
        if (searchEl) {{ searchEl.value = ''; searchEl.focus(); }}
        applyFilter('all');
      }});
    }})();
  </script>"""

    script += STMT_JS
    return render_shell(
        title="Trackrecord.info • Verify executive guidance against reported results",
        description="People-first corporate guidance tracker comparing official financial ranges issued by named executives against reported outcomes from primary filings.",
        canonical_path="/",
        body_html=body,
        active_nav="",
        extra_scripts=script,
    )


def build_forecasters_page(people: list[dict], records: list[dict]) -> str:
    companies_ordered = []
    seen_co = set()
    for p in people:
        cslug = p["current_company_slug"]
        if cslug not in seen_co:
            seen_co.add(cslug)
            companies_ordered.append((cslug, p["current_company"]))

    cards_html = []
    for p in people:
        pid = p["person_id"]
        p_recs = [r for r in records if pid in r["person_ids"]]
        stats = compute_person_stats(headline_records(p_recs))
        c = stats["counts"]
        company_slugs = sorted({r["company_slug"] for r in p_recs} | {p["current_company_slug"]})
        initials, avatar_bg = initials_and_color(p["name"])
        search_blob = " ".join([p["name"], p["current_role"], p["current_company"], " ".join(company_slugs)] + [m["metric_label"] for m in stats["metrics"]] + [r["company"] for r in p_recs[:1]]).lower()
        cards_html.append(f"""        <a href="/people/{esc(pid)}.html" data-companies="{esc(','.join(company_slugs))}" data-search="{esc(search_blob)}" class="person-card group block bg-slate-100 rounded-3xl p-8 hover:bg-slate-50 transition-colors flex flex-col justify-between gap-6">
          <div class="space-y-6">
            <div class="flex flex-col items-start gap-3">
              <div class="w-12 h-12 {avatar_bg} rounded-2xl flex items-center justify-center text-white font-normal text-xl flex-shrink-0">{esc(initials)}</div>
              <div class="min-w-0 flex-1">
                <div class="font-medium text-xl text-slate-900 leading-snug">{esc(p["name"])}</div>
                <div class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
                  <span class="{STATIC_PILL} company-pill bg-slate-100 text-slate-600">{esc(p["current_company"])}</span>
                  <span class="text-sm font-normal text-slate-500">{esc(p["current_role"])}</span>
                </div>
              </div>
            </div>

            <div>
              {forecaster_scorecard_html(c["Within range"], c["Above range"], c["Below range"], c["Pending"])}
            </div>
          </div>

          <div class="flex justify-end">
            <span class="text-sm font-normal text-slate-500 group-hover:text-slate-900 transition-colors whitespace-nowrap">View profile →</span>
          </div>
        </a>""")

    filter_buttons = [
        f'<button type="button" data-filter="all" class="company-filter-btn {STATIC_PILL} bg-slate-900 text-white transition-colors">All companies</button>'
    ]
    for cslug, cname in companies_ordered:
        filter_buttons.append(
            f'<button type="button" data-filter="{esc(cslug)}" class="company-filter-btn {STATIC_PILL} bg-slate-100 text-slate-600 hover:bg-slate-200 transition-colors">{esc(cname)}</button>'
        )

    body = f"""    <div class="max-w-7xl mx-auto px-6 py-10">
      <nav class="mb-8">
        <a href="/" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors">← Home</a>
      </nav>

      <div class="flex flex-wrap items-end justify-between gap-6 mb-8">
        <div>
          <h1 class="text-3xl md:text-4xl font-medium tracking-tight text-slate-900">Forecasters</h1>
          <p class="mt-2 text-sm font-normal text-slate-500">All tracked executives — first-guidance GAAP ranged outcomes.</p>
        </div>
        <div class="pill-scroll no-scrollbar home-company-filters" role="group" aria-label="Filter by company">
          {"".join(filter_buttons)}
        </div>
      </div>

      <div class="relative max-w-xl mb-8">
        <i class="fa-solid fa-search absolute left-5 top-1/2 -translate-y-1/2 text-slate-400 text-base pointer-events-none" aria-hidden="true"></i>
        <input type="search" id="forecaster-search" placeholder="Search a forecaster..." class="w-full pl-12 pr-5 py-3.5 rounded-3xl text-base font-normal text-slate-900 placeholder-slate-400 bg-slate-100 focus:outline-none focus:ring-2 focus:ring-emerald-500" autocomplete="off" aria-label="Search forecasters by name, company, role or metric">
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6" id="people-grid">
{"".join(cards_html)}
      </div>
      <p id="search-empty" class="hidden mt-6 text-sm font-normal text-slate-500">No forecasters match your search. <button type="button" id="search-reset" class="text-slate-900 underline underline-offset-2 hover:text-emerald-700 transition-colors">Clear search</button></p>
    </div>"""

    script = """  <script>
    (function () {
      var buttons = document.querySelectorAll('.company-filter-btn');
      var cards = document.querySelectorAll('.person-card');
      var searchEl = document.getElementById('forecaster-search');
      var emptyEl = document.getElementById('search-empty');
      var resetEl = document.getElementById('search-reset');
      var currentSlug = 'all';

      function applyFilter(slug) {
        currentSlug = slug;
        var q = searchEl ? searchEl.value.trim().toLowerCase() : '';
        var terms = q ? q.split(/\\s+/) : [];
        var visible = 0;
        cards.forEach(function (card) {
          var companies = (card.getAttribute('data-companies') || '').split(',');
          var hay = card.getAttribute('data-search') || '';
          var show = (slug === 'all' || companies.indexOf(slug) !== -1) &&
            terms.every(function (t) { return hay.indexOf(t) !== -1; });
          card.classList.toggle('hidden', !show);
          if (show) visible += 1;
        });
        buttons.forEach(function (btn) {
          var active = btn.getAttribute('data-filter') === slug;
          btn.className = active
            ? 'company-filter-btn inline-flex items-center px-3 py-1 rounded-full text-xs font-medium leading-4 whitespace-nowrap shrink-0 bg-slate-900 text-white transition-colors'
            : 'company-filter-btn inline-flex items-center px-3 py-1 rounded-full text-xs font-medium leading-4 whitespace-nowrap shrink-0 bg-slate-100 text-slate-600 hover:bg-slate-200 transition-colors';
        });
        if (emptyEl) emptyEl.classList.toggle('hidden', visible !== 0);
      }

      buttons.forEach(function (btn) {
        btn.addEventListener('click', function () { applyFilter(btn.getAttribute('data-filter')); });
      });
      if (searchEl) searchEl.addEventListener('input', function () { applyFilter(currentSlug); });
      if (resetEl) resetEl.addEventListener('click', function () {
        if (searchEl) searchEl.value = '';
        applyFilter('all');
      });
    })();
  </script>"""

    return render_shell(
        title="Forecasters — Trackrecord.info",
        description="All tracked corporate executives and their first-guidance GAAP track records.",
        canonical_path="/forecasters.html",
        body_html=body,
        active_nav="forecasters",
        extra_scripts=script,
    )


def build_person_page(person: dict, records: list[dict], all_by_id: dict[str, dict]) -> str:
    pid = person["person_id"]
    p_recs = sorted(
        [r for r in records if pid in r["person_ids"]],
        key=lambda r: (r["guidance_date"], r["record_id"]),
        reverse=True,
    )
    stats = compute_person_stats(headline_records(p_recs))
    full_stats = compute_person_stats(p_recs)
    c = stats["counts"]
    initials, avatar_bg = initials_and_color(person["name"])

    revisions_for: dict[str, list[dict]] = defaultdict(list)
    for r in p_recs:
        if r["guidance_version"] == "last" and r.get("supersedes_id"):
            revisions_for[r["supersedes_id"]].append(r)

    items = [statement_item(r) for r in p_recs]
    track_html = track_summary_html(
        "",
        c["Within range"], c["Above range"], c["Below range"], c["Pending"], c["Unscored"],
    )

    outs = [o for o in ("Below range", "Within range", "Above range", "Pending", "Unscored") if any(it["outcome"] == o for it in items)]
    metrics = [g for g in ("Revenue / Sales", "Gross margin", "Non-GAAP gross margin") if any(it["metric"] == g for it in items)]
    years = sorted({it["year"] for it in items}, reverse=True)
    quarters = [q for q in ("Q1", "Q2", "Q3", "Q4", "FY") if any(
        (record.get("period_type") == "annual" if q == "FY" else it["quarter"] == q)
        for it, record in zip(items, p_recs)
    )]
    card_people = sorted({n for it in items for n in it["people"]} - {person["name"]})
    PN = "bg-slate-100 hover:bg-slate-200 text-slate-600"
    primary_rows = [
        filter_dim_row("Metric", [filter_bar_pill("metric", g, PN) for g in metrics], wrap=True),
    ]
    secondary_rows = [
        filter_dim_row("Year", [filter_bar_pill("year", y, PN) for y in years], wrap=True),
        filter_dim_row("Quarter", [filter_bar_pill("quarter", q, PN) for q in quarters], wrap=True),
        filter_dim_row("People", [filter_bar_pill("people", n, PN) for n in card_people], wrap=True, scroll=True) if card_people else "",
    ]
    if not qualifying_series(p_recs):
        primary_rows = [
            f'<div class="pill-scroll no-scrollbar" role="group" aria-label="Metric">{"".join(filter_bar_pill("metric", g, PN) for g in metrics)}</div>'
        ] if metrics else []
    extra_row = "".join(secondary_rows)
    payload = {"items": items, "defaults": None, "card_dims": PROFILE_CARD_DIMS, "max_shown": 0, "show_attr": True, "home": False, "filter_neutral": "bg-slate-100 hover:bg-slate-200 text-slate-600", "outcome_boxes": True, "self": person["name"]}
    cards = "\n".join(render_statement_card(it, PROFILE_CARD_DIMS, show_attr=True, self_name=person["name"]) for it in items if not it["ng"])

    summaries = []
    time_series = render_time_series(p_recs, summaries)
    time_series_html = ("        " + time_series + "\n") if time_series else ""
    filter_wrapper_class = "" if time_series else "border-t border-slate-200/80 pt-4 mt-5"
    if time_series:
        series = qualifying_series(p_recs)
        shorten = len(series) > 1 and all(s["label"].lower().endswith(" revenue") for s in series)
        labels = {}
        pills = []
        for i, s in enumerate(series):
            key = str(s["metric"])
            label = s["label"][:-len(" revenue")] if shorten else s["label"]
            labels[key] = label
            active_cls = "bg-slate-900 text-white" if i == 0 else PN
            close = ' <span aria-hidden="true">×</span>' if i == 0 else ""
            pills.append(
                f'<button type="button" data-dim="series" data-val="{esc(key)}" data-label="{esc(label)}" '
                f'aria-pressed="{str(i == 0).lower()}" aria-controls="pts-panel-{i}" '
                f'class="{STMT_PILL_BASE} {active_cls}">{esc(label)}{close}</button>'
            )
        primary_rows = [f'<div class="pill-scroll no-scrollbar" role="group" aria-label="Metric">{"".join(pills)}</div>']

        def unlabeled_row(label, row):
            if not row:
                return ""
            return re.sub(
                r'^<div class="flex [^"]*"><span class="w-16[^"]*">.*?</span>',
                f'<div class="flex items-start" role="group" aria-label="{esc(label)}">',
                row, count=1,
            )

        extra_row = "".join(unlabeled_row(label, row) for label, row in zip(("Year", "Quarter", "People"), secondary_rows)) + "".join(summaries)
        chart_ids = {r["record_id"] for s in series for r in s["rows"]}
        for it, record in zip(items, p_recs):
            it["series"] = str(record["metric"])
            it["chart"] = record["record_id"] in chart_ids
            it["annual"] = record.get("period_type") == "annual"
        default_series = str(series[0]["metric"])
        payload["profile_series"] = list(labels)
        payload["series_labels"] = labels
        payload["chart_data"] = chart_data(p_recs)
        filter_wrapper_class = "profile-filters"
        cards = "\n".join(
            render_statement_card(it, PROFILE_CARD_DIMS, show_attr=True, self_name=person["name"])
            for it in items if it["series"] == default_series and it["chart"]
        )

    if time_series:
        initial_count = sum(1 for it in items if it["series"] == default_series and it["chart"])
    else:
        initial_count = sum(1 for it in items if not it["ng"])

    body = f"""    <style>{PROFILE_CSS}</style>
    <div class="max-w-5xl mx-auto px-6 py-10 profile-page{' profile-chart-page metric-filtered' if time_series else ''}">
      <nav class="mb-8">
        <a href="/forecasters.html" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors">← All forecasters</a>
      </nav>

      <div data-stmt-root>
      <div id="tr-eyebrow" class="text-sm font-normal text-emerald-600 mb-2">Overall track record</div>

      <section class="bg-slate-100 rounded-3xl p-6 sm:p-8 profile-card">
        <div class="flex flex-col items-start gap-3">
          <div class="w-12 h-12 {avatar_bg} rounded-2xl flex items-center justify-center text-white font-normal text-xl flex-shrink-0">{esc(initials)}</div>
          <div class="min-w-0 w-full">
            <h1 class="text-xl font-bold tracking-tight leading-7 text-slate-900">{esc(person["name"])}</h1>
            <div class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
              <span class="{STATIC_PILL} company-pill bg-slate-100 text-slate-600">{esc(person["current_company"])}</span>
              <span class="text-sm font-normal text-slate-500">{esc(person["current_role"])}</span>
            </div>
          </div>
        </div>
        <div id="tr-summary" class="mt-6 max-w-xl" aria-live="polite">
          {track_html}
        </div>
{time_series_html}        <div class="{filter_wrapper_class}">
          <div id="stmt-filter" class="space-y-2">
            {"".join(primary_rows)}
            <div id="stmt-extra" class="hidden space-y-2">{extra_row}</div>
          </div>
          <div class="flex flex-wrap items-center gap-4 mt-3">
            {'<button type="button" id="stmt-extra-toggle" data-label="More filters" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors whitespace-nowrap" aria-expanded="false">+ More filters</button>' if extra_row else ''}
            <button type="button" id="stmt-clear" class="hidden text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors whitespace-nowrap">× Clear filters</button>
          </div>
        </div>
      </section>

      <section class="mt-10 profile-forecasts">
        <h2 class="text-xl font-medium text-slate-900 mb-4">Forecasts <span id="stmt-count">({initial_count})</span></h2>
        <div id="stmt-grid" class="grid md:grid-cols-2 gap-4">
{cards}
        </div>
        <p id="stmt-empty" class="hidden mt-4 text-sm font-normal text-slate-500">No forecasts match these filters. <button type="button" class="stmt-clear-inline text-slate-900 underline underline-offset-2 hover:text-emerald-700 transition-colors">Clear filters</button></p>
        {data_script(payload)}
      </section>
      </div>

      <section class="mt-14 p-8 rounded-3xl bg-white ring-1 ring-slate-300 max-w-2xl space-y-4" id="follow-person">
        <div>
          <p class="text-sm font-normal text-emerald-600 mb-2">Email alerts</p>
          <h2 class="text-2xl font-medium tracking-tight text-slate-900">Follow {esc(person["name"])}</h2>
          <p class="mt-2 text-sm font-normal text-slate-600 leading-relaxed">
            Get notified when new quarterly or annual guidance is logged or resolved for {esc(person["name"])}. No spam, no investment advice.
          </p>
          {next_check_html([r for r in records if pid in r.get("person_ids", [])])}
        </div>
        <form id="follow-form" action="https://formspree.io/f/xjgznjrr" method="POST" class="flex flex-col sm:flex-row gap-3">
          <input type="email" name="email" required placeholder="you@domain.com" aria-label="Email address" class="flex-1 px-4 py-3 rounded-2xl bg-slate-100 text-slate-900 placeholder-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500">
          <input type="hidden" name="person_id" value="{esc(pid)}">
          <input type="hidden" name="person_name" value="{esc(person["name"])}">
          <input type="hidden" name="source_page" id="field-source-page" value="/people/{esc(pid)}.html">
          <input type="hidden" name="utm_source" id="field-utm-source" value="">
          <input type="hidden" name="utm_medium" id="field-utm-medium" value="">
          <input type="hidden" name="utm_campaign" id="field-utm-campaign" value="">
          <input type="text" name="_gotcha" tabindex="-1" autocomplete="off" class="honeypot" aria-hidden="true">
          <button type="submit" id="follow-submit" class="px-5 py-3 rounded-2xl bg-slate-500 hover:bg-slate-400 text-white text-sm font-normal transition-colors">
            Follow {esc(person["name"].split()[0])}
          </button>
        </form>
        <p id="follow-status" class="text-sm font-normal hidden" role="status" aria-live="polite"></p>
      </section>

    </div>"""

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
            if (typeof window.plausible === 'function') window.plausible('signup', { props: { location: 'profile' } });
            status.textContent = 'Subscribed. You will receive updates for this executive.';
            status.className = 'text-sm font-normal text-emerald-700';
            form.reset();
          } else {
            status.textContent = 'Submission failed. Please try again.';
            status.className = 'text-sm font-normal text-rose-600';
          }
        } catch (err) {
          status.textContent = 'Connection error. Please try again.';
          status.className = 'text-sm font-normal text-rose-600';
        } finally {
          btn.disabled = false;
          btn.textContent = orig;
        }
      });
    })();
  </script>"""

    script += (chart_browser_script() if time_series else "") + STMT_JS
    return render_shell(
        title=f"{person['name']} • Corporate guidance track record • Trackrecord.info",
        description=f"Verified financial guidance track record for {person['name']} ({person['current_company']}), scored against primary filings.",
        canonical_path=f"/people/{pid}.html",
        body_html=body,
        active_nav="forecasters",
        extra_scripts=script,
        extra_head='<style>@import url("https://fonts.googleapis.com/css2?family=Inter:wght@700&display=swap");</style>',
        footer_note=f'<p class="text-xs font-normal text-slate-500 tabular-nums">Roster added: {esc(format_date(person["roster_added_date"]))}</p>',
    )


def render_range_bar(record: dict) -> str:
    """Zero-JS pure-CSS range bar for resolved ranged records (VISUAL_SYSTEM.md palette)."""
    if record["outcome"] not in RANGED_OUTCOMES:
        return ""
    try:
        low = float(record["guidance_low"])
        high = float(record["guidance_high"])
        actual = float(record["actual_value"])
    except (TypeError, ValueError, KeyError):
        return ""
    if high < low:
        low, high = high, low
    lo_v = min(low, actual)
    hi_v = max(high, actual)
    span = hi_v - lo_v
    if span <= 0:
        span = abs(hi_v) * 0.02 or 1.0
    pad = span * 0.12
    s_min = lo_v - pad
    s_max = hi_v + pad
    total = s_max - s_min

    def pct(v: float) -> float:
        return round(max(0.0, min(100.0, (v - s_min) / total * 100)), 2)

    band_left = pct(low)
    band_width = max(round(pct(high) - band_left, 2), 1.0)
    dot = pct(actual)
    dot_cls = {
        "Within range": "bg-slate-900",
        "Above range": "bg-emerald-600",
        "Below range": "bg-rose-600",
    }[record["outcome"]]
    return f"""      <section class="mt-10 space-y-3" aria-label="Guidance range versus reported actual">
        <p class="text-sm font-normal text-emerald-600">Guidance vs. actual</p>
        <div class="relative h-3.5 flex items-center">
          <div class="bg-slate-200 rounded-full h-2.5 relative w-full">
            <div class="bg-slate-400/60 rounded-full h-2.5 absolute top-0" style="left: {band_left}%; width: {band_width}%;"></div>
          </div>
          <div class="w-3.5 h-3.5 rounded-full {dot_cls} absolute top-1/2 -translate-y-1/2 -translate-x-1/2 ring-2 ring-white shadow-sm" style="left: {dot}%;" title="Reported actual"></div>
        </div>
        <div class="flex flex-wrap justify-between gap-x-6 gap-y-1 text-xs tabular-nums text-slate-500">
          <span>Guidance band: {esc(record["guidance_text"])}</span>
          <span>Actual: {esc(record["actual_text"])} ({esc(record["deviation_text"])})</span>
        </div>
      </section>
"""


def build_statement_page(record: dict, all_by_id: dict[str, dict], superseded_by: dict[str, list[str]]) -> str:
    rid = record["record_id"]
    exec_names = " & ".join(ex["name"] for ex in record["executives_at_issue"])

    exec_cards = []
    for ex in record["executives_at_issue"]:
        initials, avatar_bg = initials_and_color(ex["name"])
        exec_cards.append(
            f'<a href="/people/{esc(ex["person_id"])}.html" class="flex items-center gap-x-4 p-5 rounded-2xl bg-slate-100 hover:bg-slate-50 transition-colors">'
            f'<div class="w-11 h-11 {avatar_bg} rounded-2xl flex items-center justify-center text-white font-normal text-base flex-shrink-0">{esc(initials)}</div>'
            f'<div class="min-w-0">'
            f'<p class="text-base font-medium text-slate-900">{esc(ex["name"])}</p>'
            f'<p class="text-sm font-normal text-slate-600">{esc(ex["role_at_issue"])} · {esc(record["company"])}</p>'
            f'<p class="mt-0.5 text-xs font-normal text-slate-400">{esc(ex["attribution_basis"])}</p>'
            f'</div>'
            f'</a>'
        )

    revision_note = ""
    if record["guidance_version"] == "last" and record.get("supersedes_id"):
        sid = record["supersedes_id"]
        revision_note = (
            f'<section class="mt-8 p-6 rounded-2xl bg-slate-100 space-y-1">'
            f'<p class="text-sm font-normal text-emerald-600">Revision context</p>'
            f'<p class="text-sm font-normal text-slate-800 leading-relaxed">'
            f'This is the last formal guidance for {esc(record["period"])}, superseding '
            f'<a href="/statements/{esc(sid)}.html" class="text-emerald-700 hover:text-emerald-800 tabular-nums">{esc(sid)}</a>. '
            f'Only first guidance counts in headline profile scores.</p></section>'
        )
    elif rid in superseded_by:
        links = ", ".join(
            f'<a href="/statements/{esc(cid)}.html" class="text-emerald-700 hover:text-emerald-800 tabular-nums">{esc(cid)}</a>'
            for cid in superseded_by[rid]
        )
        revision_note = (
            f'<section class="mt-8 p-6 rounded-2xl bg-slate-100 space-y-1">'
            f'<p class="text-sm font-normal text-emerald-600">Revision context</p>'
            f'<p class="text-sm font-normal text-slate-800 leading-relaxed">'
            f'This is the first formal guidance for {esc(record["period"])} (counted in headline scores). '
            f'Later revised by: {links}.</p></section>'
        )

    def_html = ""
    if record.get("definition_change", {}).get("flag"):
        def_html = f"""      <section class="mt-8 p-6 rounded-2xl bg-amber-50 space-y-2">
        <p class="text-sm font-normal text-amber-800">Definition change</p>
        <p class="text-sm font-normal text-slate-800 leading-relaxed">{esc(record["definition_change"]["note"])}</p>
      </section>"""

    mid_q_html = ""
    if record.get("mid_quarter_disclosure"):
        mid_q_html = f"""      <section class="mt-8 p-6 rounded-2xl bg-slate-100 space-y-2">
        <p class="text-sm font-normal text-emerald-600">Mid-period disclosure</p>
        <p class="text-sm font-normal text-slate-800 leading-relaxed">{esc(record["mid_quarter_disclosure"])}</p>
      </section>"""

    if record.get("actual_url"):
        outcome_block = f"""        <p class="mt-6 font-normal text-slate-800 leading-relaxed">
          Reported actual: {esc(record["actual_text"])} ({esc(record["outcome"])}; deviation from midpoint: {esc(record["deviation_text"])}).
        </p>
        <p class="mt-3">
          <a href="{esc(record["actual_url"])}" target="_blank" rel="noopener noreferrer" class="text-sm font-normal text-emerald-700 hover:text-emerald-800 transition-colors underline underline-offset-2 inline-flex items-center">
            Primary results filing{EXT_ICON}
          </a>
        </p>"""
    else:
        outcome_block = """        <p class="mt-6 font-normal text-slate-800 leading-relaxed">
          Awaiting primary results release.
        </p>"""

    it = statement_item(record)
    tint = STMT_TINT[it["outcome"]]
    version_label = "Revised (last)" if record["guidance_version"] == "last" else "First"
    company = record["company"]
    period = it["title"][len(company) + 3:] if it["title"].startswith(company + " · ") else it["title"]
    link_cls = "text-sm font-normal text-slate-600 hover:text-slate-900 underline decoration-slate-300 underline-offset-4 transition-colors inline-flex items-center"
    person_pills = "".join(
        f'<a href="/people/{esc(ex["person_id"])}.html" class="{STATIC_PILL} bg-slate-100 hover:bg-slate-200 text-slate-600 transition-colors">{esc(ex["name"])}</a>'
        for ex in record["executives_at_issue"]
    )
    bar = bar_html(it, "mt-4 ")
    dev = str(record.get("deviation_text") or "").strip()
    dev_html = ""
    dev_ok = record["outcome"] in RANGED_OUTCOMES or record["outcome"].startswith("Unscored (point")
    if dev_ok and record.get("actual_url") and dev and dev not in ("—", "-", "n/a", "N/A", "Pending"):
        dev_html = (f'<div class="bg-white rounded-xl px-3.5 py-2.5 mt-2.5 flex items-center justify-between gap-3">'
                    f'<p class="text-xs font-normal text-slate-500">Deviation from midpoint</p>'
                    f'<p class="text-sm font-medium text-slate-900 tabular-nums">{esc(dev)}</p></div>')
    sources = [f'<a href="{esc(guidance_quote_url(record))}" target="_blank" rel="noopener noreferrer" class="{link_cls}">Original guidance filing{EXT_ICON}</a>']
    if record.get("actual_url"):
        sources.append(f'<a href="{esc(record["actual_url"])}" target="_blank" rel="noopener noreferrer" class="{link_cls}">Primary results filing{EXT_ICON}</a>')
    defbox = ""
    if it.get("defnote"):
        defbox = (f'<div class="mt-3 bg-amber-50 ring-1 ring-amber-200/70 text-amber-900 rounded-xl px-3.5 py-2.5 text-xs leading-relaxed">'
                  f'<span class="font-medium">Definition change</span> · {esc(it["defnote"])}</div>')

    notify_html = ""
    if record["outcome"] == "Pending":
        subj = f'Trackrecord.info alert: {company} {record["period"]} {it["mtitle"]}'
        notify_html = f"""
      <section class="bg-white ring-1 ring-slate-300 rounded-2xl p-5 sm:p-6 mt-5" id="notify-resolve">
        <h2 class="text-base font-medium text-slate-900">Get notified when this resolves</h2>
        <p class="mt-1 text-sm font-normal text-slate-600">We'll email you once {esc(company)} reports {esc(record["period"])} results.</p>
        <form id="notify-form" action="https://formspree.io/f/xjgznjrr" method="POST" class="mt-4 flex flex-col sm:flex-row gap-2.5">
          <input type="email" name="email" required placeholder="you@example.com" aria-label="Email address" class="flex-1 min-w-0 px-4 py-2.5 rounded-xl bg-slate-100 text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-900">
          <input type="hidden" name="statement_id" value="{esc(rid)}">
          <input type="hidden" name="company" value="{esc(company)}">
          <input type="hidden" name="period" value="{esc(record["period"])}">
          <input type="hidden" name="metric" value="{esc(it["mtitle"])}">
          <input type="hidden" name="_subject" value="{esc(subj)}">
          <input type="hidden" name="source_page" id="notify-field-source-page" value="/statements/{esc(rid)}.html">
          <input type="hidden" name="utm_source" id="notify-field-utm-source" value="">
          <input type="hidden" name="utm_medium" id="notify-field-utm-medium" value="">
          <input type="hidden" name="utm_campaign" id="notify-field-utm-campaign" value="">
          <input type="text" name="_gotcha" tabindex="-1" autocomplete="off" class="honeypot" aria-hidden="true">
          <button type="submit" id="notify-submit" class="bg-slate-900 text-white hover:bg-slate-800 rounded-xl px-4 py-2.5 text-sm font-medium transition-colors whitespace-nowrap">Notify me</button>
        </form>
        <p id="notify-status" class="mt-3 text-sm font-normal hidden" role="status" aria-live="polite"></p>
        <script>
        (function () {{
          var params = new URLSearchParams(window.location.search);
          var setVal = function (id, val) {{ var el = document.getElementById(id); if (el && val) el.value = val; }};
          setVal('notify-field-source-page', window.location.href);
          setVal('notify-field-utm-source', params.get('utm_source') || '');
          setVal('notify-field-utm-medium', params.get('utm_medium') || '');
          setVal('notify-field-utm-campaign', params.get('utm_campaign') || '');
          var form = document.getElementById('notify-form');
          var btn = document.getElementById('notify-submit');
          var status = document.getElementById('notify-status');
          if (!form || !btn || !status) return;
          form.addEventListener('submit', async function (e) {{
            e.preventDefault();
            btn.disabled = true;
            var orig = btn.textContent;
            btn.textContent = 'Sending...';
            status.classList.add('hidden');
            try {{
              var res = await fetch(form.action, {{ method: 'POST', body: new FormData(form), headers: {{ 'Accept': 'application/json' }} }});
              if (res.ok) {{
                if (typeof window.plausible === 'function') window.plausible('signup', {{ props: {{ location: 'statement' }} }});
                status.textContent = 'Subscribed. We will email you when this resolves.';
                status.className = 'mt-3 text-sm font-normal text-emerald-700';
                form.reset();
              }} else {{
                status.textContent = 'Submission failed. Please try again.';
                status.className = 'mt-3 text-sm font-normal text-rose-600';
              }}
            }} catch (err) {{
              status.textContent = 'Connection error. Please try again.';
              status.className = 'mt-3 text-sm font-normal text-rose-600';
            }} finally {{
              btn.disabled = false;
              btn.textContent = orig;
            }}
          }});
        }})();
        </script>
      </section>"""

    rows = [
        ("Stated guidance", f'{esc(record["guidance_text"])} <span class="text-slate-500">(band: {esc(record["band_width"])})</span>'),
        ("Reported actual", esc(record["actual_text"] or "Awaiting primary results release")),
        ("Published", esc(format_date(record["guidance_date"]))),
        ("Period end", esc(format_date(record["period_end_date"]))),
        ("Resolved", esc(format_date(record.get("actual_date")))),
        ("Version", esc(version_label)),
        ("Attribution", esc(record["attribution_type"])),
        ("Executives", "<br>".join(f'{esc(ex["name"])}, {esc(ex["role_at_issue"])} <span class="text-slate-500">({esc(ex["attribution_basis"])})</span>' for ex in record["executives_at_issue"])),
        ("Record status", esc(record["label"])),
    ]
    if record["guidance_version"] == "last" and record.get("supersedes_id"):
        sid = record["supersedes_id"]
        rows.append(("Revision", f'Last formal guidance, superseding <a href="/statements/{esc(sid)}.html" class="underline decoration-slate-300 underline-offset-4 hover:text-slate-900">first guidance</a>. Only first guidance counts in headline scores.'))
    elif rid in superseded_by:
        links = ", ".join(f'<a href="/statements/{esc(cid)}.html" class="underline decoration-slate-300 underline-offset-4 hover:text-slate-900">revision {i + 1}</a>' for i, cid in enumerate(superseded_by[rid]))
        rows.append(("Revision", f'First formal guidance (counted in headline scores). Later revised: {links}.'))
    if record.get("mid_quarter_disclosure"):
        rows.append(("Mid-period disclosure", esc(record["mid_quarter_disclosure"])))
    rows.append(("Verification", esc(record.get("note") or "Scored directly from primary company earnings releases and SEC filings under the original as-reported accounting definition.")))
    rows_html = "".join(
        f'<div class="py-2.5 grid sm:grid-cols-[11rem_1fr] gap-x-4 gap-y-0.5"><dt class="text-sm font-normal text-slate-500">{k}</dt>'
        f'<dd class="text-sm font-normal text-slate-900 tabular-nums leading-relaxed [overflow-wrap:anywhere]">{v}</dd></div>'
        for k, v in rows
    )

    body = f"""    <div class="max-w-3xl mx-auto px-6 py-10">
      <nav class="mb-8">
        <a href="/forecasters.html" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors">← All forecasters</a>
      </nav>

      <article class="{tint} rounded-2xl p-5 sm:p-6">
        <h1 class="text-xl font-medium text-slate-900 leading-snug">{esc(it["mtitle"])}</h1>
        <div class="flex items-center justify-between gap-2 mt-1.5">
          <div class="flex items-center gap-2 min-w-0">
            <span class="{STATIC_PILL} company-pill bg-slate-100 text-slate-600">{esc(company)}</span>
            <span class="text-sm font-normal text-slate-500 whitespace-nowrap">{esc(period)}</span>
          </div>
          <span class="{STATIC_PILL} {OUTCOME_BADGE[it["outcome"]]}">{esc(it["outcome_label"])}</span>
        </div>
        <div class="mt-3 flex flex-wrap gap-2">{person_pills}</div>
        {bar}
        <div class="mt-4 grid grid-cols-2 gap-2.5">
          <div class="bg-white rounded-xl px-3.5 py-3 min-w-0"><p class="text-xs font-normal text-slate-500">Guidance</p><p class="mt-0.5 text-[13px] sm:text-sm font-medium tracking-tight text-slate-900 tabular-nums">{esc(it["guidance"])}</p></div>
          <div class="bg-white rounded-xl px-3.5 py-3 min-w-0"><p class="text-xs font-normal text-slate-500">Result</p><p class="mt-0.5 text-[13px] sm:text-sm font-medium tracking-tight text-slate-900 tabular-nums">{esc(it["result"])}</p></div>
        </div>
        {dev_html}
        <div class="bg-white rounded-xl px-4 py-3.5 mt-3">
          <p class="text-base font-normal text-slate-900 leading-relaxed">“{esc(record["guidance_quote"])}”</p>
          <div class="mt-3 flex flex-wrap gap-x-5 gap-y-1.5">{"".join(sources)}</div>
        </div>
        {defbox}
      </article>
{notify_html}
      <section class="bg-slate-50 rounded-2xl p-5 sm:p-6 mt-6">
        <h2 class="text-base font-medium text-slate-900">Details</h2>
        <dl class="mt-2 divide-y divide-slate-200/70">{rows_html}</dl>
        <p class="pt-4 text-xs font-normal text-slate-500">
          Record ID: <span class="tabular-nums">{esc(rid)}</span> · Scored under the Trackrecord.info <a href="/methodology.html" class="underline decoration-slate-300 underline-offset-4 hover:text-slate-900">corporate guidance methodology</a>.
        </p>
      </section>
    </div>"""

    plausible_event = f"""  <script>
    if (window.plausible) {{
      window.plausible('statement_opened', {{ props: {{ record_id: {json.dumps(rid)}, company: {json.dumps(record["company"])} }} }});
    }}
  </script>"""

    return render_shell(
        title=f"{record['company']} {record['period']} {record['metric_label']} • Trackrecord.info",
        description=f"Official {record['period']} {record['metric_label']} guidance ({record['guidance_text']}) vs reported result ({record['actual_text']}) — {record['outcome']}.",
        canonical_path=f"/statements/{rid}.html",
        body_html=body,
        active_nav="forecasters",
        extra_scripts=plausible_event,
    )


def build_methodology_page() -> str:
    sections = [
        (
            "1. People-first attribution",
            "Trackrecord.info tracks individuals, not just companies. Every guidance record is linked to one or more named executives (person_ids ≥ 1) together with their exact title and company on the date the guidance was issued. Official quarterly and annual Outlook tables in earnings releases are attributed to the CFO and CEO in office on the issue date (Company Outlook (CFO + CEO)). Standalone quantitative forecasts made in Q&A, interviews, or prepared remarks are attributed solely to the speaker (Individual statement). Attribution is permanently locked on the issue date so a successor never inherits a predecessor's forecast, and an executive's track record travels with them across companies. Company views deduplicate shared records by record ID so no period is ever double-counted.",
        ),
        (
            "2. Inclusion rules & anti-selection bias",
            "Executives are added to the tracked roster in advance, with a permanent roster-added date. Once an executive is on the roster, every official quarterly and annual guidance period is logged without cherry-picking — including quarters affected by macro shocks, export controls, tariffs, or supply-chain disruptions. Mid-quarter disclosures (such as Form 8-K warnings) that do not state a new quantitative range are logged as factual context and never exclude a period from scoring.",
        ),
        (
            "3. Primary sources only",
            "Every guidance figure and every reported actual must link directly to a primary company source: official quarterly earnings releases, SEC Form 8-K or Form 6-K filings, Form 10-Q/10-K, or official annual reports. Secondary media summaries or analyst consensus estimates are never used as the source of record.",
        ),
        (
            "4. First vs. last guidance",
            "For each executive, metric, and reporting period, we log the first formal guidance issued for that period (first) and, if management formally issues a revised quantitative range before results are reported, the final revised guidance (last) linked to the original record. Headline profile counts and median deviations use first guidance only, so repeated late revisions cannot obscure an executive's initial forecasting pattern. Revised guidance is shown alongside as transparent context.",
        ),
        (
            "5. Three-way directional scoring (no close-miss tolerance)",
            "Every ranged forecast is scored strictly into three factual outcomes against management's stated lower and upper bounds: Within range, Above range, or Below range. There is no artificial close-miss tolerance band, because relative tolerances reward executives who widen their guidance bands. Every record displays the exact numerical deviation from the guidance midpoint (in % or basis points) alongside management's stated band width.",
        ),
        (
            "6. Point and qualitative guidance",
            "When management issues a point estimate without a formal band (such as 'around 57%') or a qualitative directional statement (such as 'similar to 2023'), we log the statement verbatim and show the actual outcome and deviation where measurable, but assign Unscored (point) or Unscored (qualitative). These records are never forced into an arbitrary range and do not enter the ranged Within/Above/Below counts.",
        ),
        (
            "7. Profile summaries",
            "Executive profiles lead with a headline met-or-beat-guidance ratio (resolved GAAP first-guidance ranged forecasts that landed within or above the stated range, out of all resolved ones), the full Below / Within / Above / Pending split, and per-metric counts with the median deviation from midpoint. Outcome colours are fixed site-wide: Below range red, Within range neutral grey, Above range green, Pending amber. We never lead with raw averages alone, so a single extreme quarter cannot distort an executive's long-term pattern.",
        ),
        (
            "8. Backfilled vs. pre-committed records (no Brier score)",
            "Periods added after their results were already public are permanently labeled Backfilled. Guidance logged before the results release is labeled Pre-committed. We do not publish Brier scores or probabilistic calibration scores on range-based corporate guidance, because management states numerical ranges rather than probability distributions, and we never apply probabilistic scores to backfilled periods.",
        ),
        (
            "9. Accounting definitions & the yardstick rule",
            "Outcomes are scored on the as-reported accounting definition under which the guidance was issued. Resolved records are never rescored retroactively if a company later recasts comparative figures. When a company changes a non-GAAP or accounting definition, or discontinues a previously tracked reporting metric, the affected records and executive profiles carry a visible Definition change or Reporting scope notice explaining what changed. Resolved records are immutable except for documented factual corrections.",
        ),
    ]

    reading_outcomes_html = """        <section class="space-y-2">
          <h2 class="text-xl md:text-2xl font-medium tracking-tight text-slate-900">10. Reading the outcome distribution</h2>
          <p class="font-normal text-slate-800 leading-relaxed">
            Large public companies frequently issue guidance as a range, and those ranges are often set conservatively. A high share of Within range and Above range outcomes therefore reflects common corporate guidance practices rather than an automatic endorsement of a forecast. Across all resolved ranged records on this site, 69 of 72 (95.8%) landed within or above the stated range.
          </p>
          <p class="font-normal text-slate-800 leading-relaxed">
            To judge a record, look at the stated band width and the deviation from the guidance midpoint shown on each statement page, and inspect the concrete misses. For example, <a href="/statements/guid-nvda-fy26-q1-gaap-gm.html" class="underline decoration-slate-300 underline-offset-4 hover:text-slate-900">NVIDIA guided Q1 FY2026 GAAP gross margin to 70.6% ± 50 bps</a> (a range of 70.1% to 71.1%); the reported result was 60.5%, 1,010 basis points below the midpoint, which is scored Below range.
          </p>
        </section>"""

    blocks = []
    for heading, text in sections:
        blocks.append(f"""        <section class="space-y-2">
          <h2 class="text-xl md:text-2xl font-medium tracking-tight text-slate-900">{esc(heading)}</h2>
          <p class="font-normal text-slate-800 leading-relaxed">{esc(text)}</p>
        </section>""")

    body = f"""    <div class="bg-slate-100">
      <div class="max-w-5xl mx-auto px-6 pt-14 pb-12">
        <div class="max-w-3xl space-y-4">
          <p class="text-sm font-normal text-emerald-600">Methodology</p>
          <h1 class="text-4xl md:text-5xl font-medium tracking-tight leading-tight text-slate-900">
            How we track and score executive guidance
          </h1>
          <p class="text-lg font-normal text-slate-600 leading-relaxed">
            Every rule below is designed to eliminate cherry-picking, keep attribution tied to named individuals, and prevent the yardstick from moving after results arrive.
          </p>
        </div>
      </div>
    </div>

    <div class="max-w-3xl mx-auto px-6 py-12 space-y-10">
      {"".join(blocks)}
{reading_outcomes_html}

      <div class="pt-4">
        <a href="/forecasters.html" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors">← All forecasters</a>
      </div>
    </div>"""

    return render_shell(
        title="Methodology • Trackrecord.info",
        description="How Trackrecord.info attributes and scores corporate financial guidance issued by named executives against primary filings.",
        canonical_path="/methodology.html",
        body_html=body,
        active_nav="methodology",
    )


def build_archive_index() -> str:
    body = """    <div class="bg-slate-100">
      <div class="max-w-5xl mx-auto px-6 pt-14 pb-12">
        <div class="max-w-3xl space-y-4">
          <p class="text-sm font-normal text-emerald-600">Archive</p>
          <h1 class="text-4xl md:text-5xl font-medium tracking-tight leading-tight text-slate-900">
            World Cup 2026 archive
          </h1>
          <p class="text-lg font-normal text-slate-600 leading-relaxed">
            Trackrecord.info now focuses on corporate financial guidance issued by named executives. The earlier World Cup 2026 predictions remain preserved here for reference.
          </p>
        </div>
      </div>
    </div>

    <div class="max-w-5xl mx-auto px-6 py-12 space-y-8">
      <div class="grid sm:grid-cols-2 gap-6 max-w-3xl">
        <a href="/archive/wc2026/predictions.html" class="block p-8 rounded-3xl bg-slate-100 hover:bg-slate-50 transition-colors">
          <p class="text-sm font-normal text-emerald-600 mb-2">Archived table</p>
          <p class="text-xl font-medium text-slate-900">WC 2026 predictions</p>
          <p class="mt-2 text-sm font-normal text-slate-600">All logged tournament predictions and resolutions.</p>
        </a>
        <a href="/archive/wc2026/forecasters.html" class="block p-8 rounded-3xl bg-slate-100 hover:bg-slate-50 transition-colors">
          <p class="text-sm font-normal text-emerald-600 mb-2">Archived profiles</p>
          <p class="text-xl font-medium text-slate-900">WC 2026 forecasters</p>
          <p class="mt-2 text-sm font-normal text-slate-600">Forecaster scorecards from the 2026 tournament.</p>
        </a>
      </div>

      <div>
        <a href="/forecasters.html" class="text-sm font-normal text-slate-500 hover:text-slate-900 transition-colors">← All forecasters</a>
      </div>
    </div>"""

    return render_shell(
        title="World Cup 2026 archive • Trackrecord.info",
        description="Archived World Cup 2026 predictions and forecasters from Trackrecord.info.",
        canonical_path="/archive/wc2026/",
        body_html=body,
        active_nav="archive",
    )


SITE_URL = "https://trackrecord.info"

ROBOTS_TXT = """User-agent: *
Allow: /

Sitemap: https://trackrecord.info/sitemap.xml
"""


def write_sitemap(people: list[dict], records: list[dict]) -> None:
    """Write sitemap.xml with every active canonical public URL, kept in sync on each regeneration."""
    paths = ["/", "/forecasters.html", "/methodology.html"]
    paths += [f"/people/{p['person_id']}.html" for p in people]
    paths += [f"/statements/{r['record_id']}.html" for r in records]
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    lines += [f"  <url><loc>{SITE_URL}{path}</loc></url>" for path in paths]
    lines.append("</urlset>")
    (REPO_ROOT / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def sync_archive_headers(archive_dir: Path) -> None:
    """Apply the current shared header to preserved archive pages."""
    shell = render_shell(title="", description="", canonical_path="/archive/wc2026/", body_html="", active_nav="archive")
    nav = re.search(r'<nav id="main-nav".*?</nav>', shell, re.S).group(0)
    css_start = shell.index("    #main-nav .site-logo")
    css_end = shell.index("  </style>", css_start)
    css = shell[css_start:css_end]
    script = next(m.group(0) for m in re.finditer(r"<script>.*?</script>", shell, re.S) if "mobile-menu-btn" in m.group(0))
    script = script.replace("<script>", '<script id="shared-menu-script">', 1)
    style = '<style id="shared-header-style">\n' + css + "  </style>"
    breadcrumbs = (
        '<div id="archive-links" class="max-w-7xl mx-auto px-6 pt-4 text-sm text-slate-600">'
        '<a href="/archive/wc2026/" class="underline">World Cup 2026 archive</a> · '
        '<a href="/archive/wc2026/predictions.html" class="underline">Archived predictions</a> · '
        '<a href="/archive/wc2026/forecasters.html" class="underline">Archived forecasters</a></div>'
    )
    for path in sorted(archive_dir.rglob("*.html")):
        if path == archive_dir / "index.html":
            continue
        original = path.read_text(encoding="utf-8")
        text = original
        if re.search(r'<nav id="main-nav".*?</nav>', text, re.S):
            text = re.sub(r'<nav id="main-nav".*?</nav>', lambda m: nav, text, count=1, flags=re.S)
        else:
            text = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + "\n  " + nav, text, count=1)
        if 'id="archive-links"' not in text:
            text = text.replace("</nav>", "</nav>\n  " + breadcrumbs, 1)
        text = re.sub(r'<style id="shared-header-style">.*?</style>\s*', "", text, flags=re.S)
        text = re.sub(r'<script(?: id="shared-menu-script")?>.*?</script>\n?', lambda m: "" if "mobile-menu-btn" in m.group(0) else m.group(0), text, flags=re.S)
        assets = ""
        if "cdn.tailwindcss.com" not in text:
            assets += '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
            assets += '<script src="https://cdn.tailwindcss.com"></script>\n'
            assets += '<script>tailwind.config = { corePlugins: { preflight: false } };</script>' + chr(10)
            assets += '<style>#main-nav, #main-nav *, #archive-links { box-sizing: border-box; } #main-nav a { text-decoration: none; } #main-nav button { background: transparent; border: 0; margin: 0; cursor: pointer; appearance: none; -webkit-appearance: none; -webkit-tap-highlight-color: transparent; outline: none; } #archive-links { color: #475569; font-family: Inter, system-ui, sans-serif; } #archive-links a { color: #475569; } #main-nav svg { display: block; } body { margin: 0; }</style>' + chr(10)
            assets += '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">\n'
            assets += '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500&display=swap">\n'
        text = text.replace("</head>", assets + style + "\n</head>", 1)
        text = text.replace("</body>", script + "\n</body>", 1)
        if text != original:
            path.write_text(text, encoding="utf-8")


def main() -> None:
    people = load_jsonl(PEOPLE_PATH)
    records = load_jsonl(GUIDANCE_PATH)
    for _p in people:
        _p["current_role"] = clean_role(_p["current_role"])
        for _r in _p.get("roles", []):
            _r["role"] = clean_role(_r["role"])
    for _r in records:
        for _ex in _r.get("executives_at_issue", []):
            _ex["role_at_issue"] = clean_role(_ex["role_at_issue"])
    validate_data(people, records)
    for _r in records:
        _r["period"] = norm_period(_r["period"])
        for k in ("metric_label", "guidance_text", "actual_text", "deviation_text", "note", "mid_quarter_disclosure", "band_width"):
            if isinstance(_r.get(k), str):
                _r[k] = norm_fy(_r[k])
        if isinstance(_r.get("definition_change"), dict) and isinstance(_r["definition_change"].get("note"), str):
            _r["definition_change"]["note"] = norm_fy(_r["definition_change"]["note"])
    assign_avatars(people)

    all_by_id = {r["record_id"]: r for r in records}
    superseded_by: dict[str, list[str]] = defaultdict(list)
    for r in records:
        if r.get("supersedes_id"):
            superseded_by[r["supersedes_id"]].append(r["record_id"])

    people_dir = REPO_ROOT / "people"
    statements_dir = REPO_ROOT / "statements"
    archive_dir = REPO_ROOT / "archive" / "wc2026"
    people_dir.mkdir(exist_ok=True)
    statements_dir.mkdir(exist_ok=True)
    archive_dir.mkdir(parents=True, exist_ok=True)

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
    (REPO_ROOT / "forecasters.html").write_text(build_forecasters_page(people, records), encoding="utf-8")
    (REPO_ROOT / "methodology.html").write_text(build_methodology_page(), encoding="utf-8")
    (archive_dir / "index.html").write_text(build_archive_index(), encoding="utf-8")

    for p in people:
        (people_dir / f"{p['person_id']}.html").write_text(
            build_person_page(p, records, all_by_id), encoding="utf-8"
        )

    for r in records:
        (statements_dir / f"{r['record_id']}.html").write_text(
            build_statement_page(r, all_by_id, superseded_by), encoding="utf-8"
        )

    sync_archive_headers(archive_dir)
    write_sitemap(people, records)
    (REPO_ROOT / "robots.txt").write_text(ROBOTS_TXT, encoding="utf-8")

    print(
        f"Generated index.html, methodology.html, archive/wc2026/index.html, {len(people)} people pages, and {len(records)} statement pages."
    )


if __name__ == "__main__":
    main()
