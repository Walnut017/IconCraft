"""Declarative JSON PageSpec & DeckSpec compiler for IconCraft v3.0 export engine."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import html as html_mod
from typing import TYPE_CHECKING, Any, Sequence

from ..charts import render_chart
from ..components import (
    render_alert,
    render_badge,
    render_bento_card,
    render_browser_frame,
    render_callout,
    render_card,
    render_comparison_matrix,
    render_display_title,
    render_gov_redhead,
    render_magic_card,
    render_metric_card,
    render_prose,
    render_steps,
    render_table,
    render_terminal_window,
    render_timeline,
)
from .presets import CanvasPreset, get_preset

if TYPE_CHECKING:
    from ..registry import DesignRegistry

_BLOCK_TO_COMP_IDS: dict[str, str] = {
    "card": "ui/card",
    "alert": "ui/alert",
    "badge": "ui/badge",
    "callout": "ui/callout",
    "table": "ui/table",
    "steps": "ui/steps",
    "prose": "prose/article",
    "gov_redhead": "prose/gov-document",
    "display_title": "display/gradient-title",
    "magic_card": "display/magic-card",
    "bento_card": "display/bento-spotlight",
    "metric_card": "display/metric-ticker",
    "terminal": "display/terminal-window",
    "browser_frame": "display/browser-frame",
    "comparison": "editorial/comparison-matrix",
    "timeline": "editorial/timeline-rail",
}


@dataclass
class CompiledDocument:
    kind: str  # "page" | "deck"
    preset: CanvasPreset
    theme_name: str
    font_mode: str
    title: str
    html: str
    slide_htmls: list[str] = field(default_factory=list)
    slide_titles: list[str] = field(default_factory=list)
    slide_notes: list[str] = field(default_factory=list)
    needs_local_scripts: bool = False
    wait_selector: str | None = None
    source_spec: dict[str, Any] | None = None


def _esc(val: Any) -> str:
    return html_mod.escape("" if val is None else str(val), quote=True)


def _walk_blocks(blocks: Sequence[dict[str, Any]], acc: dict[str, Any]) -> None:
    for b in blocks:
        if not isinstance(b, dict):
            continue
        btype = str(b.get("type", "")).lower()
        comp_id = _BLOCK_TO_COMP_IDS.get(btype)
        if comp_id:
            acc["components"].add(comp_id)
        if btype == "display_title":
            acc["include_display"] = True
            if b.get("variant") == "stamp":
                acc["components"].add("display/stamp-title")
        if btype == "badge" and b.get("variant") == "shiny":
            acc["components"].add("display/shiny-badge")
        if btype == "prose":
            acc["include_prose"] = True
            if b.get("mode") == "gov":
                acc["components"].add("prose/gov-document")
        if btype == "gov_redhead":
            acc["include_prose"] = True
            acc["include_display"] = True
        if btype in ("card", "alert", "magic_card", "bento_card") and b.get("icon"):
            acc["icons"].append(str(b["icon"]))
        if btype == "shape" and b.get("shape"):
            acc["shapes"].append(str(b["shape"]))
        if isinstance(b.get("blocks"), list):
            _walk_blocks(b["blocks"], acc)
        if isinstance(b.get("items"), list):
            _walk_blocks(b["items"], acc)


def _icon_svg(icon_name: str, registry: DesignRegistry, *, size: int = 20) -> str:
    if not icon_name:
        return ""
    from .. import search as icon_search
    key = icon_name.strip()
    if key in registry.catalog.icons:
        svg = registry.catalog.icons[key].svg
    else:
        ranked = icon_search.rank(registry.catalog, key, family="all", top=1)
        cands = ranked.get("candidates", [])
        if not cands:
            return ""
        svg = registry.catalog.icons[cands[0]["id"]].svg
    return f'<span class="ic-inline-icon" style="display:inline-flex;align-items:center;justify-content:center;width:{size}px;height:{size}px;color:var(--brand-primary);" aria-hidden="true">{svg}</span>'


def _render_block(
    block: dict[str, Any],
    *,
    theme: Any,
    registry: DesignRegistry,
    resolved_shapes: dict[str, str],
) -> str:
    btype = str(block.get("type", "card")).lower()

    if btype == "grid":
        cols = int(block.get("columns", 2))
        gap = int(block.get("gap", 18))
        children = block.get("items") or block.get("blocks") or []
        inner = "\n".join(
            _render_block(ch, theme=theme, registry=registry, resolved_shapes=resolved_shapes)
            for ch in children
        )
        return f'<div class="ic-export-grid" style="display:grid;grid-template-columns:repeat({cols},minmax(0,1fr));gap:{gap}px;align-items:stretch;">{inner}</div>'

    if btype == "row":
        template = str(block.get("template") or f"repeat({int(block.get('columns', 2))},minmax(0,1fr))")
        gap = int(block.get("gap", 18))
        children = block.get("items") or block.get("blocks") or []
        inner = "\n".join(
            _render_block(ch, theme=theme, registry=registry, resolved_shapes=resolved_shapes)
            for ch in children
        )
        return f'<div class="ic-export-row" style="display:grid;grid-template-columns:{_esc(template)};gap:{gap}px;align-items:stretch;">{inner}</div>'

    if btype == "display_title":
        return render_display_title(
            str(block.get("text", block.get("title", ""))),
            variant=str(block.get("variant", "gradient")),
            eyebrow=str(block.get("eyebrow", "")),
            subtitle=str(block.get("subtitle", "")),
            seal_svg=str(block.get("seal_svg", "")),
            seal_text=str(block.get("seal_text", "")),
            tag=str(block.get("tag", "h1")),
        )

    if btype == "card":
        icon_html = _icon_svg(str(block.get("icon", "")), registry)
        sub_blocks = block.get("blocks")
        if isinstance(sub_blocks, list):
            body = "\n".join(
                _render_block(sb, theme=theme, registry=registry, resolved_shapes=resolved_shapes)
                for sb in sub_blocks
            )
            raw_body = True
        else:
            body = str(block.get("body", ""))
            raw_body = bool(block.get("raw_body", False))
        return render_card(
            str(block.get("title", "")),
            body,
            description=str(block.get("description", "")),
            eyebrow=str(block.get("eyebrow", "")),
            footer=str(block.get("footer", "")),
            icon_html=icon_html,
            variant=str(block.get("variant", "default")),
            extra_class=str(block.get("extra_class", "")),
            raw_body=raw_body,
        )

    if btype == "magic_card":
        icon_html = _icon_svg(str(block.get("icon", "")), registry)
        sub_blocks = block.get("blocks")
        if isinstance(sub_blocks, list):
            body = "\n".join(
                _render_block(sb, theme=theme, registry=registry, resolved_shapes=resolved_shapes)
                for sb in sub_blocks
            )
            raw_body = True
        else:
            body = str(block.get("body", ""))
            raw_body = bool(block.get("raw_body", False))
        return render_magic_card(
            str(block.get("title", "")),
            body,
            eyebrow=str(block.get("eyebrow", "")),
            footer=str(block.get("footer", "")),
            icon_html=icon_html,
            raw_body=raw_body,
        )

    if btype == "bento_card":
        icon_html = _icon_svg(str(block.get("icon", "")), registry, size=24)
        return render_bento_card(
            str(block.get("title", "")),
            str(block.get("body", "")),
            eyebrow=str(block.get("eyebrow", "")),
            metric=str(block.get("metric", "")),
            badge=str(block.get("badge", "")),
            icon_html=icon_html,
        )

    if btype == "metric_card":
        default_slot = "m-" + hashlib.sha1(repr(block).encode("utf8")).hexdigest()[:6]
        return render_metric_card(
            str(block.get("label", "")),
            str(block.get("value", "")),
            delta=str(block.get("delta", "")),
            delta_variant=str(block.get("delta_variant", "positive")),
            points=list(block.get("points", ())),
            slot=str(block.get("slot") or default_slot),
            caption=str(block.get("caption", "")),
        )

    if btype == "alert":
        icon_html = _icon_svg(str(block.get("icon", "")), registry, size=18)
        return render_alert(
            str(block.get("title", "")),
            str(block.get("body", "")),
            variant=str(block.get("variant", "info")),
            icon_html=icon_html,
        )

    if btype == "badge":
        return render_badge(
            str(block.get("text", "")),
            variant=str(block.get("variant", "default")),
        )

    if btype == "callout":
        return render_callout(
            str(block.get("title", "")),
            str(block.get("body", "")),
            eyebrow=str(block.get("eyebrow", "")),
            footer=str(block.get("footer", "")),
            variant=str(block.get("variant", "accent")),
            raw_body=bool(block.get("raw_body", False)),
        )

    if btype == "table":
        return render_table(
            list(block.get("headers", ())),
            list(block.get("rows", ())),
            numeric_cols=list(block.get("numeric_cols", ())),
            caption=str(block.get("caption", "")),
            compact=bool(block.get("compact", False)),
        )

    if btype == "steps":
        return render_steps(list(block.get("steps", ())))

    if btype == "prose":
        inner = str(block.get("html") or f"<p>{_esc(block.get('text', ''))}</p>")
        return render_prose(
            inner,
            size=str(block.get("size", "base")),
            mode=str(block.get("mode", "default")),
        )

    if btype == "terminal":
        return render_terminal_window(
            str(block.get("code", "")),
            title=str(block.get("title", "terminal")),
        )

    if btype == "browser_frame":
        sub = block.get("blocks")
        inner = (
            "\n".join(_render_block(sb, theme=theme, registry=registry, resolved_shapes=resolved_shapes) for sb in sub)
            if isinstance(sub, list)
            else str(block.get("html", ""))
        )
        return render_browser_frame(inner, url=str(block.get("url", "iconcraft://local/preview")))

    if btype == "comparison":
        return render_comparison_matrix(
            list(block.get("columns", ())),
            list(block.get("rows", ())),
            featured_col=block.get("featured_col"),
            dim_header=str(block.get("dim_header", "对比维度")),
        )

    if btype == "timeline":
        return render_timeline(list(block.get("items", ())))

    if btype == "gov_redhead":
        return render_gov_redhead(
            str(block.get("org_title", "")),
            str(block.get("doc_number", "")),
            main_title=str(block.get("main_title", "")),
            date=str(block.get("date", "")),
            body_html=str(block.get("body_html", "")),
            seal_svg=str(block.get("seal_svg", "")),
            seal_text=str(block.get("seal_text", "")),
        )

    if btype == "chart":
        chart_kind = str(block.get("chart") or block.get("kind") or "bar")
        svg = render_chart(chart_kind, block, theme=theme)
        return f'<figure class="ic-chart-frame" style="margin:0;width:100%;">{svg}</figure>'

    if btype == "shape":
        sid = str(block.get("shape", ""))
        svg = resolved_shapes.get(sid, "")
        return f'<div class="ic-shape-slot" style="width:100%;line-height:0;">{svg}</div>'

    if btype == "diagram":
        from pathlib import Path as _Path
        import json as _json
        from ..catalog import namespace_svg_ids
        from ..diagrams import (
            is_mermaid_sequence,
            mermaid_sequence_to_diagram_spec,
            mermaid_to_diagram_spec,
            normalize_diagram_spec,
            render_diagram_svg,
        )
        theme_name = str(block.get("style") or getattr(theme, "name", None) or "apple-minimal")
        if block.get("mermaid"):
            mm_text = str(block["mermaid"])
            title_hint = str(block.get("title") or "")
            if is_mermaid_sequence(mm_text):
                raw_dspec = mermaid_sequence_to_diagram_spec(
                    mm_text,
                    title=title_hint or "Sequence",
                    style=theme_name,
                    diagram_style=str(block.get("diagram_style") or "xyflow-modern"),
                )
            else:
                raw_dspec = mermaid_to_diagram_spec(
                    mm_text,
                    title=title_hint or "Flow",
                    style=theme_name,
                    diagram_style=str(block.get("diagram_style") or "xyflow-modern"),
                )
                if block.get("diagram_type"):
                    raw_dspec["diagram_type"] = str(block["diagram_type"])
        elif isinstance(block.get("spec"), dict):
            raw_dspec = dict(block["spec"])
            raw_dspec.setdefault("style", theme_name)
        elif block.get("spec_path"):
            sp = _Path(str(block["spec_path"]))
            raw_dspec = _json.loads(sp.read_text("utf8"))
            raw_dspec.setdefault("style", theme_name)
        else:
            raise ValueError("diagram block requires 'mermaid', 'spec', or 'spec_path'")
        norm_dspec = normalize_diagram_spec(raw_dspec)
        slot_id = "dg_" + hashlib.sha1(repr(block).encode("utf8")).hexdigest()[:8]
        svg, _, _, _ = render_diagram_svg(norm_dspec, cat=registry.catalog, slot=slot_id)
        svg = namespace_svg_ids(svg, slot_id)
        if "data-ic-primitive=" not in svg and "data-ic-shape=" not in svg and "data-ic-asset=" not in svg:
            svg = svg.replace("<svg ", f'<svg data-ic-primitive="diagram/{_esc(norm_dspec["diagram_type"])}" ', 1)
        cap = f'<figcaption class="ic-diagram-caption">{_esc(block["caption"])}</figcaption>' if block.get("caption") else ""
        return f'<figure class="ic-diagram-frame" data-ic-diagram="{_esc(norm_dspec["diagram_type"])}">{svg}{cap}</figure>'

    if btype == "media":
        from ..media_vault import media_img_tag
        media_id = str(block.get("media") or block.get("id") or "")
        if not media_id:
            raise ValueError("media block requires 'media' or 'id'")
        alt = str(block.get("alt") or block.get("caption") or media_id)
        fit = str(block.get("fit") or "cover")
        radius = str(block.get("radius") or "var(--radius-md, 12px)")
        height = block.get("height")
        h_css = f"height:{int(height)}px;" if isinstance(height, (int, float)) else "width:100%;"
        img_style = f"width:100%;{h_css}object-fit:{fit};border-radius:{radius};display:block;"
        tag = media_img_tag(media_id, alt=alt, cls="ic-media-img", style=img_style)
        cap = f'<figcaption class="ic-media-caption">{_esc(block["caption"])}</figcaption>' if block.get("caption") else ""
        return f'<figure class="ic-media-frame">{tag}{cap}</figure>'

    if btype == "html":
        return str(block.get("html", ""))

    raise ValueError(f"Unsupported spec block type: {btype!r}")


def _layout_css(preset: CanvasPreset, *, backdrop_uri: str | None = None, tile_backdrop: bool = False) -> str:
    h_rule = f"height:{preset.height}px;min-height:{preset.height}px;overflow:hidden;" if preset.is_fixed_height else "min-height:100vh;"
    if backdrop_uri and tile_backdrop:
        bg_rule = (
            f"background-color: var(--canvas-bg); background-image: url('{backdrop_uri}'); "
            "background-size: auto; background-position: top left; background-repeat: repeat;"
        )
    elif backdrop_uri:
        bg_rule = (
            f"background-color: var(--canvas-bg); background-image: url('{backdrop_uri}'); "
            "background-size: cover; background-position: center; background-repeat: no-repeat;"
        )
    else:
        bg_rule = "background: var(--canvas-bg);"
    return (
        "<style data-ic-export=\"1\">\n"
        "*, *::before, *::after { box-sizing: border-box; }\n"
        "html, body { margin: 0; padding: 0; background: var(--canvas-bg); color: var(--ink-primary); "
        "font-family: var(--font-body); font-synthesis: none; -webkit-font-smoothing: antialiased; }\n"
        "body { display: flex; flex-direction: column; align-items: center; }\n"
        f".ic-stage-canvas {{ width: {preset.width}px; max-width: 100%; {h_rule} "
        f"padding: {preset.padding_px}px; display: flex; flex-direction: column; justify-content: space-between; gap: 20px; "
        f"{bg_rule} }}\n"
        ".ic-stage-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; "
        "padding-bottom: 14px; border-bottom: 1px solid var(--border-hairline); }\n"
        ".ic-stage-header-copy { min-width: 0; flex: 1 1 auto; }\n"
        ".ic-stage-header-badge { flex-shrink: 0; white-space: nowrap; }\n"
        ".ic-stage-eyebrow { font-size: 12px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; "
        "color: var(--ink-muted-canvas, var(--ink-secondary)); margin: 0 0 6px; }\n"
        ".ic-stage-title { font-family: var(--font-heading, var(--font-display)); font-size: 30px; font-weight: 800; "
        "line-height: 1.18; margin: 0; color: var(--ink-primary); }\n"
        ".ic-stage-subtitle { font-size: 14px; color: var(--ink-secondary); margin: 6px 0 0; line-height: 1.5; }\n"
        ".ic-stage-body { flex: 1 1 auto; display: flex; flex-direction: column; gap: 20px; min-height: 0; }\n"
        ".ic-stage-footer { display: flex; align-items: center; justify-content: space-between; gap: 12px; "
        "padding-top: 10px; border-top: 1px solid var(--border-hairline); font-size: 12px; color: var(--ink-muted-canvas, var(--ink-secondary)); }\n"
        ".ic-chart-frame svg, .ic-diagram-frame svg { width: 100%; height: auto; display: block; }\n"
        ".ic-chart-frame svg text, .ic-diagram-frame svg text { font-synthesis: none; }\n"
        ".ic-diagram-frame, .ic-media-frame { margin: 0; width: 100%; }\n"
        ".ic-diagram-caption, .ic-media-caption { margin-top: 6px; font-size: 12px; color: var(--ink-secondary); text-align: center; }\n"
        "</style>"
    )


def _render_canvas_inner(
    *,
    title: str = "",
    eyebrow: str = "",
    subtitle: str = "",
    footer: str = "",
    badge: str = "",
    blocks: Sequence[dict[str, Any]],
    theme: Any,
    registry: DesignRegistry,
    resolved_shapes: dict[str, str],
) -> str:
    header_html = ""
    if title or eyebrow or subtitle or badge:
        eb = f'<p class="ic-stage-eyebrow">{_esc(eyebrow)}</p>' if eyebrow else ""
        h1 = f'<h1 class="ic-stage-title">{_esc(title)}</h1>' if title else ""
        sub = f'<p class="ic-stage-subtitle">{_esc(subtitle)}</p>' if subtitle else ""
        badge_html = f'<div class="ic-stage-header-badge">{render_badge(badge, variant="outline")}</div>' if badge else ""
        header_html = f'<header class="ic-stage-header"><div class="ic-stage-header-copy">{eb}{h1}{sub}</div>{badge_html}</header>'

    body_blocks = "\n".join(
        _render_block(b, theme=theme, registry=registry, resolved_shapes=resolved_shapes)
        for b in blocks
    )
    footer_html = f'<footer class="ic-stage-footer"><span>{_esc(footer)}</span><span>IconCraft v3.0 Offline</span></footer>' if footer else ""
    return (
        '<main class="ic-stage-canvas">'
        f"{header_html}"
        f'<div class="ic-stage-body">{body_blocks}</div>'
        f"{footer_html}"
        "</main>"
    )


def _wrap_html_doc(title: str, head_assets: str, layout_css: str, body_inner: str, *, extra_style: str = "") -> str:
    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"zh-CN\">\n"
        "<head>\n"
        "  <meta charset=\"utf-8\">\n"
        "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"  <title>{_esc(title)}</title>\n"
        f"  {head_assets}\n"
        f"  {layout_css}\n"
        f"  {extra_style}\n"
        "</head>\n"
        "<body>\n"
        f"  {body_inner}\n"
        "</body>\n"
        "</html>\n"
    )


def compile_spec(
    spec: dict[str, Any],
    *,
    preset_override: str | None = None,
    theme_override: str | None = None,
    font_mode_override: str | None = None,
    display_font_override: str | None = None,
    heading_font_override: str | None = None,
    body_font_override: str | None = None,
    registry: DesignRegistry | None = None,
) -> CompiledDocument:
    """Compile a PageSpec or multi-slide DeckSpec JSON dictionary into self-contained HTML."""
    if registry is None:
        from ..registry import get_registry
        reg = get_registry()
    else:
        reg = registry
    is_deck = isinstance(spec.get("slides"), list)
    kind = "deck" if is_deck else "page"

    default_preset = "slide-16x9" if is_deck else "poster-a4"
    preset = get_preset(preset_override or str(spec.get("preset") or default_preset))
    theme_name = str(theme_override or spec.get("theme") or "apple-minimal")
    font_mode = font_mode_override or spec.get("font_mode")
    display_font = display_font_override or spec.get("display_font")
    heading_font = heading_font_override or spec.get("heading_font")
    body_font = body_font_override or spec.get("body_font")
    doc_title = str(spec.get("title") or ("IconCraft Deck" if is_deck else "IconCraft Page"))

    acc: dict[str, Any] = {
        "components": {"ui/badge"},
        "icons": [],
        "shapes": [],
        "include_display": False,
        "include_prose": False,
    }
    if is_deck:
        for sl in spec["slides"]:
            _walk_blocks(sl.get("blocks", ()), acc)
    else:
        _walk_blocks(spec.get("blocks", ()), acc)

    bundle = reg.resolve_bundle(
        theme=theme_name,
        font_mode=font_mode,
        display_font=display_font,
        heading_font=heading_font,
        body_font=body_font,
        shapes=sorted(set(acc["shapes"])),
        components=sorted(acc["components"]),
        include_ui_css=True,
        include_prose=bool(acc["include_prose"]),
        include_display=bool(acc["include_display"]),
    )
    backdrop_id = spec.get("backdrop")
    backdrop_uri: str | None = None
    if backdrop_id:
        from ..media_vault import media_data_uri
        backdrop_uri = media_data_uri(str(backdrop_id))
    head_assets = bundle.render_head()
    css_layout = _layout_css(
        preset,
        backdrop_uri=backdrop_uri,
        tile_backdrop=bool(backdrop_id and str(backdrop_id).startswith("texture/")),
    )

    if not is_deck:
        inner = _render_canvas_inner(
            title=str(spec.get("title", "")),
            eyebrow=str(spec.get("eyebrow", "")),
            subtitle=str(spec.get("subtitle", "")),
            footer=str(spec.get("footer", "")),
            badge=str(spec.get("badge", "")),
            blocks=spec.get("blocks", ()),
            theme=bundle.theme,
            registry=reg,
            resolved_shapes=bundle.shapes,
        )
        full_html = _wrap_html_doc(doc_title, head_assets, css_layout, inner)
        return CompiledDocument(
            kind="page",
            preset=preset,
            theme_name=theme_name,
            font_mode=bundle.font_mode,
            title=doc_title,
            html=full_html,
            slide_htmls=[full_html],
            slide_titles=[doc_title],
            slide_notes=[str(spec.get("notes", ""))],
            source_spec=spec,
        )

    slide_htmls: list[str] = []
    slide_inners: list[str] = []
    slide_titles: list[str] = []
    slide_notes: list[str] = []
    total_slides = len(spec["slides"])
    for idx, sl in enumerate(spec["slides"], 1):
        sl_title = str(sl.get("title") or f"Slide {idx}")
        sl_badge = str(sl.get("badge") or f"{idx:02d} / {total_slides:02d}")
        inner = _render_canvas_inner(
            title=sl_title,
            eyebrow=str(sl.get("eyebrow") or spec.get("eyebrow", "")),
            subtitle=str(sl.get("subtitle", "")),
            footer=str(sl.get("footer") or spec.get("footer") or doc_title),
            badge=sl_badge,
            blocks=sl.get("blocks", ()),
            theme=bundle.theme,
            registry=reg,
            resolved_shapes=bundle.shapes,
        )
        slide_titles.append(sl_title)
        slide_notes.append(str(sl.get("notes", "")))
        slide_inners.append(inner)
        sl_backdrop = sl.get("backdrop")
        if sl_backdrop and sl_backdrop != backdrop_id:
            from ..media_vault import media_data_uri
            sl_css = _layout_css(
                preset,
                backdrop_uri=media_data_uri(str(sl_backdrop)),
                tile_backdrop=str(sl_backdrop).startswith("texture/"),
            )
        else:
            sl_css = css_layout
        slide_htmls.append(_wrap_html_doc(sl_title, head_assets, sl_css, inner))

    page_h = preset.height if preset.is_fixed_height else 1754
    print_extra = (
        "<style data-ic-deck-print=\"1\">\n"
        f"@page {{ size: {preset.width}px {page_h}px; margin: 0; }}\n"
        ".ic-deck-slide-wrap { page-break-after: always; break-after: page; }\n"
        ".ic-deck-slide-wrap:last-child { page-break-after: auto; break-after: auto; }\n"
        "@media screen { .ic-deck-slide-wrap { margin-bottom: 24px; box-shadow: var(--shadow-card); } }\n"
        "</style>"
    )
    combined_body = "\n".join(
        f'<div class="ic-deck-slide-wrap" data-slide-index="{i}">{inner}</div>'
        for i, inner in enumerate(slide_inners, 1)
    )
    overview_html = _wrap_html_doc(doc_title, head_assets, css_layout, combined_body, extra_style=print_extra)

    return CompiledDocument(
        kind="deck",
        preset=preset,
        theme_name=theme_name,
        font_mode=bundle.font_mode,
        title=doc_title,
        html=overview_html,
        slide_htmls=slide_htmls,
        slide_titles=slide_titles,
        slide_notes=slide_notes,
        source_spec=spec,
    )


__all__ = ["CompiledDocument", "compile_spec"]
