"""Offline deterministic vector chart primitives styled with ThemeTokens v3."""
from __future__ import annotations

import hashlib
import math
import re
from typing import Any, Sequence
from xml.sax.saxutils import escape as _xml_escape

from ..tokens.color import contrast_ratio, hex_to_srgb, srgb_to_hex
from ..tokens.system import ThemeTokens, get_theme

CHART_KINDS: tuple[str, ...] = ("bar", "line", "donut", "gauge", "radar", "heatmap", "funnel")

CHART_METADATA: dict[str, dict[str, Any]] = {
    "bar": {
        "id": "bar",
        "name_zh": "柱状图 / 条形图",
        "name_en": "Bar / Column Chart",
        "description": "Vertical or horizontal single-series and grouped bar chart with tabular values",
        "supports_multi_series": True,
        "default_size": (640, 340),
    },
    "line": {
        "id": "line",
        "name_zh": "折线 / 面积趋势图",
        "name_en": "Line & Area Trend Chart",
        "description": "Multi-series smooth curve or polyline trend chart with soft gradient area fill",
        "supports_multi_series": True,
        "default_size": (640, 340),
    },
    "donut": {
        "id": "donut",
        "name_zh": "环形占比图",
        "name_en": "Donut / Ring Composition Chart",
        "description": "Precision arc-sliced donut chart with centered KPI summary and aligned legend",
        "supports_multi_series": False,
        "default_size": (520, 320),
    },
    "gauge": {
        "id": "gauge",
        "name_zh": "KPI 仪表盘刻度图",
        "name_en": "KPI Radial Gauge",
        "description": "220-degree radial KPI gauge with semantic thresholds and tabular target indicator",
        "supports_multi_series": False,
        "default_size": (360, 240),
    },
    "radar": {
        "id": "radar",
        "name_zh": "多维能力雷达图",
        "name_en": "Multi-Axis Radar Chart",
        "description": "Multi-axis polygon capability comparison chart with concentric level rings",
        "supports_multi_series": True,
        "default_size": (480, 380),
    },
    "heatmap": {
        "id": "heatmap",
        "name_zh": "矩阵热力图",
        "name_en": "Matrix Heatmap Chart",
        "description": "2D matrix heatmap with perceptual color interpolation and auto-contrast cell values",
        "supports_multi_series": False,
        "default_size": (640, 340),
    },
    "funnel": {
        "id": "funnel",
        "name_zh": "转化漏斗图",
        "name_en": "Conversion Funnel Chart",
        "description": "Centered trapezoidal funnel chart showing stage volumes and step conversion rates",
        "supports_multi_series": False,
        "default_size": (580, 340),
    },
}


def _resolve_theme(theme: str | ThemeTokens) -> ThemeTokens:
    return theme if isinstance(theme, ThemeTokens) else get_theme(theme)


def _is_dark(t: ThemeTokens) -> bool:
    r, g, b = hex_to_srgb(t.surface_bg)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) < 0.25


def _blend_hex(hex_a: str, hex_b: str, ratio: float) -> str:
    ratio = max(0.0, min(1.0, float(ratio)))
    ar, ag, ab = hex_to_srgb(hex_a)
    br, bg, bb = hex_to_srgb(hex_b)
    return srgb_to_hex((
        ar + (br - ar) * ratio,
        ag + (bg - ag) * ratio,
        ab + (bb - ab) * ratio,
    ))


def _pick_ink(bg_hex: str, t: ThemeTokens) -> str:
    candidates = ("#FFFFFF", "#0F172A", t.ink_primary, t.ink_on_accent)
    best = candidates[0]
    best_cr = -1.0
    for c in candidates:
        if not c.startswith("#"):
            continue
        cr = contrast_ratio(c, bg_hex)
        if cr > best_cr:
            best_cr = cr
            best = c
    return best


def _palette(t: ThemeTokens) -> tuple[str, ...]:
    if t.data_palette:
        return tuple(t.data_palette)
    return (
        t.brand_primary,
        t.brand_secondary,
        t.accent_highlight,
        t.semantic_positive,
        t.semantic_warning,
        t.semantic_danger,
    )


def _grid_stroke(t: ThemeTokens) -> str:
    if _is_dark(t):
        return t.neutral_scale.get("6", "#334155")
    return t.neutral_scale.get("5", "#CBD5E1")


def _surface_fill(t: ThemeTokens, transparent: bool) -> str:
    return "none" if transparent else t.surface_bg


def _track_fill(t: ThemeTokens) -> str:
    return t.neutral_scale.get("4", "#E2E8F0" if not _is_dark(t) else "#1E293B")


def _uid(kind: str, payload: Any) -> str:
    raw = f"{kind}:{repr(payload)}".encode("utf8", "replace")
    return f"ic_{kind}_{hashlib.sha1(raw).hexdigest()[:8]}"


def _fmt_num(val: float, unit: str = "") -> str:
    if abs(val) >= 1_000_000:
        s = f"{val / 1_000_000:.2f}".rstrip("0").rstrip(".") + "M"
    elif abs(val) >= 10_000 and abs(val - round(val)) < 1e-6:
        s = f"{int(round(val)):,}"
    elif abs(val - round(val)) < 1e-6:
        s = f"{int(round(val)):,}"
    elif abs(val) >= 100:
        s = f"{val:,.1f}".rstrip("0").rstrip(".")
    else:
        s = f"{val:.2f}".rstrip("0").rstrip(".")
    return f"{s}{unit}" if unit else s


def _nice_bounds(lo: float, hi: float, ticks: int = 5) -> tuple[float, float, list[float]]:
    if hi <= lo:
        hi = lo + 10.0 if lo == 0 else abs(lo) + lo + 1.0
    if lo > 0 and lo / max(hi, 1e-9) < 0.45:
        lo = 0.0
    span = hi - lo
    raw_step = span / max(ticks - 1, 1)
    mag = 10.0 ** math.floor(math.log10(max(raw_step, 1e-12)))
    norm = raw_step / mag
    if norm <= 1.0:
        nice_step = 1.0 * mag
    elif norm <= 2.0:
        nice_step = 2.0 * mag
    elif norm <= 2.5:
        nice_step = 2.5 * mag
    elif norm <= 5.0:
        nice_step = 5.0 * mag
    else:
        nice_step = 10.0 * mag
    nice_lo = math.floor(lo / nice_step) * nice_step
    nice_hi = math.ceil(hi / nice_step) * nice_step
    if nice_hi == nice_lo:
        nice_hi = nice_lo + nice_step
    vals: list[float] = []
    cur = nice_lo
    while cur <= nice_hi + nice_step * 0.001 and len(vals) < 12:
        vals.append(0.0 if abs(cur) < nice_step * 1e-6 else cur)
        cur += nice_step
    return nice_lo, vals[-1], vals


