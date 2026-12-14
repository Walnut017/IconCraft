"""OKLCH gradient interpolation, anti-muddy accessible ink solver, and SVG gradient helpers."""
import math
from .color import lch, from_lch, luminance, hex_to_srgb
from ..catalog import namespace_svg_ids


def stops(left: str, right: str, count: int = 3) -> list[str]:
    if not 1 <= count <= 3:
        raise ValueError("1..3 intermediate stops")
    y, c, h = lch(left)
    z, d, k = lch(right)
    if c < 1e-6:
        h = k
    if d < 1e-6:
        k = h
    delta = math.remainder(k - h, math.tau)
    return [left] + [
        from_lch(y + (z - y) * t, c + (d - c) * t, h + delta * t)
        for t in (i / (count + 1) for i in range(1, count + 1))
    ] + [right]


def min_gradient_contrast(fg_hex: str, gradient_stops: list[str]) -> float:
    # Each sRGB segment has convex luminance. Max at endpoints, min by ternary search.
    colors = list(map(hex_to_srgb, gradient_stops))
    fg = luminance(hex_to_srgb(fg_hex))
    lo, hi = min(map(luminance, colors)), max(map(luminance, colors))
    for a, b in zip(colors, colors[1:]):
        if all(x <= y for x, y in zip(a, b)) or all(x >= y for x, y in zip(a, b)):
            continue

        def lum(t):
            return luminance(tuple(x + (y - x) * t for x, y in zip(a, b)))

        u, v = 0.0, 1.0
        for _ in range(40):
            p, q = (2 * u + v) / 3, (u + 2 * v) / 3
            if lum(p) < lum(q):
                v = q
            else:
                u = p
        lo = min(lo, lum((u + v) / 2))
    if lo <= fg <= hi:
        return 1.0
    return (lo + 0.05) / (fg + 0.05) if fg < lo else (fg + 0.05) / (hi + 0.05)


def pick_accessible_ink(
    bg_stops: list[str],
    prefer_dark: str = "#0F172A",
    prefer_light: str = "#FFFFFF",
    min_ratio: float = 4.5,
) -> tuple[str, list[str]]:
    values = list(map(lch, bg_stops))
    for i in range(101):
        options = []
        for ink, direction in ((prefer_dark, 1), (prefer_light, -1)):
            adjusted = [from_lch(max(0, min(1, y + direction * i / 100)), c, h) for y, c, h in values]
            options.append((min_gradient_contrast(ink, adjusted), ink, adjusted))
        ratio, ink, colors = max(options)
        if ratio >= min_ratio:
            return ink, colors
    raise ValueError("unreachable contrast")


def pick_accessible_ink_smart(
    bg_stops: list[str],
    min_ratio: float = 4.5,
    min_chroma_retention: float = 0.78,
) -> tuple[str, list[str]]:
    """Select high-contrast foreground ink while protecting vibrant gradient chroma (>= 0.78).

    Bright ramps (average relative luminance > 0.36) prefer crisp dark ink rather than
    muddying the gradient by darkening it. Only if neither dark nor white ink meets WCAG
    on the original ramp will bounded OKLCH lightness nudging be attempted.
    """
    original = list(bg_stops)
    if not original or not 1 <= min_ratio <= 21 or not 0 <= min_chroma_retention <= 1:
        raise ValueError("Invalid gradient or contrast constraints")

    avg_lum = sum(luminance(hex_to_srgb(x)) for x in original) / len(original)
    dark_candidates = ["#14161F", "#111827", "#000000"]
    light_candidates = ["#FFFFFF"]

    if avg_lum > 0.36:
        # Bright vibrant gradients must keep their lively chroma and switch to dark ink.
        for ink in dark_candidates[:2]:
            if min_gradient_contrast(ink, original) >= min_ratio:
                return ink, original
    else:
        best_pair = max(
            ("#14161F", "#FFFFFF"),
            key=lambda candidate: min_gradient_contrast(candidate, original),
        )
        if min_gradient_contrast(best_pair, original) >= min_ratio:
            return best_pair, original

    # Try pure black or white on the unadjusted ramp before touching any stop.
    for ink in (["#000000"] if avg_lum > 0.36 else ["#000000", "#FFFFFF"]):
        if min_gradient_contrast(ink, original) >= min_ratio:
            return ink, original

    values = list(map(lch, original))
    search_inks = ["#14161F", "#000000"] if avg_lum > 0.36 else ["#14161F", "#FFFFFF", "#000000"]
    for step in range(1, 25):
        for ink in search_inks:
            delta = (-1 if ink == "#FFFFFF" else 1) * step / 200.0
            adjusted = []
            for color, (light, chroma, hue) in zip(original, values):
                if min_gradient_contrast(ink, [color]) >= min_ratio:
                    adjusted.append(color)
                    continue
                new_color = from_lch(max(0.0, min(1.0, light + delta)), chroma, hue)
                floor = max(min_chroma_retention, 0.80 if delta < 0 else 0.0)
                if chroma > 1e-6 and lch(new_color)[1] < chroma * floor:
                    break
                adjusted.append(new_color)
            else:
                if min_gradient_contrast(ink, adjusted) >= min_ratio:
                    return ink, adjusted
    raise ValueError("No accessible ink within OKLCH lightness and chroma retention limits")


def gradient_coords(angle_deg: float) -> str:
    """Explicit SVG objectBoundingBox x1/y1/x2/y2 coordinates for any angle in degrees."""
    theta = math.radians(angle_deg)
    dx, dy = math.cos(theta), math.sin(theta)
    scale = 50.0 * (abs(dx) + abs(dy))
    offsets = (-dx, -dy, dx, dy)
    return " ".join(
        f'{key}="{round(50.0 + scale * v, 6):g}%"'
        for key, v in zip(("x1", "y1", "x2", "y2"), offsets)
    )


def surface(colors: list[str], mode: str = "linear", angle: float = 0, slot: str = "s") -> str:
    if mode not in ("linear", "radial", "aurora", "border-gradient") or len(colors) < 2:
        raise ValueError("gradient mode or stops")
    for color in colors:
        hex_to_srgb(color)
    dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    scale = abs(dx) * 320 + abs(dy) * 120
    coords = (
        f'gradientUnits="userSpaceOnUse" '
        f'x1="{160 - dx * scale / 2:g}" y1="{60 - dy * scale / 2:g}" '
        f'x2="{160 + dx * scale / 2:g}" y2="{60 + dy * scale / 2:g}"'
    )
    body = "".join(f'<stop offset="{i / (len(colors) - 1):g}" stop-color="{s}"/>' for i, s in enumerate(colors))
    defs = f'<linearGradient id="g" {coords}>{body}</linearGradient>'
    if mode == "radial":
        defs = f'<radialGradient id="g" cx="50%" cy="50%" r="65%">{body}</radialGradient>'
    paint = 'fill="url(#g)"'
    if mode == "border-gradient":
        paint = 'stroke="url(#g)" stroke-width="3" fill="#F8FAFC"'
    rect = '<rect x="2" y="2" width="316" height="116" rx="18" '
    layers = rect + paint + "/>"
    if mode == "aurora":
        for i, col in enumerate((colors[-1], colors[0])):
            defs += (
                f'<radialGradient id="a{i}" cx="{0.2 + i * 0.6:g}" cy="{0.8 - i * 0.6:g}" r="65%">'
                f'<stop offset="0" stop-color="{col}" stop-opacity=".38"/>'
                f'<stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>'
            )
            layers += rect + f'fill="url(#a{i})"/>'
    return namespace_svg_ids(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 120"><defs>{defs}</defs>{layers}</svg>',
        slot,
    )
