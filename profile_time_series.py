"""Minimal, dependency-free quarterly guidance deviation charts for forecaster profiles."""

from __future__ import annotations

import html
import math
import re
import statistics
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

RESOLVED = {"Above range", "Within range", "Below range"}
COLORS = {
    "Above range": "#059669",
    "Within range": "#334155",
    "Below range": "#e11d48",
    "Pending": "#d97706",
}


def esc(value):
    return html.escape("" if value is None else str(value), quote=True)


def num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def rounded(value, digits=0):
    d = Decimal(str(value)).quantize(Decimal("1") if digits == 0 else Decimal("0." + "0" * (digits - 1) + "1"), rounding=ROUND_HALF_UP)
    if d == 0:
        d = abs(d)
    return d


def fixed(value, digits):
    return f"{rounded(value, digits):,.{digits}f}"


def deviation(value, unit, digits=None):
    if digits is None:
        digits = 0 if unit == "bps" else 2
    d = rounded(value, digits)
    sign = "+" if d > 0 else "-" if d < 0 else ""
    body = f"{abs(d):,.{digits}f}"
    return f"{sign}{body}" + (" bps" if unit == "bps" else "%")


def band_text(value, unit, digits=None):
    if unit == "bps":
        d = rounded(value, 1)
        body = f"{d:,.0f}" if d == d.to_integral_value() else f"{d:,.1f}"
        return f"±{body} bps"
    if digits is None:
        digits = 1
    return f"±{fixed(value, digits)}%"


def period_label(r):
    p = str(r.get("period") or "")
    p = re.sub(r"\bFY\s+(20\d\d)\b", r"FY\1", p)
    return re.sub(r"\bFY(\d\d)\b", r"FY20\1", p)


def short_period(r):
    m = re.match(r"(Q[1-4])\s+(?:FY)?(\d{4}|\d{2})", str(r.get("period") or ""))
    return f"{m.group(1)} '{m.group(2)[-2:]}" if m else period_label(r)


def chrono(r):
    end = r.get("period_end_date")
    if end:
        return (str(end), str(r.get("record_id", "")))
    m = re.match(r"Q([1-4])\s+(?:FY)?(\d{4}|\d{2})", str(r.get("period") or ""))
    if m:
        year = int(m.group(2))
        year += 2000 if year < 100 else 0
        return (f"{year:04d}-{int(m.group(1)) * 3:02d}-28", str(r.get("record_id", "")))
    return ("", str(r.get("record_id", "")))


def clean_label(r):
    return re.sub(r"\s*\([^)]*\)", "", str(r.get("metric_label") or r.get("metric") or "")).strip()


def chart_title(label):
    words = label.split()
    if words:
        first = words[0]
        if first[:1].isupper() and first[1:].islower():
            # Preserve proper segment names such as "Intelligent Cloud".
            if len(words) == 1 or not (words[1][:1].isupper() or words[1] == "&"):
                words[0] = first.lower()
    return "Quarterly " + " ".join(words) + " guidance"


def band_half(r, unit):
    lo, hi = float(r["guidance_low"]), float(r["guidance_high"])
    mid = float(r["midpoint"]) if num(r.get("midpoint")) else (lo + hi) / 2
    half = (hi - lo) / 2
    if unit == "bps":
        return half * 100
    return half / abs(mid) * 100 if mid else None