def _svg_font_family(stack: str | None) -> str:
    """Keep ASCII font family tokens allowed by validate_svg_v2 without quotes or non-ASCII fallbacks."""
    if not stack:
        return "sans-serif"
    cleaned: list[str] = []
    for raw in stack.split(","):
        name = raw.strip().strip("'\"")
        if name and re.fullmatch(r"[a-zA-Z0-9 _-]+", name):
            cleaned.append(name)
    return ", ".join(cleaned) or "sans-serif"


def _svg_open(
    kind: str,
    width: int,
    height: int,
    t: ThemeTokens,
    *,
    title: str = "",
    subtitle: str = "",
    transparent: bool = False,
    rx: int = 12,
) -> tuple[list[str], int]:
    """Emit root <svg> and optional header block; return (parts, top_content_y)."""
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" data-ic-primitive="chart/{kind}">'
    ]
    if not transparent:
        parts.append(
            f'  <rect x="0" y="0" width="{width}" height="{height}" rx="{rx}" '
            f'fill="{t.surface_bg}" stroke="{_grid_stroke(t)}" stroke-opacity="0.45" stroke-width="1"/>'
        )
    y = 28
    head_ff = _svg_font_family(t.font_heading or t.font_body)
    body_ff = _svg_font_family(t.font_body)
    if title:
        parts.append(
            f'  <text x="24" y="{y}" fill="{t.ink_primary}" font-family="{head_ff}" '
            f'font-size="16" font-weight="700">{_xml_escape(title)}</text>'
        )
        y += 20
    if subtitle:
        parts.append(
            f'  <text x="24" y="{y}" fill="{t.ink_muted}" font-family="{body_ff}" '
            f'font-size="12" font-weight="400">{_xml_escape(subtitle)}</text>'
        )
        y += 18
    return parts, (y + 6 if (title or subtitle) else 24)


def _normalize_series(
    values_or_series: Sequence[float | int] | Sequence[dict[str, Any]],
    expected_len: int,
) -> list[dict[str, Any]]:
    if not values_or_series:
        return [{"name": "Series 1", "values": [0.0] * expected_len}]
    first = values_or_series[0]
    if isinstance(first, dict):
        out: list[dict[str, Any]] = []
        for idx, item in enumerate(values_or_series):
            vals = [float(v) for v in item.get("values", [])]
            if len(vals) < expected_len:
                vals.extend([0.0] * (expected_len - len(vals)))
            out.append({
                "name": str(item.get("name", f"Series {idx + 1}")),
                "values": vals[:expected_len],
                "color": item.get("color"),
            })
        return out
    vals = [float(v) for v in values_or_series]
    if len(vals) < expected_len:
        vals.extend([0.0] * (expected_len - len(vals)))
    return [{"name": "", "values": vals[:expected_len], "color": None}]


