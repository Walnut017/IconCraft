"""Declarative JSON PageSpec, DeckSpec, and Canonical IR v4 compiler for IconCraft v4.0 export engine."""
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
from ..composer.archetypes import ARCHETYPES, emit_archetype_css, render_archetype_body
from ..composer.ir import PageIR, normalize_to_ir
from ..composer.paginate import solve_document_pagination
from ..composer.scale import emit_canvas_scale_css, get_canvas_scale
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
    ir: dict[str, Any] | None = None
    pagination_log: list[dict[str, Any]] = field(default_factory=list)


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
        if b.get("kind") in ("shape", "seal") and b.get("ref"):
            acc["shapes"].append(str(b["ref"]))
        if b.get("kind") == "xarrow":
            acc["include_xarrows"] = True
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
        resolved_id = key
        svg = registry.catalog.icons[key].svg
    else:
        ranked = icon_search.rank(registry.catalog, key, family="all", top=1)
        cands = ranked.get("candidates", [])
        if not cands:
            return ""
        resolved_id = cands[0]["id"]
        svg = registry.catalog.icons[resolved_id].svg
    if "data-ic-icon=" not in svg and "<svg" in svg:
        svg = svg.replace("<svg", f'<svg data-ic-icon="{html_mod.escape(resolved_id, quote=True)}"', 1)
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
        gap = int(block.get("gap", 20))
        children = block.get("items") or block.get("blocks") or []
        inner = "\n".join(
            _render_block(ch, theme=theme, registry=registry, resolved_shapes=resolved_shapes)
            for ch in children
        )
        return f'<div class="ic-export-grid" style="display:grid;grid-template-columns:repeat({cols},minmax(0,1fr));gap:{gap}px;align-items:stretch;">{inner}</div>'

    if btype == "row":
        template = str(block.get("template") or f"repeat({int(block.get('columns', 2))},minmax(0,1fr))")
        gap = int(block.get("gap", 20))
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
        sid = str(block.get("shape") or block.get("ref") or "")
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
        media_id = str(block.get("media") or block.get("id") or block.get("ref") or "")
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

    # Fault-tolerant fallback for simple text/quote items inside archetype slots
    if block.get("text") or block.get("body") or block.get("title"):
        return render_card(
            str(block.get("title", "")),
            str(block.get("body") or block.get("text") or ""),
            eyebrow=str(block.get("eyebrow", "")),
        )
    raise ValueError(f"Unsupported spec block type: {btype!r}")


_SEAMLESS_TILE_MEDIA = frozenset({
    "texture/linen-paper",
    "texture/dot-matrix-card",
    "texture/blueprint-grid",
})


def _should_tile_media(media_id: str | None) -> bool:
    """Only genuinely seamless micro-patterns should tile; gradient papers must use cover."""
    return bool(media_id and str(media_id) in _SEAMLESS_TILE_MEDIA)


def _render_l0_backdrop(l0_items: Sequence[dict[str, Any]], resolved_shapes: dict[str, str]) -> str:
    if not l0_items:
        return ""
    fragments: list[str] = []
    for item in l0_items:
        kind = str(item.get("kind") or item.get("type") or "").lower()
        ref = str(item.get("ref") or item.get("shape") or item.get("media") or "")
        if not ref:
            continue
        if kind == "shape":
            svg = resolved_shapes.get(ref, "")
            if not svg:
                continue
            has_anchor = "anchor" in item and bool(item.get("anchor"))
            anchor = str(item.get("anchor") or "")
            if ref.startswith("frame/corner") and not has_anchor:
                opacity = min(0.55, max(0.05, float(item.get("opacity", 0.42))))
                if "preserveAspectRatio=" not in svg:
                    svg = svg.replace("<svg ", '<svg preserveAspectRatio="none" ', 1)
                pos_css = "position:absolute;inset:24px;width:calc(100% - 48px);height:calc(100% - 48px);line-height:0;"
            elif ref.startswith("accent/blob") and not has_anchor:
                opacity = min(0.28, max(0.03, float(item.get("opacity", 0.16))))
                pos_css = "position:absolute;right:-60px;bottom:-60px;width:540px;height:540px;line-height:0;"
            else:
                opacity = min(0.35, max(0.03, float(item.get("opacity", 0.16))))
                if anchor == "bottom":
                    pos_css = "position:absolute;left:0;right:0;bottom:0;width:100%;line-height:0;"
                elif anchor == "top":
                    pos_css = "position:absolute;left:0;right:0;top:0;width:100%;line-height:0;"
                elif anchor == "corner-tl":
                    pos_css = "position:absolute;top:14px;left:14px;width:110px;height:110px;line-height:0;"
                elif anchor == "corner-tr":
                    pos_css = "position:absolute;top:14px;right:14px;width:110px;height:110px;line-height:0;transform:scaleX(-1);"
                elif anchor == "corner-bl":
                    pos_css = "position:absolute;bottom:14px;left:14px;width:110px;height:110px;line-height:0;transform:scaleY(-1);"
                elif anchor == "corner-br":
                    pos_css = "position:absolute;bottom:14px;right:14px;width:110px;height:110px;line-height:0;transform:scale(-1,-1);"
                else:
                    pos_css = "position:absolute;inset:0;width:100%;height:100%;line-height:0;"
            fragments.append(f'<div style="{pos_css}opacity:{opacity:g};">{svg}</div>')
        elif kind == "media":
            from ..media_vault import media_data_uri
            uri = media_data_uri(ref)
            opacity = min(0.35, max(0.05, float(item.get("opacity", 0.25))))
            tile = _should_tile_media(ref)
            rep = "repeat" if tile else "no-repeat"
            sz = "auto" if tile else "cover"
            bg_pos = "top left" if tile else "center"
            fragments.append(
                f'<div style="position:absolute;inset:0;background-image:url(\'{uri}\');background-repeat:{rep};background-size:{sz};background-position:{bg_pos};opacity:{opacity:g};"></div>'
            )
    if not fragments:
        return ""
    return f'<div class="ic-layer-backdrop" data-ic-layer="backdrop" aria-hidden="true">{"".join(fragments)}</div>'


