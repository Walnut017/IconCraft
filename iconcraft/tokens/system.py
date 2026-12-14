"""Eight-dimensional ThemeTokens system, 8 calibrated themes, and arbitrary brand derivation."""
from dataclasses import dataclass
from functools import lru_cache
import math

from .color import contrast_ratio, from_lch, hex_to_srgb, lch, luminance, srgb_to_hex
from .gradients import min_gradient_contrast, pick_accessible_ink_smart, stops


@dataclass(frozen=True)
class CompareTokens:
    stops: tuple[str, ...]
    ink: str


@dataclass(frozen=True)
class ThemeTokens:
    name: str
    # 1. Surface Ladder (5 levels)
    canvas_bg: str
    surface_bg: str
    surface_elevated: str
    surface_tinted: str
    surface_glass: str
    # 2. Ink Hierarchy (4 levels + safe muted on tinted/canvas)
    ink_primary: str
    ink_secondary: str
    ink_muted: str
    ink_muted_on_canvas: str
    ink_on_accent: str
    # 3. Brand & Gradients
    brand_primary: str
    brand_secondary: str
    accent_highlight: str
    hero_gradient_stops: tuple[str, ...]
    subtle_surface_gradient: tuple[str, ...]
    ambient_glow_colors: tuple[str, ...]
    # 4. Semantic & Theme-harmonized Comparison
    semantic_positive: str
    semantic_warning: str
    semantic_danger: str
    compare_a_tokens: CompareTokens
    compare_b_tokens: CompareTokens
    # 5. Borders & Multi-layer Physical Shadows
    border_hairline: str
    border_strong: str
    border_highlight_top: str
    shadow_card: str
    shadow_badge: str
    shadow_svg_color: str
    shadow_svg_opacity: float
    # 6. Geometry & Typography Scale
    radius_card: int
    radius_pill: int
    radius_badge_mode: str
    font_display: str
    font_body: str
    font_mono_num: str
    type_scale: dict[str, float]
    tracking_display: str = "-0.025em"
    tracking_eyebrow: str = "0.08em"
    # 7. 60-30-10 Color Discipline Quotas
    max_accent_area_ratio: float = 0.18
    target_whitespace_range: tuple[float, float] = (0.32, 0.48)


@dataclass(frozen=True)
class Recipe:
    canvas: str
    surface: str
    elevated: str
    brand: str
    neighbor: str
    accent: str
    radius: int
    mode: str = "rounded"
    ink: str = "#14161F"
    secondary: str = "#475569"
    muted: str = "#64748B"
    edge: str = ""
    highlight_top: str = ""


_NIGHT = dict(
    ink="#F8FAFC",
    secondary="#CBD5E1",
    muted="#94A3B8",
    edge="rgba(255,255,255,0.09)",
)

RECIPES: dict[str, Recipe] = {
    "apple-minimal": Recipe(
        "#F5F7FA", "#FFFFFF", "#FCFDFF",
        "#2563EB", "#4F46E5", "#0284C7",
        24, "squircle",
        ink="#0F172A", secondary="#475569", muted="#64748B",
        highlight_top="rgba(255,255,255,0.85)",
    ),
    "linear-dark": Recipe(
        "#090C14", "#111625", "#171E31",
        "#818CF8", "#C084FC", "#38BDF8",
        16, "rounded",
        highlight_top="rgba(129,140,248,0.35)",
        **_NIGHT,
    ),
    "editorial-warm": Recipe(
        "#F7F3EC", "#FFFDF9", "#FFFFFF",
        "#C2410C", "#9A3412", "#C2410C",
        10, "sharp",
        ink="#1C1917", secondary="#57534E", muted="#78716C",
        edge="#E6DEC8",
        highlight_top="rgba(255,255,255,0.8)",
    ),
    "consulting-pro": Recipe(
        "#FFFFFF", "#F4F6F9", "#FAFBFD",
        "#0F3A66", "#1D5B94", "#B45309",
        6, "sharp",
        ink="#0F253D", secondary="#334E68", muted="#52687E",
        edge="#DCE3EC",
        highlight_top="rgba(255,255,255,0.9)",
    ),
    "xiaohongshu-pop": Recipe(
        "#FFFBF7", "#FFFFFF", "#FFF5F1",
        "#FF6B8B", "#FF9E6D", "#A78BFA",
        28, "squircle",
        ink="#1F172A", secondary="#5B4659", muted="#7E657A",
        edge="#F5E4DF",
        highlight_top="rgba(255,255,255,0.85)",
    ),
    "glass-aurora": Recipe(
        "#0B1120", "#111C33", "#182744",
        "#06B6D4", "#3B82F6", "#A855F7",
        24, "squircle",
        highlight_top="rgba(255,255,255,0.22)",
        **_NIGHT,
    ),
    "gov-classic": Recipe(
        "#F9FAFB", "#FFFFFF", "#FFFDF8",
        "#991B1B", "#B91C1C", "#1E3A8A",
        4, "sharp",
        ink="#1F2430", secondary="#465063", muted="#606B7E",
        edge="#C8B08A",
        highlight_top="rgba(255,255,255,0.9)",
    ),
    "neo-brutal": Recipe(
        "#FFFDF0", "#FFFFFF", "#FFF9D9",
        "#FDE047", "#FB923C", "#6D28D9",
        8, "sharp",
        ink="#18181B", secondary="#3F3D38", muted="#68635A",
        edge="#18181B",
        highlight_top="rgba(255,255,255,0.8)",
    ),
}