def bar_chart(
    categories: Sequence[str],
    values_or_series: Sequence[float | int] | Sequence[dict[str, Any]],
    *,
    title: str = "",
    subtitle: str = "",
    horizontal: bool = False,
    show_values: bool = True,
    theme: str | ThemeTokens = "apple-minimal",
    width: int = 640,
    height: int = 340,
    unit: str = "",
    highlight_index: int | None = None,
    transparent: bool = False,
) -> str:
    """Render a vertical or horizontal grouped/single bar chart as pure offline SVG."""
    t = _resolve_theme(theme)
    cats = [str(c) for c in categories] or ["N/A"]
    series = _normalize_series(values_or_series, len(cats))
    pal = _palette(t)
    uid = _uid("bar", (cats, series, title, horizontal, t.name))
    parts, top_y = _svg_open("bar", width, height, t, title=title, subtitle=subtitle, transparent=transparent)

    multi = len(series) > 1
    if multi:
        lx = 24
        ly = top_y
        for idx, s in enumerate(series):
            col = s.get("color") or pal[idx % len(pal)]
            parts.append(f'  <rect x="{lx}" y="{ly - 9}" width="10" height="10" rx="3" fill="{col}"/>')
            parts.append(
                f'  <text x="{lx + 15}" y="{ly}" fill="{t.ink_secondary}" '
                f'font-family="{_svg_font_family(t.font_body)}" font-size="11.5" font-weight="500">'
                f'{_xml_escape(s["name"])}</text>'
            )
            lx += max(68, 28 + len(s["name"]) * 9)
        top_y += 22

    # Gradient defs for highlighted / primary bar
    defs: list[str] = []
    for idx, s in enumerate(series):
        col = s.get("color") or pal[idx % len(pal)]
        col_top = _blend_hex(col, "#FFFFFF", 0.12 if not _is_dark(t) else 0.18)
        x2, y2 = ("100%", "0%") if horizontal else ("0%", "100%")
        defs.append(
            f'    <linearGradient id="{uid}_g{idx}" x1="0%" y1="0%" x2="{x2}" y2="{y2}">\n'
            f'      <stop offset="0%" stop-color="{col_top}"/>\n'
            f'      <stop offset="100%" stop-color="{col}"/>\n'
            f'    </linearGradient>'
        )
    parts.append("  <defs>\n" + "\n".join(defs) + "\n  </defs>")

    all_vals = [v for s in series for v in s["values"]] + [0.0]
    lo, hi, ticks = _nice_bounds(min(all_vals), max(all_vals), ticks=5)
    grid_c = _grid_stroke(t)
    mono_ff = _svg_font_family(t.font_mono_num or t.font_body)
    body_ff = _svg_font_family(t.font_body)

    if not horizontal:
        pad_l, pad_r, pad_b = 58, 26, 40
        plot_w = max(80, width - pad_l - pad_r)
        plot_h = max(80, height - top_y - pad_b)
        y_base = top_y + plot_h

        def y_of(v: float) -> float:
            return top_y + plot_h * (1.0 - (v - lo) / max(hi - lo, 1e-9))

        for tv in ticks:
            yy = y_of(tv)
            is_zero = abs(tv) < 1e-9
            dash_attr = "" if is_zero else ' stroke-dasharray="3 3"'
            parts.append(
                f'  <line x1="{pad_l}" y1="{yy:.1f}" x2="{width - pad_r}" y2="{yy:.1f}" '
                f'stroke="{grid_c}" stroke-width="{"1.2" if is_zero else "1"}" '
                f'stroke-opacity="{"0.85" if is_zero else "0.45"}"{dash_attr}/>'
            )
            parts.append(
                f'  <text x="{pad_l - 8}" y="{yy + 4:.1f}" text-anchor="end" fill="{t.ink_muted}" '
                f'font-family="{mono_ff}" font-size="11">'
                f'{_xml_escape(_fmt_num(tv, unit))}</text>'
            )

        y0 = y_of(max(lo, min(0.0, hi)))
        slot_w = plot_w / len(cats)
        n_ser = len(series)
        inner_pad = min(slot_w * 0.24, 18.0)
        group_w = max(6.0, slot_w - inner_pad)
        gap = 4.0 if n_ser > 1 else 0.0
        bw = max(4.0, (group_w - gap * (n_ser - 1)) / n_ser)
        bw = min(bw, 56.0)
        actual_group_w = bw * n_ser + gap * (n_ser - 1)

        for ci, cat in enumerate(cats):
            gx = pad_l + ci * slot_w + (slot_w - actual_group_w) / 2.0
            for si, s in enumerate(series):
                val = s["values"][ci]
                bx = gx + si * (bw + gap)
                yv = y_of(val)
                top_r = min(y0, yv)
                bh = max(2.0, abs(y0 - yv))
                rx_b = min(6.0, bw * 0.3, bh * 0.5)
                fill_ref = f"url(#{uid}_g{si})"
                if highlight_index is not None and not multi and ci == highlight_index:
                    fill_ref = t.accent_highlight
                opacity = "0.72" if (highlight_index is not None and not multi and ci != highlight_index) else "1"
                parts.append(
                    f'  <rect x="{bx:.1f}" y="{top_r:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
                    f'rx="{rx_b:.1f}" fill="{fill_ref}" fill-opacity="{opacity}"/>'
                )
                if show_values and bw >= 12.0:
                    ly_txt = top_r - 6 if val >= 0 else top_r + bh + 13
                    parts.append(
                        f'  <text x="{bx + bw / 2:.1f}" y="{ly_txt:.1f}" text-anchor="middle" '
                        f'fill="{t.ink_primary}" font-family="{mono_ff}" '
                        f'font-size="10.5" font-weight="600">{_xml_escape(_fmt_num(val, unit))}</text>'
                    )
            cx = pad_l + (ci + 0.5) * slot_w
            parts.append(
                f'  <text x="{cx:.1f}" y="{y_base + 20:.1f}" text-anchor="middle" '
                f'fill="{t.ink_secondary}" font-family="{body_ff}" font-size="11.5" font-weight="500">'
                f'{_xml_escape(cat)}</text>'
            )
    else:
        max_cat_chars = max((len(c) for c in cats), default=4)
        pad_l = min(160, max(78, 22 + max_cat_chars * 10))
        pad_r, pad_b = 58, 32
        plot_w = max(80, width - pad_l - pad_r)
        plot_h = max(80, height - top_y - pad_b)

        def x_of(v: float) -> float:
            return pad_l + plot_w * ((v - lo) / max(hi - lo, 1e-9))

        for tv in ticks:
            xx = x_of(tv)
            is_zero = abs(tv) < 1e-9
            dash_attr = "" if is_zero else ' stroke-dasharray="3 3"'
            parts.append(
                f'  <line x1="{xx:.1f}" y1="{top_y}" x2="{xx:.1f}" y2="{top_y + plot_h}" '
                f'stroke="{grid_c}" stroke-width="{"1.2" if is_zero else "1"}" '
                f'stroke-opacity="{"0.85" if is_zero else "0.45"}"{dash_attr}/>'
            )
            parts.append(
                f'  <text x="{xx:.1f}" y="{top_y + plot_h + 18}" text-anchor="middle" fill="{t.ink_muted}" '
                f'font-family="{mono_ff}" font-size="11">'
                f'{_xml_escape(_fmt_num(tv, unit))}</text>'
            )

        x0 = x_of(max(lo, min(0.0, hi)))
        slot_h = plot_h / len(cats)
        n_ser = len(series)
        gap = 3.0 if n_ser > 1 else 0.0
        bh = max(4.0, min(32.0, (slot_h * 0.72 - gap * (n_ser - 1)) / n_ser))
        group_h = bh * n_ser + gap * (n_ser - 1)

        for ci, cat in enumerate(cats):
            gy = top_y + ci * slot_h + (slot_h - group_h) / 2.0
            for si, s in enumerate(series):
                val = s["values"][ci]
                by = gy + si * (bh + gap)
                xv = x_of(val)
                left_b = min(x0, xv)
                bw = max(2.0, abs(xv - x0))
                rx_b = min(6.0, bh * 0.35, bw * 0.5)
                fill_ref = f"url(#{uid}_g{si})"
                if highlight_index is not None and not multi and ci == highlight_index:
                    fill_ref = t.accent_highlight
                opacity = "0.72" if (highlight_index is not None and not multi and ci != highlight_index) else "1"
                parts.append(
                    f'  <rect x="{left_b:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
                    f'rx="{rx_b:.1f}" fill="{fill_ref}" fill-opacity="{opacity}"/>'
                )
                if show_values:
                    anchor = "start" if val >= 0 else "end"
                    tx = left_b + bw + 6 if val >= 0 else left_b - 6
                    parts.append(
                        f'  <text x="{tx:.1f}" y="{by + bh / 2 + 4:.1f}" text-anchor="{anchor}" '
                        f'fill="{t.ink_primary}" font-family="{mono_ff}" '
                        f'font-size="11" font-weight="600">{_xml_escape(_fmt_num(val, unit))}</text>'
                    )
            cy = top_y + (ci + 0.5) * slot_h + 4
            parts.append(
                f'  <text x="{pad_l - 10}" y="{cy:.1f}" text-anchor="end" fill="{t.ink_secondary}" '
                f'font-family="{body_ff}" font-size="11.5" font-weight="500">{_xml_escape(cat)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def _smooth_cubic_path(pts: Sequence[tuple[float, float]]) -> str:
    if len(pts) == 1:
        x, y = pts[0]
        return f"M {x:.1f} {y:.1f}"
    if len(pts) == 2:
        return f"M {pts[0][0]:.1f} {pts[0][1]:.1f} L {pts[1][0]:.1f} {pts[1][1]:.1f}"
    cmds = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1x = p1[0] + (p2[0] - p0[0]) / 6.0
        c1y = p1[1] + (p2[1] - p0[1]) / 6.0
        c2x = p2[0] - (p3[0] - p1[0]) / 6.0
        c2y = p2[1] - (p3[1] - p1[1]) / 6.0
        cmds.append(f"C {c1x:.1f} {c1y:.1f}, {c2x:.1f} {c2y:.1f}, {p2[0]:.1f} {p2[1]:.1f}")
    return " ".join(cmds)


def line_chart(
    labels: Sequence[str],
    series_input: Sequence[float | int] | Sequence[dict[str, Any]],
    *,
    title: str = "",
    subtitle: str = "",
    area: bool = True,
    smooth: bool = True,
    show_points: bool = True,
    theme: str | ThemeTokens = "apple-minimal",
    width: int = 640,
    height: int = 340,
    unit: str = "",
    transparent: bool = False,
) -> str:
    """Render single or multi-series smooth/polyline trend chart with optional gradient area."""
    t = _resolve_theme(theme)
    labs = [str(l) for l in labels] or ["T1"]
    series = _normalize_series(series_input, len(labs))
    pal = _palette(t)
    uid = _uid("line", (labs, series, title, area, smooth, t.name))
    parts, top_y = _svg_open("line", width, height, t, title=title, subtitle=subtitle, transparent=transparent)

    multi = len(series) > 1
    if multi or (series[0]["name"]):
        lx = 24
        ly = top_y
        for idx, s in enumerate(series):
            if not s["name"]:
                continue
            col = s.get("color") or pal[idx % len(pal)]
            parts.append(f'  <line x1="{lx}" y1="{ly - 4}" x2="{lx + 16}" y2="{ly - 4}" stroke="{col}" stroke-width="2.5" stroke-linecap="round"/>')
            parts.append(f'  <circle cx="{lx + 8}" cy="{ly - 4}" r="3" fill="{col}"/>')
            parts.append(
                f'  <text x="{lx + 22}" y="{ly}" fill="{t.ink_secondary}" font-family="{_svg_font_family(t.font_body)}" '
                f'font-size="11.5" font-weight="500">{_xml_escape(s["name"])}</text>'
            )
            lx += max(72, 34 + len(s["name"]) * 9)
        if lx > 24:
            top_y += 22

    defs: list[str] = []
    for idx, s in enumerate(series):
        col = s.get("color") or pal[idx % len(pal)]
        defs.append(
            f'    <linearGradient id="{uid}_a{idx}" x1="0%" y1="0%" x2="0%" y2="100%">\n'
            f'      <stop offset="0%" stop-color="{col}" stop-opacity="{"0.26" if not multi else "0.14"}"/>\n'
            f'      <stop offset="100%" stop-color="{col}" stop-opacity="0.01"/>\n'
            f'    </linearGradient>'
        )
    parts.append("  <defs>\n" + "\n".join(defs) + "\n  </defs>")

    all_vals = [v for s in series for v in s["values"]]
    lo, hi, ticks = _nice_bounds(min(all_vals), max(all_vals), ticks=5)
    grid_c = _grid_stroke(t)
    mono_ff = _svg_font_family(t.font_mono_num or t.font_body)
    body_ff = _svg_font_family(t.font_body)

    pad_l, pad_r, pad_b = 58, 30, 38
    plot_w = max(80, width - pad_l - pad_r)
    plot_h = max(80, height - top_y - pad_b)
    y_base = top_y + plot_h

    def y_of(v: float) -> float:
        return top_y + plot_h * (1.0 - (v - lo) / max(hi - lo, 1e-9))

    def x_of(i: int) -> float:
        if len(labs) == 1:
            return pad_l + plot_w / 2.0
        return pad_l + plot_w * (i / (len(labs) - 1))

    for tv in ticks:
        yy = y_of(tv)
        parts.append(
            f'  <line x1="{pad_l}" y1="{yy:.1f}" x2="{width - pad_r}" y2="{yy:.1f}" '
            f'stroke="{grid_c}" stroke-width="1" stroke-opacity="0.45" stroke-dasharray="3 3"/>'
        )
        parts.append(
            f'  <text x="{pad_l - 8}" y="{yy + 4:.1f}" text-anchor="end" fill="{t.ink_muted}" '
            f'font-family="{mono_ff}" font-size="11">'
            f'{_xml_escape(_fmt_num(tv, unit))}</text>'
        )

    step = max(1, math.ceil(len(labs) / 8))
    for i, lab in enumerate(labs):
        if i % step != 0 and i != len(labs) - 1:
            continue
        anchor = "middle"
        if i == 0 and len(labs) > 3:
            anchor = "start"
        elif i == len(labs) - 1 and len(labs) > 3:
            anchor = "end"
        parts.append(
            f'  <text x="{x_of(i):.1f}" y="{y_base + 20}" text-anchor="{anchor}" fill="{t.ink_secondary}" '
            f'font-family="{body_ff}" font-size="11.5" font-weight="500">{_xml_escape(lab)}</text>'
        )

    for si, s in enumerate(series):
        col = s.get("color") or pal[si % len(pal)]
        pts = [(x_of(i), y_of(v)) for i, v in enumerate(s["values"])]
        d = _smooth_cubic_path(pts) if smooth else " ".join(
            f"{'M' if i == 0 else 'L'} {px:.1f} {py:.1f}" for i, (px, py) in enumerate(pts)
        )
        if area and len(pts) >= 2:
            area_d = f"{d} L {pts[-1][0]:.1f} {y_base:.1f} L {pts[0][0]:.1f} {y_base:.1f} Z"
            parts.append(f'  <path d="{area_d}" fill="url(#{uid}_a{si})"/>')
        parts.append(
            f'  <path d="{d}" fill="none" stroke="{col}" stroke-width="2.6" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
        )
        if show_points:
            halo = t.surface_bg if not transparent else "#FFFFFF"
            for px, py in pts:
                parts.append(f'  <circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{col}" stroke="{halo}" stroke-width="1.8"/>')
        # End-point readout for compact visual clarity
        last_val = s["values"][-1]
        lx_v, ly_v = pts[-1]
        parts.append(
            f'  <text x="{lx_v:.1f}" y="{ly_v - 10:.1f}" text-anchor="end" fill="{col}" '
            f'font-family="{mono_ff}" font-size="11" font-weight="700">'
            f'{_xml_escape(_fmt_num(last_val, unit))}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def donut_chart(
    segments: Sequence[dict[str, Any] | tuple[str, float | int]],
    *,
    title: str = "",
    subtitle: str = "",
    center_value: str | None = None,
    center_label: str = "Total",
    inner_ratio: float = 0.60,
    theme: str | ThemeTokens = "apple-minimal",
    width: int = 520,
    height: int = 320,
    unit: str = "",
    transparent: bool = False,
) -> str:
    """Render an annular donut chart with center KPI readout and right-hand legend."""
    t = _resolve_theme(theme)
    pal = _palette(t)
    parts, top_y = _svg_open("donut", width, height, t, title=title, subtitle=subtitle, transparent=transparent)

    norm: list[dict[str, Any]] = []
    for idx, seg in enumerate(segments):
        if isinstance(seg, dict):
            norm.append({
                "label": str(seg.get("label", f"Item {idx + 1}")),
                "value": max(0.0, float(seg.get("value", 0.0))),
                "color": seg.get("color") or pal[idx % len(pal)],
            })
        else:
            norm.append({
                "label": str(seg[0]),
                "value": max(0.0, float(seg[1])),
                "color": pal[idx % len(pal)],
            })
    if not norm:
        norm = [{"label": "Empty", "value": 1.0, "color": pal[0]}]

    total = sum(s["value"] for s in norm)
    avail_h = max(120, height - top_y - 20)
    ring_area_w = width * 0.48
    outer_r = max(44.0, min(avail_h * 0.44, ring_area_w * 0.42))
    inner_r = outer_r * max(0.35, min(0.80, inner_ratio))
    cx = 28.0 + outer_r + max(0.0, (ring_area_w - outer_r * 2 - 28.0) * 0.35)
    cy = top_y + avail_h / 2.0

    def pt(radius: float, deg: float) -> tuple[float, float]:
        rad = math.radians(deg)
        return cx + radius * math.cos(rad), cy + radius * math.sin(rad)

    if total <= 0:
        parts.append(
            f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{(outer_r + inner_r)/2:.1f}" '
            f'fill="none" stroke="{_track_fill(t)}" stroke-width="{outer_r - inner_r:.1f}"/>'
        )
    else:
        positive_items = [s for s in norm if s["value"] > 0]
        gap_deg = 1.4 if len(positive_items) > 1 else 0.0
        angle = -90.0
        for seg in norm:
            frac = seg["value"] / total
            span = frac * 360.0
            if span <= 0.1:
                continue
            if span >= 359.8:
                # Full circle donut via two 180 arcs
                mid_r = (outer_r + inner_r) / 2.0
                parts.append(
                    f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{mid_r:.1f}" fill="none" '
                    f'stroke="{seg["color"]}" stroke-width="{outer_r - inner_r:.1f}"/>'
                )
                break
            a0 = angle + gap_deg * 0.5
            a1 = angle + span - gap_deg * 0.5
            if a1 <= a0:
                a1 = angle + span
            ox0, oy0 = pt(outer_r, a0)
            ox1, oy1 = pt(outer_r, a1)
            ix1, iy1 = pt(inner_r, a1)
            ix0, iy0 = pt(inner_r, a0)
            large = 1 if (a1 - a0) > 180.0 else 0
            d = (
                f"M {ox0:.2f} {oy0:.2f} "
                f"A {outer_r:.2f} {outer_r:.2f} 0 {large} 1 {ox1:.2f} {oy1:.2f} "
                f"L {ix1:.2f} {iy1:.2f} "
                f"A {inner_r:.2f} {inner_r:.2f} 0 {large} 0 {ix0:.2f} {iy0:.2f} Z"
            )
            parts.append(f'  <path d="{d}" fill="{seg["color"]}"/>')
            angle += span

    mono_ff = _svg_font_family(t.font_mono_num or t.font_body)
    body_ff = _svg_font_family(t.font_body)
    disp_val = center_value if center_value is not None else _fmt_num(total, unit)
    val_sz = 20 if len(disp_val) <= 7 else 16
    parts.append(
        f'  <text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" fill="{t.ink_primary}" '
        f'font-family="{mono_ff}" font-size="{val_sz}" font-weight="700">'
        f'{_xml_escape(disp_val)}</text>'
    )
    if center_label:
        parts.append(
            f'  <text x="{cx:.1f}" y="{cy + 22:.1f}" text-anchor="middle" fill="{t.ink_muted}" '
            f'font-family="{body_ff}" font-size="11" font-weight="500">{_xml_escape(center_label)}</text>'
        )

    # Right legend column
    leg_x = max(cx + outer_r + 32.0, width * 0.50)
    row_h = min(30.0, max(20.0, avail_h / max(len(norm), 1)))
    leg_top = cy - (len(norm) * row_h) / 2.0 + row_h * 0.65
    val_x = width - 24
    for i, seg in enumerate(norm):
        ry = leg_top + i * row_h
        pct = (seg["value"] / total * 100.0) if total > 0 else 0.0
        parts.append(f'  <circle cx="{leg_x + 5:.1f}" cy="{ry - 4:.1f}" r="5" fill="{seg["color"]}"/>')
        parts.append(
            f'  <text x="{leg_x + 17:.1f}" y="{ry:.1f}" fill="{t.ink_secondary}" '
            f'font-family="{body_ff}" font-size="12" font-weight="500">{_xml_escape(seg["label"])}</text>'
        )
        parts.append(
            f'  <text x="{val_x:.1f}" y="{ry:.1f}" text-anchor="end" fill="{t.ink_primary}" '
            f'font-family="{mono_ff}" font-size="11.5" font-weight="600">'
            f'{_xml_escape(_fmt_num(seg["value"], unit))} ({pct:.1f}%)</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def gauge_chart(
    value: float,
    *,
    min_val: float = 0.0,
    max_val: float = 100.0,
    title: str = "",
    subtitle: str = "",
    label: str = "",
    unit: str = "%",
    thresholds: tuple[float, float] | None = None,
    theme: str | ThemeTokens = "apple-minimal",
    width: int = 360,
    height: int = 240,
    transparent: bool = False,
) -> str:
    """Render a 220-degree KPI radial gauge with semantic color feedback."""
    t = _resolve_theme(theme)
    uid = _uid("gauge", (value, min_val, max_val, title, t.name))
    parts, top_y = _svg_open("gauge", width, height, t, title=title, subtitle=subtitle, transparent=transparent)

    span = max(max_val - min_val, 1e-6)
    ratio = max(0.0, min(1.0, (float(value) - min_val) / span))
    if thresholds:
        low_t, high_t = thresholds
        if value >= high_t:
            arc_color = t.semantic_positive
        elif value >= low_t:
            arc_color = t.semantic_warning
        else:
            arc_color = t.semantic_danger
    else:
        arc_color = t.brand_primary

    arc_hi = _blend_hex(arc_color, "#FFFFFF", 0.22 if not _is_dark(t) else 0.28)
    parts.append(
        "  <defs>\n"
        f'    <linearGradient id="{uid}_arc" x1="0%" y1="0%" x2="100%" y2="0%">\n'
        f'      <stop offset="0%" stop-color="{arc_hi}"/>\n'
        f'      <stop offset="100%" stop-color="{arc_color}"/>\n'
        "    </linearGradient>\n"
        "  </defs>"
    )

    avail_h = max(100.0, height - top_y - 16.0)
    r = min(width * 0.34, avail_h * 0.56)
    stroke_w = max(12.0, min(20.0, r * 0.20))
    cx = width / 2.0
    cy = top_y + avail_h * 0.58

    start_deg = 160.0
    sweep_deg = 220.0
    end_deg = start_deg + sweep_deg
    val_deg = start_deg + sweep_deg * ratio

    def arc_path(a0: float, a1: float) -> str:
        r0, r1 = math.radians(a0), math.radians(a1)
        x0, y0 = cx + r * math.cos(r0), cy + r * math.sin(r0)
        x1, y1 = cx + r * math.cos(r1), cy + r * math.sin(r1)
        large = 1 if abs(a1 - a0) > 180.0 else 0
        return f"M {x0:.2f} {y0:.2f} A {r:.2f} {r:.2f} 0 {large} 1 {x1:.2f} {y1:.2f}"

    parts.append(
        f'  <path d="{arc_path(start_deg, end_deg)}" fill="none" stroke="{_track_fill(t)}" '
        f'stroke-width="{stroke_w:.1f}" stroke-linecap="round"/>'
    )
    if ratio > 0.005:
        parts.append(
            f'  <path d="{arc_path(start_deg, val_deg)}" fill="none" stroke="url(#{uid}_arc)" '
            f'stroke-width="{stroke_w:.1f}" stroke-linecap="round"/>'
        )
    # Tip indicator dot
    tip_r = math.radians(val_deg)
    tx, ty = cx + r * math.cos(tip_r), cy + r * math.sin(tip_r)
    parts.append(
        f'  <circle cx="{tx:.1f}" cy="{ty:.1f}" r="{stroke_w * 0.34:.1f}" '
        f'fill="{t.surface_bg}" stroke="{arc_color}" stroke-width="2.5"/>'
    )

    mono_ff = _svg_font_family(t.font_mono_num or t.font_body)
    body_ff = _svg_font_family(t.font_body)
    val_str = _fmt_num(float(value), unit)
    parts.append(
        f'  <text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" fill="{t.ink_primary}" '
        f'font-family="{mono_ff}" font-size="28" font-weight="700">'
        f'{_xml_escape(val_str)}</text>'
    )
    if label:
        parts.append(
            f'  <text x="{cx:.1f}" y="{cy + 26:.1f}" text-anchor="middle" fill="{t.ink_muted}" '
            f'font-family="{body_ff}" font-size="12" font-weight="500">{_xml_escape(label)}</text>'
        )

    # Min / max captions cleanly below arc endpoints
    sx, sy = cx + r * math.cos(math.radians(start_deg)), cy + r * math.sin(math.radians(start_deg))
    ex, ey = cx + r * math.cos(math.radians(end_deg)), cy + r * math.sin(math.radians(end_deg))
    parts.append(
        f'  <text x="{sx:.1f}" y="{sy + 20:.1f}" text-anchor="middle" fill="{t.ink_muted}" '
        f'font-family="{mono_ff}" font-size="10.5">{_xml_escape(_fmt_num(min_val, unit))}</text>'
    )
    parts.append(
        f'  <text x="{ex:.1f}" y="{ey + 20:.1f}" text-anchor="middle" fill="{t.ink_muted}" '
        f'font-family="{mono_ff}" font-size="10.5">{_xml_escape(_fmt_num(max_val, unit))}</text>'
    )

    parts.append("</svg>")
    return "\n".join(parts)


def radar_chart(
    axes: Sequence[str],
    series_input: Sequence[float | int] | Sequence[dict[str, Any]],
    *,
    title: str = "",
    subtitle: str = "",
    max_val: float = 100.0,
    levels: int = 4,
    theme: str | ThemeTokens = "apple-minimal",
    width: int = 480,
    height: int = 380,
    transparent: bool = False,
) -> str:
    """Render a multi-axis capability radar chart with concentric rings and polygon fills."""
    t = _resolve_theme(theme)
    ax_labels = [str(a) for a in axes]
    if len(ax_labels) < 3:
        ax_labels = (ax_labels + ["Axis A", "Axis B", "Axis C"])[:3]
    series = _normalize_series(series_input, len(ax_labels))
    pal = _palette(t)
    parts, top_y = _svg_open("radar", width, height, t, title=title, subtitle=subtitle, transparent=transparent)

    has_leg = any(s["name"] for s in series)
    leg_reserve = 30 if has_leg else 14
    avail_h = max(140.0, height - top_y - leg_reserve)
    r = min(width * 0.31, avail_h * 0.39)
    cx = width / 2.0
    cy = top_y + avail_h * 0.50
    n = len(ax_labels)
    grid_c = _grid_stroke(t)
    body_ff = _svg_font_family(t.font_body)
    mono_ff = _svg_font_family(t.font_mono_num or t.font_body)

    def angle_of(i: int) -> float:
        return -math.pi / 2.0 + (2.0 * math.pi * i) / n

    # Concentric grid polygons
    for lv in range(1, levels + 1):
        rr = r * (lv / levels)
        pts = " ".join(f"{cx + rr * math.cos(angle_of(i)):.1f},{cy + rr * math.sin(angle_of(i)):.1f}" for i in range(n))
        parts.append(
            f'  <polygon points="{pts}" fill="none" stroke="{grid_c}" '
            f'stroke-width="{"1.2" if lv == levels else "0.9"}" stroke-opacity="0.55"/>'
        )
        # Small scale label along top vertical spoke (skip outer ring to avoid colliding with top vertex dot)
        if lv < levels:
            lv_val = max_val * (lv / levels)
            parts.append(
                f'  <text x="{cx + 5:.1f}" y="{cy - rr + 11:.1f}" fill="{t.ink_muted}" '
                f'font-family="{mono_ff}" font-size="9.5">{_xml_escape(_fmt_num(lv_val))}</text>'
            )

    # Spokes + vertex labels
    for i, label in enumerate(ax_labels):
        ang = angle_of(i)
        ca, sa = math.cos(ang), math.sin(ang)
        parts.append(
            f'  <line x1="{cx:.1f}" y1="{cy:.1f}" x2="{cx + r * ca:.1f}" y2="{cy + r * sa:.1f}" '
            f'stroke="{grid_c}" stroke-width="0.9" stroke-opacity="0.5"/>'
        )
        lx = cx + (r + 16.0) * ca
        ly = cy + (r + 16.0) * sa + (4.0 if sa > 0.2 else (-2.0 if sa < -0.2 else 4.0))
        if ca > 0.25:
            anchor = "start"
        elif ca < -0.25:
            anchor = "end"
        else:
            anchor = "middle"
        parts.append(
            f'  <text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" fill="{t.ink_secondary}" '
            f'font-family="{body_ff}" font-size="11.5" font-weight="600">{_xml_escape(label)}</text>'
        )

    # Series polygons
    for si, s in enumerate(series):
        col = s.get("color") or pal[si % len(pal)]
        coords: list[tuple[float, float]] = []
        for i, val in enumerate(s["values"]):
            frac = max(0.0, min(1.0, float(val) / max(max_val, 1e-6)))
            ang = angle_of(i)
            coords.append((cx + r * frac * math.cos(ang), cy + r * frac * math.sin(ang)))
        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in coords)
        parts.append(
            f'  <polygon points="{pts_str}" fill="{col}" fill-opacity="0.20" '
            f'stroke="{col}" stroke-width="2.2" stroke-linejoin="round"/>'
        )
        for px, py in coords:
            parts.append(f'  <circle cx="{px:.1f}" cy="{py:.1f}" r="3.4" fill="{col}" stroke="{t.surface_bg}" stroke-width="1.5"/>')

    if has_leg:
        named = [(si, s) for si, s in enumerate(series) if s["name"]]
        total_w = sum(40 + len(s["name"]) * 9 for _, s in named)
        lx = max(24.0, (width - total_w) / 2.0)
        ly = height - 14.0
        for si, s in named:
            col = s.get("color") or pal[si % len(pal)]
            parts.append(f'  <rect x="{lx:.1f}" y="{ly - 9:.1f}" width="10" height="10" rx="3" fill="{col}"/>')
            parts.append(
                f'  <text x="{lx + 15:.1f}" y="{ly:.1f}" fill="{t.ink_secondary}" font-family="{body_ff}" '
                f'font-size="11.5" font-weight="500">{_xml_escape(s["name"])}</text>'
            )
            lx += 36 + len(s["name"]) * 9

    parts.append("</svg>")
    return "\n".join(parts)


