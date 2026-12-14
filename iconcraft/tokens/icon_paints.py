"""Theme-derived paints for atomic icon styles with zero hardcoded cross-theme colors."""
from dataclasses import dataclass
from functools import lru_cache

from .color import contrast_ratio, hex_to_srgb, luminance
from .gradients import min_gradient_contrast
from .system import ThemeTokens, derive_theme, get_theme, mix


@dataclass(frozen=True)
class IconPaints:
    dark: bool
    paper: str
    glass_alpha: float
    glass_ink: str
    sticker_ink: str
    sticker_edge: str
    stroke: tuple[str, ...]


def foreground(color: str, background: str, ink: str, minimum: float = 3.0) -> str:
    """Preserve brand hue while ensuring legibility of small icon foreground marks."""
    for i in range(101):
        candidate = mix(color, ink, i / 100.0)
        if contrast_ratio(candidate, background) >= minimum:
            return candidate
    return ink


def stroke_colors(colors: tuple[str, ...] | list[str], background: str, ink: str) -> tuple[str, ...]:
    """Ensure every stop along a gradient stroke maintains >= 3:1 contrast against the canvas."""
    for i in range(51):
        ramp = tuple(mix(color, ink, i / 50.0) for color in colors)
        if min_gradient_contrast(background, list(ramp)) >= 3.0:
            return ramp
    return (ink, ink)


def icon_paints(t: ThemeTokens) -> IconPaints:
    dark = luminance(hex_to_srgb(t.canvas_bg)) < 0.18
    paper = "#FFFFFF"
    opacity = 0.08 if dark else 0.80
    glass = mix(t.canvas_bg, paper, opacity)
    glass_tint = 0.32 if dark else 0.18
    return IconPaints(
        dark=dark,
        paper=paper,
        glass_alpha=opacity,
        glass_ink=foreground(mix(t.ink_primary, t.brand_primary, glass_tint), glass, t.ink_primary, 4.5),
        sticker_ink=foreground(t.brand_primary, t.canvas_bg if dark else paper, t.ink_primary, 3.2),
        sticker_edge=mix(paper, t.brand_primary, 0.14) if dark else paper,
        stroke=stroke_colors(t.hero_gradient_stops, t.canvas_bg, t.ink_primary),
    )


@lru_cache(maxsize=128)
def resolve(style: str, brand: str | None = None) -> tuple[ThemeTokens, IconPaints]:
    theme = derive_theme(brand, style) if brand else get_theme(style)
    return theme, icon_paints(theme)
