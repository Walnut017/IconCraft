"""Full-featured DesignSpec v2 -> modern offline HTML/CSS page compiler."""
import re

from ..catalog import Catalog
from ..search import rank
from ..tokens.palettes import PALETTES
from ..tokens.system import derive_theme, get_theme
from .components import CSS as COMPONENT_CSS, icon, textbox
from .css_tokens import document
from .layouts import CSS as LAYOUT_CSS, page_header, render_layout

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _resolve_theme_and_brand(spec: dict, brand_override: str | None = None):
    style = spec["style"]
    font_mode = spec.get("font_mode")
    brand = brand_override or spec.get("brand")
    palette = spec.get("palette", "auto")
    if not brand and isinstance(palette, str):
        if _HEX_RE.fullmatch(palette.strip()):
            brand = palette.strip().upper()
        elif palette != "auto" and palette in PALETTES:
            brand = "#" + PALETTES[palette].split()[0]
        elif palette != "auto":
            raise ValueError(f"Unsupported palette value for HTML engine: {palette}")
    theme = derive_theme(brand, style, font_mode=font_mode) if brand else get_theme(style, font_mode=font_mode)
    return theme, brand


def _resolve_icon_uid(cat: Catalog, item: dict, domain: str) -> str | None:
    if item.get("icon"):
        return item["icon"]
    query = item.get("metaphor_hint") or item.get("label")
    if not query:
        return None
    try:
        res = rank(cat, query, family="all", domain=domain, top=1)
        if res.get("candidates"):
            return res["candidates"][0]["id"]
    except Exception:
        return None
    return None


def render_spec_with_meta(spec: dict, *, brand: str | None = None, cat: Catalog | None = None) -> tuple[str, dict]:
    """Compile any valid DesignSpec v2 into self-contained HTML while honoring every field."""
    catalog = cat or Catalog()
    theme, resolved_brand = _resolve_theme_and_brand(spec, brand_override=brand)
    style = spec["style"]
    scene = spec.get("scene", "ppt")
    surface_mode = spec.get("surface_mode", "light")
    requested_layout = spec.get("layout", "auto")
    icon_style = spec.get("icon_style", "auto")
    textbox_style = spec.get("textbox_style", "auto")
    header_variant = spec.get("header", "number")
    domain = spec.get("domain", "")

    used_packs: set[str] = set()
    resolved_items: list[dict] = []
    for item in spec["items"]:
        enriched = dict(item)
        uid = _resolve_icon_uid(catalog, enriched, domain)
        if uid:
            enriched["icon"] = uid
            used_packs.add(uid.split("/")[0])
        resolved_items.append(enriched)

    if requested_layout == "auto":
        if all(it.get("metric") for it in resolved_items):
            layout_kind = "kpi-dashboard"
        elif scene == "wechat":
            layout_kind = "editorial-stack"
        else:
            layout_kind = "bento"
    elif requested_layout == "kpi-strip":
        layout_kind = "kpi-dashboard"
    else:
        layout_kind = requested_layout

    if textbox_style != "auto":
        blocks = []
        for idx, item in enumerate(resolved_items):
            glyph = (
                icon(
                    style,
                    item["icon"],
                    style="tinted-squircle" if icon_style == "auto" else icon_style,
                    slot=f"craftbox-{idx}",
                    brand=resolved_brand,
                    size=48,
                    cat=catalog,
                )
                if item.get("icon")
                else ""
            )
            blocks.append(
                textbox(
                    textbox_style,
                    item["label"],
                    item.get("description", ""),
                    theme=style,
                    eyebrow=item.get("eyebrow") or item.get("tag", ""),
                    metric=item.get("metric", ""),
                    trend=item.get("trend", ""),
                    icon_svg=glyph,
                    author=item.get("author", "ICONCRAFT / BRIEF"),
                    brand=resolved_brand,
                    slot=f"craftbox-{idx}",
                )
            )
        content = '<div class="stack">' + "".join(blocks) + "</div>"
    else:
        content = render_layout(
            layout_kind,
            resolved_items,
            theme=style,
            brand=resolved_brand,
            icon_style=icon_style,
            slot="craft",
            cat=catalog,
        )

    page_classes = ["page", f"scene-{scene}", f"mode-{surface_mode}"]
    if spec.get("ambient_glow", True):
        page_classes.append("mesh")
    if spec.get("dot_grid", False):
        page_classes.append("dot-grid")
    if spec.get("card_elevation") is False and "card_elevation" in spec:
        page_classes.append("no-elevation")

    header_icon = ""
    if header_variant == "icon":
        first_uid = resolved_items[0].get("icon") or "lucide/sparkles"
        used_packs.add(first_uid.split("/")[0])
        header_icon = icon(style, first_uid, style="gradient-badge", slot="craft-head", brand=resolved_brand, size=40, cat=catalog)

    kicker = f"{scene.upper()} · {style.upper()}"
    head = page_header(
        kicker,
        spec["title"],
        spec.get("subtitle", ""),
        variant=header_variant,
        number="01",
        icon_svg=header_icon,
    )

    extra_css = COMPONENT_CSS + LAYOUT_CSS
    if surface_mode == "transparent":
        extra_css += "\nhtml, body { background: transparent !important; }\n"

    body = f'<main class="{" ".join(page_classes)}">{head}{content}</main>'
    html = document(body, theme, title=spec["title"], extra_css=extra_css)
    meta = {
        "style": style,
        "brand": resolved_brand,
        "layout": layout_kind,
        "scene": scene,
        "packs": sorted(used_packs),
    }
    return html, meta


def render_spec(spec: dict, *, brand: str | None = None) -> str:
    html, _ = render_spec_with_meta(spec, brand=brand)
    return html