def qualifying_series(records):
    groups = defaultdict(list)
    for r in records:
        # The live dataset uses "quarterly"; accept "quarter" as well.
        if r.get("period_type") not in ("quarter", "quarterly"):
            continue
        # Match the profile scorecard: first guidance only, never count revisions twice.
        if r.get("guidance_version", "first") != "first":
            continue
        lo, hi = r.get("guidance_low"), r.get("guidance_high")
        if not num(lo) or not num(hi) or hi < lo:
            continue
        groups[r["metric"]].append(r)

    result = []
    for metric, rows in groups.items():
        rows = sorted(rows, key=chrono)
        resolved = [r for r in rows if r.get("outcome") in RESOLVED and num(r.get("deviation_numeric"))]
        if len(resolved) < 4:
            continue
        unit = next((r.get("deviation_unit") for r in resolved if r.get("deviation_unit")), None)
        unit = unit or ("bps" if resolved[0].get("unit") == "percent" else "percent")
        resolved = [r for r in resolved if band_half(r, unit) is not None and (r.get("deviation_unit") or unit) == unit]
        if len(resolved) < 4:
            continue
        last = chrono(resolved[-1])
        pending = [r for r in rows if r.get("outcome") == "Pending" and chrono(r) > last and band_half(r, unit) is not None]
        series = resolved + pending
        label = clean_label(resolved[0])
        result.append({"metric": metric, "label": label, "unit": unit, "rows": series, "resolved": resolved})

    def order(s):
        name = (str(s["metric"]) + " " + s["label"]).lower()
        priority = 0 if ("revenue" in name or "sales" in name) else 1 if "margin" in name else 2
        non_gaap = 1 if "non-gaap" in name or "non_gaap" in name else 0
        return (-len(s["resolved"]), priority, non_gaap)

    return sorted(result, key=order)


def find_outliers(values, max_band):
    """Break the axis only for isolated extremes, not for a consistently shifted series."""
    outliers = set()
    base = max_band if max_band > 0 else 0
    for sign in (-1, 1):
        side = sorted((abs(v), i) for i, v in enumerate(values) if v is not None and v * sign > 0)
        previous = base
        for pos, (v, i) in enumerate(side):
            if v > 4 * base and v >= 3 * previous and (previous > 0 or v > 0):
                outliers.update(j for _, j in side[pos:])
                break
            previous = max(previous, v)
    return outliers


def nice_step(raw):
    if raw <= 0:
        return 1
    exp = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 4, 5, 10):
        if raw <= m * exp * (1 + 1e-9):
            return m * exp
    return 10 * exp


def ticks_between(lo, hi, step):
    start, end = math.ceil(lo / step - 1e-9), math.floor(hi / step + 1e-9)
    return [k * step for k in range(start, end + 1)]


def text_width(text, size):
    total = 0.0
    for ch in text:
        if ch in " .,:;'|!il":
            total += 0.29
        elif ch in "mwMW":
            total += 0.86
        elif ch.isupper():
            total += 0.69
        else:
            total += 0.57
    return total * size


def overlap(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def segment_hits(a, b, box):
    x1, y1 = a
    x2, y2 = b
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - box[0]), (dx, box[2] - x1), (-dy, y1 - box[1]), (dy, box[3] - y1)):
        if p == 0:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                if t > t1:
                    return False
                t0 = max(t0, t)
            else:
                if t < t0:
                    return False
                t1 = min(t1, t)
    return True


