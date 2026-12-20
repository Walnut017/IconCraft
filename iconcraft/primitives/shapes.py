"""Parametric offline vector shape generators & curated shape vault loader.

Inspired by Haikei (layered waves, stacked peaks, organic blobs, low-poly grids,
topographic contours, radial bursts), SVG grain filters, editorial hairline
dividers, corner frames (including Chinese Huiwen lattice), and traditional seal
frames (Zhuwen / Baiwen).

Every generated SVG:
- Is 100% deterministic for a given ``seed``
- Passes ``iconcraft.catalog.validate_svg_v2(..., allow_defs=True)``
- Tags root provenance via ``data-ic-shape="..."``
- Supports runtime theme recoloring without touching the filesystem
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from pathlib import Path
from typing import Any

from iconcraft.catalog import namespace_svg_ids, validate_svg_v2
from iconcraft.paths import user_shapes_dir

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_SHAPES_DIR = _REPO_ROOT / "design_system" / "shapes"
_MANIFEST_LOCK = _REPO_ROOT / "design_system" / "manifest.lock.json"

SHAPE_GENERATORS: tuple[str, ...] = (
    "layered_waves",
    "stacked_peaks",
    "organic_blob",
    "low_poly_grid",
    "topo_contours",
    "radial_burst",
    "grid_fade",
    "paper_grain",
    "divider",
    "corner_frame",
    "stamp_seal",
)


def _catmull_rom_open_path(pts: list[tuple[float, float]]) -> str:
    """Convert open polyline points into a smooth SVG cubic Bezier curve."""
    if len(pts) < 2:
        return ""
    if len(pts) == 2:
        return f"M {pts[0][0]:.2f} {pts[0][1]:.2f} L {pts[1][0]:.2f} {pts[1][1]:.2f}"
    d = [f"M {pts[0][0]:.2f} {pts[0][1]:.2f}"]
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        c1x = p1[0] + (p2[0] - p0[0]) / 6.0
        c1y = p1[1] + (p2[1] - p0[1]) / 6.0
        c2x = p2[0] - (p3[0] - p1[0]) / 6.0
        c2y = p2[1] - (p3[1] - p1[1]) / 6.0
        d.append(f"C {c1x:.2f} {c1y:.2f} {c2x:.2f} {c2y:.2f} {p2[0]:.2f} {p2[1]:.2f}")
    return " ".join(d)


def _catmull_rom_closed_path(pts: list[tuple[float, float]]) -> str:
    """Convert closed polygon vertices into a smooth closed cubic Bezier loop."""
    n = len(pts)
    if n < 3:
        return ""
    d = [f"M {pts[0][0]:.2f} {pts[0][1]:.2f}"]
    for i in range(n):
        p0 = pts[(i - 1) % n]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n]
        c1x = p1[0] + (p2[0] - p0[0]) / 6.0
        c1y = p1[1] + (p2[1] - p0[1]) / 6.0
        c2x = p2[0] - (p3[0] - p1[0]) / 6.0
        c2y = p2[1] - (p3[1] - p1[1]) / 6.0
        d.append(f"C {c1x:.2f} {c1y:.2f} {c2x:.2f} {c2y:.2f} {p2[0]:.2f} {p2[1]:.2f}")
    d.append("Z")
    return " ".join(d)


def _wrap_svg(
    width: float,
    height: float,
    inner: str,
    *,
    shape_tag: str,
    preserve_aspect: str | None = None,
) -> str:
    pa = f' preserveAspectRatio="{preserve_aspect}"' if preserve_aspect else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" height="{height:g}" '
        f'viewBox="0 0 {width:g} {height:g}"{pa} data-ic-shape="{shape_tag}">'
        f"{inner}</svg>"
    )


# ---------------------------------------------------------------------------
# 11 Parametric Seeded SVG Generators
# ---------------------------------------------------------------------------

def generate_layered_waves(
    width: float = 1200.0,
    height: float = 320.0,
    *,
    layers: int = 4,
    seed: int = 1,
    amplitude: float = 34.0,
    primary: str = "#2563eb",
    secondary: str = "#7c3aed",
    opacity: float = 0.92,
    flip: bool = False,
    smooth: bool = True,
) -> str:
    """Generate Haikei-style layered ocean waves spanning width x height."""
    rng = random.Random(seed)
    n_layers = max(2, min(8, layers))
    cols = 8
    paths: list[str] = []
    op_min, op_max = 0.24, max(0.3, min(1.0, opacity))

    for li in range(n_layers):
        t = li / max(1, n_layers - 1)
        base_y = height * (0.28 + 0.56 * t)
        if flip:
            base_y = height - base_y
        phase = rng.uniform(0.0, math.tau)
        freq = rng.uniform(1.1, 2.1)
        pts: list[tuple[float, float]] = []
        for ci in range(cols + 1):
            xt = ci / cols
            x = width * xt
            wave = math.sin(xt * math.tau * freq + phase) * amplitude
            jitter = rng.uniform(-amplitude * 0.28, amplitude * 0.28)
            y = max(4.0, min(height - 4.0, base_y + wave + jitter))
            pts.append((x, y))
        curve = _catmull_rom_open_path(pts) if smooth else (
            f"M {pts[0][0]:.2f} {pts[0][1]:.2f} " + " ".join(f"L {x:.2f} {y:.2f}" for x, y in pts[1:])
        )
        edge_y = 0.0 if flip else height
        d = f"{curve} L {width:.2f} {edge_y:.2f} L 0.00 {edge_y:.2f} Z"
        color = primary if li % 2 == 0 else secondary
        layer_op = op_min + (op_max - op_min) * ((li + 1) / n_layers)
        paths.append(f'<path d="{d}" fill="{color}" fill-opacity="{layer_op:.3f}"/>')

    return _wrap_svg(width, height, "".join(paths), shape_tag="bg/layered-waves", preserve_aspect="none")


def generate_stacked_peaks(
    width: float = 1200.0,
    height: float = 320.0,
    *,
    layers: int = 4,
    peaks: int = 6,
    seed: int = 2,
    jaggedness: float = 0.45,
    primary: str = "#2563eb",
    secondary: str = "#7c3aed",
    opacity: float = 0.92,
) -> str:
    """Generate Haikei-style angular mountain ridge layers."""
    rng = random.Random(seed)
    n_layers = max(2, min(7, layers))
    cols = max(4, peaks * 2)
    paths: list[str] = []
    op_min, op_max = 0.26, max(0.3, min(1.0, opacity))

    for li in range(n_layers):
        t = li / max(1, n_layers - 1)
        base_y = height * (0.24 + 0.56 * t)
        amp = height * 0.22 * (0.6 + jaggedness)
        pts: list[tuple[float, float]] = []
        for ci in range(cols + 1):
            x = width * (ci / cols)
            dir_sign = -1.0 if ci % 2 == 1 else 0.75
            delta = dir_sign * rng.uniform(0.35, 1.0) * amp
            y = max(4.0, min(height - 4.0, base_y + delta))
            pts.append((x, y))
        segs = f"M {pts[0][0]:.2f} {pts[0][1]:.2f} " + " ".join(f"L {x:.2f} {y:.2f}" for x, y in pts[1:])
        d = f"{segs} L {width:.2f} {height:.2f} L 0.00 {height:.2f} Z"
        color = primary if li % 2 == 0 else secondary
        layer_op = op_min + (op_max - op_min) * ((li + 1) / n_layers)
        paths.append(f'<path d="{d}" fill="{color}" fill-opacity="{layer_op:.3f}"/>')

    return _wrap_svg(width, height, "".join(paths), shape_tag="bg/stacked-peaks", preserve_aspect="none")


def generate_organic_blob(
    width: float = 400.0,
    height: float = 400.0,
    *,
    lobes: int = 7,
    variance: float = 0.26,
    seed: int = 3,
    primary: str = "#2563eb",
    secondary: str = "#7c3aed",
    opacity: float = 0.92,
    gradient: bool = True,
) -> str:
    """Generate a smooth organic closed Bezier blob."""
    rng = random.Random(seed)
    cx, cy = width * 0.5, height * 0.5
    base_r = min(width, height) * 0.37
    n = max(5, min(14, lobes))
    pts: list[tuple[float, float]] = []
    phase = rng.uniform(0.0, math.tau)
    for i in range(n):
        ang = phase + math.tau * (i / n)
        r = base_r * (1.0 + rng.uniform(-variance, variance))
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    d = _catmull_rom_closed_path(pts)

    gid = f"ic_blob_g_{abs(seed)}"
    if gradient:
        inner = (
            f'<defs><linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="100%">'
            f'<stop offset="0%" stop-color="{primary}"/>'
            f'<stop offset="100%" stop-color="{secondary}"/>'
            f"</linearGradient></defs>"
            f'<path d="{d}" fill="url(#{gid})" fill-opacity="{opacity:.3f}"/>'
        )
    else:
        inner = f'<path d="{d}" fill="{primary}" fill-opacity="{opacity:.3f}"/>'
    return _wrap_svg(width, height, inner, shape_tag="accent/organic-blob")


def generate_low_poly_grid(
    width: float = 960.0,
    height: float = 540.0,
    *,
    cols: int = 8,
    rows: int = 5,
    jitter: float = 0.36,
    seed: int = 4,
    primary: str = "#2563eb",
    secondary: str = "#7c3aed",
    opacity: float = 0.94,
) -> str:
    """Generate a faceted low-poly triangle grid for geometric hero panels."""
    rng = random.Random(seed)
    dx = width / cols
    dy = height / rows
    grid: list[list[tuple[float, float]]] = []
    for r in range(rows + 1):
        row_pts: list[tuple[float, float]] = []
        for c in range(cols + 1):
            px = c * dx
            py = r * dy
            if 0 < c < cols:
                px += rng.uniform(-jitter, jitter) * dx
            if 0 < r < rows:
                py += rng.uniform(-jitter, jitter) * dy
            row_pts.append((px, py))
        grid.append(row_pts)

    polys: list[str] = []
    for r in range(rows):
        for c in range(cols):
            p00 = grid[r][c]
            p10 = grid[r][c + 1]
            p01 = grid[r + 1][c]
            p11 = grid[r + 1][c + 1]
            if (r + c) % 2 == 0:
                tris = [(p00, p10, p11), (p00, p11, p01)]
            else:
                tris = [(p00, p10, p01), (p10, p11, p01)]
            for idx, tri in enumerate(tris):
                grad_t = ((c + idx * 0.5) / cols + r / rows) * 0.5
                shade = max(0.18, min(opacity, opacity * (0.28 + 0.72 * grad_t + rng.uniform(-0.08, 0.08))))
                color = primary if (r + c + idx) % 2 == 0 else secondary
                pts_str = " ".join(f"{x:.2f},{y:.2f}" for x, y in tri)
                polys.append(
                    f'<polygon points="{pts_str}" fill="{color}" fill-opacity="{shade:.3f}" '
                    f'stroke="{color}" stroke-opacity="{min(1.0, shade * 0.45):.3f}" stroke-width="0.6"/>'
                )

    return _wrap_svg(width, height, "".join(polys), shape_tag="bg/low-poly-grid", preserve_aspect="none")


def generate_topo_contours(
    width: float = 800.0,
    height: float = 500.0,
    *,
    rings: int = 9,
    center: tuple[float, float] | None = None,
    seed: int = 5,
    primary: str = "#2563eb",
    secondary: str = "#7c3aed",
    opacity: float = 0.46,
    stroke_width: float = 1.6,
) -> str:
    """Generate nested topographic contour loops."""
    rng = random.Random(seed)
    cx, cy = center if center is not None else (width * 0.52, height * 0.48)
    max_r = math.hypot(width, height) * 0.55
    steps = 28
    p1 = rng.uniform(0.0, math.tau)
    p2 = rng.uniform(0.0, math.tau)
    paths: list[str] = []

    for ri in range(1, max(3, rings) + 1):
        frac = ri / rings
        base_r = max_r * (0.10 + 0.90 * frac)
        pts: list[tuple[float, float]] = []
        for si in range(steps):
            ang = math.tau * (si / steps)
            mod = (
                1.0
                + 0.14 * math.sin(ang * 2.0 + p1 + frac * 0.8)
                + 0.08 * math.cos(ang * 3.0 + p2 - frac * 1.1)
                + 0.04 * math.sin(ang * 5.0)
            )
            r = base_r * mod
            pts.append((cx + math.cos(ang) * r * 1.15, cy + math.sin(ang) * r * 0.78))
        d = _catmull_rom_closed_path(pts)
        color = primary if ri % 2 == 1 else secondary
        ring_op = max(0.15, min(1.0, opacity * (1.15 - 0.55 * frac)))
        paths.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{stroke_width:.2f}" '
            f'stroke-opacity="{ring_op:.3f}"/>'
        )

    return _wrap_svg(width, height, "".join(paths), shape_tag="bg/topo-contours")


def generate_radial_burst(
    width: float = 500.0,
    height: float = 500.0,
    *,
    rays: int = 24,
    inner_radius: float = 22.0,
    seed: int = 6,
    primary: str = "#2563eb",
    secondary: str = "#7c3aed",
    opacity: float = 0.24,
) -> str:
    """Generate a subtle spotlight starburst watermark."""
    rng = random.Random(seed)
    cx, cy = width * 0.5, height * 0.5
    outer_r = math.hypot(width, height) * 0.62
    n = max(8, rays)
    step = math.tau / n
    phase = rng.uniform(0.0, step)
    paths: list[str] = []

    for i in range(n):
        a0 = phase + i * step
        a1 = a0 + step * 0.44
        p0 = (cx + math.cos(a0) * inner_radius, cy + math.sin(a0) * inner_radius)
        p1 = (cx + math.cos(a0) * outer_r, cy + math.sin(a0) * outer_r)
        p2 = (cx + math.cos(a1) * outer_r, cy + math.sin(a1) * outer_r)
        p3 = (cx + math.cos(a1) * inner_radius, cy + math.sin(a1) * inner_radius)
        color = primary if i % 2 == 0 else secondary
        pts_str = " ".join(f"{x:.2f},{y:.2f}" for x, y in (p0, p1, p2, p3))
        paths.append(f'<polygon points="{pts_str}" fill="{color}" fill-opacity="{opacity:.3f}"/>')

    return _wrap_svg(width, height, "".join(paths), shape_tag="accent/radial-burst")


def generate_grid_fade(
    width: float = 800.0,
    height: float = 500.0,
    *,
    step: float = 32.0,
    style: str = "dots",
    seed: int = 7,
    primary: str = "#2563eb",
    opacity: float = 0.42,
    radius: float = 1.8,
) -> str:
    """Generate an architectural dot/line/cross grid with smooth edge fade."""
    step = max(12.0, float(step))
    cols = int(width // step) + 1
    rows = int(height // step) + 1
    cx, cy = width * 0.5, height * 0.5
    max_d = max(1.0, math.hypot(cx, cy))
    elems: list[str] = []

    for r in range(rows):
        y = r * step + step * 0.5
        if y > height:
            continue
        for c in range(cols):
            x = c * step + step * 0.5
            if x > width:
                continue
            dist_norm = math.hypot(x - cx, y - cy) / max_d
            fade = max(0.05, 1.0 - (dist_norm ** 1.6))
            el_op = opacity * fade
            if el_op < 0.04:
                continue
            if style == "dots":
                elems.append(
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.2f}" '
                    f'fill="{primary}" fill-opacity="{el_op:.3f}"/>'
                )
            elif style == "crosses":
                arm = max(3.0, radius * 2.1)
                elems.append(
                    f'<path d="M {x - arm:.1f} {y:.1f} H {x + arm:.1f} M {x:.1f} {y - arm:.1f} V {y + arm:.1f}" '
                    f'stroke="{primary}" stroke-width="1.2" stroke-linecap="round" stroke-opacity="{el_op:.3f}"/>'
                )

    if style == "lines":
        for c in range(cols):
            x = c * step + step * 0.5
            if x <= width:
                fade = max(0.08, 1.0 - (abs(x - cx) / max(1.0, cx)) ** 1.7)
                elems.append(
                    f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{height:g}" '
                    f'stroke="{primary}" stroke-width="1" stroke-opacity="{opacity * fade:.3f}"/>'
                )
        for r in range(rows):
            y = r * step + step * 0.5
            if y <= height:
                fade = max(0.08, 1.0 - (abs(y - cy) / max(1.0, cy)) ** 1.7)
                elems.append(
                    f'<line x1="0" y1="{y:.1f}" x2="{width:g}" y2="{y:.1f}" '
                    f'stroke="{primary}" stroke-width="1" stroke-opacity="{opacity * fade:.3f}"/>'
                )

    return _wrap_svg(width, height, "".join(elems), shape_tag=f"bg/grid-fade-{style}")


def generate_paper_grain_svg(
    width: float = 600.0,
    height: float = 400.0,
    *,
    base_frequency: float = 0.65,
    num_octaves: int = 3,
    opacity: float = 0.10,
    seed: int = 8,
    primary: str = "#2563eb",
) -> str:
    """Generate a subtle fractal-noise paper/ink grain texture overlay."""
    fid = f"ic_grain_{abs(seed)}"
    inner = (
        f'<defs><filter id="{fid}">'
        f'<feTurbulence type="fractalNoise" baseFrequency="{base_frequency:.3f}" '
        f'numOctaves="{max(1, num_octaves)}" stitchTiles="stitch" seed="{abs(seed)}"/>'
        f"</filter></defs>"
        f'<rect width="{width:g}" height="{height:g}" fill="{primary}" fill-opacity="{opacity * 0.25:.3f}"/>'
        f'<rect width="{width:g}" height="{height:g}" filter="url(#{fid})" opacity="{opacity:.3f}"/>'
    )
    return _wrap_svg(width, height, inner, shape_tag="texture/paper-grain", preserve_aspect="none")


def generate_divider_svg(
    width: float = 1200.0,
    height: float = 48.0,
    *,
    style: str = "double-hairline",
    seed: int = 9,
    primary: str = "#2563eb",
    secondary: str = "#7c3aed",
    opacity: float = 0.85,
) -> str:
    """Generate section dividers (double hairline, diamond rule, wave rule, cloud knot)."""
    mid_y = height * 0.5
    mid_x = width * 0.5
    if style == "double-hairline":
        inner = (
            f'<line x1="0" y1="{mid_y - 3.0:.2f}" x2="{width:g}" y2="{mid_y - 3.0:.2f}" '
            f'stroke="{primary}" stroke-width="2" stroke-opacity="{opacity:.3f}"/>'
            f'<line x1="0" y1="{mid_y + 3.0:.2f}" x2="{width:g}" y2="{mid_y + 3.0:.2f}" '
            f'stroke="{secondary}" stroke-width="0.9" stroke-opacity="{opacity * 0.75:.3f}"/>'
        )
    elif style == "diamond-rule":
        gap = 22.0
        pts = f"{mid_x:.2f},{mid_y - 8:.2f} {mid_x + 8:.2f},{mid_y:.2f} {mid_x:.2f},{mid_y + 8:.2f} {mid_x - 8:.2f},{mid_y:.2f}"
        inner = (
            f'<line x1="0" y1="{mid_y:.2f}" x2="{mid_x - gap:.2f}" y2="{mid_y:.2f}" '
            f'stroke="{primary}" stroke-width="1.5" stroke-opacity="{opacity * 0.75:.3f}"/>'
            f'<polygon points="{pts}" fill="{secondary}" fill-opacity="{opacity:.3f}"/>'
            f'<line x1="{mid_x + gap:.2f}" y1="{mid_y:.2f}" x2="{width:g}" y2="{mid_y:.2f}" '
            f'stroke="{primary}" stroke-width="1.5" stroke-opacity="{opacity * 0.75:.3f}"/>'
        )
    elif style == "wave-rule":
        pts: list[tuple[float, float]] = []
        steps = 40
        amp = min(height * 0.28, 10.0)
        for i in range(steps + 1):
            t = i / steps
            pts.append((width * t, mid_y + math.sin(t * math.tau * 8.0) * amp))
        d = _catmull_rom_open_path(pts)
        inner = f'<path d="{d}" fill="none" stroke="{primary}" stroke-width="2" stroke-linecap="round" stroke-opacity="{opacity:.3f}"/>'
    elif style == "cloud-knot":
        inner = (
            f'<line x1="0" y1="{mid_y:.2f}" x2="{mid_x - 42:.2f}" y2="{mid_y:.2f}" '
            f'stroke="{primary}" stroke-width="1.6" stroke-opacity="{opacity * 0.7:.3f}"/>'
            f'<rect x="{mid_x - 10:.2f}" y="{mid_y - 10:.2f}" width="20" height="20" '
            f'transform="rotate(45 {mid_x:.2f} {mid_y:.2f})" fill="none" stroke="{secondary}" stroke-width="1.8" stroke-opacity="{opacity:.3f}"/>'
            f'<circle cx="{mid_x:.2f}" cy="{mid_y:.2f}" r="4" fill="{primary}" fill-opacity="{opacity:.3f}"/>'
            f'<circle cx="{mid_x - 24:.2f}" cy="{mid_y:.2f}" r="3" fill="{secondary}" fill-opacity="{opacity:.3f}"/>'
            f'<circle cx="{mid_x + 24:.2f}" cy="{mid_y:.2f}" r="3" fill="{secondary}" fill-opacity="{opacity:.3f}"/>'
            f'<line x1="{mid_x + 42:.2f}" y1="{mid_y:.2f}" x2="{width:g}" y2="{mid_y:.2f}" '
            f'stroke="{primary}" stroke-width="1.6" stroke-opacity="{opacity * 0.7:.3f}"/>'
        )
    else:
        raise ValueError(f"Unknown divider style {style!r}")
    return _wrap_svg(width, height, inner, shape_tag=f"divider/{style}")


def generate_corner_frame_svg(
    width: float = 320.0,
    height: float = 220.0,
    *,
    style: str = "bracket",
    corner_size: float = 28.0,
    stroke_width: float = 2.2,
    primary: str = "#2563eb",
    secondary: str = "#7c3aed",
    opacity: float = 0.88,
    seed: int = 10,
) -> str:
    """Generate 4-corner editorial frame accents (bracket, chamfer, huiwen lattice)."""
    p = 6.0
    c = max(12.0, min(corner_size, min(width, height) * 0.35))
    w, h = width, height
    paths: list[str] = []

    if style == "bracket":
        corners = [
            f"M {p:.1f} {p + c:.1f} V {p:.1f} H {p + c:.1f}",
            f"M {w - p - c:.1f} {p:.1f} H {w - p:.1f} V {p + c:.1f}",
            f"M {w - p:.1f} {h - p - c:.1f} V {h - p:.1f} H {w - p - c:.1f}",
            f"M {p + c:.1f} {h - p:.1f} H {p:.1f} V {h - p - c:.1f}",
        ]
        for d in corners:
            paths.append(
                f'<path d="{d}" fill="none" stroke="{primary}" stroke-width="{stroke_width:.2f}" '
                f'stroke-linecap="square" stroke-opacity="{opacity:.3f}"/>'
            )
    elif style == "chamfer":
        ch = c * 0.42
        d = (
            f"M {p + ch:.1f} {p:.1f} H {w - p - ch:.1f} L {w - p:.1f} {p + ch:.1f} "
            f"V {h - p - ch:.1f} L {w - p - ch:.1f} {h - p:.1f} H {p + ch:.1f} "
            f"L {p:.1f} {h - p - ch:.1f} V {p + ch:.1f} Z"
        )
        paths.append(
            f'<path d="{d}" fill="none" stroke="{primary}" stroke-width="{stroke_width:.2f}" '
            f'stroke-opacity="{opacity:.3f}"/>'
        )
        paths.append(
            f'<rect x="{p + ch:.1f}" y="{p + ch:.1f}" width="{w - 2 * (p + ch):.1f}" '
            f'height="{h - 2 * (p + ch):.1f}" fill="none" stroke="{secondary}" stroke-width="1" '
            f'stroke-opacity="{opacity * 0.5:.3f}"/>'
        )
    elif style == "huiwen":
        # Traditional Chinese meandering fret corner spirals
        s1 = c
        s2 = c * 0.56
        tl = f"M {p:.1f} {p + s1:.1f} V {p:.1f} H {p + s1:.1f} V {p + s2:.1f} H {p + s2 * 0.45:.1f}"
        tr = f"M {w - p - s1:.1f} {p:.1f} H {w - p:.1f} V {p + s1:.1f} H {w - p - s2:.1f} V {p + s2 * 0.45:.1f}"
        br = f"M {w - p:.1f} {h - p - s1:.1f} V {h - p:.1f} H {w - p - s1:.1f} V {h - p - s2:.1f} H {w - p - s2 * 0.45:.1f}"
        bl = f"M {p + s1:.1f} {h - p:.1f} H {p:.1f} V {h - p - s1:.1f} H {p + s2:.1f} V {h - p - s2 * 0.45:.1f}"
        for idx, d in enumerate((tl, tr, br, bl)):
            col = primary if idx % 2 == 0 else secondary
            paths.append(
                f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{stroke_width:.2f}" '
                f'stroke-linecap="square" stroke-opacity="{opacity:.3f}"/>'
            )
    else:
        raise ValueError(f"Unknown corner frame style {style!r}")

    return _wrap_svg(width, height, "".join(paths), shape_tag=f"frame/corner-{style}")


def generate_stamp_seal_frame(
    size: float = 140.0,
    *,
    variant: str = "zhuwen",
    primary: str = "#b91c1c",
    secondary: str = "#fff1f2",
    opacity: float = 0.94,
    seed: int = 11,
    border_width: float = 5.0,
    radius: float = 12.0,
) -> str:
    """Generate a traditional Chinese Yin/Zhu square chop seal frame."""
    rng = random.Random(seed)
    pad = border_width * 0.5 + 3.0
    span = size - pad * 2.0
    if variant == "zhuwen":
        body = (
            f'<rect x="{pad:.2f}" y="{pad:.2f}" width="{span:.2f}" height="{span:.2f}" '
            f'rx="{radius:.2f}" fill="{secondary}" fill-opacity="0.72" '
            f'stroke="{primary}" stroke-width="{border_width:.2f}" stroke-opacity="{opacity:.3f}"/>'
            f'<rect x="{pad + 6:.2f}" y="{pad + 6:.2f}" width="{span - 12:.2f}" height="{span - 12:.2f}" '
            f'rx="{max(4.0, radius - 4):.2f}" fill="none" stroke="{primary}" stroke-width="1.2" '
            f'stroke-opacity="{opacity * 0.55:.3f}"/>'
        )
    elif variant == "baiwen":
        body = (
            f'<rect x="{pad:.2f}" y="{pad:.2f}" width="{span:.2f}" height="{span:.2f}" '
            f'rx="{radius:.2f}" fill="{primary}" fill-opacity="{opacity:.3f}"/>'
            f'<rect x="{pad + 6:.2f}" y="{pad + 6:.2f}" width="{span - 12:.2f}" height="{span - 12:.2f}" '
            f'rx="{max(4.0, radius - 4):.2f}" fill="none" stroke="{secondary}" stroke-width="1.4" '
            f'stroke-opacity="0.75"/>'
        )
    else:
        raise ValueError(f"Unknown stamp seal variant {variant!r}. Valid: ('zhuwen', 'baiwen')")

    # Subtle traditional stone-carving edge nicks along border
    nicks: list[str] = []
    for _ in range(5):
        edge = rng.randrange(4)
        pos = rng.uniform(pad + 16, size - pad - 16)
        r = rng.uniform(1.4, 2.8)
        cx = pos if edge in (0, 2) else (pad if edge == 3 else size - pad)
        cy = (pad if edge == 0 else size - pad) if edge in (0, 2) else pos
        nicks.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{secondary}" fill-opacity="0.82"/>')

    return _wrap_svg(size, size, body + "".join(nicks), shape_tag=f"seal/{variant}")


# ---------------------------------------------------------------------------
# Curated Shape Vault Loader
# ---------------------------------------------------------------------------

def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_shape_registry(shapes_dir: Path | None = None, *, include_user: bool = True) -> dict[str, Any]:
    sdir = shapes_dir or _SHAPES_DIR
    reg_path = sdir / "registry.json"
    if reg_path.is_file():
        reg = json.loads(reg_path.read_text(encoding="utf8"))
    else:
        reg = {"schema_version": 1, "count": 0, "categories": [], "shapes": {}}
    shapes = dict(reg.get("shapes", {}))
    if include_user and shapes_dir is None:
        user_dir = user_shapes_dir()
        user_reg_path = user_dir / "registry.json"
        if user_reg_path.is_file():
            try:
                user_reg = json.loads(user_reg_path.read_text(encoding="utf8"))
                for sid, meta in user_reg.get("shapes", {}).items():
                    key = sid if sid.startswith("user/") else f"user/{sid}"
                    entry = dict(meta)
                    entry["id"] = key
                    entry["scope"] = "user"
                    entry["_base_dir"] = str(user_dir.resolve())
                    shapes[key] = entry
            except Exception:
                pass
    cats = sorted({v.get("category", "custom") for v in shapes.values()})
    return {
        "schema_version": reg.get("schema_version", 1),
        "count": len(shapes),
        "categories": cats,
        "shapes": shapes,
    }


def load_shape(
    shape_id: str,
    *,
    primary: str | None = None,
    secondary: str | None = None,
    opacity: float | None = None,
    verify: bool = True,
    namespace: str | None = None,
    include_user: bool = True,
) -> str:
    """Load a curated SVG decoration from design_system/shapes/ or ICONCRAFT_HOME/shapes/ with SHA-256 check."""
    reg = load_shape_registry(include_user=include_user)
    shapes = reg.get("shapes", {})
    if shape_id not in shapes:
        raise KeyError(f"Unknown shape {shape_id!r}. Available: {sorted(shapes)}")
    meta = shapes[shape_id]
    rel_file = meta["file"]
    is_user = meta.get("scope") == "user" or shape_id.startswith("user/")
    if is_user:
        base_dir = Path(meta.get("_base_dir") or user_shapes_dir())
        svg_path = base_dir / rel_file
        if not svg_path.is_file() or not svg_path.resolve().is_relative_to(base_dir.resolve()):
            raise FileNotFoundError(f"User shape SVG missing on disk: {svg_path}")
        raw = svg_path.read_bytes()
        expected = meta.get("sha256")
        if verify and expected:
            actual = _sha256_bytes(raw)
            if actual != expected:
                raise ValueError(
                    f"Integrity check failed for user shape {shape_id}: expected {expected}, got {actual}"
                )
    else:
        svg_path = _REPO_ROOT / "design_system" / rel_file
        if not svg_path.is_file():
            raise FileNotFoundError(f"Shape SVG missing on disk: {svg_path}")
        raw = svg_path.read_bytes()
        if verify and _MANIFEST_LOCK.is_file():
            lock = json.loads(_MANIFEST_LOCK.read_text(encoding="utf8"))
            expected = lock.get("files", {}).get(rel_file, {}).get("sha256")
            if expected:
                actual = _sha256_bytes(raw)
                if actual != expected:
                    raise ValueError(
                        f"Integrity check failed for {rel_file}: expected {expected}, got {actual}"
                    )

    svg = raw.decode("utf8")
    def_primary = meta.get("default_primary", "#2563eb")
    def_secondary = meta.get("default_secondary", "#7c3aed")
    p_tok = "__IC_PRIMARY_SENTINEL__"
    s_tok = "__IC_SECONDARY_SENTINEL__"
    if primary:
        svg = svg.replace(def_primary, p_tok)
    if secondary:
        svg = svg.replace(def_secondary, s_tok)
    if primary:
        svg = svg.replace(p_tok, primary)
    if secondary:
        svg = svg.replace(s_tok, secondary)
    if opacity is not None:
        svg = svg.replace("<svg ", f'<svg opacity="{opacity:.3f}" ', 1)

    ns = namespace or f"ic_s_{shape_id.replace('-', '_').replace('/', '_')}"
    svg = namespace_svg_ids(svg, ns)
    validate_svg_v2(svg, allow_defs=True)
    return svg


__all__ = [
    "SHAPE_GENERATORS",
    "generate_corner_frame_svg",
    "generate_divider_svg",
    "generate_grid_fade",
    "generate_layered_waves",
    "generate_low_poly_grid",
    "generate_organic_blob",
    "generate_paper_grain_svg",
    "generate_radial_burst",
    "generate_stacked_peaks",
    "generate_stamp_seal_frame",
    "generate_topo_contours",
    "load_shape",
    "load_shape_registry",
]
