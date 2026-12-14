"""Pressure-sensitive freehand brush strokes & editorial annotations.

Core stroke outline algorithm ported from `perfect-freehand` (v1.2.3, MIT License,
Copyright (c) 2021 Steve Ruiz). Zero external runtime dependencies.
"""
from dataclasses import dataclass
import math
import random
from typing import Callable, Iterable, Sequence

from ..catalog import validate_svg_v2

ANNOTATION_STYLES = (
    "freehand-underline",
    "freehand-double-underline",
    "freehand-wave",
    "freehand-circle",
    "freehand-highlighter",
    "freehand-bracket",
    "freehand-arrow",
)

_FIXED_PI = math.pi + 0.0001
_RATE_OF_PRESSURE_CHANGE = 0.275


@dataclass
class StrokePoint:
    point: tuple[float, float]
    pressure: float
    vector: tuple[float, float]
    distance: float
    running_length: float


def _neg(v: tuple[float, float]) -> tuple[float, float]:
    return (-v[0], -v[1])


def _add(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    return (a[0] + b[0], a[1] + b[1])


def _sub(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    return (a[0] - b[0], a[1] - b[1])


def _mul(v: tuple[float, float], n: float) -> tuple[float, float]:
    return (v[0] * n, v[1] * n)


def _div(v: tuple[float, float], n: float) -> tuple[float, float]:
    return (v[0] / n, v[1] / n) if n else (0.0, 0.0)


def _per(v: tuple[float, float]) -> tuple[float, float]:
    return (v[1], -v[0])


def _dpr(a: tuple[float, float], b: tuple[float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _dist2(a: tuple[float, float], b: tuple[float, float]) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _uni(v: tuple[float, float]) -> tuple[float, float]:
    return _div(v, math.hypot(v[0], v[1]))


def _lrp(a: tuple[float, float], b: tuple[float, float], t: float) -> tuple[float, float]:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _rot_around(a: tuple[float, float], c: tuple[float, float], r: float) -> tuple[float, float]:
    sn, cs = math.sin(r), math.cos(r)
    px, py = a[0] - c[0], a[1] - c[1]
    return (px * cs - py * sn + c[0], px * sn + py * cs + c[1])


def _get_stroke_radius(size: float, thinning: float, pressure: float, easing: Callable[[float], float]) -> float:
    return size * easing(0.5 - thinning * (0.5 - pressure))


def _simulate_pressure(prev_pressure: float, distance: float, size: float) -> float:
    sp = min(1.0, distance / max(1e-6, size))
    rp = min(1.0, 1.0 - sp)
    return min(1.0, prev_pressure + (rp - prev_pressure) * (sp * _RATE_OF_PRESSURE_CHANGE))


def _draw_dot(center: tuple[float, float], radius: float) -> list[tuple[float, float]]:
    offset = _mul(_uni(_per(_sub(center, (center[0] + 1.0, center[1] + 1.0)))), -radius)
    start = _add(center, offset)
    pts: list[tuple[float, float]] = []
    step = 1.0 / 13.0
    t = step
    while t <= 1.0 + 1e-9:
        pts.append(_rot_around(start, center, _FIXED_PI * 2.0 * t))
        t += step
    return pts


def _draw_round_start_cap(center: tuple[float, float], right_point: tuple[float, float], segments: int) -> list[tuple[float, float]]:
    cap: list[tuple[float, float]] = []
    step = 1.0 / segments
    t = step
    while t <= 1.0 + 1e-9:
        cap.append(_rot_around(right_point, center, _FIXED_PI * t))
        t += step
    return cap


def _draw_flat_start_cap(center: tuple[float, float], left_point: tuple[float, float], right_point: tuple[float, float]) -> list[tuple[float, float]]:
    corners = _sub(right_point, left_point)
    offset_a = _mul(corners, 0.5)
    offset_b = _mul(corners, 0.51)
    return [_sub(center, offset_a), _sub(center, offset_b), _add(center, offset_b), _add(center, offset_a)]


def _draw_round_end_cap(center: tuple[float, float], direction: tuple[float, float], radius: float, segments: int) -> list[tuple[float, float]]:
    cap: list[tuple[float, float]] = []
    start = _add(center, _mul(direction, radius))
    step = 1.0 / segments
    t = step
    while t < 1.0:
        cap.append(_rot_around(start, center, _FIXED_PI * 3.0 * t))
        t += step
    return cap


def _draw_flat_end_cap(center: tuple[float, float], direction: tuple[float, float], radius: float) -> list[tuple[float, float]]:
    return [
        _add(center, _mul(direction, radius)),
        _add(center, _mul(direction, radius * 0.99)),
        _sub(center, _mul(direction, radius * 0.99)),
        _sub(center, _mul(direction, radius)),
    ]


def _resolve_taper(taper: float | bool, size: float, total_length: float) -> float:
    if taper is False or taper is None:
        return 0.0
    if taper is True:
        return max(size, total_length)
    return float(taper)


def get_stroke_points(
    points: Sequence[Sequence[float]],
    *,
    size: float = 16.0,
    streamline: float = 0.5,
    last: bool = False,
) -> list[StrokePoint]:
    if not points:
        return []
    t = 0.15 + (1.0 - streamline) * 0.85
    pts: list[tuple[float, float, float | None]] = []
    for p in points:
        x, y = float(p[0]), float(p[1])
        pr = float(p[2]) if len(p) >= 3 and p[2] is not None and p[2] >= 0 else None
        pts.append((x, y, pr))

    if len(pts) == 2:
        p0, p1 = pts[0], pts[1]
        pts = [p0]
        for k in range(1, 5):
            nx, ny = _lrp((p0[0], p0[1]), (p1[0], p1[1]), k / 4.0)
            pts.append((nx, ny, p0[2]))
    elif len(pts) == 1:
        p0 = pts[0]
        pts = [p0, (p0[0] + 1.0, p0[1] + 1.0, p0[2])]

    first = pts[0]
    stroke_pts = [
        StrokePoint(
            point=(first[0], first[1]),
            pressure=first[2] if first[2] is not None else 0.25,
            vector=(1.0, 1.0),
            distance=0.0,
            running_length=0.0,
        )
    ]
    has_reached_min = False
    running = 0.0
    prev = stroke_pts[0]
    n_max = len(pts) - 1

    for i in range(1, len(pts)):
        x, y, pr = pts[i]
        pt = (x, y) if (last and i == n_max) else _lrp(prev.point, (x, y), t)
        if abs(pt[0] - prev.point[0]) < 1e-9 and abs(pt[1] - prev.point[1]) < 1e-9:
            continue
        dist = math.hypot(pt[0] - prev.point[0], pt[1] - prev.point[1])
        running += dist
        if i < n_max and not has_reached_min:
            if running < size:
                continue
            has_reached_min = True
        sp = StrokePoint(
            point=pt,
            pressure=pr if pr is not None else 0.5,
            vector=_uni(_sub(prev.point, pt)),
            distance=dist,
            running_length=running,
        )
        stroke_pts.append(sp)
        prev = sp

    if len(stroke_pts) > 1:
        stroke_pts[0].vector = stroke_pts[1].vector
    else:
        stroke_pts[0].vector = (0.0, 0.0)
    return stroke_pts


def get_stroke_outline_points(
    points: Sequence[StrokePoint],
    *,
    size: float = 16.0,
    thinning: float = 0.5,
    smoothing: float = 0.5,
    simulate_pressure: bool = True,
    easing: Callable[[float], float] = lambda p: p,
    start_cap: bool = True,
    start_taper: float | bool = 0.0,
    start_easing: Callable[[float], float] = lambda d: d * (2.0 - d),
    end_cap: bool = True,
    end_taper: float | bool = 0.0,
    end_easing: Callable[[float], float] = lambda d: (d - 1.0) ** 3 + 1.0,
    last: bool = False,
) -> list[tuple[float, float]]:
    if not points or size <= 0:
        return []

    total_length = points[-1].running_length
    taper_start = _resolve_taper(start_taper, size, total_length)
    taper_end = _resolve_taper(end_taper, size, total_length)
    min_distance = (size * smoothing) ** 2

    left_pts: list[tuple[float, float]] = []
    right_pts: list[tuple[float, float]] = []

    prev_pressure = points[0].pressure
    for sp in points[:10]:
        p = sp.pressure
        if simulate_pressure:
            p = _simulate_pressure(prev_pressure, sp.distance, size)
        prev_pressure = (prev_pressure + p) / 2.0

    radius = _get_stroke_radius(size, thinning, points[-1].pressure, easing)
    first_radius: float | None = None
    prev_vector = points[0].vector
    pl = points[0].point
    pr = points[0].point
    tl = pl
    tr = pr
    is_sharp_corner = False

    for i, sp in enumerate(points):
        pressure = sp.pressure
        pt = sp.point
        vec = sp.vector
        dist = sp.distance
        running = sp.running_length
        is_last = i == len(points) - 1

        if not is_last and total_length - running < 3.0:
            continue

        if thinning:
            if simulate_pressure:
                pressure = _simulate_pressure(prev_pressure, dist, size)
            radius = _get_stroke_radius(size, thinning, pressure, easing)
        else:
            radius = size / 2.0

        if first_radius is None:
            first_radius = radius

        ts = start_easing(running / taper_start) if taper_start and running < taper_start else 1.0
        te = end_easing((total_length - running) / taper_end) if taper_end and (total_length - running) < taper_end else 1.0
        radius = max(0.01, radius * min(ts, te))

        next_vec = points[i].vector if is_last else points[i + 1].vector
        next_dpr = 1.0 if is_last else _dpr(vec, next_vec)
        prev_dpr = _dpr(vec, prev_vector)

        is_prev_sharp = prev_dpr < 0 and not is_sharp_corner
        is_next_sharp = next_dpr is not None and next_dpr < 0

        if is_prev_sharp or is_next_sharp:
            offset = _mul(_per(prev_vector), radius)
            step = 1.0 / 13.0
            t = 0.0
            while t <= 1.0 + 1e-9:
                tl = _rot_around(_sub(pt, offset), pt, _FIXED_PI * t)
                left_pts.append(tl)
                tr = _rot_around(_add(pt, offset), pt, _FIXED_PI * -t)
                right_pts.append(tr)
                t += step
            pl = tl
            pr = tr
            if is_next_sharp:
                is_sharp_corner = True
            continue

        is_sharp_corner = False
        if is_last:
            offset = _mul(_per(vec), radius)
            left_pts.append(_sub(pt, offset))
            right_pts.append(_add(pt, offset))
            continue

        offset = _mul(_per(_lrp(next_vec, vec, next_dpr)), radius)
        tl = _sub(pt, offset)
        if i <= 1 or _dist2(pl, tl) > min_distance:
            left_pts.append(tl)
            pl = tl
        tr = _add(pt, offset)
        if i <= 1 or _dist2(pr, tr) > min_distance:
            right_pts.append(tr)
            pr = tr

        prev_pressure = pressure
        prev_vector = vec

    first_point = points[0].point
    last_point = points[-1].point if len(points) > 1 else _add(points[0].point, (1.0, 1.0))

    if len(points) == 1:
        if not (taper_start or taper_end) or last:
            return _draw_dot(first_point, first_radius or radius)
        return []

    start_cap_pts: list[tuple[float, float]] = []
    end_cap_pts: list[tuple[float, float]] = []

    if not (taper_start or (taper_end and len(points) == 1)):
        if left_pts and right_pts:
            if start_cap:
                start_cap_pts = _draw_round_start_cap(first_point, right_pts[0], 13)
            else:
                start_cap_pts = _draw_flat_start_cap(first_point, left_pts[0], right_pts[0])

    direction = _per(_neg(points[-1].vector))
    if taper_end or (taper_start and len(points) == 1):
        end_cap_pts.append(last_point)
    elif end_cap:
        end_cap_pts.extend(_draw_round_end_cap(last_point, direction, radius, 29))
    else:
        end_cap_pts.extend(_draw_flat_end_cap(last_point, direction, radius))

    return left_pts + end_cap_pts + list(reversed(right_pts)) + start_cap_pts


def get_stroke(
    points: Sequence[Sequence[float]],
    *,
    size: float = 16.0,
    thinning: float = 0.55,
    smoothing: float = 0.5,
    streamline: float = 0.5,
    simulate_pressure: bool = True,
    start_cap: bool = True,
    start_taper: float | bool = 0.0,
    end_cap: bool = True,
    end_taper: float | bool = 0.0,
    last: bool = True,
) -> list[tuple[float, float]]:
    stroke_pts = get_stroke_points(points, size=size, streamline=streamline, last=last)
    return get_stroke_outline_points(
        stroke_pts,
        size=size,
        thinning=thinning,
        smoothing=smoothing,
        simulate_pressure=simulate_pressure,
        start_cap=start_cap,
        start_taper=start_taper,
        end_cap=end_cap,
        end_taper=end_taper,
        last=last,
    )


def svg_path_from_stroke(outline: Sequence[tuple[float, float]], closed: bool = True) -> str:
    if not outline:
        return ""
    if len(outline) == 1:
        x, y = outline[0]
        return f"M{x:.2f} {y:.2f} Z" if closed else f"M{x:.2f} {y:.2f}"
    parts = [f"M{outline[0][0]:.2f} {outline[0][1]:.2f}"]
    n = len(outline)
    for i in range(n):
        a = outline[i]
        b = outline[(i + 1) % n] if closed else (outline[i + 1] if i + 1 < n else a)
        mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
        parts.append(f"Q{a[0]:.2f} {a[1]:.2f} {mx:.2f} {my:.2f}")
    if closed:
        parts.append("Z")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# High-Level Deterministic Editorial Annotation Presets
# ---------------------------------------------------------------------------

def _jitter(rng: random.Random, amp: float) -> float:
    return (rng.random() * 2.0 - 1.0) * amp


def freehand_underline(
    x0: float,
    y: float,
    x1: float,
    *,
    size: float = 5.5,
    style: str = "brush",
    seed: int = 1,
) -> str | tuple[str, str]:
    rng = random.Random(seed)
    span = max(12.0, x1 - x0)
    steps = max(14, int(span / 12.0))

    if style == "wave":
        pts = []
        cycles = max(2.5, span / 34.0)
        for i in range(steps + 1):
            t = i / steps
            px = x0 + span * t
            py = y + math.sin(t * math.tau * cycles) * (size * 0.72) + _jitter(rng, 0.35)
            pr = 0.35 + 0.55 * math.sin(math.pi * t)
            pts.append((px, py, pr))
        return svg_path_from_stroke(get_stroke(pts, size=size * 0.85, thinning=0.45, simulate_pressure=False, start_taper=span * 0.08, end_taper=span * 0.14))

    def _brush_pass(y_base: float, pass_size: float, bow_amp: float) -> str:
        pts = []
        for i in range(steps + 1):
            t = i / steps
            px = x0 + span * t
            py = y_base - math.sin(math.pi * t) * bow_amp + _jitter(rng, 0.45)
            pr = 0.25 + 0.70 * (math.sin(math.pi * t) ** 0.7)
            pts.append((px, py, pr))
        return svg_path_from_stroke(
            get_stroke(pts, size=pass_size, thinning=0.6, simulate_pressure=False, start_taper=span * 0.09, end_taper=span * 0.18)
        )

    if style == "double":
        p1 = _brush_pass(y - size * 0.48, size * 0.88, 2.2)
        p2 = _brush_pass(y + size * 0.75, size * 0.72, 1.4)
        return (p1, p2)

    return _brush_pass(y, size, 2.8)


def freehand_circle(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    *,
    size: float = 5.2,
    seed: int = 1,
) -> str:
    rng = random.Random(seed)
    steps = 36
    pts = []
    start_angle = -math.pi * 0.72
    sweep = math.tau * 1.07
    for i in range(steps + 1):
        t = i / steps
        ang = start_angle + sweep * t
        r_mod = 1.0 + 0.045 * math.sin(ang * 2.0 + 0.5) + _jitter(rng, 0.015)
        px = cx + math.cos(ang) * rx * r_mod
        py = cy + math.sin(ang) * ry * r_mod
        pr = 0.28 + 0.65 * math.sin(math.pi * min(1.0, t * 0.95))
        pts.append((px, py, pr))
    outline = get_stroke(
        pts,
        size=size,
        thinning=0.58,
        smoothing=0.62,
        simulate_pressure=False,
        start_taper=22.0,
        end_taper=34.0,
    )
    return svg_path_from_stroke(outline)


def freehand_highlighter(
    x0: float,
    y: float,
    x1: float,
    *,
    height: float = 18.0,
    seed: int = 1,
) -> str:
    rng = random.Random(seed)
    span = max(16.0, x1 - x0)
    steps = max(12, int(span / 14.0))
    pts = []
    for i in range(steps + 1):
        t = i / steps
        px = x0 + span * t
        py = y + (t - 0.5) * -1.4 + _jitter(rng, 0.45)
        pr = 0.75 + 0.15 * math.sin(math.pi * t)
        pts.append((px, py, pr))
    outline = get_stroke(
        pts,
        size=height,
        thinning=0.22,
        smoothing=0.45,
        simulate_pressure=False,
        start_cap=False,
        end_cap=False,
        start_taper=min(10.0, span * 0.06),
        end_taper=min(12.0, span * 0.08),
    )
    return svg_path_from_stroke(outline)


def freehand_bracket(
    x: float,
    y0: float,
    y1: float,
    *,
    side: str = "left",
    size: float = 4.8,
    seed: int = 1,
) -> str:
    rng = random.Random(seed)
    h = max(24.0, y1 - y0)
    dir_sign = -1.0 if side == "left" else 1.0
    arm = min(16.0, h * 0.22)
    mid_y = (y0 + y1) / 2.0
    raw = [
        (x - dir_sign * arm, y0),
        (x + _jitter(rng, 0.6), y0 + h * 0.12),
        (x + _jitter(rng, 0.5), mid_y - h * 0.14),
        (x + dir_sign * (arm * 0.65), mid_y),
        (x + _jitter(rng, 0.5), mid_y + h * 0.14),
        (x + _jitter(rng, 0.6), y1 - h * 0.12),
        (x - dir_sign * arm, y1),
    ]
    outline = get_stroke(
        [(px, py, 0.35 + 0.5 * math.sin(math.pi * i / (len(raw) - 1))) for i, (px, py) in enumerate(raw)],
        size=size,
        thinning=0.48,
        smoothing=0.55,
        simulate_pressure=False,
        start_taper=8.0,
        end_taper=8.0,
    )
    return svg_path_from_stroke(outline)


def freehand_arrow(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    bow: float = 0.22,
    size: float = 5.0,
    seed: int = 1,
) -> tuple[str, str]:
    rng = random.Random(seed)
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy) or 1.0
    mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    nx, ny = -dy / dist, dx / dist
    ctrl = (mx + nx * dist * bow, my + ny * dist * bow)

    steps = max(14, int(dist / 10.0))
    shaft_pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        px = mt * mt * x0 + 2 * mt * t * ctrl[0] + t * t * x1 + _jitter(rng, 0.35)
        py = mt * mt * y0 + 2 * mt * t * ctrl[1] + t * t * y1 + _jitter(rng, 0.35)
        pr = 0.32 + 0.56 * math.sin(math.pi * t * 0.88)
        shaft_pts.append((px, py, pr))
    shaft_d = svg_path_from_stroke(
        get_stroke(shaft_pts, size=size, thinning=0.55, simulate_pressure=False, start_taper=dist * 0.08, end_taper=dist * 0.05)
    )

    ang = math.atan2(y1 - ctrl[1], x1 - ctrl[0])
    wing = max(10.0, size * 2.5)
    a1 = ang + math.radians(150)
    a2 = ang - math.radians(150)
    w1 = (x1 + math.cos(a1) * wing, y1 + math.sin(a1) * wing)
    w2 = (x1 + math.cos(a2) * wing, y1 + math.sin(a2) * wing)
    head_pts = [
        (w1[0], w1[1], 0.35),
        ((w1[0] + x1) / 2, (w1[1] + y1) / 2, 0.65),
        (x1, y1, 0.85),
        ((w2[0] + x1) / 2, (w2[1] + y1) / 2, 0.65),
        (w2[0], w2[1], 0.35),
    ]
    head_d = svg_path_from_stroke(
        get_stroke(head_pts, size=size * 0.88, thinning=0.45, simulate_pressure=False, start_taper=4.0, end_taper=4.0)
    )
    return shaft_d, head_d


def render_freehand_svg(
    path_d: str,
    *,
    width: float,
    height: float,
    fill: str = "currentColor",
    opacity: float = 1.0,
    extra_paths: Iterable[str] = (),
    primitive_id: str = "freehand",
    view_box: str | None = None,
) -> str:
    vb = view_box or f"0 0 {width:g} {height:g}"
    paths = [path_d, *extra_paths]
    op_attr = f' opacity="{opacity:g}"' if opacity < 1.0 else ""
    body = "".join(f'<path d="{d}" fill="{fill}"{op_attr}/>' for d in paths if d)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" height="{height:g}" '
        f'viewBox="{vb}" data-ic-primitive="annotation/{primitive_id}">{body}</svg>'
    )
    validate_svg_v2(svg)
    return svg
