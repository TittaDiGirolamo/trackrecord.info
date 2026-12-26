#!/usr/bin/env python3
"""Verification suite for Trackrecord.info Release 1."""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_TERMS = [
    "sandbagging",
    "overpromising",
    "pilot companies",
    "pilot company",
]


class LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            for k, v in attrs:
                if k == "href" and v:
                    self.hrefs.append(v)


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    errors: list[str] = []
    people = load_jsonl(REPO_ROOT / "data" / "people.jsonl")
    records = load_jsonl(REPO_ROOT / "data" / "guidance_v1.jsonl")

    if len(people) != 11:
        errors.append(f"Expected 11 people, got {len(people)}")
    if len(records) != 90:
        errors.append(f"Expected 90 records, got {len(records)}")
    unique_ids = {r["record_id"] for r in records}
    if len(unique_ids) != 90:
        errors.append(f"Expected 90 unique record_ids, got {len(unique_ids)}")

    # Required files
    required = [
        REPO_ROOT / "index.html",
        REPO_ROOT / "forecasters.html",
        REPO_ROOT / "methodology.html",
        REPO_ROOT / "archive" / "wc2026" / "index.html",
        REPO_ROOT / "archive" / "wc2026" / "predictions.html",
        REPO_ROOT / "archive" / "wc2026" / "forecasters.html",
    ]
    required.extend(REPO_ROOT / "people" / f"{p['person_id']}.html" for p in people)
    required.extend(REPO_ROOT / "statements" / f"{r['record_id']}.html" for r in records)

    for path in required:
        if not path.exists():
            errors.append(f"Missing required file: {path.relative_to(REPO_ROOT)}")

    # Inspect all generated public HTML files
    public_pages = [
        REPO_ROOT / "index.html",
        REPO_ROOT / "forecasters.html",
        REPO_ROOT / "methodology.html",
        REPO_ROOT / "archive" / "wc2026" / "index.html",
        *sorted((REPO_ROOT / "people").glob("*.html")),
        *sorted((REPO_ROOT / "statements").glob("*.html")),
    ]

    broken_links = 0
    for page in public_pages:
        text = page.read_text(encoding="utf-8")
        lower = text.lower()
        rel = page.relative_to(REPO_ROOT)

        # Basic HTML validity
        if "<!DOCTYPE html>" not in text or "</html>" not in text:
            errors.append(f"Malformed HTML in {rel}")

        # Forbidden terms check (note: methodology.html explains "no Close miss", so check Close miss everywhere else)
        for term in FORBIDDEN_TERMS:
            if term in lower:
                errors.append(f"Forbidden term '{term}' found in {rel}")
        if "close miss" in lower:
            errors.append(f"Forbidden term 'close miss' found in {rel}")

        # Visual system font-weight discipline
        # The forecaster's name on a profile page is the only bold heading.
        weight_text = text
        if str(rel).replace("\\", "/").startswith("people/"):
            weight_text = weight_text.replace('<h1 class="text-xl font-bold tracking-tight leading-7 text-slate-900">', '<h1 class="text-xl tracking-tight leading-7 text-slate-900">', 1)
        if "font-semibold" in weight_text or "font-bold" in weight_text:
            errors.append(f"Disallowed font-semibold/font-bold in {rel}")

        # Check internal links
        parser = LinkCollector()
        parser.feed(text)
        for href in parser.hrefs:
            if href.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_path = href.split("#", 1)[0].split("?", 1)[0]
            if not target_path:
                continue
            if target_path.startswith("/"):
                fs_target = REPO_ROOT / target_path.lstrip("/")
            else:
                fs_target = page.parent / target_path
            if fs_target.is_dir():
                fs_target = fs_target / "index.html"
            if not fs_target.exists():
                broken_links += 1
                errors.append(f"Broken internal link in {rel}: {href}")

    # Homepage deduplicated total check
    idx_text = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
    expected_resolved = sum(1 for r in records if r["outcome"] != "Pending")
    expected_pending = sum(1 for r in records if r["outcome"] == "Pending")
    expected_summary = f'"all": {{"total": {len(unique_ids)}, "resolved": {expected_resolved}, "pending": {expected_pending}'
    if expected_summary not in idx_text:
        errors.append(f"Homepage summary data missing exact deduplicated count: '{expected_summary}'")
    if "unique records (" in idx_text:
        errors.append("Homepage hero must not show the loose record-count sentence (v1.6)")
    if "People-first corporate guidance" not in idx_text or "v1.6 ·" in idx_text:
        errors.append("Footer must read 'People-first corporate guidance' without version number")

    # v1.6 rules: no parentheticals in roles, no Role timeline / per-metric cards on profiles
    for pg in [REPO_ROOT / "index.html", REPO_ROOT / "forecasters.html", *sorted((REPO_ROOT / "people").glob("*.html"))]:
        txt = pg.read_text(encoding="utf-8")
        for bad in ("(through Q3 FY27 guidance)", "(until April 2024)", "Role timeline", "met or beat</p>", "Definition and reporting-scope notices", "− More filters", "- More filters"):
            if bad in txt:
                errors.append(f"v1.6 rule violated in {pg.relative_to(REPO_ROOT)}: {bad}")

    # v1.6 rules: clickable outcome boxes, no Outcome row, no self in People row, GAAP-only default cards
    import json as _json
    for pg in sorted((REPO_ROOT / "people").glob("*.html")):
        txt = pg.read_text(encoding="utf-8")
        rel = pg.relative_to(REPO_ROOT)
        if '"outcome_boxes":true' not in txt or "data-outcome-box" not in txt:
            errors.append(f"v1.6: clickable outcome boxes missing in {rel}")
        if ">Outcome</span>" in txt:
            errors.append(f"v1.6: Outcome filter row present in {rel}")
        m = _json.loads(txt.split('id="stmt-data">',1)[1].split(chr(60)+'/script>',1)[0].replace(chr(60)+chr(92)+'/', chr(60)+'/'))
        self_name = m.get("self")
        if self_name and f'data-dim="people" data-val="{self_name}"' in txt:
            errors.append(f"v1.6: own name {self_name} is a People filter pill in {rel}")
        grid = txt.split('id="stmt-grid"', 1)[1].split('id="stmt-empty"', 1)[0]
        if "Non-GAAP gross margin" in grid:
            errors.append(f"v1.6: Non-GAAP card in GAAP default grid of {rel}")

    # v1.6 statements + clear label
    for pg in [REPO_ROOT / "index.html", *sorted((REPO_ROOT / "people").glob("*.html"))]:
        if "× Clear filters" not in pg.read_text(encoding="utf-8"):
            errors.append(f"v1.6: '× Clear filters' missing in {pg.relative_to(REPO_ROOT)}")
    for pg in sorted((REPO_ROOT / "statements").glob("*.html")):
        txt = pg.read_text(encoding="utf-8")
        rel = pg.relative_to(REPO_ROOT)
        for need in ("← All forecasters", ">Details</h2>", "Original guidance filing", "divide-y divide-slate-200/70"):
            if need not in txt:
                errors.append(f"v1.6 statement layout: missing {need!r} in {rel}")
        if "text-emerald-700 hover:text-emerald-800" in txt:
            errors.append(f"v1.6 statement layout: loud emerald link in {rel}")

    # v1.6: FY normalisation, pending notify form, deviation applicability
    _fy_bad = re.compile(r"\bFY\d\d\b|\bFY 20\d\d\b")
    for pg in [REPO_ROOT / "index.html", REPO_ROOT / "forecasters.html", *sorted((REPO_ROOT / "people").glob("*.html")), *sorted((REPO_ROOT / "statements").glob("*.html"))]:
        txt = pg.read_text(encoding="utf-8")
        for q in re.findall(r"“[^”]*”", txt):
            txt = txt.replace(q, "")
        m = _fy_bad.search(re.sub(r'"guidance_quote":"[^"]*"', "", txt))
        if m:
            errors.append(f"v1.6: non-normalised fiscal year {m.group(0)!r} in {pg.relative_to(REPO_ROOT)}")
    for pg in sorted((REPO_ROOT / "statements").glob("*.html")):
        txt = pg.read_text(encoding="utf-8")
        rel = pg.relative_to(REPO_ROOT)
        pending = ">Pending</span>" in txt.split("<article", 1)[1].split("mt-3 flex flex-wrap gap-2", 1)[0]
        qual = "Unscored (qualitative)" in txt.split("<article", 1)[1].split("mt-3 flex flex-wrap gap-2", 1)[0]
        has_form = "Get notified when this resolves" in txt
        if pending != has_form:
            errors.append(f"v1.6: notify form {'missing' if pending else 'unexpected'} on {rel}")
        if (pending or qual) and "Deviation from midpoint" in txt:
            errors.append(f"v1.6: Deviation from midpoint shown on pending/qualitative {rel}")

    # v1.6: Forecast cards use company pills (no plain-text "NVIDIA · FY…" headers)
    for pg in [REPO_ROOT / "index.html", *sorted((REPO_ROOT / "people").glob("*.html"))]:
        txt = pg.read_text(encoding="utf-8")
        if re.search(r'text-slate-500">(NVIDIA|ASML|Microsoft|Meta|SpaceX) · ', txt) or "+ esc(it.title) +" in txt:
            errors.append(f"v1.6: plain-text company header on Forecast card in {pg.relative_to(REPO_ROOT)}")
        if 'company-pill bg-slate-100 text-slate-600">\' + esc(it.company)' not in txt and "esc(it.company)" not in txt:
            errors.append(f"v1.6: company pill missing in card template of {pg.relative_to(REPO_ROOT)}")

    # Header order: metric title before the company/outcome row (cards + statements)
    for pg in sorted((REPO_ROOT / "statements").glob("*.html")):
        txt = pg.read_text(encoding="utf-8")
        art = txt.split("<article", 1)[1]
        if art.find("<h1") > art.find("company-pill bg-slate-100 text-slate-600"):
            errors.append(f"header order: metric title must come before company pill in {pg.relative_to(REPO_ROOT)}")
    for pg in [REPO_ROOT / "index.html", *sorted((REPO_ROOT / "people").glob("*.html"))]:
        txt = pg.read_text(encoding="utf-8")
        if "'<div class=\"space-y-4\"><div>' +" not in txt:
            errors.append(f"header order: card template not metric-first in {pg.relative_to(REPO_ROOT)}")

    # Person pages: Formspree + UTM + person_id
    for p in people:
        ptext = (REPO_ROOT / "people" / f"{p['person_id']}.html").read_text(encoding="utf-8")
        for token in ["https://formspree.io/f/xjgznjrr", 'name="person_id"', 'name="utm_source"', 'name="utm_medium"', 'name="utm_campaign"']:
            if token not in ptext:
                errors.append(f"Missing {token} on people/{p['person_id']}.html")

    # Statement pages: Plausible statement_opened event
    for r in records:
        stext = (REPO_ROOT / "statements" / f"{r['record_id']}.html").read_text(encoding="utf-8")
        if "window.plausible('statement_opened'" not in stext:
            errors.append(f"Missing Plausible statement_opened event on statements/{r['record_id']}.html")

    # Q1 distribution fixes: social preview tags, sitemap.xml, robots.txt, archive link only in footer
    og_required = [
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="Trackrecord.info">',
        '<meta property="og:title" content=',
        '<meta property="og:description" content=',
        '<meta property="og:url" content=',
        '<meta property="og:image" content="https://trackrecord.info/og-image.png">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:title" content=',
        '<meta name="twitter:description" content=',
        '<meta name="twitter:image" content="https://trackrecord.info/og-image.png">',
    ]
    for page in public_pages:
        text = page.read_text(encoding="utf-8")
        rel = page.relative_to(REPO_ROOT)
        for token in og_required:
            if text.count(token) != 1:
                errors.append(f"Social preview tag missing or duplicated in {rel}: {token}")
        nav_html = text.split('<nav id="main-nav"', 1)[1].split("</nav>", 1)[0] if '<nav id="main-nav"' in text else ""
        if 'href="/archive/wc2026/"' in nav_html:
            errors.append(f"Archive link still in top navigation of {rel}")
        footer_html = text.split("<footer", 1)[1] if "<footer" in text else ""
        if 'href="/archive/wc2026/"' not in footer_html:
            errors.append(f"World Cup 2026 archive link missing from footer of {rel}")
    if not (REPO_ROOT / "og-image.png").exists():
        errors.append("Missing og-image.png")

    sitemap = REPO_ROOT / "sitemap.xml"
    if not sitemap.exists():
        errors.append("Missing sitemap.xml")
    else:
        import xml.etree.ElementTree as ET
        try:
            root = ET.parse(sitemap).getroot()
            locs = {el.text for el in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
            expected_locs = {"https://trackrecord.info/", "https://trackrecord.info/forecasters.html", "https://trackrecord.info/methodology.html"}
            expected_locs |= {f"https://trackrecord.info/people/{p['person_id']}.html" for p in people}
            expected_locs |= {f"https://trackrecord.info/statements/{r['record_id']}.html" for r in records}
            if locs != expected_locs:
                errors.append(f"sitemap.xml URLs differ from active public pages: missing {sorted(expected_locs - locs)}, extra {sorted(locs - expected_locs)}")
        except ET.ParseError as exc:
            errors.append(f"sitemap.xml is not valid XML: {exc}")

    robots = REPO_ROOT / "robots.txt"
    if not robots.exists():
        errors.append("Missing robots.txt")
    else:
        robots_text = robots.read_text(encoding="utf-8")
        for token in ("User-agent: *", "Allow: /", "Sitemap: https://trackrecord.info/sitemap.xml"):
            if token not in robots_text:
                errors.append(f"robots.txt missing {token!r}")

    if errors:
        print("VERIFICATION FAILED:")
        for e in errors:
            print("  -", e)
        return 1

    print(
        f"VERIFICATION PASSED: {len(public_pages)} public HTML pages checked, "
        f"90 unique records, 0 broken internal links, 0 forbidden terms, 0 double-counting."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
