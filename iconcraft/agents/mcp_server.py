"""Pure-stdlib JSON-RPC 2.0 stdio MCP v4 server (2025-06-18 ResourceLink, 3-tier detail, 17 tools)."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import traceback
from typing import Any, Callable, TextIO

from ..charts import CHART_KINDS, render_chart
from ..export import CANVAS_PRESETS, export_artifact
from ..ingest import (
    import_iconify_json,
    ingest_directory,
    ingest_font,
    ingest_icon,
    ingest_media,
    ingest_shape,
    list_user_assets,
    remove_user_asset,
)
from ..lint import LINT_RULES, lint_html, lint_path, lint_wechat_html
from ..media_vault import load_media_registry, media_data_uri, media_img_tag
from ..primitives import (
    SHAPE_GENERATORS,
    generate_corner_frame_svg,
    generate_divider_svg,
    generate_grid_fade,
    generate_layered_waves,
    generate_low_poly_grid,
    generate_organic_blob,
    generate_paper_grain_svg,
    generate_radial_burst,
    generate_stacked_peaks,
    generate_stamp_seal_frame,
    generate_topo_contours,
    load_shape,
)
from ..tokens import serialize as token_serialize
from ..tokens import system as token_system
from .resource_store import (
    apply_circuit_breaker,
    apply_field_mask,
    build_steering_error,
    get_resource_store,
    make_resource_link,
    paginate_items,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
SERVER_NAME = "iconcraft"
SERVER_VERSION = "4.0.0"

_SHAPE_GEN_MAP: dict[str, Callable[..., str]] = {
    "layered_waves": generate_layered_waves,
    "stacked_peaks": generate_stacked_peaks,
    "organic_blob": generate_organic_blob,
    "low_poly_grid": generate_low_poly_grid,
    "topo_contours": generate_topo_contours,
    "radial_burst": generate_radial_burst,
    "grid_fade": generate_grid_fade,
    "paper_grain": generate_paper_grain_svg,
    "divider": generate_divider_svg,
    "corner_frame": generate_corner_frame_svg,
    "stamp_seal": generate_stamp_seal_frame,
}


def _get_reg():
    from ..registry import get_registry
    return get_registry()


def _detail_mode(args: dict[str, Any], default: str = "summary") -> str:
    val = str(args.get("detail") or default).strip().lower()
    return val if val in ("index", "summary", "full") else default


def _compact_entry(item: Any, detail: str) -> Any:
    if not isinstance(item, dict):
        return item
    if detail == "index":
        out: dict[str, Any] = {}
        for k in ("id", "name", "title", "label_zh", "category", "kind", "family", "style", "presets"):
            if k in item:
                out[k] = item[k]
        return out or dict(list(item.items())[:3])
    if detail == "summary":
        skip = {"svg", "html", "css", "template", "raw", "data_uri", "head_html"}
        return {k: v for k, v in item.items() if k not in skip and not str(k).startswith("_")}
    return item


def _hydrate_ir_from_args(args: dict[str, Any]) -> Any:
    if isinstance(args.get("ir"), dict):
        return args["ir"]
    if isinstance(args.get("spec"), dict):
        return args["spec"]
    ir_handle = args.get("ir_handle")
    if ir_handle:
        stored = get_resource_store().get_by_handle(str(ir_handle))
        if stored is None:
            raise KeyError(f"Unknown ir_handle {ir_handle!r}. Call iconcraft_plan first.")
        if isinstance(stored.obj, dict):
            return stored.obj
        return json.loads(stored.text)
    if args.get("ir_path"):
        return Path(str(args["ir_path"]))
    if args.get("markdown"):
        return str(args["markdown"])
    if args.get("source"):
        src = str(args["source"])
        p = Path(src)
        return p if p.is_file() else src
    raise ValueError("Provide one of: 'ir_handle', 'ir', 'spec', 'ir_path', 'markdown', or 'source'.")


def _tool_doctor(_args: dict[str, Any]) -> dict[str, Any]:
    reg = _get_reg()
    rep = reg.verify_all()
    user_assets = list_user_assets()
    rep["user_assets"] = {k: len(v) for k, v in user_assets.items()}
    return rep


def _tool_search(args: dict[str, Any]) -> dict[str, Any]:
    query = str(args.get("query") or "").strip()
    if not query:
        raise ValueError("query is required")
    kind = args.get("kind")
    detail = _detail_mode(args, "summary")
    limit = max(1, min(50, int(args.get("limit", 12))))
    offset = max(0, int(args.get("offset", 0)))
    fields = args.get("fields")
    raw = _get_reg().search(query, kind=str(kind) if kind else None, limit=max(limit + offset, limit))
    matches = [_compact_entry(m, detail) for m in raw.get("matches", [])]
    page_matches, p_meta = paginate_items(matches, offset=offset, limit=limit)
    page_matches = apply_field_mask(page_matches, fields)
    out: dict[str, Any] = {
        "query": query,
        "detail": detail,
        "matches": page_matches,
        "pagination": p_meta,
    }
    if "icons" in raw:
        icons_list = [_compact_entry(ic, detail) for ic in raw.get("icons", [])]
        out["icons"] = apply_field_mask(icons_list[:limit], fields)
    return out


def _tool_describe(args: dict[str, Any]) -> dict[str, Any]:
    rid = str(args.get("id") or "").strip()
    if not rid:
        raise ValueError("id is required")
    detail = _detail_mode(args, "summary")
    info = _get_reg().describe(rid)
    if detail != "full":
        return _compact_entry(info, detail)
    return info


def _tool_list(args: dict[str, Any]) -> dict[str, Any]:
    kind = str(args.get("kind") or "").strip() or None
    category = args.get("category")
    detail = _detail_mode(args, "summary")
    offset = max(0, int(args.get("offset", 0)))
    limit = max(1, min(200, int(args.get("limit", 20))))
    fields = args.get("fields")
    reg = _get_reg()

    # Multi-vault overview (default when kind omitted or 'all')
    if not kind or kind == "all":
        all_data = reg.list_resources(None, category=str(category) if category else None)
        if detail == "full":
            return all_data
        index_summary: dict[str, Any] = {}
        for k, v in all_data.items():
            if isinstance(v, list):
                sample_ids = [
                    (x.get("id") or x.get("name") or str(x)) if isinstance(x, dict) else str(x)
                    for x in v[:3]
                ]
                index_summary[k] = {"count": len(v), "sample": sample_ids}
            elif isinstance(v, dict):
                keys = list(v.keys())
                index_summary[k] = {"count": len(keys), "sample": keys[:5]}
        return {
            "detail": detail,
            "vaults": index_summary,
            "hint": "Pass kind='<vault>' with offset/limit (and optional detail='full' or fields=[...]) to inspect items.",
        }

    raw = reg.list_resources(kind, category=str(category) if category else None)
    if not raw:
        return {"kind": kind, "items": [], "pagination": paginate_items([], offset=offset, limit=limit)[1]}

    # Most vaults return {key: list_or_dict}
    list_key = next(iter(raw.keys()))
    collection = raw[list_key]
    if isinstance(collection, list):
        compacted = [_compact_entry(it, detail) for it in collection]
        page_items, p_meta = paginate_items(compacted, offset=offset, limit=limit)
        page_items = apply_field_mask(page_items, fields)
        return {
            "kind": kind,
            "detail": detail,
            list_key: page_items,
            "pagination": p_meta,
        }
    return raw


def _tool_icons(args: dict[str, Any]) -> dict[str, Any]:
    from .. import search as icon_search
    reg = _get_reg()
    query = str(args.get("query") or "").strip()
    if not query:
        raise ValueError("query is required")
    family = str(args.get("family") or "all")
    detail = _detail_mode(args, "summary")
    top = max(1, min(30, int(args.get("limit") or args.get("top") or 5)))
    offset = max(0, int(args.get("offset", 0)))
    include_svg = bool(args.get("include_svg", False)) or detail == "full"
    ranked = icon_search.rank(reg.catalog, query, family=family, top=min(50, top + offset))
    cands = list(ranked.get("candidates", []))
    page_cands, p_meta = paginate_items(cands, offset=offset, limit=top)
    if include_svg:
        for cand in page_cands:
            rec = reg.catalog.icons.get(cand["id"])
            if rec:
                cand["svg"] = rec.svg
    else:
        page_cands = [_compact_entry(c, detail) for c in page_cands]
    page_cands = apply_field_mask(page_cands, args.get("fields"))
    return {
        "query": query,
        "status": ranked.get("status", "SUGGESTED"),
        "detail": detail,
        "candidates": page_cands,
        "pagination": p_meta,
    }


def _tool_theme(args: dict[str, Any]) -> dict[str, Any]:
    theme_name = str(args.get("theme") or "apple-minimal")
    brand = args.get("brand")
    brand_ref = args.get("brand_ref")
    font_mode = args.get("font_mode")
    display_font = args.get("display_font")
    heading_font = args.get("heading_font")
    body_font = args.get("body_font")
    fmt = str(args.get("format") or "css").lower()
    detail = _detail_mode(args, "summary")

    if brand_ref and not brand:
        from ..director.brand import resolve_brand
        kit = resolve_brand(str(brand_ref))
        if kit is not None:
            brand = kit.primary_hex
            if not args.get("theme"):
                theme_name = kit.mood
            if not font_mode and kit.font_mode:
                font_mode = kit.font_mode

    if brand:
        t = token_system.derive_theme(
            str(brand), theme_name,
            font_mode=str(font_mode) if font_mode else None,
            display_font=str(display_font) if display_font else None,
            heading_font=str(heading_font) if heading_font else None,
            body_font=str(body_font) if body_font else None,
        )
    else:
        t = token_system.get_theme(
            theme_name,
            font_mode=str(font_mode) if font_mode else None,
            display_font=str(display_font) if display_font else None,
            heading_font=str(heading_font) if heading_font else None,
            body_font=str(body_font) if body_font else None,
        )

    if fmt in ("json", "dtcg"):
        tok_fmt = "dtcg" if fmt == "dtcg" else "flat"
        return {
            "theme": theme_name,
            "font_mode": t.font_mode,
            "format": tok_fmt,
            "tokens": json.loads(token_serialize.json_tokens(t, format=tok_fmt)),
        }

    include_fonts = bool(args.get("include_fonts", True))
    css_text = token_serialize.css(
        t,
        include_primitives=bool(args.get("include_primitives", False)),
        include_fonts=include_fonts,
    )
    if args.get("out_file"):
        out_p = Path(str(args["out_file"]))
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(css_text, encoding="utf8")

    # Return raw CSS only when explicitly requested via detail='full' or compact include_fonts=False
    if detail == "full" or (not include_fonts and len(css_text) <= 5000):
        return {
            "theme": theme_name,
            "font_mode": t.font_mode,
            "required_fonts": list(t.required_fonts),
            "css": css_text,
        }

    stored = get_resource_store().put(
        "theme",
        theme_name,
        css_text,
        mime_type="text/css",
        name=f"Theme CSS ({theme_name})",
        obj=t,
    )
    return {
        "theme": theme_name,
        "font_mode": t.font_mode,
        "required_fonts": list(t.required_fonts),
        "brand_primary": t.brand_primary,
        "canvas_bg": t.canvas_bg,
        "surface_bg": t.surface_bg,
        "ink_primary": t.ink_primary,
        "accent_highlight": t.accent_highlight,
        "css_bytes": stored.bytes,
        "theme_handle": stored.handle,
        "resource_uri": stored.uri,
        "hint": "Full CSS (including offline @font-face) stored out-of-band. Read resource_uri or pass detail='full'.",
        "_resource_links": [make_resource_link(stored, f"Lossless CSS for theme {theme_name}")],
    }


def _tool_bundle(args: dict[str, Any]) -> dict[str, Any]:
    reg = _get_reg()
    detail = _detail_mode(args, "summary")
    theme_name = str(args.get("theme") or "apple-minimal")
    brand = str(args["brand"]) if args.get("brand") else None
    bundle = reg.resolve_bundle(
        theme=theme_name,
        brand=brand,
        font_mode=str(args["font_mode"]) if args.get("font_mode") else None,
        display_font=str(args["display_font"]) if args.get("display_font") else None,
        heading_font=str(args["heading_font"]) if args.get("heading_font") else None,
        body_font=str(args["body_font"]) if args.get("body_font") else None,
        icons=list(args.get("icons") or ()),
        shapes=list(args.get("shapes") or ()),
        components=list(args.get("components") or ()),
        arrows=list(args.get("arrows") or ()),
        annotations=list(args.get("annotations") or ()),
        include_ui_css=bool(args.get("include_ui_css", False)),
        include_prose=bool(args.get("include_prose", False)),
        include_display=bool(args.get("include_display", False)),
        include_xarrows=bool(args.get("include_xarrows", False)),
        include_rough=bool(args.get("include_rough", False)),
        inline_vendor=bool(args.get("inline_vendor", False)),
    )
    head_html = bundle.render_head()
    if args.get("out_file"):
        out_p = Path(str(args["out_file"]))
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(head_html, encoding="utf8")

    stored = get_resource_store().put(
        "bundle",
        theme_name,
        head_html,
        mime_type="text/html",
        name=f"ResourceBundle ({theme_name})",
        obj=bundle,
    )
    out = bundle.to_dict()
    out["required_fonts"] = list(bundle.theme.required_fonts)
    out["head_bytes"] = stored.bytes
    out["bundle_handle"] = stored.handle
    out["resource_uri"] = stored.uri

    if detail == "full":
        if bool(args.get("include_head", True)):
            out["head_html"] = head_html
        if args.get("include_svg_payloads", False):
            out["shape_svgs"] = bundle.shapes
            out["icon_svgs"] = {k: v["svg"] for k, v in bundle.icons.items()}
        return out

    # Default zero-loss dual-channel summary (< ~250 tokens!)
    out["hint"] = (
        "Zero-loss ResourceLink mode: pass bundle_handle to iconcraft_export, "
        "read resource_uri via resources/read, or pass detail='full' for inline head_html."
    )
    out["_resource_links"] = [make_resource_link(stored, f"Full tree-shaken <head> bundle for {theme_name}")]
    return out


def _tool_chart(args: dict[str, Any]) -> dict[str, Any]:
    kind = str(args.get("kind") or "bar")
    if kind not in CHART_KINDS:
        raise ValueError(f"Unknown chart kind {kind!r}. Valid: {list(CHART_KINDS)}")
    data = dict(args.get("data") or {})
    theme_name = str(args.get("theme") or "apple-minimal")
    svg = render_chart(kind, data, theme=theme_name)
    out_path = args.get("out_path")
    if out_path:
        p = Path(str(out_path))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(svg, "utf8")
        return {"kind": kind, "theme": theme_name, "out_path": str(p), "bytes": len(svg.encode("utf8"))}
    return {"kind": kind, "theme": theme_name, "svg": svg}


def _tool_diagram(args: dict[str, Any]) -> dict[str, Any]:
    from ..diagrams import (
        export_diagram,
        is_mermaid_sequence,
        mermaid_sequence_to_diagram_spec,
        mermaid_to_diagram_spec,
        normalize_diagram_spec,
        render_diagram_svg,
    )
    theme_name = str(args.get("style") or args.get("theme") or "apple-minimal")
    dstyle = str(args.get("diagram_style") or "xyflow-modern")
    if args.get("mermaid"):
        mm = str(args["mermaid"])
        title = str(args.get("title") or "Diagram")
        if is_mermaid_sequence(mm):
            raw_spec = mermaid_sequence_to_diagram_spec(mm, title=title, style=theme_name, diagram_style=dstyle)
        else:
            raw_spec = mermaid_to_diagram_spec(
                mm, title=title, style=theme_name, diagram_style=dstyle,
            )
            if args.get("diagram_type"):
                raw_spec["diagram_type"] = str(args["diagram_type"])
    elif isinstance(args.get("spec"), dict):
        raw_spec = dict(args["spec"])
        raw_spec.setdefault("style", theme_name)
    else:
        raise ValueError("Provide either 'mermaid' string or 'spec' DiagramSpec v2 dict")
    norm = normalize_diagram_spec(raw_spec)
    out_dir = args.get("out_dir")
    if out_dir:
        return export_diagram(
            norm,
            Path(str(out_dir)),
            png=bool(args.get("png", False)),
            pptx=bool(args.get("pptx", False)),
            cat=_get_reg().catalog,
        )
    svg, layout, routed, _ = render_diagram_svg(norm, cat=_get_reg().catalog, slot=str(args.get("slot") or "mcp_diag"))
    return {
        "diagram_type": layout.diagram_type,
        "diagram_style": layout.diagram_style,
        "width": layout.width,
        "height": layout.height,
        "node_count": len(layout.nodes),
        "edge_count": len(routed),
        "svg": svg,
    }


def _tool_shape(args: dict[str, Any]) -> dict[str, Any]:
    shape_id = args.get("id")
    generator = args.get("generator")
    primary = args.get("primary")
    secondary = args.get("secondary")
    if shape_id:
        svg = load_shape(
            str(shape_id),
            primary=str(primary) if primary else None,
            secondary=str(secondary) if secondary else None,
        )
        return {"id": str(shape_id), "svg": svg}
    if generator:
        gen_name = str(generator)
        fn = _SHAPE_GEN_MAP.get(gen_name)
        if fn is None:
            raise ValueError(f"Unknown generator {gen_name!r}. Valid: {list(SHAPE_GENERATORS)}")
        params = dict(args.get("params") or {})
        if primary:
            params.setdefault("primary", str(primary))
        if secondary:
            params.setdefault("secondary", str(secondary))
        svg = fn(**params)
        return {"generator": gen_name, "svg": svg}
    raise ValueError("Provide either 'id' (curated/user shape) or 'generator'")


def _tool_media(args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or "list").lower()
    detail = _detail_mode(args, "summary")
    if action == "list":
        reg = load_media_registry(include_user=True)
        cat = args.get("category")
        items = list(reg["media"].values())
        if cat:
            items = [x for x in items if x.get("category") == str(cat)]
        cleaned = [_compact_entry(it, detail) for it in items]
        page_items, p_meta = paginate_items(
            cleaned, offset=int(args.get("offset", 0)), limit=int(args.get("limit", 20))
        )
        page_items = apply_field_mask(page_items, args.get("fields"))
        return {
            "count": len(items),
            "categories": reg["categories"],
            "media": page_items,
            "pagination": p_meta,
        }
    media_id = str(args.get("id") or "").strip()
    if not media_id:
        raise ValueError("id is required for action='data_uri' or 'img_tag'")
    if action == "data_uri":
        uri_str = media_data_uri(media_id)
        if detail != "full" and len(uri_str) > 4096:
            stored = get_resource_store().put("media", media_id, uri_str, mime_type="text/plain", name=f"Media data URI ({media_id})")
            return {
                "id": media_id,
                "bytes": stored.bytes,
                "media_handle": stored.handle,
                "resource_uri": stored.uri,
                "_resource_links": [make_resource_link(stored, f"RFC 2397 data URI for {media_id}")],
            }
        return {"id": media_id, "data_uri": uri_str}
    if action == "img_tag":
        return {"id": media_id, "html": media_img_tag(media_id, alt=str(args.get("alt") or media_id))}
    raise ValueError(f"Unknown media action: {action!r}")


def _tool_export(args: dict[str, Any]) -> dict[str, Any]:
    source = args.get("spec") if isinstance(args.get("spec"), dict) else args.get("source")
    bundle_handle = args.get("bundle_handle")
    b_theme = str(args["theme"]) if args.get("theme") else None
    b_font_mode = str(args["font_mode"]) if args.get("font_mode") else None
    b_display = str(args["display_font"]) if args.get("display_font") else None
    b_heading = str(args["heading_font"]) if args.get("heading_font") else None
    b_body = str(args["body_font"]) if args.get("body_font") else None

    if bundle_handle:
        b_res = get_resource_store().get_by_handle(str(bundle_handle))
        if b_res is None:
            raise KeyError(f"Unknown bundle_handle {bundle_handle!r}.")
        b_obj = b_res.obj
        if b_obj is not None:
            b_theme = b_theme or b_obj.theme_name
            b_font_mode = b_font_mode or b_obj.font_mode

    if source is None and args.get("ir_handle"):
        ir_res = get_resource_store().get_by_handle(str(args["ir_handle"]))
        if ir_res is None:
            raise KeyError(f"Unknown ir_handle {args['ir_handle']!r}.")
        source = ir_res.obj if isinstance(ir_res.obj, dict) else json.loads(ir_res.text)

    out_dir = args.get("out_dir")
    if source is None or not out_dir:
        raise ValueError("Provide 'spec'/'ir_handle'/'source' and 'out_dir'.")
    return export_artifact(
        source,
        str(out_dir),
        formats=tuple(args.get("formats") or ("html", "png")),
        preset=str(args["preset"]) if args.get("preset") else None,
        theme=b_theme,
        font_mode=b_font_mode,
        display_font=b_display,
        heading_font=b_heading,
        body_font=b_body,
        art_direction=str(args["art_direction"]) if args.get("art_direction") else None,
        brand_ref=str(args["brand_ref"]) if args.get("brand_ref") else None,
        auto_paginate=bool(args["auto_paginate"]) if "auto_paginate" in args else None,
        pptx_mode=str(args.get("pptx_mode") or "image"),
        rasterize_display_titles=bool(args.get("rasterize_display_titles", False)),
        wechat_rasterize=bool(args.get("wechat_rasterize", False)),
        overwrite=bool(args.get("overwrite", True)),
    )


def _tool_lint(args: dict[str, Any]) -> dict[str, Any]:
    path = args.get("path")
    html_text = args.get("html")
    strict = bool(args.get("strict", False))
    browser = bool(args.get("browser", False))
    wechat = bool(args.get("wechat", False))
    ooxml = bool(args.get("ooxml", False))
    if path:
        report = lint_path(
            Path(str(path)),
            strict=strict,
            browser=browser,
            theme=args.get("theme"),
            wechat=wechat,
            ooxml=ooxml,
        )
    elif isinstance(html_text, str):
        report = (
            lint_wechat_html(html_text, filename="<inline>.html", strict=strict)
            if wechat
            else lint_html(html_text, filename="<inline>.html", strict=strict)
        )
    else:
        raise ValueError("Provide either 'path' or 'html'")
    out = report.to_dict()
    out["summary"] = report.format_text()
    return out


def _tool_ingest(args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or "list").lower()
    if action == "list":
        return list_user_assets(str(args["kind"]) if args.get("kind") else None)
    if action == "remove":
        return remove_user_asset(str(args["kind"]), str(args["id"]))
    src = str(args.get("source") or "")
    if not src:
        raise ValueError("source path is required")
    overwrite = bool(args.get("overwrite", False))
    if action == "icon":
        return ingest_icon(src, args.get("name"), label=str(args.get("label") or ""), terms=args.get("terms") or (), preserve_colors=bool(args.get("preserve_colors", False)), overwrite=overwrite)
    if action == "shape":
        return ingest_shape(src, args.get("name"), category=str(args.get("category") or "custom"), title=str(args.get("title") or ""), tags=args.get("tags") or (), scope=str(args.get("scope") or "user"), overwrite=overwrite)
    if action == "font":
        return ingest_font(src, args.get("font_id"), display_name_zh=str(args.get("display_name_zh") or ""), category=str(args.get("category") or "sans-modern"), overwrite=overwrite)
    if action == "media":
        return ingest_media(src, args.get("media_id"), category=str(args.get("category") or "photo"), title=str(args.get("title") or ""), tags=args.get("tags") or (), scope=str(args.get("scope") or "user"), overwrite=overwrite)
    if action == "batch":
        return ingest_directory(src, str(args.get("kind") or "icon"), category=str(args.get("category") or "custom"), scope=str(args.get("scope") or "user"), overwrite=overwrite)
    if action == "iconify":
        return import_iconify_json(src, pack_id=args.get("pack_id"), preserve_colors=bool(args.get("preserve_colors", False)))
    raise ValueError(f"Unknown ingest action: {action!r}")


# --- Stage 7 High-Level 3-Step Golden Workflow Tools ---

def _tool_plan(args: dict[str, Any]) -> dict[str, Any]:
    from ..director import plan_document
    detail = _detail_mode(args, "summary")
    source: Any
    if isinstance(args.get("spec"), dict):
        source = args["spec"]
    elif isinstance(args.get("ir"), dict):
        source = args["ir"]
    elif args.get("markdown"):
        source = str(args["markdown"])
    elif args.get("source"):
        s = str(args["source"])
        p = Path(s)
        source = p if p.is_file() else s
    else:
        raise ValueError("Provide 'markdown', 'source', 'spec', or 'ir'.")

    plan = plan_document(
        source,
        intent=str(args["intent"]) if args.get("intent") else None,
        preset=str(args["preset"]) if args.get("preset") else None,
        art_direction=str(args["art_direction"]) if args.get("art_direction") else None,
        theme=str(args["theme"]) if args.get("theme") else None,
        font_mode=str(args["font_mode"]) if args.get("font_mode") else None,
        brand_ref=str(args["brand_ref"]) if args.get("brand_ref") else None,
        auto_paginate=bool(args.get("auto_paginate", True)),
        workspace_dir=args.get("workspace_dir"),
    )
    ir_json = json.dumps(plan["ir"], ensure_ascii=False, indent=2)
    if args.get("out_ir"):
        op = Path(str(args["out_ir"]))
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(ir_json + "\n", encoding="utf8")

    stored = get_resource_store().put(
        "ir",
        plan["intent"],
        ir_json,
        mime_type="application/json",
        name=f"DocumentIR ({plan['intent']}, {plan['page_count']} pages)",
        obj=plan["ir"],
    )
    out = {k: v for k, v in plan.items() if k != "ir"}
    out["ir_handle"] = stored.handle
    out["resource_uri"] = stored.uri
    if detail == "full":
        out["ir"] = plan["ir"]
    else:
        out["hint"] = "Next step: call iconcraft_compose(ir_handle=..., out_dir=..., formats=['html','png','pptx'])."
        out["_resource_links"] = [make_resource_link(stored, "Canonical Document IR v4 plan")]
    return out


def _tool_compose(args: dict[str, Any]) -> dict[str, Any]:
    from ..director import compose_and_heal
    detail = _detail_mode(args, "summary")
    out_dir = args.get("out_dir")
    if not out_dir:
        raise ValueError("out_dir is required")
    source = _hydrate_ir_from_args(args)
    rep = compose_and_heal(
        source,
        str(out_dir),
        formats=tuple(args.get("formats") or ("html", "png")),
        intent=str(args["intent"]) if args.get("intent") else None,
        preset=str(args["preset"]) if args.get("preset") else None,
        art_direction=str(args["art_direction"]) if args.get("art_direction") else None,
        theme=str(args["theme"]) if args.get("theme") else None,
        font_mode=str(args["font_mode"]) if args.get("font_mode") else None,
        brand_ref=str(args["brand_ref"]) if args.get("brand_ref") else None,
        pptx_mode=str(args.get("pptx_mode") or "editable"),
        auto_paginate=bool(args.get("auto_paginate", True)),
        max_heal_rounds=int(args.get("max_heal_rounds", 2)),
        browser_lint=bool(args.get("browser_lint", True)),
        rasterize_display_titles=bool(args.get("rasterize_display_titles", False)),
        wechat_rasterize=bool(args.get("wechat_rasterize", False)),
        workspace_dir=args.get("workspace_dir"),
    )
    ir_dict = rep.pop("ir")
    ir_json = json.dumps(ir_dict, ensure_ascii=False, indent=2)
    stored = get_resource_store().put(
        "ir",
        rep.get("preset") or "composed",
        ir_json,
        mime_type="application/json",
        name=f"Composed IR ({rep.get('slide_count')} pages, score={rep.get('health_score')})",
        obj=ir_dict,
    )
    rep["ir_handle"] = stored.handle
    rep["resource_uri"] = stored.uri
    if detail == "full":
        rep["ir"] = ir_dict
    else:
        rep["_resource_links"] = [make_resource_link(stored, "Final healed Document IR v4")]
    return rep


def _tool_refine(args: dict[str, Any]) -> dict[str, Any]:
    from ..director import refine_ir
    detail = _detail_mode(args, "summary")
    source = _hydrate_ir_from_args(args)
    if isinstance(source, Path):
        source = json.loads(source.read_text(encoding="utf8"))
    elif isinstance(source, str):
        source = json.loads(source)

    res = refine_ir(
        source,
        page_id=str(args["page_id"]) if args.get("page_id") else None,
        page_index=int(args["page_index"]) if args.get("page_index") is not None else None,
        node_id=str(args["node_id"]) if args.get("node_id") else None,
        patch=dict(args.get("patch") or {}),
        operations=list(args.get("operations") or ()),
    )
    ir_dict = res["ir"]
    ir_json = json.dumps(ir_dict, ensure_ascii=False, indent=2)
    if args.get("out_ir"):
        op = Path(str(args["out_ir"]))
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(ir_json + "\n", encoding="utf8")

    stored = get_resource_store().put(
        "ir",
        "refined",
        ir_json,
        mime_type="application/json",
        name=f"Refined IR ({','.join(res['modified_pages'])})",
        obj=ir_dict,
    )
    out: dict[str, Any] = {
        "modified_pages": res["modified_pages"],
        "unchanged_pages": res["unchanged_pages"],
        "page_hashes_after": res["page_hashes_after"],
        "content_digest": res["content_digest"],
        "ir_handle": stored.handle,
        "resource_uri": stored.uri,
    }
    if args.get("out_dir"):
        exp = export_artifact(
            ir_dict,
            str(args["out_dir"]),
            formats=tuple(args.get("formats") or ("html", "png")),
            pptx_mode=str(args.get("pptx_mode") or "editable"),
            auto_paginate=False,
        )
        out["export"] = {
            "ok": exp["ok"],
            "outputs": exp["outputs"],
            "blocked_requests": exp["blocked_requests"],
        }
    if detail == "full":
        out["ir"] = ir_dict
    else:
        out["_resource_links"] = [make_resource_link(stored, "Updated Document IR v4 after surgical refine")]
    return out


_TOOLS: list[tuple[dict[str, Any], Callable[[dict[str, Any]], dict[str, Any]]]] = [
    ({"name": "iconcraft_doctor", "description": "Verify IconCraft offline asset locks, fonts, icons, shapes, media, diagrams, archetypes, and user assets.", "inputSchema": {"type": "object", "properties": {}}}, _tool_doctor),
    ({"name": "iconcraft_search", "description": "Unified bilingual search across all IconCraft vaults with detail/offset/limit/fields control.", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "kind": {"type": "string"}, "detail": {"type": "string", "enum": ["index", "summary", "full"]}, "offset": {"type": "integer"}, "limit": {"type": "integer"}, "fields": {"type": "array", "items": {"type": "string"}}}, "required": ["query"]}}, _tool_search),
    ({"name": "iconcraft_describe", "description": "Return metadata and Python usage snippet for any IconCraft resource ID.", "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}, "detail": {"type": "string", "enum": ["index", "summary", "full"]}}, "required": ["id"]}}, _tool_describe),
    ({"name": "iconcraft_list", "description": "List offline resources by kind with zero-loss index/summary/full detail & pagination.", "inputSchema": {"type": "object", "properties": {"kind": {"type": "string"}, "category": {"type": "string"}, "detail": {"type": "string", "enum": ["index", "summary", "full"]}, "offset": {"type": "integer"}, "limit": {"type": "integer"}, "fields": {"type": "array", "items": {"type": "string"}}}}}, _tool_list),
    ({"name": "iconcraft_icons", "description": "Rank and retrieve cleaned SVG icons from 21,393+ icons (include_svg=true or detail='full' for raw SVG).", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "family": {"type": "string"}, "top": {"type": "integer"}, "offset": {"type": "integer"}, "limit": {"type": "integer"}, "detail": {"type": "string", "enum": ["index", "summary", "full"]}, "include_svg": {"type": "boolean"}, "fields": {"type": "array", "items": {"type": "string"}}}, "required": ["query"]}}, _tool_icons),
    ({"name": "iconcraft_theme", "description": "Generate WCAG AA ThemeTokens (css via ResourceLink summary, flat JSON, or W3C DTCG 2025.10 JSON).", "inputSchema": {"type": "object", "properties": {"theme": {"type": "string"}, "brand": {"type": "string"}, "brand_ref": {"type": "string"}, "font_mode": {"type": "string"}, "display_font": {"type": "string"}, "heading_font": {"type": "string"}, "body_font": {"type": "string"}, "format": {"type": "string", "enum": ["css", "json", "dtcg"]}, "detail": {"type": "string", "enum": ["index", "summary", "full"]}, "include_primitives": {"type": "boolean"}, "include_fonts": {"type": "boolean"}, "out_file": {"type": "string"}}}}, _tool_theme),
    ({"name": "iconcraft_bundle", "description": "Resolve a tree-shaken ResourceBundle using zero-loss ResourceLink dual-channel handle (detail='full' for raw head_html).", "inputSchema": {"type": "object", "properties": {"theme": {"type": "string"}, "brand": {"type": "string"}, "font_mode": {"type": "string"}, "display_font": {"type": "string"}, "heading_font": {"type": "string"}, "body_font": {"type": "string"}, "icons": {"type": "array", "items": {"type": "string"}}, "shapes": {"type": "array", "items": {"type": "string"}}, "components": {"type": "array", "items": {"type": "string"}}, "arrows": {"type": "array", "items": {"type": "string"}}, "annotations": {"type": "array", "items": {"type": "string"}}, "include_ui_css": {"type": "boolean"}, "include_prose": {"type": "boolean"}, "include_display": {"type": "boolean"}, "include_head": {"type": "boolean"}, "include_svg_payloads": {"type": "boolean"}, "detail": {"type": "string", "enum": ["index", "summary", "full"]}, "out_file": {"type": "string"}}}}, _tool_bundle),
    ({"name": "iconcraft_chart", "description": "Render an offline validated SVG chart (bar, line, donut, gauge, radar, heatmap, funnel).", "inputSchema": {"type": "object", "properties": {"kind": {"type": "string"}, "data": {"type": "object"}, "theme": {"type": "string"}, "out_path": {"type": "string"}}, "required": ["kind", "data"]}}, _tool_chart),
    ({"name": "iconcraft_diagram", "description": "Render DiagramSpec v2 or Mermaid (flowchart/sequence) into validated SVG or export directory (SVG/HTML/PNG/PPTX).", "inputSchema": {"type": "object", "properties": {"mermaid": {"type": "string"}, "spec": {"type": "object"}, "title": {"type": "string"}, "style": {"type": "string"}, "diagram_type": {"type": "string"}, "diagram_style": {"type": "string"}, "out_dir": {"type": "string"}, "png": {"type": "boolean"}, "pptx": {"type": "boolean"}}}}, _tool_diagram),
    ({"name": "iconcraft_shape", "description": "Load a curated/user SVG shape or run one of 11 deterministic parametric SVG generators.", "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}, "generator": {"type": "string"}, "params": {"type": "object"}, "primary": {"type": "string"}, "secondary": {"type": "string"}}}}, _tool_shape),
    ({"name": "iconcraft_media", "description": "List local textures/backdrops/photos or return offline RFC 2397 data URI / <img> tag.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["list", "data_uri", "img_tag"]}, "id": {"type": "string"}, "category": {"type": "string"}, "alt": {"type": "string"}, "detail": {"type": "string", "enum": ["index", "summary", "full"]}, "offset": {"type": "integer"}, "limit": {"type": "integer"}, "fields": {"type": "array", "items": {"type": "string"}}}}}, _tool_media),
    ({"name": "iconcraft_export", "description": "Export a spec, ir_handle, or bundle_handle to HTML, portable-html, wechat-html, PNG, PDF, or editable/image PPTX.", "inputSchema": {"type": "object", "properties": {"spec": {"type": "object"}, "source": {"type": "string"}, "ir_handle": {"type": "string"}, "bundle_handle": {"type": "string"}, "out_dir": {"type": "string"}, "formats": {"type": "array", "items": {"type": "string"}}, "preset": {"type": "string"}, "theme": {"type": "string"}, "art_direction": {"type": "string"}, "brand_ref": {"type": "string"}, "font_mode": {"type": "string"}, "display_font": {"type": "string"}, "heading_font": {"type": "string"}, "body_font": {"type": "string"}, "auto_paginate": {"type": "boolean"}, "pptx_mode": {"type": "string", "enum": ["image", "editable"]}, "rasterize_display_titles": {"type": "boolean"}, "wechat_rasterize": {"type": "boolean"}, "overwrite": {"type": "boolean"}}, "required": ["out_dir"]}}, _tool_export),
    ({"name": "iconcraft_lint", "description": "Run IconCraft design-system linter rules IC001-IC012, browser IC101-IC106, WeChat IC201-IC206, and ECMA-376 OOXML.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "html": {"type": "string"}, "theme": {"type": "string"}, "browser": {"type": "boolean"}, "wechat": {"type": "boolean"}, "ooxml": {"type": "boolean"}, "strict": {"type": "boolean"}}}}, _tool_lint),
    ({"name": "iconcraft_ingest", "description": "Ingest local SVG icons/shapes, fonts, media, batch folders, or offline Iconify JSON packs into ICONCRAFT_HOME (~/.iconcraft).", "inputSchema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["icon", "shape", "font", "media", "batch", "iconify", "list", "remove"]}, "source": {"type": "string"}, "kind": {"type": "string"}, "id": {"type": "string"}, "name": {"type": "string"}, "category": {"type": "string"}, "scope": {"type": "string"}, "overwrite": {"type": "boolean"}}, "required": ["action"]}}, _tool_ingest),
    # 3 High-Level Workflow Tools (Stage 7: Golden 3-Step Flow)
    ({"name": "iconcraft_plan", "description": "Step 1 of Golden Workflow: Deterministically plan Markdown/outline/spec into Canonical Document IR v4 with anti-monotony rhythm & icon dedup (returns ir_handle + ResourceLink).", "inputSchema": {"type": "object", "properties": {"markdown": {"type": "string"}, "source": {"type": "string"}, "spec": {"type": "object"}, "ir": {"type": "object"}, "intent": {"type": "string"}, "preset": {"type": "string"}, "art_direction": {"type": "string"}, "theme": {"type": "string"}, "font_mode": {"type": "string"}, "brand_ref": {"type": "string"}, "auto_paginate": {"type": "boolean"}, "out_ir": {"type": "string"}, "workspace_dir": {"type": "string"}, "detail": {"type": "string", "enum": ["index", "summary", "full"]}}}}, _tool_plan),
    ({"name": "iconcraft_compose", "description": "Step 2 of Golden Workflow: Export, lint, and run bounded Auto-Heal (<=2 rounds with monotonic rollback & content_digest lock) on an ir_handle or Markdown/spec.", "inputSchema": {"type": "object", "properties": {"ir_handle": {"type": "string"}, "ir": {"type": "object"}, "spec": {"type": "object"}, "ir_path": {"type": "string"}, "markdown": {"type": "string"}, "source": {"type": "string"}, "out_dir": {"type": "string"}, "formats": {"type": "array", "items": {"type": "string"}}, "intent": {"type": "string"}, "preset": {"type": "string"}, "art_direction": {"type": "string"}, "theme": {"type": "string"}, "font_mode": {"type": "string"}, "brand_ref": {"type": "string"}, "pptx_mode": {"type": "string", "enum": ["image", "editable"]}, "auto_paginate": {"type": "boolean"}, "max_heal_rounds": {"type": "integer"}, "browser_lint": {"type": "boolean"}, "rasterize_display_titles": {"type": "boolean"}, "wechat_rasterize": {"type": "boolean"}, "workspace_dir": {"type": "string"}, "detail": {"type": "string", "enum": ["index", "summary", "full"]}}, "required": ["out_dir"]}}, _tool_compose),
    ({"name": "iconcraft_refine", "description": "Step 3 of Golden Workflow: Surgically patch a single page_id or node_id inside an IR v4 without mutating sibling pages (SHA-256 Edit Locality).", "inputSchema": {"type": "object", "properties": {"ir_handle": {"type": "string"}, "ir": {"type": "object"}, "ir_path": {"type": "string"}, "page_id": {"type": "string"}, "page_index": {"type": "integer"}, "node_id": {"type": "string"}, "patch": {"type": "object"}, "operations": {"type": "array", "items": {"type": "object"}}, "out_ir": {"type": "string"}, "out_dir": {"type": "string"}, "formats": {"type": "array", "items": {"type": "string"}}, "pptx_mode": {"type": "string", "enum": ["image", "editable"]}, "detail": {"type": "string", "enum": ["index", "summary", "full"]}}}}, _tool_refine),
]

MCP_TOOL_NAMES: tuple[str, ...] = tuple(spec["name"] for spec, _ in _TOOLS)
_TOOL_DISPATCH: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {spec["name"]: fn for spec, fn in _TOOLS}


def _build_resources() -> list[tuple[dict[str, Any], Callable[[], str]]]:
    from ..composer import list_archetypes, list_art_directions
    from ..diagrams import list_diagram_extensions
    from .adapters import build_capability_manifest

    skill_path = _REPO_ROOT / "SKILL.md"
    return [
        ({"uri": "iconcraft://manifest", "name": "IconCraft Capability Manifest", "mimeType": "application/json"}, lambda: json.dumps(build_capability_manifest(), ensure_ascii=False, indent=2)),
        ({"uri": "iconcraft://skill", "name": "IconCraft Agent Playbook (SKILL.md)", "mimeType": "text/markdown"}, lambda: skill_path.read_text("utf8") if skill_path.is_file() else ""),
        ({"uri": "iconcraft://themes", "name": "Theme Recipes", "mimeType": "application/json"}, lambda: json.dumps(_get_reg().list_resources("themes"), ensure_ascii=False, indent=2)),
        ({"uri": "iconcraft://fonts", "name": "Fonts & Typography Modes", "mimeType": "application/json"}, lambda: json.dumps({**_get_reg().list_resources("fonts"), **_get_reg().list_resources("font_modes")}, ensure_ascii=False, indent=2)),
        ({"uri": "iconcraft://charts", "name": "Offline Vector Charts", "mimeType": "application/json"}, lambda: json.dumps(_get_reg().list_resources("charts"), ensure_ascii=False, indent=2)),
        ({"uri": "iconcraft://diagrams", "name": "Diagram Extensions", "mimeType": "application/json"}, lambda: json.dumps(list_diagram_extensions(), ensure_ascii=False, indent=2)),
        ({"uri": "iconcraft://presets", "name": "Export Canvas Presets", "mimeType": "application/json"}, lambda: json.dumps([p.to_dict() for p in CANVAS_PRESETS.values()], ensure_ascii=False, indent=2)),
        ({"uri": "iconcraft://lint-rules", "name": "Design-System Lint Rules", "mimeType": "application/json"}, lambda: json.dumps([{"id": r.id, "name": r.name, "severity": r.severity, "summary": r.summary, "suggestion": r.suggestion} for r in LINT_RULES.values()], ensure_ascii=False, indent=2)),
        ({"uri": "iconcraft://archetypes", "name": "14 Orthogonal Scene Archetypes", "mimeType": "application/json"}, lambda: json.dumps(list_archetypes(), ensure_ascii=False, indent=2)),
        ({"uri": "iconcraft://art-directions", "name": "8 Orthogonal Art Direction Recipes", "mimeType": "application/json"}, lambda: json.dumps(list_art_directions(), ensure_ascii=False, indent=2)),
    ]


MCP_RESOURCE_URIS: tuple[str, ...] = (
    "iconcraft://manifest",
    "iconcraft://skill",
    "iconcraft://themes",
    "iconcraft://fonts",
    "iconcraft://charts",
    "iconcraft://diagrams",
    "iconcraft://presets",
    "iconcraft://lint-rules",
    "iconcraft://archetypes",
    "iconcraft://art-directions",
)


def handle_rpc_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 MCP message and return a response dict (or None for notifications)."""
    if not isinstance(msg, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
    method = msg.get("method")
    req_id = msg.get("id")
    is_notification = "id" not in msg
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    def _ok(result: Any) -> dict[str, Any] | None:
        return None if is_notification else {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _err(code: int, message: str) -> dict[str, Any] | None:
        return None if is_notification else {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    if method == "notifications/initialized" or method == "notifications/cancelled":
        return None
    if method == "ping":
        return _ok({})
    if method == "initialize":
        req_ver = str(params.get("protocolVersion") or SUPPORTED_PROTOCOLS[0])
        ver = req_ver if req_ver in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
        return _ok({
            "protocolVersion": ver,
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        })
    if method == "tools/list":
        return _ok({"tools": [spec for spec, _ in _TOOLS]})
    if method == "tools/call":
        name = str(params.get("name") or "")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return _err(-32602, "Tool arguments must be an object")
        fn = _TOOL_DISPATCH.get(name)
        if fn is None:
            return _err(-32602, f"Unknown tool: {name}")
        try:
            res = fn(arguments)
            extra_links = res.pop("_resource_links", []) if isinstance(res, dict) else []
            detail = _detail_mode(arguments, "summary")
            final_res, cb_links = apply_circuit_breaker(name, res, detail=detail)
            content: list[dict[str, Any]] = [
                {"type": "text", "text": json.dumps(final_res, ensure_ascii=False, indent=2)},
                *extra_links,
                *cb_links,
            ]
            return _ok({"content": content, "isError": False})
        except Exception as exc:
            print(f"[iconcraft-mcp] tool {name} error: {exc}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            err_payload = build_steering_error(name, exc)
            return _ok({
                "content": [{"type": "text", "text": json.dumps(err_payload, ensure_ascii=False)}],
                "isError": True,
            })
    if method == "resources/list":
        return _ok({"resources": [meta for meta, _ in _build_resources()]})
    if method == "resources/read":
        uri = str(params.get("uri") or "")
        # First check dynamic out-of-band ResourceStore handles
        dyn = get_resource_store().get_by_uri(uri)
        if dyn is not None:
            return _ok({"contents": [{"uri": dyn.uri, "mimeType": dyn.mime_type, "text": dyn.text}]})
        res_map = {meta["uri"]: (meta, fn) for meta, fn in _build_resources()}
        entry = res_map.get(uri)
        if entry is None:
            return _err(-32602, f"Unknown resource URI: {uri}")
        meta, fn = entry
        return _ok({"contents": [{"uri": uri, "mimeType": meta["mimeType"], "text": fn()}]})

    if is_notification:
        return None
    return _err(-32601, f"Method not found: {method}")


def serve_stdio(stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    """Run the newline-delimited JSON-RPC 2.0 MCP server loop on stdin/stdout."""
    inp = stdin or sys.stdin
    out = stdout or sys.stdout
    for raw_line in inp:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}
            out.write(json.dumps(err, ensure_ascii=False) + "\n")
            out.flush()
            continue
        resp = handle_rpc_message(msg)
        if resp is not None:
            out.write(json.dumps(resp, ensure_ascii=False) + "\n")
            out.flush()
    return 0


def self_test() -> dict[str, Any]:
    """Run an offline in-process JSON-RPC loopback check across MCP v4 (2025-06-18, ResourceLink, 17 tools)."""
    import io
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "self-test", "version": "4.0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "resources/list"},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "iconcraft_doctor", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "iconcraft_bundle", "arguments": {"theme": "weibei-ink", "include_head": True}}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "iconcraft_plan", "arguments": {"markdown": "# Self Test\n---\n## KPI\n- KPI: Score = 99% (+1%)"}}},
        {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "iconcraft_describe", "arguments": {"id": "nonexistent:xyz"}}},
    ]
    buf_in = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    buf_out = io.StringIO()
    serve_stdio(buf_in, buf_out)
    responses = [json.loads(ln) for ln in buf_out.getvalue().splitlines() if ln.strip()]
    by_id = {r["id"]: r for r in responses}
    tools_list = by_id[2]["result"]["tools"]
    res_list = by_id[3]["result"]["resources"]
    doc_payload = json.loads(by_id[4]["result"]["content"][0]["text"])
    bundle_content = by_id[5]["result"]["content"]
    bundle_text = bundle_content[0]["text"]
    bundle_slim_ok = len(bundle_text) < 2500 and any(c.get("type") == "resource_link" for c in bundle_content)
    plan_payload = json.loads(by_id[6]["result"]["content"][0]["text"])
    err_payload = json.loads(by_id[7]["result"]["content"][0]["text"])
    err_isolated = bool(by_id[7]["result"]["isError"]) and bool(err_payload.get("hint"))

    # Verify out-of-band hydration via resources/read works cleanly
    b_uri = json.loads(bundle_text).get("resource_uri", "")
    read_resp = handle_rpc_message({"jsonrpc": "2.0", "id": 9, "method": "resources/read", "params": {"uri": b_uri}})
    hydrate_ok = bool(read_resp and "<style" in read_resp["result"]["contents"][0]["text"])

    ok = (
        len(responses) == 7
        and by_id[1]["result"]["protocolVersion"] == "2025-06-18"
        and len(tools_list) == len(MCP_TOOL_NAMES)
        and len(res_list) == len(MCP_RESOURCE_URIS)
        and bool(doc_payload.get("ok"))
        and bundle_slim_ok
        and hydrate_ok
        and bool(plan_payload.get("ir_handle"))
        and err_isolated
    )
    return {
        "ok": ok,
        "protocol": by_id[1]["result"]["protocolVersion"],
        "tools_count": len(tools_list),
        "resources_count": len(res_list),
        "bundle_summary_chars": len(bundle_text),
        "hydrate_ok": hydrate_ok,
        "doctor_ok": bool(doc_payload.get("ok")),
        "error_isolation_ok": err_isolated,
    }


__all__ = [
    "MCP_RESOURCE_URIS",
    "MCP_TOOL_NAMES",
    "SUPPORTED_PROTOCOLS",
    "handle_rpc_message",
    "self_test",
    "serve_stdio",
]
