"""Theme-derived atomic SVG icon renderer with 8 zero-hardcode styles and explicit gradient coordinates."""
from dataclasses import replace
from functools import lru_cache
from html import escape

from ..catalog import namespace_svg_ids
from ..media import FONT, frame, paint
from ..tokens.color import contrast_ratio
from ..tokens.gradients import gradient_coords, min_gradient_contrast
from ..tokens.icon_paints import resolve, stroke_colors
from ..tokens.palettes import ramp
from ..tokens.typography import wrap_text
from .geometry import normalize_stroke_width, squircle, topology
from .presets import DEFAULT_PALETTE, ICONS

COMPOSITES = {
    "lucide/shield-check": ("lucide/shield", "lucide/check"),
}


def source_icon(cat, uid: str):
    if uid in cat.assets:
        return cat.assets[uid]
    if uid not in COMPOSITES:
        raise KeyError(uid)
    base, mark = COMPOSITES[uid]
    shield = cat.assets[base]
    check = cat.assets[mark].svg.split(">", 1)[1].split("</svg>")[0]
    # Scale the inner checkmark cleanly while compensating optical stroke width.
    layer = f'<g transform="translate(6 5.5) scale(.5)" stroke-width="4">{check}</g>'
    return replace(shield, id=uid, svg=shield.svg.replace("</svg>", layer + "</svg>"))


