"""Vector arrow geometry and SVG renderers for IconCraft v3.0.

Includes a pure-Python MIT-licensed port of ``perfect-arrows`` (v0.3.7,
copyright Steve Ruiz) extended with orthogonal rounded-elbow routing,
tapered ``perfect-freehand`` strokes, multi-style arrowheads/tails, and
SVG gradient connectors.

All generated SVG fragments follow IconCraft's strict offline SVG allowlist
(no ``<style>``, no inline ``style=``, no external ``url(...)``).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

from .freehand import get_stroke, svg_path_from_stroke

ARROW_LINE_STYLES: tuple[str, ...] = (
    "curved",
    "straight",
    "orthogonal",
    "dashed",
    "tapered",
    "gradient",
)

ARROW_HEAD_STYLES: tuple[str, ...] = (
    "triangle",
    "stealth",
    "open",
    "circle",
    "diamond",
    "bar",
    "none",
)

ARROW_TAIL_STYLES: tuple[str, ...] = (
    "none",
    "circle",
    "bar",
    "diamond",
)


@dataclass(frozen=True)
class ArrowGeometry:
    """Resolved geometric coordinates and tangent angles of an arrow."""

    sx: float
    sy: float
    cx: float
    cy: float
    ex: float
    ey: float
    ae: float
    as_: float
    mx: float
    my: float
    path_d: str
    line_kind: str = "curved"

    @property
    def ae_deg(self) -> float:
        return math.degrees(self.ae)

    @property
    def as_deg(self) -> float:
        return math.degrees(self.as_)

    def to_dict(self) -> dict[str, float | str]:
        return {
            "sx": round(self.sx, 3),
            "sy": round(self.sy, 3),
            "cx": round(self.cx, 3),
            "cy": round(self.cy, 3),
            "ex": round(self.ex, 3),
            "ey": round(self.ey, 3),
            "ae": round(self.ae, 6),
            "as": round(self.as_, 6),
            "ae_deg": round(self.ae_deg, 3),
            "as_deg": round(self.as_deg, 3),
            "mx": round(self.mx, 3),
            "my": round(self.my, 3),
            "path_d": self.path_d,
            "line_kind": self.line_kind,
        }


# ---------------------------------------------------------------------------
# Pure geometry utilities (matching perfect-arrows@0.3.7 math)
# ---------------------------------------------------------------------------

def get_angle(x0: float, y0: float, x1: float, y1: float) -> float:
    return math.atan2(y1 - y0, x1 - x0)


def get_distance(x0: float, y0: float, x1: float, y1: float) -> float:
    return math.hypot(x1 - x0, y1 - y0)


def project_point(x0: float, y0: float, angle: float, distance: float) -> tuple[float, float]:
    return (x0 + math.cos(angle) * distance, y0 + math.sin(angle) * distance)


def rotate_point(x: float, y: float, cx: float, cy: float, angle: float) -> tuple[float, float]:
    s = math.sin(angle)
    c = math.cos(angle)
    px = x - cx
    py = y - cy
    return (px * c - py * s + cx, px * s + py * c + cy)


def modulate(
    value: float,
    range_a: tuple[float, float],
    range_b: tuple[float, float],
    clamp: bool = False,
) -> float:
    from_low, from_high = range_a
    to_low, to_high = range_b
    if from_high == from_low:
        return to_low
    result = to_low + ((value - from_low) / (from_high - from_low)) * (to_high - to_low)
    if clamp:
        if to_low < to_high:
            if result < to_low:
                return to_low
            if result > to_high:
                return to_high
        else:
            if result > to_low:
                return to_low
            if result < to_high:
                return to_high
    return result


def get_angliness(x0: float, y0: float, x1: float, y1: float) -> float:
    dy = y1 - y0
    if abs(dy) < 1e-9:
        return float("inf")
    return abs((x1 - x0) / dy)


def get_sector(angle: float, sectors: int = 8) -> int:
    # Match JavaScript Math.floor(s * (0.5 + ((angle / (PI * 2)) % s))) parity
    return math.floor(sectors * (0.5 + math.fmod(angle / math.tau, sectors)))


def get_point_on_curve(
    sx: float,
    sy: float,
    cx: float,
    cy: float,
    ex: float,
    ey: float,
    t: float = 0.5,
) -> tuple[float, float]:
    u = 1.0 - t
    x = (u * u) * sx + 2.0 * u * t * cx + (t * t) * ex
    y = (u * u) * sy + 2.0 * u * t * cy + (t * t) * ey
    return (x, y)


def _is_cardinal_or_diagonal(x0: float, y0: float, x1: float, y1: float) -> bool:
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    return dx < 1e-6 or dy < 1e-6 or math.isclose(dx, dy, abs_tol=1e-6)


def _ray_box_intersection(
    cx: float,
    cy: float,
    tx: float,
    ty: float,
    bx: float,
    by: float,
    bw: float,
    bh: float,
    pad: float = 0.0,
) -> tuple[float, float]:
    """Intersect ray from center (cx, cy) toward (tx, ty) with padded box."""
    dx = tx - cx
    dy = ty - cy
    hw = max(0.0, bw * 0.5 + pad)
    hh = max(0.0, bh * 0.5 + pad)
    if hw == 0.0 and hh == 0.0:
        return (cx, cy)
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return (cx + hw, cy)
    tx_hit = hw / abs(dx) if abs(dx) > 1e-9 else float("inf")
    ty_hit = hh / abs(dy) if abs(dy) > 1e-9 else float("inf")
    t = min(tx_hit, ty_hit)
    return (cx + dx * t, cy + dy * t)


# ---------------------------------------------------------------------------
# Arrow layout calculators
# ---------------------------------------------------------------------------

def get_straight_arrow(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    pad_start: float = 0.0,
    pad_end: float = 0.0,
) -> ArrowGeometry:
    """Compute a straight arrow with start/end padding."""
    dist = get_distance(x0, y0, x1, y1)
    if dist < 1e-6:
        return ArrowGeometry(
            sx=x0, sy=y0, cx=x0, cy=y0, ex=x1, ey=y1,
            ae=0.0, as_=math.pi, mx=x0, my=y0,
            path_d=f"M {x0:.2f} {y0:.2f} L {x1:.2f} {y1:.2f}",
            line_kind="straight",
        )
    angle = get_angle(x0, y0, x1, y1)
    total_pad = max(0.0, pad_start) + max(0.0, pad_end)
    scale = (dist * 0.9 / total_pad) if total_pad > dist * 0.9 and total_pad > 0 else 1.0
    sx, sy = project_point(x0, y0, angle, max(0.0, pad_start) * scale)
    ex, ey = project_point(x1, y1, angle + math.pi, max(0.0, pad_end) * scale)
    mx, my = (sx + ex) * 0.5, (sy + ey) * 0.5
    return ArrowGeometry(
        sx=sx, sy=sy, cx=mx, cy=my, ex=ex, ey=ey,
        ae=angle, as_=angle + math.pi, mx=mx, my=my,
        path_d=f"M {sx:.2f} {sy:.2f} L {ex:.2f} {ey:.2f}",
        line_kind="straight",
    )


def get_arrow(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    bow: float = 0.0,
    stretch: float = 0.5,
    stretch_min: float = 0.0,
    stretch_max: float = 420.0,
    pad_start: float = 0.0,
    pad_end: float = 0.0,
    flip: bool = False,
    straights: bool = True,
    _rot_override: int | None = None,
) -> ArrowGeometry:
    """Compute quadratic Bezier arrow geometry (perfect-arrows algorithm)."""
    dist = get_distance(x0, y0, x1, y1)
    if dist < 1e-6:
        return ArrowGeometry(
            sx=x0, sy=y0, cx=x0, cy=y0, ex=x1, ey=y1,
            ae=0.0, as_=math.pi, mx=x0, my=y0,
            path_d=f"M {x0:.2f} {y0:.2f} L {x1:.2f} {y1:.2f}",
            line_kind="straight",
        )

    angle = get_angle(x0, y0, x1, y1)
    if _rot_override is not None:
        rot = _rot_override
    else:
        rot = (1 if get_sector(angle) % 2 == 0 else -1) * (-1 if flip else 1)

    is_straight = straights and _is_cardinal_or_diagonal(x0, y0, x1, y1)
    if is_straight and bow == 0.0:
        return get_straight_arrow(x0, y0, x1, y1, pad_start=pad_start, pad_end=pad_end)

    cardinal_factor = 0.0 if is_straight else 1.0
    arc = (bow + modulate(dist, (stretch_min, stretch_max), (1.0, 0.0), clamp=True) * stretch * cardinal_factor)
    if abs(arc) < 1e-6:
        return get_straight_arrow(x0, y0, x1, y1, pad_start=pad_start, pad_end=pad_end)

    # Perpendicular offset from chord midpoint scaled smoothly by distance
    raw_mx = (x0 + x1) * 0.5
    raw_my = (y0 + y1) * 0.5
    perp_dist = min(dist * 0.48, dist * arc * 0.45)
    cx, cy = project_point(raw_mx, raw_my, angle + rot * (math.pi * 0.5), perp_dist)

    total_pad = max(0.0, pad_start) + max(0.0, pad_end)
    scale = (dist * 0.9 / total_pad) if total_pad > dist * 0.9 and total_pad > 0 else 1.0
    start_dir = get_angle(x0, y0, cx, cy)
    end_in_dir = get_angle(cx, cy, x1, y1)

    sx, sy = project_point(x0, y0, start_dir, max(0.0, pad_start) * scale)
    ex, ey = project_point(x1, y1, end_in_dir + math.pi, max(0.0, pad_end) * scale)

    ae = get_angle(cx, cy, ex, ey)
    as_ = get_angle(cx, cy, sx, sy)
    mx, my = get_point_on_curve(sx, sy, cx, cy, ex, ey, 0.5)
    path_d = f"M {sx:.2f} {sy:.2f} Q {cx:.2f} {cy:.2f} {ex:.2f} {ey:.2f}"
    return ArrowGeometry(
        sx=sx, sy=sy, cx=cx, cy=cy, ex=ex, ey=ey,
        ae=ae, as_=as_, mx=mx, my=my,
        path_d=path_d, line_kind="curved",
    )


def get_box_to_box_arrow(
    x0: float,
    y0: float,
    w0: float,
    h0: float,
    x1: float,
    y1: float,
    w1: float,
    h1: float,
    *,
    bow: float = 0.0,
    stretch: float = 0.5,
    stretch_min: float = 0.0,
    stretch_max: float = 420.0,
    pad_start: float = 0.0,
    pad_end: float = 0.0,
    flip: bool = False,
    straights: bool = True,
) -> ArrowGeometry:
    """Connect two bounding boxes along their perimeter edges."""
    cx0, cy0 = x0 + w0 * 0.5, y0 + h0 * 0.5
    cx1, cy1 = x1 + w1 * 0.5, y1 + h1 * 0.5

    center_angle = get_angle(cx0, cy0, cx1, cy1)
    rot = (1 if get_sector(center_angle) % 2 == 0 else -1) * (-1 if flip else 1)

    initial = get_arrow(
        cx0, cy0, cx1, cy1,
        bow=bow, stretch=stretch, stretch_min=stretch_min, stretch_max=stretch_max,
        pad_start=0.0, pad_end=0.0, flip=flip, straights=straights,
        _rot_override=rot,
    )

    sx, sy = _ray_box_intersection(cx0, cy0, initial.cx, initial.cy, x0, y0, w0, h0, pad=max(0.0, pad_start))
    ex, ey = _ray_box_intersection(cx1, cy1, initial.cx, initial.cy, x1, y1, w1, h1, pad=max(0.0, pad_end))

    return get_arrow(
        sx, sy, ex, ey,
        bow=bow, stretch=stretch, stretch_min=stretch_min, stretch_max=stretch_max,
        pad_start=0.0, pad_end=0.0, flip=flip, straights=straights,
        _rot_override=rot,
    )


def _parse_grid_break(grid_break: str | float, span: float) -> float:
    if isinstance(grid_break, (int, float)):
        return float(grid_break)
    s = str(grid_break).strip()
    if s.endswith("%"):
        try:
            pct = float(s[:-1]) / 100.0
            return span * pct
        except ValueError:
            return span * 0.5
    if s.endswith("px"):
        s = s[:-2].strip()
    try:
        return float(s)
    except ValueError:
        return span * 0.5


def get_orthogonal_arrow(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    grid_break: str | float = "50%",
    radius: float = 10.0,
    pad_start: float = 0.0,
    pad_end: float = 0.0,
    orientation: str = "auto",
) -> ArrowGeometry:
    """Compute a 90-degree elbow connector with rounded corners."""
    dx = x1 - x0
    dy = y1 - y0
    if math.hypot(dx, dy) < 1e-6:
        return get_straight_arrow(x0, y0, x1, y1)

    if abs(dx) < 1e-3 or abs(dy) < 1e-3:
        geom = get_straight_arrow(x0, y0, x1, y1, pad_start=pad_start, pad_end=pad_end)
        return ArrowGeometry(
            sx=geom.sx, sy=geom.sy, cx=geom.cx, cy=geom.cy,
            ex=geom.ex, ey=geom.ey, ae=geom.ae, as_=geom.as_,
            mx=geom.mx, my=geom.my, path_d=geom.path_d, line_kind="orthogonal",
        )

    orient = orientation.lower()
    if orient not in ("horizontal", "vertical"):
        orient = "horizontal" if abs(dx) >= abs(dy) else "vertical"

    if orient == "horizontal":
        sx = x0 + (pad_start if dx > 0 else -pad_start)
        sy = y0
        ex = x1 - (pad_end if dx > 0 else -pad_end)
        ey = y1
        if (ex - sx) * dx <= 4.0:
            sx, ex = x0, x1
        mid_x = sx + _parse_grid_break(grid_break, ex - sx)
        pts = [(sx, sy), (mid_x, sy), (mid_x, ey), (ex, ey)]
        as_ = math.pi if dx > 0 else 0.0
        ae = 0.0 if dx > 0 else math.pi
        mx, my = mid_x, (sy + ey) * 0.5
    else:
        sx = x0
        sy = y0 + (pad_start if dy > 0 else -pad_start)
        ex = x1
        ey = y1 - (pad_end if dy > 0 else -pad_end)
        if (ey - sy) * dy <= 4.0:
            sy, ey = y0, y1
        mid_y = sy + _parse_grid_break(grid_break, ey - sy)
        pts = [(sx, sy), (sx, mid_y), (ex, mid_y), (ex, ey)]
        as_ = -math.pi * 0.5 if dy > 0 else math.pi * 0.5
        ae = math.pi * 0.5 if dy > 0 else -math.pi * 0.5
        mx, my = (sx + ex) * 0.5, mid_y

    d_parts: list[str] = [f"M {pts[0][0]:.2f} {pts[0][1]:.2f}"]
    r_req = max(0.0, float(radius))
    for i in range(1, len(pts) - 1):
        px0, py0 = pts[i - 1]
        px1, py1 = pts[i]
        px2, py2 = pts[i + 1]
        len1 = math.hypot(px1 - px0, py1 - py0)
        len2 = math.hypot(px2 - px1, py2 - py1)
        r = min(r_req, len1 * 0.45, len2 * 0.45)
        if r < 1.0 or len1 < 1e-6 or len2 < 1e-6:
            d_parts.append(f"L {px1:.2f} {py1:.2f}")
            continue
        ax = px1 - (px1 - px0) / len1 * r
        ay = py1 - (py1 - py0) / len1 * r
        bx = px1 + (px2 - px1) / len2 * r
        by = py1 + (py2 - py1) / len2 * r
        d_parts.append(f"L {ax:.2f} {ay:.2f}")
        d_parts.append(f"Q {px1:.2f} {py1:.2f} {bx:.2f} {by:.2f}")
    d_parts.append(f"L {pts[-1][0]:.2f} {pts[-1][1]:.2f}")

    return ArrowGeometry(
        sx=sx, sy=sy, cx=mx, cy=my, ex=ex, ey=ey,
        ae=ae, as_=as_, mx=mx, my=my,
        path_d=" ".join(d_parts), line_kind="orthogonal",
    )


# ---------------------------------------------------------------------------
# Polyline sampling for tapered perfect-freehand strokes
# ---------------------------------------------------------------------------

def _sample_arrow_points(geom: ArrowGeometry, samples: int = 28) -> list[tuple[float, float]]:
    if geom.line_kind == "straight":
        return [
            (
                geom.sx + (geom.ex - geom.sx) * (i / samples),
                geom.sy + (geom.ey - geom.sy) * (i / samples),
            )
            for i in range(samples + 1)
        ]
    if geom.line_kind == "curved":
        return [
            get_point_on_curve(geom.sx, geom.sy, geom.cx, geom.cy, geom.ex, geom.ey, i / samples)
            for i in range(samples + 1)
        ]
    # Orthogonal: sample along corner waypoints
    pts: list[tuple[float, float]] = []
    if abs(geom.cx - geom.mx) < 1e-6 and abs(geom.sy - geom.ey) > 1e-6 and abs(geom.sx - geom.ex) > 1e-6:
        # Either horizontal-first or vertical-first
        if abs(geom.my - (geom.sy + geom.ey) * 0.5) < 1e-3:
            corners = [(geom.sx, geom.sy), (geom.cx, geom.sy), (geom.cx, geom.ey), (geom.ex, geom.ey)]
        else:
            corners = [(geom.sx, geom.sy), (geom.sx, geom.cy), (geom.ex, geom.cy), (geom.ex, geom.ey)]
    else:
        corners = [(geom.sx, geom.sy), (geom.ex, geom.ey)]
    per_seg = max(6, samples // max(1, len(corners) - 1))
    for i in range(len(corners) - 1):
        x0, y0 = corners[i]
        x1, y1 = corners[i + 1]
        for j in range(per_seg):
            t = j / per_seg
            pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    pts.append(corners[-1])
    return pts


# ---------------------------------------------------------------------------
# SVG Head / Tail / Connector Renderers (offline allowlist safe)
# ---------------------------------------------------------------------------

def render_arrowhead_svg(
    x: float,
    y: float,
    angle_rad: float,
    *,
    style: str = "triangle",
    size: float = 10.0,
    color: str = "currentColor",
    stroke_width: float = 1.8,
) -> str:
    """Render an arrowhead anchored at tip (x, y) pointing along angle_rad."""
    if style == "none" or size <= 0:
        return ""
    deg = math.degrees(angle_rad)
    s = float(size)
    tr = f"translate({x:.2f} {y:.2f}) rotate({deg:.2f})"

    if style == "triangle":
        pts = f"0,0 {-s:.2f},{-s * 0.48:.2f} {-s * 0.78:.2f},0 {-s:.2f},{s * 0.48:.2f}"
        return f'<polygon points="{pts}" fill="{color}" transform="{tr}"/>'
    if style == "stealth":
        pts = f"{s * 0.1:.2f},0 {-s * 1.1:.2f},{-s * 0.5:.2f} {-s * 0.65:.2f},0 {-s * 1.1:.2f},{s * 0.5:.2f}"
        return f'<polygon points="{pts}" fill="{color}" transform="{tr}"/>'
    if style == "open":
        d = f"M {-s * 0.95:.2f} {-s * 0.48:.2f} L 0 0 L {-s * 0.95:.2f} {s * 0.48:.2f}"
        return (
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{stroke_width:.2f}" '
            f'stroke-linecap="round" stroke-linejoin="round" transform="{tr}"/>'
        )
    if style == "circle":
        r = s * 0.36
        return f'<circle cx="{-r:.2f}" cy="0" r="{r:.2f}" fill="{color}" transform="{tr}"/>'
    if style == "diamond":
        pts = f"0,0 {-s * 0.55:.2f},{-s * 0.36:.2f} {-s * 1.1:.2f},0 {-s * 0.55:.2f},{s * 0.36:.2f}"
        return f'<polygon points="{pts}" fill="{color}" transform="{tr}"/>'
    if style == "bar":
        return (
            f'<line x1="0" y1="{-s * 0.52:.2f}" x2="0" y2="{s * 0.52:.2f}" '
            f'stroke="{color}" stroke-width="{max(2.0, stroke_width):.2f}" stroke-linecap="round" transform="{tr}"/>'
        )
    raise ValueError(f"Unknown arrowhead style {style!r}. Valid: {ARROW_HEAD_STYLES}")


def render_tail_svg(
    x: float,
    y: float,
    angle_rad: float,
    *,
    style: str = "none",
    size: float = 6.0,
    color: str = "currentColor",
    stroke_width: float = 1.8,
) -> str:
    """Render an optional tail marker anchored at (x, y)."""
    if style == "none" or size <= 0:
        return ""
    deg = math.degrees(angle_rad)
    s = float(size)
    tr = f"translate({x:.2f} {y:.2f}) rotate({deg:.2f})"
    if style == "circle":
        return f'<circle cx="0" cy="0" r="{s * 0.5:.2f}" fill="{color}" transform="{tr}"/>'
    if style == "bar":
        return (
            f'<line x1="0" y1="{-s * 0.75:.2f}" x2="0" y2="{s * 0.75:.2f}" '
            f'stroke="{color}" stroke-width="{max(2.0, stroke_width):.2f}" stroke-linecap="round" transform="{tr}"/>'
        )
    if style == "diamond":
        pts = f"{s * 0.65:.2f},0 0,{-s * 0.45:.2f} {-s * 0.65:.2f},0 0,{s * 0.45:.2f}"
        return f'<polygon points="{pts}" fill="{color}" transform="{tr}"/>'
    raise ValueError(f"Unknown arrow tail style {style!r}. Valid: {ARROW_TAIL_STYLES}")


def render_arrow_svg(
    geom: ArrowGeometry,
    *,
    line_style: str = "curved",
    head: str = "triangle",
    tail: str = "none",
    stroke: str = "currentColor",
    stroke_width: float = 2.0,
    head_size: float = 10.0,
    tail_size: float = 6.0,
    dasharray: str = "6 4",
    grad_id: str | None = None,
    grad_to: str | None = None,
    opacity: float = 1.0,
    label: str | None = None,
    label_bg: str | None = None,
    label_color: str = "currentColor",
    data_primitive: str = "arrow",
) -> str:
    """Render an ArrowGeometry as a provenance-tagged SVG <g> element."""
    if line_style not in ARROW_LINE_STYLES:
        raise ValueError(f"Unknown line_style {line_style!r}. Valid: {ARROW_LINE_STYLES}")

    parts: list[str] = [
        f'<g data-ic-primitive="{data_primitive}" data-ic-asset="{line_style}">'
    ]
    stroke_paint = stroke
    head_color = grad_to or stroke

    if line_style == "gradient":
        gid = grad_id or f"ic_arr_grad_{abs(hash((round(geom.sx), round(geom.sy), round(geom.ex), round(geom.ey)))) % 1000000}"
        end_c = grad_to or stroke
        parts.append(
            f'<defs><linearGradient id="{gid}" gradientUnits="userSpaceOnUse" '
            f'x1="{geom.sx:.2f}" y1="{geom.sy:.2f}" x2="{geom.ex:.2f}" y2="{geom.ey:.2f}">'
            f'<stop offset="0%" stop-color="{stroke}"/><stop offset="100%" stop-color="{end_c}"/>'
            f"</linearGradient></defs>"
        )
        stroke_paint = f"url(#{gid})"

    if line_style == "tapered":
        pts = _sample_arrow_points(geom, samples=28)
        outline = get_stroke(
            pts,
            size=max(3.5, stroke_width * 2.1),
            thinning=0.55,
            smoothing=0.5,
            streamline=0.55,
            simulate_pressure=True,
            start_cap=True,
            start_taper=max(4.0, stroke_width * 2.2),
            end_cap=True,
            end_taper=0.0,
            last=True,
        )
        taper_d = svg_path_from_stroke(outline, closed=True)
        op_attr = f' opacity="{opacity:.2f}"' if opacity < 1.0 else ""
        parts.append(f'<path d="{taper_d}" fill="{stroke}"{op_attr}/>')
    else:
        dash_attr = f' stroke-dasharray="{dasharray}"' if line_style == "dashed" else ""
        op_attr = f' opacity="{opacity:.2f}"' if opacity < 1.0 else ""
        parts.append(
            f'<path d="{geom.path_d}" fill="none" stroke="{stroke_paint}" '
            f'stroke-width="{stroke_width:.2f}" stroke-linecap="round" '
            f'stroke-linejoin="round"{dash_attr}{op_attr}/>'
        )

    tail_svg = render_tail_svg(
        geom.sx, geom.sy, geom.as_, style=tail, size=tail_size, color=stroke, stroke_width=stroke_width
    )
    if tail_svg:
        parts.append(tail_svg)

    head_svg = render_arrowhead_svg(
        geom.ex, geom.ey, geom.ae, style=head, size=head_size, color=head_color, stroke_width=stroke_width
    )
    if head_svg:
        parts.append(head_svg)

    if label:
        safe_label = (
            str(label)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )
        est_w = max(40.0, sum(13.0 if ord(ch) > 127 else 7.8 for ch in str(label)) + 18.0)
        if label_bg:
            parts.append(
                f'<rect x="{geom.mx - est_w * 0.5:.2f}" y="{geom.my - 11.0:.2f}" '
                f'width="{est_w:.2f}" height="22" rx="6" fill="{label_bg}"/>'
            )
        parts.append(
            f'<text x="{geom.mx:.2f}" y="{geom.my + 4.0:.2f}" text-anchor="middle" '
            f'font-size="12" font-weight="600" fill="{label_color}">{safe_label}</text>'
        )

    parts.append("</g>")
    return "".join(parts)


__all__ = [
    "ARROW_HEAD_STYLES",
    "ARROW_LINE_STYLES",
    "ARROW_TAIL_STYLES",
    "ArrowGeometry",
    "get_angle",
    "get_angliness",
    "get_arrow",
    "get_box_to_box_arrow",
    "get_distance",
    "get_orthogonal_arrow",
    "get_point_on_curve",
    "get_sector",
    "get_straight_arrow",
    "modulate",
    "project_point",
    "render_arrow_svg",
    "render_arrowhead_svg",
    "render_tail_svg",
    "rotate_point",
]
