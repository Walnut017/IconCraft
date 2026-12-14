"""Serialize ThemeTokens into CSS custom properties and OOXML DrawingML theme XML."""
from dataclasses import asdict
from xml.etree import ElementTree as ET


def css(theme, selector: str = ":root") -> str:
    lines = [f"{selector} {{"]

    def emit(key, value):
        key = key.replace("_", "-")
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

    lines.append("  --hero-gradient: linear-gradient(125deg, var(--hero-gradient-stops));")
    lines.append("  --subtle-gradient: linear-gradient(135deg, var(--subtle-surface-gradient));")
    lines.append("  --compare-a-gradient: linear-gradient(135deg, var(--compare-a-tokens-stops));")
    lines.append("  --compare-b-gradient: linear-gradient(135deg, var(--compare-b-tokens-stops));")
    lines.append("}")
    return "\n".join(lines)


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
        child(font, "a:ea", typeface="SimSun" if "SimSun" in stack else "Microsoft YaHei")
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
