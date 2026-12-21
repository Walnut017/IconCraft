"""Pure-stdlib JSON-RPC 2.0 stdio MCP server exposing all IconCraft v3.0 capabilities."""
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
from ..lint import LINT_RULES, lint_html, lint_path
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

_REPO_ROOT = Path(__file__).resolve().parents[2]
SUPPORTED_PROTOCOLS = ("2025-03-26", "2024-11-05")
SERVER_NAME = "iconcraft"
SERVER_VERSION = "3.0.0"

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
    limit = max(1, min(50, int(args.get("limit", 12))))
    return _get_reg().search(query, kind=str(kind) if kind else None, limit=limit)


def _tool_describe(args: dict[str, Any]) -> dict[str, Any]:
    rid = str(args.get("id") or "").strip()
    if not rid:
        raise ValueError("id is required")
    return _get_reg().describe(rid)


def _tool_list(args: dict[str, Any]) -> dict[str, Any]:
    kind = args.get("kind")
    category = args.get("category")
    return _get_reg().list_resources(
        str(kind) if kind else None,
        category=str(category) if category else None,
    )


def _tool_icons(args: dict[str, Any]) -> dict[str, Any]:
    from .. import search as icon_search
    reg = _get_reg()
    query = str(args.get("query") or "").strip()
    if not query:
        raise ValueError("query is required")
    family = str(args.get("family") or "all")
    top = max(1, min(20, int(args.get("top", 5))))
    include_svg = bool(args.get("include_svg", False))
    ranked = icon_search.rank(reg.catalog, query, family=family, top=top)
    if include_svg:
        for cand in ranked.get("candidates", []):
            rec = reg.catalog.icons.get(cand["id"])
            if rec:
                cand["svg"] = rec.svg
    return ranked


def _tool_theme(args: dict[str, Any]) -> dict[str, Any]:
    theme_name = str(args.get("theme") or "apple-minimal")
    brand = args.get("brand")
    font_mode = args.get("font_mode")
    display_font = args.get("display_font")
    heading_font = args.get("heading_font")
    body_font = args.get("body_font")
    fmt = str(args.get("format") or "css").lower()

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
    css_text = token_serialize.css(
        t,
        include_primitives=bool(args.get("include_primitives", False)),
        include_fonts=bool(args.get("include_fonts", True)),
    )
    return {"theme": theme_name, "font_mode": t.font_mode, "required_fonts": list(t.required_fonts), "css": css_text}