def heatmap_chart(
    x_labels: Sequence[str],
    y_labels: Sequence[str],
    matrix: Sequence[Sequence[float | int]],
    *,
    title: str = "",
    subtitle: str = "",
    color_ramp: str = "brand",
    show_values: bool = True,
    theme: str | ThemeTokens = "apple-minimal",
    width: int = 640,
    height: int = 340,
    unit: str = "",
    transparent: bool = False,
) -> str:
    """Render a 2D matrix heatmap with perceptual tint scaling and WCAG cell text."""
    t = _resolve_theme(theme)
    xs = [str(x) for x in x_labels] or ["C1"]
    ys = [str(y) for y in y_labels] or ["R1"]
    grid: list[list[float]] = []
    for r_i in range(len(ys)):
        row = list(matrix[r_i]) if r_i < len(matrix) else []
        vals = [float(row[c_i]) if c_i < len(row) else 0.0 for c_i in range(len(xs))]
        grid.append(vals)

    flat = [v for row in grid for v in row]
    vmin = min(flat) if flat else 0.0
    vmax = max(flat) if flat else 1.0
    if vmax <= vmin:
        vmax = vmin + 1.0

    parts, top_y = _svg_open("heatmap", width, height, t, title=title, subtitle=subtitle, transparent=transparent)
    dark = _is_dark(t)
    low_c = t.surface_tinted if not dark else t.neutral_scale.get("3", "#1E293B")
    mid_c = t.semantic_warning if color_ramp == "semantic" else _blend_hex(low_c, t.brand_primary, 0.55)
    high_c = t.semantic_positive if color_ramp == "semantic" else t.brand_primary

    def cell_color(v: float) -> str:
        norm = max(0.0, min(1.0, (v - vmin) / (vmax - vmin)))
        if color_ramp == "semantic":
            if norm < 0.5:
                return _blend_hex(low_c, mid_c, norm * 2.0)
            return _blend_hex(mid_c, high_c, (norm - 0.5) * 2.0)
        return _blend_hex(low_c, high_c, norm)

    max_y_chars = max((len(y) for y in ys), default=3)
    pad_l = min(140, max(66, 20 + max_y_chars * 9))
    pad_r, pad_b = 24, 34
    col_header_y = top_y + 14
    grid_top = col_header_y + 12
    plot_w = max(80.0, width - pad_l - pad_r)
    plot_h = max(80.0, height - grid_top - pad_b)

    gap = 4.0
    cw = max(12.0, (plot_w - gap * (len(xs) - 1)) / len(xs))
    ch = max(14.0, (plot_h - gap * (len(ys) - 1)) / len(ys))
    body_ff = _svg_font_family(t.font_body)
    mono_ff = _svg_font_family(t.font_mono_num or t.font_body)

    for ci, xlab in enumerate(xs):
        cx = pad_l + ci * (cw + gap) + cw / 2.0
        parts.append(
            f'  <text x="{cx:.1f}" y="{col_header_y:.1f}" text-anchor="middle" fill="{t.ink_secondary}" '
            f'font-family="{body_ff}" font-size="11.5" font-weight="600">{_xml_escape(xlab)}</text>'
        )

    for ri, ylab in enumerate(ys):
        ry = grid_top + ri * (ch + gap)
        parts.append(
            f'  <text x="{pad_l - 10:.1f}" y="{ry + ch / 2 + 4:.1f}" text-anchor="end" fill="{t.ink_secondary}" '
            f'font-family="{body_ff}" font-size="11.5" font-weight="500">{_xml_escape(ylab)}</text>'
        )
        for ci in range(len(xs)):
            cx = pad_l + ci * (cw + gap)
            val = grid[ri][ci]
            fill = cell_color(val)
            ink = _pick_ink(fill, t)
            parts.append(
                f'  <rect x="{cx:.1f}" y="{ry:.1f}" width="{cw:.1f}" height="{ch:.1f}" '
                f'rx="5" fill="{fill}"/>'
            )
            if show_values and cw >= 26 and ch >= 18:
                parts.append(
                    f'  <text x="{cx + cw / 2:.1f}" y="{ry + ch / 2 + 4:.1f}" text-anchor="middle" '
                    f'fill="{ink}" font-family="{mono_ff}" '
                    f'font-size="11" font-weight="600">{_xml_escape(_fmt_num(val, unit))}</text>'
                )

    # Bottom-right legend scale bar
    leg_w = 120.0
    lx0 = width - pad_r - leg_w
    ly0 = height - 20.0
    steps_n = 5
    sw = leg_w / steps_n
    parts.append(
        f'  <text x="{lx0 - 8:.1f}" y="{ly0 + 9:.1f}" text-anchor="end" fill="{t.ink_muted}" '
        f'font-family="{mono_ff}" font-size="10">{_xml_escape(_fmt_num(vmin, unit))}</text>'
    )
    for k in range(steps_n):
        vv = vmin + (vmax - vmin) * (k / max(steps_n - 1, 1))
        parts.append(
            f'  <rect x="{lx0 + k * sw:.1f}" y="{ly0:.1f}" width="{sw - 1:.1f}" height="10" rx="2" '
            f'fill="{cell_color(vv)}"/>'
        )
    parts.append(
        f'  <text x="{lx0 + leg_w + 6:.1f}" y="{ly0 + 9:.1f}" text-anchor="start" fill="{t.ink_muted}" '
        f'font-family="{mono_ff}" font-size="10">{_xml_escape(_fmt_num(vmax, unit))}</text>'
    )

    parts.append("</svg>")
    return "\n".join(parts)


