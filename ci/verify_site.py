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
        if "font-semibold" in text or "font-bold" in text:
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
        if 'bg-emerald-50 text-emerald-700">\' + esc(it.company)' not in txt and "esc(it.company)" not in txt:
            errors.append(f"v1.6: company pill missing in card template of {pg.relative_to(REPO_ROOT)}")

    # Header order: metric title before the company/outcome row (cards + statements)
    for pg in sorted((REPO_ROOT / "statements").glob("*.html")):
        txt = pg.read_text(encoding="utf-8")
        art = txt.split("<article", 1)[1]
        if art.find("<h1") > art.find("bg-emerald-50 text-emerald-700"):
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