def render_svg(s, index, mobile=False):
    rows, unit = s["rows"], s["unit"]
    n = len(rows)
    bands = [band_half(r, unit) for r in rows]
    values = [float(r["deviation_numeric"]) if r["outcome"] in RESOLVED else None for r in rows]
    max_band = max(bands) if bands else 0
    outliers = find_outliers(values, max_band)
    neg = sorted(i for i in outliers if values[i] < 0)
    pos = sorted(i for i in outliers if values[i] > 0)

    W, H = (327, 250) if mobile else (920, 330)
    if mobile:
        L = 34 if unit == "percent" else 43
        R, T, bottom = 10, 8, 204
    else:
        L = 54 if unit == "percent" else 62
        R, T, bottom = 12, 8, 286
    left, right = L, W - R
    ph = bottom - T
    step_x = (right - left) / n
    xs = [left + step_x * (i + 0.5) for i in range(n)]

    normal = [v for i, v in enumerate(values) if v is not None and i not in outliers]
    lo = min([0.0] + normal + [-b for b in bands])
    hi = max([0.0] + normal + [b for b in bands])
    if hi == lo:
        lo, hi = -1.0, 1.0

    # Normal region occupies 70% when a break is needed; outlier region(s) 30%.
    normal_top, normal_bottom = float(T), float(bottom)
    breaks = []
    if pos and neg:
        normal_top = T + ph * 0.15
        normal_bottom = T + ph * 0.85
        breaks = [normal_top, normal_bottom]
    elif neg:
        normal_bottom = T + ph * 0.70
        breaks = [normal_bottom]
    elif pos:
        normal_top = T + ph * 0.30
        breaks = [normal_top]

    pad = 12 if mobile else 30
    inner_top = normal_top + pad
    inner_bottom = normal_bottom - pad

    def linear(v, a, b, ya, yb):
        if b == a:
            return (ya + yb) / 2
        return ya + (b - v) / (b - a) * (yb - ya)

    def normal_y(v):
        return linear(v, lo, hi, inner_top, inner_bottom)

    ys = []
    for i, v in enumerate(values):
        if v is None:
            ys.append(normal_y(0))
        elif i in neg:
            zone_top, zone_bottom = normal_bottom, bottom
            near = max(values[j] for j in neg)  # least extreme
            far = min(values[j] for j in neg)
            a = zone_top + (22 if mobile else 30)
            b = zone_bottom - (12 if mobile else 25)
            if len(set(values[j] for j in neg)) == 1:
                ys.append((zone_top + zone_bottom) / 2 + (2 if mobile else -5))
            else:
                ys.append(linear(v, far, near, a, b))
        elif i in pos:
            zone_top, zone_bottom = T, normal_top
            near = min(values[j] for j in pos)
            far = max(values[j] for j in pos)
            a = zone_top + (12 if mobile else 25)
            b = zone_bottom - (22 if mobile else 30)
            if len(set(values[j] for j in pos)) == 1:
                ys.append((zone_top + zone_bottom) / 2)
            else:
                ys.append(linear(v, near, far, a, b))
        else:
            ys.append(normal_y(v))

    def pts(seq):
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in seq)

    axis_size = 10.5 if mobile else 12
    micro = 10.5 if mobile else 12

    def axis_label(v):
        if unit == "percent":
            d = rounded(v, 2)
            if d == 0:
                return "0%"
            body = f"{abs(d):f}".rstrip("0").rstrip(".")
            return ("+" if d > 0 else "-") + body + "%"
        d = rounded(v, 1)
        if d == 0:
            return "0 bps"
        body = f"{abs(d):,.0f}" if d == d.to_integral_value() else f"{abs(d):,.1f}"
        return ("+" if d > 0 else "-") + body

    title = chart_title(s["label"])
    P = [
        f'<svg class="pts-svg {"pts-mobile" if mobile else "pts-desktop"}" viewBox="0 0 {W} {H}" '
        f'role="group" aria-label="{esc(title)}: deviation from guidance midpoint">',
    ]

    step = nice_step((hi - lo) / 3.5)
    ticks = ticks_between(lo, hi, step)
    # Extend the visible axis slightly only through padding; keep ticks within data bounds.
    if len([t for t in ticks if t != 0]) < 2:
        step = nice_step((hi - lo) / 5)
        ticks = ticks_between(lo, hi, step)

    axis_values = list(ticks) + [0]
    for side in (neg, pos):
        if side:
            axis_values.append(values[max(side, key=lambda i: abs(values[i]))])
    needed = max(text_width(axis_label(t), axis_size) for t in axis_values) + 9
    left = max(left, math.ceil(needed))
    step_x = (right - left) / n
    xs = [left + step_x * (i + 0.5) for i in range(n)]

    grid = []
    for t in ticks:
        if abs(t) < 1e-9:
            continue
        ty = normal_y(t)
        P.append(f'<line x1="{left}" y1="{ty:.1f}" x2="{right}" y2="{ty:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        P.append(f'<text x="{left - 5}" y="{ty + 3.5:.1f}" text-anchor="end" font-size="{axis_size}" fill="#94a3b8">{esc(axis_label(t))}</text>')
        grid.append(((left, ty), (right, ty)))

    upper = [(xs[i], normal_y(bands[i])) for i in range(n)]
    lower = [(xs[i], normal_y(-bands[i])) for i in range(n)]

    def extend(seq):
        # Match the reference mockup's edge extension, bounded by the normal plot area.
        return [(left, seq[0][1]), *seq, (right, seq[-1][1])]

    upper_e, lower_e = extend(upper), extend(lower)

    # Avoid extrapolating a band across the midpoint or outside the normal region.
    zero = normal_y(0)
    for e in (0, -1):
        src = 0 if e == 0 else -1
        uy, ly = upper_e[e][1], lower_e[e][1]
        if uy > zero or ly < zero or uy < normal_top or ly > normal_bottom:
            upper_e[e] = (upper_e[e][0], upper[src][1])
            lower_e[e] = (lower_e[e][0], lower[src][1])

    P.append(f'<polygon points="{pts(upper_e + lower_e[::-1])}" fill="#e2e8f0" fill-opacity="0.9"/>')
    for seq in (upper_e, lower_e):
        P.append(f'<polyline points="{pts(seq)}" fill="none" stroke="#cbd5e1" stroke-width="1.25"/>')
    P.append(f'<line x1="{left}" y1="{zero:.1f}" x2="{right}" y2="{zero:.1f}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="4 4"/>')
    P.append(f'<text x="{left - 5}" y="{zero + 3.5:.1f}" text-anchor="end" font-size="{axis_size}" fill="#64748b">{esc(axis_label(0))}</text>')

    line = [(xs[i], ys[i]) for i in range(n) if values[i] is not None]
    P.append(f'<polyline points="{pts(line)}" fill="none" stroke="#94a3b8" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round"/>')

    segments = []
    for seq in (upper_e, lower_e, line):
        segments.extend(zip(seq, seq[1:]))
    segments.append(((left, zero), (right, zero)))
    dots = [(xs[i] - 11, ys[i] - 11, xs[i] + 11, ys[i] + 11) for i in range(n)]
    placed = []

    def box_at(cx, baseline, text, size):
        w = text_width(text, size)
        return (cx - w / 2 - 3, baseline - size * 0.8 - 3, cx + w / 2 + 3, baseline + size * 0.22 + 3)

    def collisions(box):
        score = 0
        if box[0] < left or box[2] > right or box[1] < 0 or box[3] > bottom + 3:
            score += 100
        score += 20 * sum(segment_hits(a, b, box) for a, b in segments)
        score += 30 * sum(overlap(box, d) for d in dots)
        score += 40 * sum(overlap(box, p) for p in placed)
        score += 2 * sum(segment_hits(a, b, box) for a, b in grid)
        return score

    labels = []

    def add_label(cx, baseline, text, size, color, weight=400):
        box = box_at(cx, baseline, text, size)
        placed.append(box)
        labels.append(
            f'<text x="{cx:.1f}" y="{baseline:.1f}" text-anchor="middle" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}">{esc(text)}</text>'
        )

    def clamp_x(cx, text, size):
        half = text_width(text, size) / 2 + 2
        return min(max(cx, left + half), right - half)

    for by in breaks:
        segments.append(((left, by), (right, by)))
        P.append(f'<line x1="{left}" y1="{by:.1f}" x2="{right}" y2="{by:.1f}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="2 4"/>')

    # Scale-break caption sits on the outlier side, at the right end where possible.
    for by in breaks:
        below = bool(neg) and by == normal_bottom
        baseline = by + micro + 5 if below else by - 6
        candidates = []
        for frac in (0.88, 0.75, 0.62, 0.5, 0.38, 0.25, 0.12):
            cx = clamp_x(left + (right - left) * frac, "Scale break", micro)
            candidates.append((collisions(box_at(cx, baseline, "Scale break", micro)), len(candidates), cx))
        _, _, cx = min(candidates)
        add_label(cx, baseline, "Scale break", micro, "#64748b")

    # Mobile has no floating values, so label extreme outliers on the y-axis.
    for side in (neg, pos):
        if side:
            extreme = max(side, key=lambda i: abs(values[i]))
            P.append(
                f'<text x="{left - 5}" y="{ys[extreme] + 3.5:.1f}" text-anchor="end" '
                f'font-size="{axis_size}" fill="#64748b">{esc(axis_label(values[extreme]))}</text>'
            )

    for i, r in enumerate(rows):
        if r["outcome"] != "Pending":
            continue
        cx = clamp_x(xs[i], "Pending", micro)
        candidates = []
        for rank, baseline in enumerate((ys[i] + 20, ys[i] - 12, ys[i] + 34, ys[i] - 26)):
            candidates.append((collisions(box_at(cx, baseline, "Pending", micro)) + rank * 1.5, rank, baseline))
        _, _, baseline = min(candidates)
        add_label(cx, baseline, "Pending", micro, "#b45309", 500)

    def interpolate(seq, x):
        if x <= seq[0][0]:
            return seq[0][1]
        for (x1, y1), (x2, y2) in zip(seq, seq[1:]):
            if x1 <= x <= x2:
                return y1 + (y2 - y1) * ((x - x1) / (x2 - x1) if x2 != x1 else 0)
        return seq[-1][1]

    def place_band_label():
        text = "Guidance band"
        half = text_width(text, micro) / 2
        best = None
        for k in range(41):
            cx = left + half + 3 + (right - left - 2 * half - 6) * k / 40
            ut = interpolate(upper_e, cx)
            lb = interpolate(lower_e, cx)
            centers = []
            # Prefer the lower half of the band, as in the approved mobile design.
            for f in (0.5, 0.35, 0.65, 0.25, 0.75):
                centers.append((zero + (lb - zero) * f, 0))
                centers.append((zero - (zero - ut) * f, 0.6))
            centers.extend(((lb + micro * 0.5 + 7, 5), (ut - micro * 0.5 - 7, 5.5)))
            for center, preference in centers:
                baseline = center + micro * 0.3
                box = box_at(cx, baseline, text, micro)
                inside = all(
                    box[1] >= interpolate(upper_e, x) + 1 and box[3] <= interpolate(lower_e, x) - 1
                    for x in (box[0], cx, box[2])
                )
                score = collisions(box) + preference + (0 if inside else 4)
                score += abs(cx - (left + right) / 2) / (right - left) * 2
                if best is None or score < best[0]:
                    best = (score, cx, baseline)
        add_label(best[1], best[2], text, micro, "#64748b")

    # If the band is wide enough, reserve its label first; narrow bands are labeled afterwards.
    band_pixels = min(normal_y(-b) - normal_y(b) for b in bands)
    if mobile:
        place_band_label()
        band_done = True
    else:
        band_done = False

    if not mobile:
        size = 12
        for i, r in enumerate(rows):
            if values[i] is None:
                continue
            text = deviation(values[i], unit)
            cx0, cy = xs[i], ys[i]
            candidates = []
            directions = (-1, 1) if values[i] >= 0 else (1, -1)
            rank = 0
            for distance in (0, 10, 22, 34):
                for direction in directions:
                    for shift in (0, -0.3, 0.3, -0.55, 0.55):
                        cx = clamp_x(cx0 + shift * step_x, text, size)
                        if direction < 0:
                            baseline = cy - 15 - distance
                        else:
                            baseline = cy + 15 + size * 0.8 + distance
                        box = box_at(cx, baseline, text, size)
                        score = collisions(box)
                        score += distance * 0.18 + abs(shift) * 9
                        if direction != directions[0]:
                            score += 1
                        # Keep a label on the same side of any scale break as its point.
                        for by in breaks:
                            if (box[1] - by) * (cy - by) < 0 or (box[3] - by) * (cy - by) < 0:
                                score += 100
                        candidates.append((score, rank, cx, baseline))
                        rank += 1
            # Side positions help when lines above and below the point leave little room.
            for side in (-1, 1):
                cx = clamp_x(cx0 + side * (text_width(text, size) / 2 + 16), text, size)
                baseline = cy + size * 0.3
                box = box_at(cx, baseline, text, size)
                score = collisions(box) + 4
                for by in breaks:
                    if (box[1] - by) * (cy - by) < 0 or (box[3] - by) * (cy - by) < 0:
                        score += 100
                candidates.append((score, rank, cx, baseline))
                rank += 1
            _, _, cx, baseline = min(candidates)
            add_label(cx, baseline, text, size, "#475569", 500)

    if not band_done:
        place_band_label()

    P.extend(labels)

    tick_indices = sorted({0, (n - 1) // 2, n - 1}) if mobile else list(range(n))
    if not mobile:
        # Thin labels only if a future series becomes too dense for the desktop width.
        max_labels = max(2, int((right - left) // 82))
        if n > max_labels:
            stride = math.ceil((n - 1) / (max_labels - 1))
            tick_indices = list(range(0, n, stride))
            if tick_indices[-1] != n - 1:
                if n - 1 - tick_indices[-1] < stride:
                    tick_indices.pop()
                tick_indices.append(n - 1)
    for i in tick_indices:
        r = rows[i]
        text = short_period(r) if mobile else period_label(r)
        size = 11.5 if mobile else 12
        cx = xs[i]
        half = text_width(text, size) / 2
        cx = min(max(cx, half), W - half)
        P.append(f'<text x="{cx:.1f}" y="{bottom + 22}" text-anchor="middle" font-size="{size}" fill="#64748b">{esc(text)}</text>')

    hit = min(20 if mobile else 24, max(12, step_x / 2 + 1))
    for i, r in enumerate(rows):
        outcome = r["outcome"]
        cx, cy = xs[i], ys[i]
        desc = f'{period_label(r)}: {outcome}'
        if values[i] is not None:
            desc += f', {deviation(values[i], unit)}'
        detail_id = f"pts-{index}-detail-{i}"
        P.append(
            f'<g class="pts-point" role="button" tabindex="0" aria-label="{esc(desc)}" '
            f'aria-expanded="false" aria-controls="{detail_id}" data-point="{i}">'
        )
        P.append(f'<circle class="pts-hit" cx="{cx:.1f}" cy="{cy:.1f}" r="{hit:.1f}" fill="transparent"/>')
        P.append(f'<circle class="pts-ring" cx="{cx:.1f}" cy="{cy:.1f}" r="9.5" fill="none" stroke="#64748b" stroke-width="1.25"/>')
        if outcome == "Pending":
            P.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="#fffbeb" stroke="#d97706" stroke-width="1.75" stroke-dasharray="2.5 2"/>')
        else:
            P.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{COLORS[outcome]}" stroke="#f1f5f9" stroke-width="2"/>')
        P.append("</g>")
    P.append("</svg>")
    return "".join(P)


def guidance_text(r):
    lo, hi, unit = r["guidance_low"], r["guidance_high"], r.get("unit")

    def money(v):
        s = f"{v:,.3f}".rstrip("0").rstrip(".")
        if "." not in s:
            s += ".0"
        return s

    if unit == "percent":
        return f"{lo:g}%–{hi:g}%"
    if unit in ("USD_billions", "EUR_billions"):
        sym = "$" if unit == "USD_billions" else "€"
        return f"{sym}{money(lo)}B–{sym}{money(hi)}B"
    return f"{lo:g}–{hi:g}"


CSS = """
.pts{margin-top:24px;font-feature-settings:"tnum" 1}
.pts [hidden]{display:none!important}
.pts-switch{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}
.pts-switch button{border:0;border-radius:999px;padding:6px 12px;background:#f1f5f9;color:#475569;font-size:12.5px;font-weight:500;line-height:1.4;cursor:pointer}
.pts-switch button[aria-pressed="true"]{background:#e2e8f0;color:#0f172a}
.pts-switch button:hover{background:#e2e8f0}
.pts-card{background:#f8fafc;border-radius:24px;padding:24px 28px 20px}
.pts-title{margin:0;padding:0 4px;font-size:18px;font-weight:600;letter-spacing:-.01em;line-height:1.35;color:#0f172a}
.pts-chart{margin-top:8px}
.pts-svg{display:block;width:100%;height:auto;overflow:visible;font-family:Inter,system-ui,sans-serif;font-variant-numeric:tabular-nums}
.pts-mobile{display:none}
.pts-point{cursor:pointer;outline:none;-webkit-tap-highlight-color:transparent}
.pts-point .pts-ring{visibility:hidden;pointer-events:none}
.pts-point[aria-expanded="true"] .pts-ring,.pts-point:focus-visible .pts-ring{visibility:visible}
.pts-detail{margin:12px 4px 16px;padding:14px 16px;background:#fff;border-radius:16px}
.pts-detail-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.pts-detail-period{font-size:14px;font-weight:500;color:#0f172a}
.pts-badge{display:inline-flex;align-items:center;border-radius:999px;padding:2px 9px;font-size:11.5px;font-weight:500;line-height:1.5}
.pts-close{margin-left:auto;border:0;background:transparent;color:#64748b;font-size:20px;line-height:1;width:28px;height:28px;border-radius:999px;cursor:pointer;padding:0}
.pts-close:hover{background:#f1f5f9;color:#0f172a}
.pts-fields{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:12px 0}
.pts-fields dt{font-size:11.5px;color:#64748b;margin:0 0 2px}
.pts-fields dd{font-size:13.5px;font-weight:500;color:#0f172a;margin:0;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
.pts-detail a{font-size:12.5px;font-weight:500;color:#334155;text-decoration:underline;text-underline-offset:3px}
.pts-sum{margin:2px 0 0;padding:0 4px;font-size:13px;line-height:1.5;color:#475569;font-variant-numeric:tabular-nums}
.pts-sum b{font-weight:500;color:#0f172a}
.pts-foot{margin-top:18px;padding:0 4px;display:flex;justify-content:center;align-items:center;flex-wrap:wrap;gap:4px 6px;text-align:center;font-size:11px;line-height:1.4;color:#94a3b8}
.pts-foot .pts-brand{font-size:11.5px;letter-spacing:.01em}
.pts button:focus-visible,.pts a:focus-visible{outline:2px solid #64748b;outline-offset:2px}
@media(max-width:640px){
.pts{margin:16px -12px 0}
.pts-switch{gap:4px;margin-bottom:10px}
.pts-switch button{padding:5px 7px;font-size:11.5px}
.pts-card{padding:16px 12px 16px}
.pts-title{font-size:15.5px}
.pts-desktop{display:none}
.pts-mobile{display:block}
.pts-sum{font-size:11.5px}
.pts-foot{flex-direction:column;gap:4px}
.pts-foot .pts-sep{display:none}
.pts-fields{grid-template-columns:repeat(2,minmax(0,1fr))}
.pts-detail{padding:12px}
}
"""

JS = """<script>
(function () {
  var root = document.querySelector('[data-pts]');
  if (!root) return;
  var panels = Array.prototype.slice.call(root.querySelectorAll('[data-pts-panel]'));
  var switches = Array.prototype.slice.call(root.querySelectorAll('[data-pts-switch]'));
  function select(panel, index) {
    panel.querySelectorAll('[data-point]').forEach(function (p) {
      p.setAttribute('aria-expanded', String(p.getAttribute('data-point') === index));
    });
    panel.querySelectorAll('[data-pts-detail]').forEach(function (d) {
      d.hidden = d.getAttribute('data-pts-detail') !== index;
    });
  }
  function toggle(point) {
    var panel = point.closest('[data-pts-panel]');
    var index = point.getAttribute('data-point');
    select(panel, point.getAttribute('aria-expanded') === 'true' ? null : index);
  }
  switches.forEach(function (button) {
    button.addEventListener('click', function () {
      var index = button.getAttribute('data-pts-switch');
      switches.forEach(function (b) { b.setAttribute('aria-pressed', String(b === button)); });
      panels.forEach(function (panel) {
        select(panel, null);
        panel.hidden = panel.getAttribute('data-pts-panel') !== index;
      });
    });
  });
  panels.forEach(function (panel) {
    panel.querySelectorAll('[data-point]').forEach(function (point) {
      point.addEventListener('click', function () { toggle(point); });
      point.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          toggle(point);
        } else if (e.key === 'Escape') {
          select(panel, null);
        }
      });
    });
    panel.querySelectorAll('[data-pts-close]').forEach(function (button) {
      button.addEventListener('click', function () {
        var detail = button.closest('[data-pts-detail]');
        var index = detail.getAttribute('data-pts-detail');
        select(panel, null);
        var points = panel.querySelectorAll('[data-point="' + index + '"]');
        for (var i = 0; i < points.length; i++) {
          if (points[i].getClientRects().length) { points[i].focus({preventScroll: true}); break; }
        }
      });
    });
  });
})();
</script>"""


def render_time_series(records):
    series = qualifying_series(records)
    if not series:
        return ""

    out = ['<section class="pts" data-pts aria-label="Quarterly guidance over time">', f"<style>{CSS}</style>"]
    if len(series) > 1:
        out.append('<div class="pts-switch" role="group" aria-label="Choose a metric">')
        # When every option is a named revenue segment, omit the repeated suffix.
        shorten = all(s["label"].lower().endswith(" revenue") for s in series)
        for i, s in enumerate(series):
            switch_label = s["label"][:-len(" revenue")] if shorten else s["label"]
            out.append(
                f'<button type="button" data-pts-switch="{i}" aria-pressed="{str(i == 0).lower()}" '
                f'aria-controls="pts-panel-{i}">{esc(switch_label)}</button>'
            )
        out.append("</div>")
    out.append('<div class="pts-card">')

    badge_styles = {
        "Above range": "background:#ecfdf5;color:#047857",
        "Within range": "background:#e2e8f0;color:#334155",
        "Below range": "background:#fff1f2;color:#be123c",
        "Pending": "background:#fffbeb;color:#b45309",
    }
    for i, s in enumerate(series):
        unit, resolved, rows = s["unit"], s["resolved"], s["rows"]
        bands = [band_half(r, unit) for r in rows]
        # Small percentage bands need a second decimal to remain distinguishable.
        digits = 2 if unit == "percent" and max(bands) < 1 else 1
        bmin = band_text(min(bands), unit, digits)
        bmax = band_text(max(bands), unit, digits)
        band_summary = bmin if bmin == bmax else f"{bmin}–{bmax}"
        if unit == "bps" and bmin != bmax:
            band_summary = bmin.removesuffix(" bps") + "–" + bmax
        met = sum(r["outcome"] in ("Above range", "Within range") for r in resolved)
        med = statistics.median(float(r["deviation_numeric"]) for r in resolved)
        med_digits = 1 if unit == "bps" and float(med) != int(med) else None

        out.append(f'<div id="pts-panel-{i}" data-pts-panel="{i}"' + (" hidden" if i else "") + ">")
        out.append(f'<h2 class="pts-title">{esc(chart_title(s["label"]))}</h2>')
        out.append('<div class="pts-chart">' + render_svg(s, i, False) + render_svg(s, i, True) + "</div>")
        out.append('<div class="pts-details" aria-live="polite">')
        for j, r in enumerate(rows):
            pending = r["outcome"] == "Pending"
            fields = [
                ("Guidance", guidance_text(r)),
                ("Band", band_text(bands[j], unit, digits)),
                ("Result", "Pending" if pending else (r.get("actual_text") or "—")),
                ("Deviation", "—" if pending else deviation(float(r["deviation_numeric"]), unit)),
            ]
            dl = "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in fields)
            out.append(
                f'<div class="pts-detail" id="pts-{i}-detail-{j}" data-pts-detail="{j}" hidden>'
                f'<div class="pts-detail-head"><span class="pts-detail-period">{esc(period_label(r))}</span>'
                f'<span class="pts-badge" style="{badge_styles[r["outcome"]]}">{esc(r["outcome"])}</span>'
                f'<button type="button" class="pts-close" data-pts-close aria-label="Close quarter details">×</button></div>'
                f'<dl class="pts-fields">{dl}</dl>'
                f'<a href="/statements/{esc(r["record_id"])}.html">Inspect statement →</a></div>'
            )
        out.append("</div>")
        out.append(
            f'<div class="pts-sum"><b>{met}/{len(resolved)}</b> met or beat · Median '
            f'<b>{esc(deviation(med, unit, med_digits))}</b> · Band <b>{esc(band_summary)}</b></div>'
        )
        out.append("</div>")

    out.append(
        '<div class="pts-foot"><span>Source: Official earnings releases &amp; SEC filings</span>'
        '<span class="pts-sep" aria-hidden="true">·</span><span class="pts-brand">Trackrecord.info</span></div>'
    )
    out.append("</div>" + JS + "</section>")
    return "".join(out)