FONT_SANS = (
    '"Inter", -apple-system, BlinkMacSystemFont, "SF Pro Display", '
    '"PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif'
)
FONT_SERIF = (
    '"Newsreader", Georgia, "Songti SC", "Noto Serif CJK SC", "SimSun", serif'
)
FONT_MONO = (
    '"JetBrains Mono", "SF Mono", "SFMono-Regular", Consolas, '
    '"Noto Sans Mono CJK SC", monospace'
)


def mix(base: str, tint: str, amount: float) -> str:
    a, b = hex_to_srgb(base), hex_to_srgb(tint)
    return srgb_to_hex(tuple(x + (y - x) * amount for x, y in zip(a, b)))


def rgba(color: str, opacity: float) -> str:
    r, g, b = (round(x * 255) for x in hex_to_srgb(color))
    return f"rgba({r},{g},{b},{opacity:g})"


def readable(ink: str, primary: str, backgrounds: tuple[str, ...], minimum: float = 4.5) -> str:
    for i in range(101):
        candidate = mix(ink, primary, i / 100.0)
        if min(contrast_ratio(candidate, bg) for bg in backgrounds) >= minimum:
            return candidate
    raise ValueError("Insufficient reading contrast")


def adjacent(brand: str) -> tuple[str, str, list[str]]:
    """Derive a harmonious neighbor color (+18°..+32° OKLCH hue shift) preserving brand chroma."""
    light, chroma, hue = lch(brand)
    if chroma < 1e-6:
        hue, chroma = math.radians(230), 0.035
    direction = 1 if light < 0.55 else -1
    for degree in (24, 21, 28, 18, 32):
        for shift in (0.045 * direction, 0.0, -0.045 * direction, 0.09 * direction):
            other = from_lch(max(0.04, min(0.96, light + shift)), chroma, hue + math.radians(degree))
            try:
                ink, ramp = pick_accessible_ink_smart(stops(brand, other))
            except ValueError:
                continue
            if ramp[0] == brand:
                return other, ink, ramp
    raise ValueError(f"Unable to preserve brand color {brand}")


def derive_theme(brand_hex: str, mood: str = "apple-minimal") -> ThemeTokens:
    """Derive a full 8-dimensional ThemeTokens system from any arbitrary hex brand color."""
    if mood not in RECIPES:
        raise ValueError(f"Unknown mood theme: {mood}")
    normalized = srgb_to_hex(hex_to_srgb(brand_hex))
    return _build(mood, normalized)


@lru_cache(maxsize=32)
def get_theme(name: str) -> ThemeTokens:
    if name not in RECIPES:
        raise ValueError(f"Unknown theme: {name}")
    return _build(name, None)