class Canvas:
    def __init__(self, cat, style: str, palette: str = "auto", *, brand: str | None = None):
        self.cat, self.style = cat, style
        if not brand and isinstance(palette, str) and palette.startswith("#"):
            brand = palette
            palette = "auto"
        self.brand = brand
        self.tokens, self.paints = resolve(style, brand)
        self.bg = self.tokens.canvas_bg
        self.accent = self.tokens.accent_highlight
        self.ink = self.tokens.ink_primary
        self.dark = self.paints.dark
        self.default_ramp = DEFAULT_PALETTE[style] if palette == "auto" else None
        self.palette = self.default_ramp or palette
        self.comparisons = {
            "compare-a": self.tokens.compare_a_tokens,
            "compare-b": self.tokens.compare_b_tokens,
        }
        self.defs: dict[str, str] = {}
        self.used: set[str] = set()

    def linear(self, key: str, colors, coords: str, opacities=None) -> str:
        if key not in self.defs:
            alpha = opacities or [1] * len(colors)
            stop_tags = "".join(
                f'<stop offset="{i / max(1, len(colors) - 1):g}" stop-color="{color}" stop-opacity="{alpha[i]:g}"/>'
                for i, color in enumerate(colors)
            )
            self.defs[key] = f'<linearGradient id="{key}" {coords}>{stop_tags}</linearGradient>'
        return f"url(#{key})"

    def gradient_pair(self, name: str):
        if name in self.comparisons:
            pair = self.comparisons[name]
            return pair.ink, pair.stops
        if name == self.default_ramp:
            return self.tokens.ink_on_accent, self.tokens.hero_gradient_stops
        return ramp(name)

    def grad(self, name: str | None = None, white: bool = False):
        name = name or self.palette
        ink, colors = self.gradient_pair(name)
        return self.linear(f"{name}-{int(white)}", colors, gradient_coords(38)), ink

    def shadow(self, size: float = 64) -> str:
        key = f"shade-{round(size * 100)}"
        t = self.tokens
        self.defs[key] = (
            f'<filter id="{key}" x="-60%" y="-60%" width="220%" height="230%">'
            f'<feDropShadow dx="0" dy="{size * 0.04:g}" stdDeviation="{size * 0.048:g}" '
            f'flood-color="{t.shadow_svg_color}" flood-opacity="{t.shadow_svg_opacity:g}"/>'
            f"</filter>"
        )
        return f'filter="url(#{key})"'

    def finish(self, w: float, h: float, body: str, slot: str = "page", *, transparent: bool = False) -> str:
        bg = "" if transparent else rect(0, 0, w, h, self.bg)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" '
            f'viewBox="0 0 {w:g} {h:g}"><defs>{"".join(self.defs.values())}</defs>{bg}{body}</svg>'
        )
        return namespace_svg_ids(svg, slot)

    def _glass_shell(self, x: float, y: float, size: float, rim: str) -> str:
        t, p = self.tokens, self.paints
        self.defs["glass-bloom"] = (
            '<radialGradient id="glass-bloom" cx="24%" cy="16%" r="82%">'
            f'<stop offset="0" stop-color="{t.brand_primary}" stop-opacity="{0.42 if p.dark else 0.24}"/>'
            f'<stop offset="0.58" stop-color="{t.brand_secondary}" stop-opacity="{0.14 if p.dark else 0.08}"/>'
            f'<stop offset="1" stop-color="{t.accent_highlight}" stop-opacity="0"/>'
            "</radialGradient>"
        )
        radius = size * 0.31
        border_opacity = "0.24" if p.dark else "0.22"
        base = rect(
            x, y, size, size, p.paper, radius,
            f'fill-opacity="{p.glass_alpha:g}" stroke="{t.brand_primary}" stroke-opacity="{border_opacity}" stroke-width="1"',
        )
        bloom = rect(x, y, size, size, "url(#glass-bloom)", radius)
        inset = rect(x + 0.6, y + 0.6, size - 1.2, size - 1.2, "none", max(1.0, radius - 0.6), f'stroke="{rim}" stroke-width="1"')
        return base + bloom + inset

    def icon(self, uid: str, x: float, y: float, size: float, variant: str, sw: float = 2, foreground: str | None = None) -> str:
        if variant not in ICONS or size <= 0:
            raise ValueError("Invalid icon style or size")
        item = source_icon(self.cat, uid)
        self.used.add(uid.split("/")[0])
        source = COMPOSITES[uid][0] if uid in COMPOSITES else uid
        unit = int(float(self.cat.metadata[source]["viewBox"].split()[2]))
        t, p = self.tokens, self.paints
        ink = foreground or self.ink
        boxed = variant in ("gradient-badge", "glass-pill", "tinted-squircle")
        s = size * (0.54 if boxed else 0.78)
        body = ""

        def glyph(color: str, weight: float = sw, *, fill: str | None = None, outline: bool = False) -> str:
            svg = normalize_stroke_width(paint(item, color), unit, s, weight)
            if uid in COMPOSITES:
                svg = svg.replace(
                    f'scale(.5)" stroke-width="{weight * unit / s:.7f}"',
                    f'scale(.5)" stroke-width="{2 * weight * unit / s:.7f}"',
                )
            if fill:
                svg = svg.replace('fill="none"', f'fill="{fill}" fill-opacity=".20"', 1)
            if outline and "stroke-width=" not in svg:
                svg = svg.replace(
                    "<svg",
                    f'<svg stroke="{color}" stroke-linejoin="round" stroke-width="{weight * unit / s:g}"',
                    1,
                )
            return frame(svg, x + (size - s) / 2, y + (size - s) / 2, s)

        if variant == "gradient-stroke":
            colors = p.stroke
            if (
                self.palette == self.default_ramp
                and min_gradient_contrast(self.bg, list(t.hero_gradient_stops)) < 3.0
                and contrast_ratio(t.ink_on_accent, self.bg) >= 3.0
            ):
                colors = t.hero_gradient_stops
                body = glyph(t.ink_on_accent, sw * 1.48, outline=True)
            elif self.palette != self.default_ramp:
                colors = stroke_colors(self.gradient_pair(self.palette)[1], self.bg, self.ink)
            coords = f'gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{unit}" y2="{unit}"'
            ink = self.linear(f"stroke-{self.palette}-{unit}", colors, coords)

        elif variant == "duotone-soft":
            if 'opacity="0.2"' in item.svg:
                return glyph(ink).replace('opacity="0.2"', f'fill="{t.brand_primary}" opacity=".20"')
            if "stroke-width=" in item.svg:
                return glyph(ink, fill=t.brand_primary)
            return (
                f'<g opacity=".20" transform="translate({size * 0.036:g} {size * 0.04:g})">'
                + glyph(t.brand_primary)
                + "</g>"
                + glyph(ink)
            )

        elif variant in ("gradient-badge", "glass-pill"):
            rim = self.linear(
                "rim-light" if p.dark else "rim-bright",
                (p.paper, p.paper, p.paper),
                gradient_coords(90),
                (0.72, 0.16, 0.02) if p.dark else (0.88, 0.22, 0.03),
            )
            if variant == "glass-pill":
                body = self._glass_shell(x, y, size, rim)
                ink = foreground or p.glass_ink
            else:
                g, auto_ink = self.grad()
                ink = foreground or auto_ink
                self.defs["badge-sheen"] = (
                    '<radialGradient id="badge-sheen" cx="28%" cy="14%" r="68%">'
                    '<stop offset="0" stop-color="#FFFFFF" stop-opacity=".28"/>'
                    '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>'
                    "</radialGradient>"
                )
                outer = squircle(x, y, size)
                inset = squircle(x + 0.65, y + 0.65, size - 1.3)
                body = (
                    f'<path d="{outer}" fill="{g}" {self.shadow(size)}/>'
                    f'<path d="{outer}" fill="url(#badge-sheen)"/>'
                    f'<path d="{inset}" fill="none" stroke="{rim}" stroke-width="1"/>'
                )

        elif variant == "tinted-squircle":
            ink = foreground or t.brand_primary
            body = (
                f'<path d="{squircle(x, y, size)}" fill="{t.surface_tinted}" '
                f'stroke="{t.brand_primary}" stroke-opacity=".16" stroke-width="1"/>'
            )
            if contrast_ratio(ink, t.surface_tinted) < 3.0:
                body += glyph(t.ink_primary, sw * 1.48, outline=True)

        elif variant == "sticker-pop":
            edge = glyph(p.sticker_edge, sw + size * 0.16, outline=True)
            lining = ""
            if self.dark:
                lining = glyph(self.bg, sw + size * 0.088, outline=True)
            elif contrast_ratio(t.brand_primary, p.paper) < 3.0:
                lining = glyph(t.ink_primary, sw * 1.52, outline=True)
            mark_color = foreground or (p.sticker_ink if self.dark else t.brand_primary)
            return (
                f'<g transform="rotate(-3 {x + size / 2:g} {y + size / 2:g})">'
                f'<g {self.shadow(size)}>{edge}</g>{lining}{glyph(mark_color)}</g>'
            )

        elif variant == "editorial-ink":
            dot_x = x + size * 0.76
            dot_y = y + size * 0.24
            dot_r = size * 0.145
            body = (
                circle(dot_x, dot_y, dot_r, t.accent_highlight, 0.85)
                + f'<circle cx="{dot_x:g}" cy="{dot_y:g}" r="{dot_r * 1.38:g}" '
                  f'fill="none" stroke="{t.accent_highlight}" stroke-opacity=".28" stroke-width="1"/>'
            )

        return body + glyph(ink)

    def combine(self, ids, kind: str) -> str:
        nodes, connectors = topology(kind, len(ids))
        body = (
            f'<g stroke="{self.accent}" stroke-width="2" fill="none" '
            f'stroke-linecap="round" stroke-linejoin="round">{connectors}</g>'
        )
        for uid, (x, y, s) in zip(ids, nodes):
            body += self.icon(uid, x - s / 2, y - s / 2, s, "minimal-line")
        return body


def rect(x: float, y: float, w: float, h: float, fill: str, r: float = 0, extra: str = "") -> str:
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}" rx="{r:g}" {extra}/>'


def circle(x: float, y: float, r: float, fill: str, opacity: float = 1) -> str:
    return f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}" opacity="{opacity:g}"/>'


def text(x: float, y: float, value: str, size: float, color: str, bold: int = 400) -> str:
    return (
        f'<text x="{x:g}" y="{y:g}" font-family="{FONT}" font-size="{size:g}" '
        f'font-weight="{bold}" fill="{color}">{escape(value)}</text>'
    )


_measure_lines = lru_cache(maxsize=512)(wrap_text)


def lines(x: float, y: float, value: str, width: float, size: float, color: str, count: int = 4, bold: int = 400) -> str:
    data = _measure_lines(value, width, size, count)
    if data["truncated"]:
        raise ValueError("text exceeds component; increase width or shorten copy")
    return "".join(text(x, y + i * size * 1.5, s, size, color, bold) for i, s in enumerate(data["lines"]))
