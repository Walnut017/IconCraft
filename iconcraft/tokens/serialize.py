"""Serialize ThemeTokens v3 into three-tier CSS (fonts + primitives + theme vars) and OOXML DrawingML theme XML."""
from dataclasses import asdict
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