def _build(name: str, custom: str | None) -> ThemeTokens:
    r = RECIPES[name]
    brand = custom or r.brand
    dark = luminance(hex_to_srgb(r.canvas)) < 0.20
    _, chroma, hue = lch(brand)
    if chroma < 1e-6:
        hue = math.radians(230)

    if custom:
        neighbor, on, hero = adjacent(brand)
        accent = from_lch(0.76 if dark else 0.56, max(0.14, min(0.20, chroma or 0.15)), hue + math.radians(155))
    else:
        neighbor, accent = r.neighbor, r.accent
        on, hero = pick_accessible_ink_smart(stops(brand, neighbor))
        if not dark and min_gradient_contrast(r.ink, hero) >= 4.5:
            on = r.ink

    def tone(base: str, strength: float) -> str:
        return mix(base, brand, strength) if custom else base

    canvas = tone(r.canvas, 0.03)
    surface = tone(r.surface, 0.02)
    elevated = tone(r.elevated, 0.04)
    subtle = (mix(surface, brand, 0.03), mix(surface, neighbor, 0.07))
    tinted = mix(surface, brand, 0.045 if custom else 0.06)
    primary = tone(r.ink, 0.03)
    backgrounds = (canvas, surface, elevated, tinted, *subtle)

    secondary = readable(tone(r.secondary, 0.04), primary, backgrounds)
    safe_muted = readable(tone(r.muted, 0.04), primary, backgrounds)
    muted = r.muted if (not custom and name == "apple-minimal") else safe_muted

    # Guarantee strict 3-tier ink separation (ink_primary != ink_secondary != ink_muted).
    if secondary == primary:
        secondary = mix(primary, canvas, 0.24)
    if muted in (primary, secondary):
        muted = mix(secondary, canvas, 0.16)
        if contrast_ratio(muted, surface) < 4.5:
            muted = safe_muted

    glass = rgba(tone("#FFFFFF", 0.04), 0.07 if dark else 0.78)
    glow = (brand, "#3B82F6", accent) if (not custom and name == "glass-aurora") else (brand, neighbor, accent)

    compare_a = CompareTokens((surface, tinted), primary)
    if not custom and name == "xiaohongshu-pop":
        compare_b = CompareTokens(tuple(stops("#A78BFA", "#F472B6")), primary)
    else:
        compare_b = CompareTokens(tuple(hero), on)

    shade = mix(canvas if dark else primary, brand, 0.22)
    shadow_card = (
        f"0 1px 2px {rgba(shade, 0.26 if dark else 0.04)}, "
        f"0 8px 24px -4px {rgba(shade, 0.36 if dark else 0.08)}, "
        f"0 20px 40px -12px {rgba(shade, 0.28 if dark else 0.06)}"
    )
    shadow_badge = (
        f"0 2px 6px {rgba(brand, 0.22)}, "
        f"0 10px 24px -6px {rgba(brand, 0.34)}"
    )

    border_hairline = (r.edge if not custom else "") or (
        rgba("#FFFFFF", 0.09) if dark else mix(surface, primary, 0.12)
    )
    border_strong = rgba("#FFFFFF", 0.20) if dark else mix(surface, primary, 0.28)
    border_highlight_top = (
        r.highlight_top if (not custom and r.highlight_top) else rgba(brand if dark else "#FFFFFF", 0.35 if dark else 0.85)
    )

    serif = name in ("editorial-warm", "gov-classic")
    return ThemeTokens(
        name=name,
        canvas_bg=canvas,
        surface_bg=surface,
        surface_elevated=elevated,
        surface_tinted=tinted,
        surface_glass=glass,
        ink_primary=primary,
        ink_secondary=secondary,
        ink_muted=muted,
        ink_muted_on_canvas=safe_muted,
        ink_on_accent=on,
        brand_primary=brand,
        brand_secondary=neighbor,
        accent_highlight=accent,
        hero_gradient_stops=tuple(hero),
        subtle_surface_gradient=subtle,
        ambient_glow_colors=glow,
        semantic_positive=mix("#16A34A" if not dark else "#34D399", brand, 0.12),
        semantic_warning=mix("#D97706" if not dark else "#FBBF24", brand, 0.12),
        semantic_danger=mix("#DC2626" if not dark else "#F87171", brand, 0.12),
        compare_a_tokens=compare_a,
        compare_b_tokens=compare_b,
        border_hairline=border_hairline,
        border_strong=border_strong,
        border_highlight_top=border_highlight_top,
        shadow_card=shadow_card,
        shadow_badge=shadow_badge,
        shadow_svg_color=shade,
        shadow_svg_opacity=0.22 if dark else 0.14,
        radius_card=r.radius,
        radius_pill=999,
        radius_badge_mode=r.mode,
        font_display=FONT_SERIF if serif else FONT_SANS,
        font_body=FONT_SANS,
        font_mono_num=FONT_MONO,
        type_scale={"display": 44, "h1": 32, "h2": 22, "body": 14.5, "caption": 12, "metric": 42},
        tracking_display="-0.025em",
        tracking_eyebrow="0.08em",
        max_accent_area_ratio=0.10 if name == "editorial-warm" else 0.18,
        target_whitespace_range=(0.32, 0.48),
    )