def _render_l2_overlays(
    l2_items: Sequence[dict[str, Any]],
    *,
    theme: Any,
    resolved_shapes: dict[str, str],
) -> tuple[str, bool]:
    if not l2_items:
        return "", False
    from ..primitives import freehand_arrow, freehand_circle, freehand_underline, render_freehand_svg, xarrow_tag

    fragments: list[str] = []
    uses_xarrows = False
    for item in l2_items:
        kind = str(item.get("kind") or item.get("type") or "").lower()
        color = str(item.get("color") or getattr(theme, "accent_highlight", "var(--brand-primary)"))
        if kind == "seal":
            ref = str(item.get("ref") or "seal/zhuwen")
            svg = resolved_shapes.get(ref, "")
            if not svg:
                continue
            w = int(item.get("size", 96))
            pos_key = str(item.get("position") or "").strip().lower()
            pos_defaults = {
                "bottom-left": ("auto", "64px", "72px", "auto"),
                "bottom-right": ("auto", "64px", "auto", "72px"),
                "top-left": ("64px", "auto", "72px", "auto"),
                "top-right": ("64px", "auto", "auto", "72px"),
            }.get(pos_key, ("auto", "64px", "auto", "72px"))
            top = str(item.get("top", pos_defaults[0]))
            bottom = str(item.get("bottom", pos_defaults[1]))
            left = str(item.get("left", pos_defaults[2]))
            right = str(item.get("right", pos_defaults[3]))
            opacity = min(0.95, max(0.2, float(item.get("opacity", 0.88))))
            seal_text = str(item.get("text") or "").replace("\r\n", "\n").strip()
            if seal_text and "</svg>" in svg:
                lines = [ln.strip() for ln in seal_text.splitlines() if ln.strip()]
                if len(lines) == 1:
                    fs = 42 if len(lines[0]) <= 2 else 30
                    txt_svg = (
                        f'<text x="70" y="{70 + fs * 0.34:.1f}" text-anchor="middle" '
                        f'font-family="var(--font-display), STKaiti, serif" font-weight="700" '
                        f'font-size="{fs}" letter-spacing="2" fill="var(--canvas-bg)">{_esc(lines[0])}</text>'
                    )
                else:
                    n = len(lines)
                    fs = 38 if n == 2 else 28
                    lh = fs * 1.12
                    y0 = 70 - (n - 1) * lh * 0.5 + fs * 0.34
                    txt_svg = "".join(
                        f'<text x="70" y="{y0 + i * lh:.1f}" text-anchor="middle" '
                        f'font-family="var(--font-display), STKaiti, serif" font-weight="700" '
                        f'font-size="{fs}" letter-spacing="3" fill="var(--canvas-bg)">{_esc(ln)}</text>'
                        for i, ln in enumerate(lines)
                    )
                svg = svg.replace("</svg>", f"{txt_svg}</svg>", 1)
            fragments.append(
                f'<div style="position:absolute;top:{_esc(top)};bottom:{_esc(bottom)};left:{_esc(left)};right:{_esc(right)};width:{w}px;height:{w}px;opacity:{opacity:g};">{svg}</div>'
            )
        elif kind == "freehand_circle":
            w = int(item.get("width", 260))
            h = int(item.get("height", 110))
            d = freehand_circle(w / 2, h / 2, w * 0.43, h * 0.39, seed=int(item.get("seed", 42)))
            svg = render_freehand_svg(d, width=w, height=h, fill=color, opacity=float(item.get("opacity", 0.85)), primitive_id="freehand-circle")
            fragments.append(
                f'<div style="position:absolute;top:{_esc(item.get("top", "24px"))};left:{_esc(item.get("left", "24px"))};width:{w}px;height:{h}px;">{svg}</div>'
            )
        elif kind == "freehand_underline":
            w = int(item.get("width", 280))
            h = int(item.get("height", 28))
            d = freehand_underline(8, h * 0.55, w - 8, h * 0.55, seed=int(item.get("seed", 7)))
            svg = render_freehand_svg(d, width=w, height=h, fill=color, opacity=float(item.get("opacity", 0.88)), primitive_id="freehand-underline")
            fragments.append(
                f'<div style="position:absolute;top:{_esc(item.get("top", "80px"))};left:{_esc(item.get("left", "24px"))};width:{w}px;height:{h}px;">{svg}</div>'
            )
        elif kind == "freehand_arrow":
            w = int(item.get("width", 180))
            h = int(item.get("height", 80))
            sd, hd = freehand_arrow(12, h - 16, w - 14, 16, seed=int(item.get("seed", 19)))
            svg = render_freehand_svg(sd, extra_paths=(hd,), width=w, height=h, fill=color, opacity=float(item.get("opacity", 0.88)), primitive_id="freehand-arrow")
            fragments.append(
                f'<div style="position:absolute;top:{_esc(item.get("top", "24px"))};left:{_esc(item.get("left", "24px"))};width:{w}px;height:{h}px;">{svg}</div>'
            )
        elif kind == "xarrow":
            src_id = str(item.get("from_node_id") or "")
            dst_id = str(item.get("to_node_id") or "")
            if src_id and dst_id:
                uses_xarrows = True
                fragments.append(
                    xarrow_tag(
                        f'[data-ic-node="{src_id}"]',
                        f'[data-ic-node="{dst_id}"]',
                        path=str(item.get("path", "smooth")),
                        label=str(item.get("label", "")) or None,
                        color=color,
                    )
                )
    if not fragments:
        return "", False
    return f'<div class="ic-layer-overlay" data-ic-layer="overlay" aria-hidden="true">{"".join(fragments)}</div>', uses_xarrows


