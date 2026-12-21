"""Serialize ThemeTokens v3 into three-tier CSS (fonts + primitives + theme vars), JSON/DTCG, and OOXML DrawingML theme XML."""
from dataclasses import asdict
import json
from xml.etree import ElementTree as ET

from ..fonts import get_vault
from .color import hex_to_srgb, luminance
from .primitives import emit_primitives_css


def css(
    theme,
    selector: str = ":root",
    *,
    include_primitives: bool = True,
    include_fonts: bool = True,
) -> str:
    sections: list[str] = []
    if include_fonts and getattr(theme, "required_fonts", ()):
        font_css = get_vault().render_font_face_css(theme.required_fonts)
        if font_css.strip():
            sections.append(font_css.strip())

    if include_primitives:
        dark = luminance(hex_to_srgb(theme.canvas_bg)) < 0.20
        sections.append(emit_primitives_css(dark=dark, selector=selector))

    lines = [f"{selector} {{"]

    def emit(key, value):
        key = key.replace("_", "-")
        if key == "required-fonts":
            return
        if isinstance(value, dict):
            for name, child in value.items():
                emit(f"{key}-{name}", child)
            return
        if isinstance(value, tuple):
            for i, child in enumerate(value):
                emit(f"{key}-{i}", child)
            value = ", ".join(map(str, value))
        elif key.startswith("type-scale-") or key in ("radius-card", "radius-pill"):
            value = f"{value}px"
        lines.append(f"  --{key}: {value};")

    for key, value in asdict(theme).items():
        emit(key, value)

    # Clean semantic aliases for neutral 1-12 and categorical data palette 0-5
    for step, color in getattr(theme, "neutral_scale", {}).items():
        lines.append(f"  --neutral-{step}: {color};")
    for idx, color in enumerate(getattr(theme, "data_palette", ())):
        lines.append(f"  --data-{idx}: {color};")

    lines.append("  --hero-gradient: linear-gradient(125deg, var(--hero-gradient-stops));")
    lines.append("  --subtle-gradient: linear-gradient(135deg, var(--subtle-surface-gradient));")
    lines.append("  --compare-a-gradient: linear-gradient(135deg, var(--compare-a-tokens-stops));")
    lines.append("  --compare-b-gradient: linear-gradient(135deg, var(--compare-b-tokens-stops));")
    lines.append("}")
    sections.append("\n".join(lines))
    return "\n\n".join(sections)


def pptx_theme(t) -> str:
    """Emit a standalone OOXML DrawingML theme part including required format lists."""
    root = ET.Element(
        "a:theme",
        {"xmlns:a": "http://schemas.openxmlformats.org/drawingml/2006/main", "name": t.name},
    )
    child = ET.SubElement
    elements = child(root, "a:themeElements")
    colors = child(elements, "a:clrScheme", name=t.name)
    pair = sorted((t.ink_primary, t.surface_bg), key=lambda x: int(x[1:3], 16))
    alt = sorted((t.ink_secondary, t.canvas_bg), key=lambda x: int(x[1:3], 16))
    slots = "dk1 lt1 dk2 lt2 accent1 accent2 accent3 accent4 accent5 accent6 hlink folHlink"
    values = (
        *pair,
        *alt,
        t.brand_primary,
        t.brand_secondary,
        t.accent_highlight,
        t.semantic_positive,
        t.semantic_warning,
        t.semantic_danger,
        t.brand_primary,
        t.brand_secondary,
    )
    for slot, value in zip(slots.split(), values):
        child(child(colors, "a:" + slot), "a:srgbClr", val=value[1:])

    fonts = child(elements, "a:fontScheme", name=t.name)
    for tag, stack in (("majorFont", t.font_display), ("minorFont", t.font_body)):
        font = child(fonts, "a:" + tag)
        latin_name = stack.split(",")[0].strip().strip('"').strip("'")
        child(font, "a:latin", typeface=latin_name)
        child(font, "a:ea", typeface="SimSun" if "SimSun" in stack or "FangSong" in stack else "Microsoft YaHei")
        child(font, "a:cs", typeface="Arial")

    fmt = child(elements, "a:fmtScheme", name=t.name)
    for tag in ("fillStyleLst", "lnStyleLst", "effectStyleLst", "bgFillStyleLst"):
        group = child(fmt, "a:" + tag)
        for i in range(3):
            if tag == "effectStyleLst":
                child(child(group, "a:effectStyle"), "a:effectLst")
                continue
            parent = child(group, "a:ln", w=str(12700 * (i + 1))) if tag == "lnStyleLst" else group
            color = child(child(parent, "a:solidFill"), "a:schemeClr", val="phClr")
            if i:
                child(color, "a:tint", val=str(100000 - 20000 * i))
    return ET.tostring(root, encoding="unicode")