def funnel_chart(
    stages: Sequence[dict[str, Any] | tuple[str, float | int]],
    *,
    title: str = "",
    subtitle: str = "",
    show_conversion: bool = True,
    theme: str | ThemeTokens = "apple-minimal",
    width: int = 580,
    height: int = 340,
    unit: str = "",
    transparent: bool = False,
) -> str:
    """Render a symmetric conversion funnel chart with stage widths and conversion readouts."""
    t = _resolve_theme(theme)
    pal = _palette(t)
    parts, top_y = _svg_open("funnel", width, height, t, title=title, subtitle=subtitle, transparent=transparent)

    norm: list[dict[str, Any]] = []
    for idx, st in enumerate(stages):
        if isinstance(st, dict):
            norm.append({
                "label": str(st.get("label", f"Stage {idx + 1}")),
                "value": max(0.0, float(st.get("value", 0.0))),
                "color": st.get("color") or pal[idx % len(pal)],
            })
        else:
            norm.append({
                "label": str(st[0]),
                "value": max(0.0, float(st[1])),
                "color": pal[idx % len(pal)],
            })
    if not norm:
        norm = [{"label": "Stage 1", "value": 100.0, "color": pal[0]}]

    top_val = max(norm[0]["value"], max((s["value"] for s in norm), default=1.0), 1e-6)
    pad_l = 128.0
    pad_r = 124.0 if show_conversion else 28.0
    pad_b = 20.0
    plot_w = max(120.0, width - pad_l - pad_r)
    plot_h = max(90.0, height - top_y - pad_b)
    cx = pad_l + plot_w / 2.0

    n = len(norm)
    gap = 6.0
    row_h = max(20.0, (plot_h - gap * (n - 1)) / n)
    body_ff = _svg_font_family(t.font_body)
    mono_ff = _svg_font_family(t.font_mono_num or t.font_body)

    widths = [max(plot_w * 0.24, plot_w * (s["value"] / top_val)) for s in norm]

    for i, s in enumerate(norm):
        w_top = widths[i]
        w_bot = widths[i + 1] if i + 1 < n else max(plot_w * 0.18, w_top * 0.78)
        y0 = top_y + i * (row_h + gap)
        y1 = y0 + row_h
        x0_l, x0_r = cx - w_top / 2.0, cx + w_top / 2.0
        x1_l, x1_r = cx - w_bot / 2.0, cx + w_bot / 2.0
        fill = s["color"]
        ink = _pick_ink(fill, t)
        pts = f"{x0_l:.1f},{y0:.1f} {x0_r:.1f},{y0:.1f} {x1_r:.1f},{y1:.1f} {x1_l:.1f},{y1:.1f}"
        parts.append(f'  <polygon points="{pts}" fill="{fill}" stroke="{t.surface_bg}" stroke-width="1"/>')
        mid_y = (y0 + y1) / 2.0 + 4.0
        parts.append(
            f'  <text x="{pad_l - 12:.1f}" y="{mid_y:.1f}" text-anchor="end" fill="{t.ink_secondary}" '
            f'font-family="{body_ff}" font-size="12" font-weight="600">{_xml_escape(s["label"])}</text>'
        )
        parts.append(
            f'  <text x="{cx:.1f}" y="{mid_y:.1f}" text-anchor="middle" fill="{ink}" '
            f'font-family="{mono_ff}" font-size="12" font-weight="700">'
            f'{_xml_escape(_fmt_num(s["value"], unit))}</text>'
        )
        if show_conversion:
            overall = (s["value"] / top_val) * 100.0
            conv_txt = f"{overall:.1f}%"
            if i > 0 and norm[i - 1]["value"] > 0:
                step_pct = (s["value"] / norm[i - 1]["value"]) * 100.0
                conv_txt = f"↓ {step_pct:.1f}% ({overall:.0f}%)"
            parts.append(
                f'  <text x="{width - pad_r + 12:.1f}" y="{mid_y:.1f}" text-anchor="start" fill="{t.ink_muted}" '
                f'font-family="{mono_ff}" font-size="11" font-weight="600">'
                f'{_xml_escape(conv_txt)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def render_chart(
    kind: str,
    spec: dict[str, Any],
    *,
    theme: str | ThemeTokens = "apple-minimal",
) -> str:
    """Dispatch a chart JSON specification dict to one of the 7 offline chart primitives."""
    k = kind.strip().lower()
    t = spec.get("theme", theme)
    common = {
        k_arg: spec[k_arg]
        for k_arg in ("title", "subtitle", "width", "height", "unit", "transparent")
        if k_arg in spec
    }
    if k == "bar":
        return bar_chart(
            spec.get("categories", spec.get("labels", [])),
            spec.get("series", spec.get("values", [])),
            horizontal=bool(spec.get("horizontal", False)),
            show_values=bool(spec.get("show_values", True)),
            highlight_index=spec.get("highlight_index"),
            theme=t,
            **common,
        )
    if k == "line":
        return line_chart(
            spec.get("labels", spec.get("categories", [])),
            spec.get("series", spec.get("values", [])),
            area=bool(spec.get("area", True)),
            smooth=bool(spec.get("smooth", True)),
            show_points=bool(spec.get("show_points", True)),
            theme=t,
            **common,
        )
    if k == "donut":
        return donut_chart(
            spec.get("segments", spec.get("items", [])),
            center_value=spec.get("center_value"),
            center_label=str(spec.get("center_label", "Total")),
            inner_ratio=float(spec.get("inner_ratio", 0.60)),
            theme=t,
            **common,
        )
    if k == "gauge":
        common.pop("width", None)
        common.pop("height", None)
        return gauge_chart(
            float(spec.get("value", 0.0)),
            min_val=float(spec.get("min_val", 0.0)),
            max_val=float(spec.get("max_val", 100.0)),
            label=str(spec.get("label", "")),
            thresholds=tuple(spec["thresholds"]) if spec.get("thresholds") else None,
            theme=t,
            width=int(spec.get("width", 360)),
            height=int(spec.get("height", 240)),
            title=str(spec.get("title", "")),
            subtitle=str(spec.get("subtitle", "")),
            unit=str(spec.get("unit", "%")),
            transparent=bool(spec.get("transparent", False)),
        )
    if k == "radar":
        kw = {key: common[key] for key in ("title", "subtitle", "width", "height", "transparent") if key in common}
        return radar_chart(
            spec.get("axes", []),
            spec.get("series", spec.get("values", [])),
            max_val=float(spec.get("max_val", 100.0)),
            levels=int(spec.get("levels", 4)),
            theme=t,
            **kw,
        )
    if k == "heatmap":
        return heatmap_chart(
            spec.get("x_labels", []),
            spec.get("y_labels", []),
            spec.get("matrix", []),
            color_ramp=str(spec.get("color_ramp", "brand")),
            show_values=bool(spec.get("show_values", True)),
            theme=t,
            **common,
        )
    if k == "funnel":
        return funnel_chart(
            spec.get("stages", spec.get("items", [])),
            show_conversion=bool(spec.get("show_conversion", True)),
            theme=t,
            **common,
        )
    raise ValueError(f"Unknown chart kind '{kind}'. Expected one of: {', '.join(CHART_KINDS)}")