def _tool_bundle(args: dict[str, Any]) -> dict[str, Any]:
    reg = _get_reg()
    bundle = reg.resolve_bundle(
        theme=str(args.get("theme") or "apple-minimal"),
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
    out = bundle.to_dict()
    if bool(args.get("include_head", True)):
        out["head_html"] = bundle.render_head()
    if args.get("include_svg_payloads", False):
        out["shape_svgs"] = bundle.shapes
        out["icon_svgs"] = {k: v["svg"] for k, v in bundle.icons.items()}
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
    if action == "list":
        reg = load_media_registry(include_user=True)
        cat = args.get("category")
        items = list(reg["media"].values())
        if cat:
            items = [x for x in items if x.get("category") == str(cat)]
        return {
            "count": len(items),
            "categories": reg["categories"],
            "media": [{k: v for k, v in it.items() if not k.startswith("_")} for it in items],
        }
    media_id = str(args.get("id") or "").strip()
    if not media_id:
        raise ValueError("id is required for action='data_uri' or 'img_tag'")
    if action == "data_uri":
        return {"id": media_id, "data_uri": media_data_uri(media_id)}
    if action == "img_tag":
        return {"id": media_id, "html": media_img_tag(media_id, alt=str(args.get("alt") or media_id))}
    raise ValueError(f"Unknown media action: {action!r}")


def _tool_export(args: dict[str, Any]) -> dict[str, Any]:
    source = args.get("spec") if isinstance(args.get("spec"), dict) else args.get("source")
    out_dir = args.get("out_dir")
    if source is None or not out_dir:
        raise ValueError("Both 'spec' (or 'source' path) and 'out_dir' are required")
    return export_artifact(
        source,
        str(out_dir),
        formats=tuple(args.get("formats") or ("html", "png")),
        preset=str(args["preset"]) if args.get("preset") else None,
        theme=str(args["theme"]) if args.get("theme") else None,
        font_mode=str(args["font_mode"]) if args.get("font_mode") else None,
        display_font=str(args["display_font"]) if args.get("display_font") else None,
        heading_font=str(args["heading_font"]) if args.get("heading_font") else None,
        body_font=str(args["body_font"]) if args.get("body_font") else None,
        pptx_mode=str(args.get("pptx_mode") or "image"),
        overwrite=bool(args.get("overwrite", True)),
    )


def _tool_lint(args: dict[str, Any]) -> dict[str, Any]:
    path = args.get("path")
    html_text = args.get("html")
    strict = bool(args.get("strict", False))
    browser = bool(args.get("browser", False))
    if path:
        report = lint_path(Path(str(path)), strict=strict, browser=browser, theme=args.get("theme"))
    elif isinstance(html_text, str):
        report = lint_html(html_text, filename="<inline>.html", strict=strict)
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


_TOOLS: list[tuple[dict[str, Any], Callable[[dict[str, Any]], dict[str, Any]]]] = [
    ({"name": "iconcraft_doctor", "description": "Verify IconCraft offline asset locks, fonts, icons, shapes, media, diagrams, and user assets.", "inputSchema": {"type": "object", "properties": {}}}, _tool_doctor),
    ({"name": "iconcraft_search", "description": "Unified bilingual search across all IconCraft icons, fonts, themes, shapes, components, charts, diagrams, media, arrows, annotations, and presets.", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "kind": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["query"]}}, _tool_search),
    ({"name": "iconcraft_describe", "description": "Return detailed metadata and Python usage snippet for any IconCraft resource ID.", "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}}, _tool_describe),
    ({"name": "iconcraft_list", "description": "List offline resources by kind (shapes, components, fonts, font_modes, themes, charts, diagrams, media, presets, arrows, annotations, agents).", "inputSchema": {"type": "object", "properties": {"kind": {"type": "string"}, "category": {"type": "string"}}}}, _tool_list),
    ({"name": "iconcraft_icons", "description": "Rank and retrieve cleaned SVG icons from the 21,393+ icon vault (including user/* icons).", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "family": {"type": "string"}, "top": {"type": "integer"}, "include_svg": {"type": "boolean"}}, "required": ["query"]}}, _tool_icons),
    ({"name": "iconcraft_theme", "description": "Generate WCAG AA calibrated ThemeTokens CSS, JSON, or W3C DTCG 2025.10 JSON with optional custom brand hex, font_mode, and font slot overrides.", "inputSchema": {"type": "object", "properties": {"theme": {"type": "string"}, "brand": {"type": "string"}, "font_mode": {"type": "string"}, "display_font": {"type": "string"}, "heading_font": {"type": "string"}, "body_font": {"type": "string"}, "format": {"type": "string", "enum": ["css", "json", "dtcg"]}, "include_primitives": {"type": "boolean"}, "include_fonts": {"type": "boolean"}}}}, _tool_theme),
    ({"name": "iconcraft_bundle", "description": "Resolve a tree-shaken CSS/SVG/component ResourceBundle ready to paste into HTML <head>.", "inputSchema": {"type": "object", "properties": {"theme": {"type": "string"}, "font_mode": {"type": "string"}, "display_font": {"type": "string"}, "heading_font": {"type": "string"}, "body_font": {"type": "string"}, "icons": {"type": "array", "items": {"type": "string"}}, "shapes": {"type": "array", "items": {"type": "string"}}, "components": {"type": "array", "items": {"type": "string"}}, "arrows": {"type": "array", "items": {"type": "string"}}, "annotations": {"type": "array", "items": {"type": "string"}}, "include_ui_css": {"type": "boolean"}, "include_prose": {"type": "boolean"}, "include_display": {"type": "boolean"}, "include_head": {"type": "boolean"}, "include_svg_payloads": {"type": "boolean"}}}}, _tool_bundle),
    ({"name": "iconcraft_chart", "description": "Render an offline validated SVG chart (bar, line, donut, gauge, radar, heatmap, funnel).", "inputSchema": {"type": "object", "properties": {"kind": {"type": "string"}, "data": {"type": "object"}, "theme": {"type": "string"}, "out_path": {"type": "string"}}, "required": ["kind", "data"]}}, _tool_chart),
    ({"name": "iconcraft_diagram", "description": "Render DiagramSpec v2 or Mermaid (flowchart/sequence) into validated SVG or export directory (SVG/HTML/PNG/PPTX).", "inputSchema": {"type": "object", "properties": {"mermaid": {"type": "string"}, "spec": {"type": "object"}, "title": {"type": "string"}, "style": {"type": "string"}, "diagram_type": {"type": "string"}, "diagram_style": {"type": "string"}, "out_dir": {"type": "string"}, "png": {"type": "boolean"}, "pptx": {"type": "boolean"}}}}, _tool_diagram),
    ({"name": "iconcraft_shape", "description": "Load a curated/user SVG shape or run one of 11 deterministic parametric SVG generators.", "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}, "generator": {"type": "string"}, "params": {"type": "object"}, "primary": {"type": "string"}, "secondary": {"type": "string"}}}}, _tool_shape),
    ({"name": "iconcraft_media", "description": "List local textures/backdrops/photos or return offline RFC 2397 data URI / <img> tag.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["list", "data_uri", "img_tag"]}, "id": {"type": "string"}, "category": {"type": "string"}, "alt": {"type": "string"}}}}, _tool_media),
    ({"name": "iconcraft_export", "description": "Compile and export a PageSpec/DeckSpec to HTML, portable-html, wechat-html, PNG, PDF, or PPTX (image or editable DrawingML mode).", "inputSchema": {"type": "object", "properties": {"spec": {"type": "object"}, "source": {"type": "string"}, "out_dir": {"type": "string"}, "formats": {"type": "array", "items": {"type": "string"}}, "preset": {"type": "string"}, "theme": {"type": "string"}, "font_mode": {"type": "string"}, "display_font": {"type": "string"}, "heading_font": {"type": "string"}, "body_font": {"type": "string"}, "pptx_mode": {"type": "string", "enum": ["image", "editable"]}, "overwrite": {"type": "boolean"}}, "required": ["out_dir"]}}, _tool_export),
    ({"name": "iconcraft_lint", "description": "Run IconCraft design-system linter rules IC001-IC012 (and optional browser IC101-IC104) on HTML or file path.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "html": {"type": "string"}, "browser": {"type": "boolean"}, "strict": {"type": "boolean"}}}}, _tool_lint),
    ({"name": "iconcraft_ingest", "description": "Ingest local SVG icons/shapes, fonts, media, batch folders, or offline Iconify JSON packs into ICONCRAFT_HOME (~/.iconcraft).", "inputSchema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["icon", "shape", "font", "media", "batch", "iconify", "list", "remove"]}, "source": {"type": "string"}, "kind": {"type": "string"}, "id": {"type": "string"}, "name": {"type": "string"}, "category": {"type": "string"}, "scope": {"type": "string"}, "overwrite": {"type": "boolean"}}, "required": ["action"]}}, _tool_ingest),
]

MCP_TOOL_NAMES: tuple[str, ...] = tuple(spec["name"] for spec, _ in _TOOLS)
_TOOL_DISPATCH: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {spec["name"]: fn for spec, fn in _TOOLS}


def _build_resources() -> list[tuple[dict[str, Any], Callable[[], str]]]:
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
            return _ok({
                "content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}],
                "isError": False,
            })
        except Exception as exc:
            print(f"[iconcraft-mcp] tool {name} error: {exc}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            return _ok({
                "content": [{"type": "text", "text": json.dumps({"error": type(exc).__name__, "message": str(exc)}, ensure_ascii=False)}],
                "isError": True,
            })
    if method == "resources/list":
        return _ok({"resources": [meta for meta, _ in _build_resources()]})
    if method == "resources/read":
        uri = str(params.get("uri") or "")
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
    """Run an offline in-process JSON-RPC loopback check across initialize, tools, resources, and calls."""
    import io
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "self-test", "version": "1.0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "resources/list"},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "iconcraft_doctor", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "iconcraft_search", "arguments": {"query": "wave", "limit": 3}}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "iconcraft_chart", "arguments": {"kind": "bar", "data": {"categories": ["A", "B"], "values": [10, 20], "title": "Ping"}}}},
        {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "iconcraft_diagram", "arguments": {"mermaid": "flowchart LR\n  A[Start] --> B[End]", "title": "Ping"}}},
        {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "iconcraft_describe", "arguments": {"id": "nonexistent:xyz"}}},
    ]
    buf_in = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    buf_out = io.StringIO()
    serve_stdio(buf_in, buf_out)
    responses = [json.loads(ln) for ln in buf_out.getvalue().splitlines() if ln.strip()]
    by_id = {r["id"]: r for r in responses}
    tools_list = by_id[2]["result"]["tools"]
    res_list = by_id[3]["result"]["resources"]
    doc_payload = json.loads(by_id[4]["result"]["content"][0]["text"])
    err_isolated = bool(by_id[8]["result"]["isError"])
    ok = (
        len(responses) == 8
        and by_id[1]["result"]["protocolVersion"] == "2025-03-26"
        and len(tools_list) == len(MCP_TOOL_NAMES)
        and len(res_list) == len(MCP_RESOURCE_URIS)
        and bool(doc_payload.get("ok"))
        and not by_id[5]["result"]["isError"]
        and "<svg" in by_id[6]["result"]["content"][0]["text"]
        and "<svg" in by_id[7]["result"]["content"][0]["text"]
        and err_isolated
    )
    return {
        "ok": ok,
        "protocol": by_id[1]["result"]["protocolVersion"],
        "tools_count": len(tools_list),
        "resources_count": len(res_list),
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