def json_tokens(theme, *, format: str = "flat") -> str:
    """Serialize ThemeTokens into flat JSON or W3C DTCG 2025.10 token JSON."""
    fmt = (format or "flat").strip().lower()
    if fmt == "flat":
        return json.dumps(asdict(theme), ensure_ascii=False, indent=2)
    if fmt != "dtcg":
        raise ValueError(f"Unsupported token JSON format: {format!r}. Use 'flat' or 'dtcg'.")

    def _tok(value, ttype: str, desc: str = "") -> dict:
        item = {"$value": value, "$type": ttype}
        if desc:
            item["$description"] = desc
        return item

    def _font_stack_list(stack: str) -> list[str]:
        return [p.strip().strip("'\"") for p in str(stack or "").split(",") if p.strip()]

    dtcg = {
        "$schema": "https://design-tokens.github.io/community-group/format/2025.10/schema.json",
        "$description": f"IconCraft ThemeTokens exported as W3C DTCG 2025.10 ({theme.name})",
        "meta": {
            "theme": _tok(theme.name, "string"),
            "fontMode": _tok(getattr(theme, "font_mode", "modern-tech"), "string"),
            "requiredFonts": _tok(list(getattr(theme, "required_fonts", ())), "string"),
        },
        "color": {
            "surface": {
                "canvas": _tok(theme.canvas_bg, "color"),
                "base": _tok(theme.surface_bg, "color"),
                "elevated": _tok(theme.surface_elevated, "color"),
                "tinted": _tok(theme.surface_tinted, "color"),
                "glass": _tok(theme.surface_glass, "color"),
            },
            "ink": {
                "primary": _tok(theme.ink_primary, "color"),
                "secondary": _tok(theme.ink_secondary, "color"),
                "muted": _tok(theme.ink_muted, "color"),
                "mutedOnCanvas": _tok(theme.ink_muted_on_canvas, "color"),
                "onAccent": _tok(theme.ink_on_accent, "color"),
            },
            "brand": {
                "primary": _tok(theme.brand_primary, "color"),
                "secondary": _tok(theme.brand_secondary, "color"),
                "accentHighlight": _tok(theme.accent_highlight, "color"),
            },
            "semantic": {
                "positive": _tok(theme.semantic_positive, "color"),
                "warning": _tok(theme.semantic_warning, "color"),
                "danger": _tok(theme.semantic_danger, "color"),
                "info": _tok(getattr(theme, "semantic_info", "#0090FF"), "color"),
            },
            "border": {
                "hairline": _tok(theme.border_hairline, "color"),
                "strong": _tok(theme.border_strong, "color"),
                "highlightTop": _tok(theme.border_highlight_top, "color"),
            },
            "neutral": {
                str(step): _tok(color, "color")
                for step, color in getattr(theme, "neutral_scale", {}).items()
            },
            "data": {
                str(idx): _tok(color, "color")
                for idx, color in enumerate(getattr(theme, "data_palette", ()))
            },
        },
        "dimension": {
            "radius": {
                "card": _tok({"value": theme.radius_card, "unit": "px"}, "dimension"),
                "pill": _tok({"value": theme.radius_pill, "unit": "px"}, "dimension"),
            },
        },
        "fontFamily": {
            "display": _tok(_font_stack_list(theme.font_display), "fontFamily"),
            "heading": _tok(_font_stack_list(getattr(theme, "font_heading", "") or theme.font_display), "fontFamily"),
            "body": _tok(_font_stack_list(theme.font_body), "fontFamily"),
            "accent": _tok(_font_stack_list(getattr(theme, "font_accent", "") or theme.font_display), "fontFamily"),
            "mono": _tok(_font_stack_list(theme.font_mono_num), "fontFamily"),
        },
        "typography": {
            "scale": {
                str(k): _tok({"value": float(v), "unit": "px"}, "dimension")
                for k, v in (theme.type_scale or {}).items()
            },
            "trackingDisplay": _tok(theme.tracking_display, "string"),
            "trackingEyebrow": _tok(theme.tracking_eyebrow, "string"),
        },
        "shadow": {
            "card": _tok(theme.shadow_card, "string"),
            "badge": _tok(theme.shadow_badge, "string"),
        },
    }
    return json.dumps(dtcg, ensure_ascii=False, indent=2)