def _layout_css(
    preset: CanvasPreset,
    *,
    backdrop_uri: str | None = None,
    tile_backdrop: bool = False,
    density: str = "balanced",
) -> str:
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
    base_css = (
        "<style data-ic-export=\"1\">\n"
        "*, *::before, *::after { box-sizing: border-box; }\n"
        "html, body { margin: 0; padding: 0; background: var(--canvas-bg); color: var(--ink-primary); "
        "font-family: var(--font-body); font-synthesis: none; -webkit-font-smoothing: antialiased; }\n"
        "body { display: flex; flex-direction: column; align-items: center; }\n"
        f".ic-stage-canvas {{ width: {preset.width}px; max-width: 100%; {h_rule} "
        f"padding: {preset.padding_px}px; display: flex; flex-direction: column; justify-content: space-between; gap: 20px; position: relative; "
        f"{bg_rule} }}\n"
        ".ic-layer-backdrop svg, .ic-layer-overlay svg { width: 100%; height: 100%; display: block; }\n"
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
    scale_css = emit_canvas_scale_css(get_canvas_scale(preset.name, density), density=density)
    arch_css = emit_archetype_css()
    return f"{base_css}\n{scale_css}\n{arch_css}"


def _render_page_canvas(
    page: PageIR,
    *,
    preset: CanvasPreset,
    theme: Any,
    registry: DesignRegistry,
    resolved_shapes: dict[str, str],
    default_badge: str = "",
    footer_fallback: str = "",
) -> tuple[str, bool]:
    l0_html = _render_l0_backdrop(page.l0_backdrop, resolved_shapes)
    l2_html, uses_xarrows = _render_l2_overlays(page.l2_overlays, theme=theme, resolved_shapes=resolved_shapes)

    suppress_header = False
    if page.archetype in ARCHETYPES:
        body_html, suppress_header = render_archetype_body(
            page,
            preset=preset,
            theme=theme,
            registry=registry,
            resolved_shapes=resolved_shapes,
            render_block_fn=_render_block,
        )
    else:
        raw_blocks: list[dict[str, Any]] = []
        for items in page.l1_slots.values():
            if isinstance(items, list):
                raw_blocks.extend(items)
        body_html = "\n".join(
            _render_block(b, theme=theme, registry=registry, resolved_shapes=resolved_shapes)
            for b in raw_blocks
        )

    title = page.header.get("title", "")
    eyebrow = page.header.get("eyebrow", "")
    subtitle = page.header.get("subtitle", "")
    badge = page.header.get("badge") or default_badge
    header_html = ""
    if not suppress_header and (title or eyebrow or subtitle or badge):
        eb = f'<p class="ic-stage-eyebrow">{_esc(eyebrow)}</p>' if eyebrow else ""
        h1 = f'<h1 class="ic-stage-title">{_esc(title)}</h1>' if title else ""
        sub = f'<p class="ic-stage-subtitle">{_esc(subtitle)}</p>' if subtitle else ""
        badge_html = f'<div class="ic-stage-header-badge">{render_badge(badge, variant="outline")}</div>' if badge else ""
        header_html = f'<header class="ic-stage-header"><div class="ic-stage-header-copy">{eb}{h1}{sub}</div>{badge_html}</header>'

    eff_footer = page.footer or footer_fallback
    footer_html = ""
    if eff_footer and page.archetype not in ("gov-redhead-official", "social-card-cover"):
        footer_html = f'<footer class="ic-stage-footer"><span>{_esc(eff_footer)}</span><span>IconCraft v4.0 Offline</span></footer>'

    l1_inner = f"{header_html}<div class=\"ic-stage-body\">{body_html}</div>{footer_html}"
    # Keep flat canvas when no L0/L2 or still use .ic-layer-content for clear L1 scoping
    main_html = (
        f'<main class="ic-stage-canvas" data-ic-preset="{_esc(preset.name)}" '
        f'data-ic-archetype="{_esc(page.archetype)}" data-ic-density="{_esc(page.density)}" '
        f'data-ic-page="{_esc(page.page_id)}">'
        f"{l0_html}"
        f'<div class="ic-layer-content" data-ic-layer="content">{l1_inner}</div>'
        f"{l2_html}"
        "</main>"
    )
    return main_html, uses_xarrows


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
    art_direction_override: str | None = None,
    brand_ref_override: str | None = None,
    workspace_dir: Path | str | None = None,
    auto_paginate: bool | None = None,
    registry: DesignRegistry | None = None,
) -> CompiledDocument:
    """Compile a PageSpec, multi-slide DeckSpec, or Canonical IR v4 into self-contained HTML."""
    if registry is None:
        from ..registry import get_registry
        reg = get_registry()
    else:
        reg = registry

    ir = normalize_to_ir(
        spec,
        preset_override=preset_override,
        theme_override=theme_override,
        font_mode_override=font_mode_override,
        art_direction_override=art_direction_override,
    )
    brand_hex: str | None = None
    eff_brand_ref = brand_ref_override if brand_ref_override is not None else (ir.brand_ref or spec.get("brand"))
    if eff_brand_ref:
        from ..director.brand import resolve_brand
        kit = resolve_brand(eff_brand_ref, workspace_dir=workspace_dir)
        if kit is not None:
            brand_hex = kit.primary_hex
            ir.brand_ref = kit.brand_id
            if not theme_override and not spec.get("theme") and not spec.get("art_direction") and kit.mood:
                ir.theme = kit.mood
            if not font_mode_override and not ir.font_mode and kit.font_mode:
                ir.font_mode = kit.font_mode
            if not display_font_override and not ir.display_font and kit.display_font:
                ir.display_font = kit.display_font
            if not heading_font_override and not ir.heading_font and kit.heading_font:
                ir.heading_font = kit.heading_font
            if not body_font_override and not ir.body_font and kit.body_font:
                ir.body_font = kit.body_font
            if not ir.footer and kit.footer_text:
                ir.footer = kit.footer_text

    eff_paginate = bool(ir.auto_paginate if auto_paginate is None else auto_paginate)
    pagination_log: list[dict[str, Any]] = []
    if eff_paginate:
        ir, pagination_log = solve_document_pagination(ir, auto_paginate=True)

    is_deck = ir.is_deck
    kind = "deck" if is_deck else "page"
    preset = get_preset(ir.canvas_preset)
    theme_name = ir.theme
    font_mode = font_mode_override or ir.font_mode
    display_font = display_font_override or ir.display_font
    heading_font = heading_font_override or ir.heading_font
    body_font = body_font_override or ir.body_font
    doc_title = ir.title

    acc: dict[str, Any] = {
        "components": {"ui/badge"},
        "icons": [],
        "shapes": [],
        "include_display": False,
        "include_prose": False,
        "include_xarrows": False,
    }
    for p in ir.pages:
        if p.archetype in ("hero-cover", "section-divider", "quote-manifesto", "social-card-cover", "gov-redhead-official"):
            acc["include_display"] = True
        if p.archetype in ("editorial-magazine", "gov-redhead-official"):
            acc["include_prose"] = True
        for slot_items in p.l1_slots.values():
            if isinstance(slot_items, list):
                _walk_blocks(slot_items, acc)
        _walk_blocks(p.l0_backdrop, acc)
        _walk_blocks(p.l2_overlays, acc)

    bundle = reg.resolve_bundle(
        theme=theme_name,
        brand=brand_hex,
        font_mode=font_mode,
        display_font=display_font,
        heading_font=heading_font,
        body_font=body_font,
        shapes=sorted(set(acc["shapes"])),
        components=sorted(acc["components"]),
        include_ui_css=True,
        include_prose=bool(acc["include_prose"]),
        include_display=bool(acc["include_display"]),
        include_xarrows=bool(acc["include_xarrows"]),
    )
    backdrop_id = ir.backdrop
    backdrop_uri: str | None = None
    if backdrop_id:
        from ..media_vault import media_data_uri
        backdrop_uri = media_data_uri(str(backdrop_id))
    head_assets = bundle.render_head()

    if not is_deck:
        p0 = ir.pages[0]
        p_backdrop = p0.backdrop or backdrop_id
        p_uri = backdrop_uri
        if p_backdrop and p_backdrop != backdrop_id:
            from ..media_vault import media_data_uri
            p_uri = media_data_uri(str(p_backdrop))
        css_layout = _layout_css(
            preset,
            backdrop_uri=p_uri if p0.archetype != "gov-redhead-official" else None,
            tile_backdrop=_should_tile_media(p_backdrop),
            density=p0.density,
        )
        inner, uses_xarrows = _render_page_canvas(
            p0,
            preset=preset,
            theme=bundle.theme,
            registry=reg,
            resolved_shapes=bundle.shapes,
            footer_fallback=ir.footer,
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
            slide_titles=[p0.header.get("title") or doc_title],
            slide_notes=[p0.speaker_notes],
            needs_local_scripts=uses_xarrows,
            wait_selector="svg.ic-xarrow-layer" if uses_xarrows else None,
            source_spec=spec,
            ir=ir.to_dict(),
            pagination_log=pagination_log,
        )

    slide_htmls: list[str] = []
    slide_inners: list[str] = []
    slide_titles: list[str] = []
    slide_notes: list[str] = []
    any_xarrows = False
    total_slides = len(ir.pages)
    default_css = _layout_css(
        preset,
        backdrop_uri=backdrop_uri,
        tile_backdrop=_should_tile_media(backdrop_id),
        density="balanced",
    )
    for idx, p in enumerate(ir.pages, 1):
        sl_title = p.header.get("title") or f"Slide {idx}"
        sl_badge = p.header.get("badge") or f"{idx:02d} / {total_slides:02d}"
        inner, uses_xarrows = _render_page_canvas(
            p,
            preset=preset,
            theme=bundle.theme,
            registry=reg,
            resolved_shapes=bundle.shapes,
            default_badge=sl_badge,
            footer_fallback=ir.footer or doc_title,
        )
        any_xarrows = any_xarrows or uses_xarrows
        slide_titles.append(sl_title)
        slide_notes.append(p.speaker_notes)
        slide_inners.append(inner)
        sl_backdrop = p.backdrop
        if (sl_backdrop and sl_backdrop != backdrop_id) or p.density != "balanced" or p.archetype == "gov-redhead-official":
            from ..media_vault import media_data_uri
            sl_uri = None if p.archetype == "gov-redhead-official" else (
                media_data_uri(str(sl_backdrop)) if sl_backdrop else None
            )
            sl_css = _layout_css(
                preset,
                backdrop_uri=sl_uri,
                tile_backdrop=_should_tile_media(sl_backdrop),
                density=p.density,
            )
        else:
            sl_css = default_css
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
    overview_html = _wrap_html_doc(doc_title, head_assets, default_css, combined_body, extra_style=print_extra)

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
        needs_local_scripts=any_xarrows,
        wait_selector="svg.ic-xarrow-layer" if any_xarrows else None,
        source_spec=spec,
        ir=ir.to_dict(),
        pagination_log=pagination_log,
    )


__all__ = ["CompiledDocument", "compile_spec"]
