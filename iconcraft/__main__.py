"""IconCraft v3.0 unified CLI entrypoint."""
import argparse
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
import sys

from . import VERSION
from .catalog import Catalog, Problem, import_svg
from .search import rank


def dump(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _register_catalog(subs, recipes: tuple[str, ...], font_modes: tuple[str, ...]) -> None:
    cat_parser = subs.add_parser("catalog", help="Discover offline icons, fonts, themes, colors, and primitives")
    cat_subs = cat_parser.add_subparsers(dest="catalog_kind", required=True)

    p_icons = cat_subs.add_parser("icons", help="Search 21,393 offline icons with bilingual & metaphor ranking")
    p_icons.add_argument("query")
    p_icons.add_argument("--domain", default="")
    p_icons.add_argument("--family", default="all")
    p_icons.add_argument("--weight", choices=("all", "outline", "duotone", "filled", "thin"), default=None)
    p_icons.add_argument("--top", type=int, default=6)

    p_fonts = cat_subs.add_parser("fonts", help="List bundled multi-style Chinese/Latin font families")
    p_fonts.add_argument("--category", default=None)

    p_modes = cat_subs.add_parser("font-modes", help="List or inspect Typography Modes")
    p_modes.add_argument("--mode", choices=font_modes, default=None)

    p_themes = cat_subs.add_parser("themes", help="Inspect themes or derive from --brand hex")
    src = p_themes.add_mutually_exclusive_group(required=False)
    src.add_argument("--theme", choices=recipes)
    src.add_argument("--brand")
    p_themes.add_argument("--mood", choices=recipes)
    p_themes.add_argument("--font-mode", choices=font_modes, default=None)
    p_themes.add_argument("--format", choices=("json", "css", "pptx-theme"), default="json")

    p_colors = cat_subs.add_parser("colors", help="Inspect Radix 12-step scales and Open Color palettes")
    p_colors.add_argument("--system", choices=("all", "radix", "open-color"), default="all")
    p_colors.add_argument("--hue", default=None)
    p_colors.add_argument("--dark", action="store_true")

    p_prims = cat_subs.add_parser("primitives", help="Inspect Open Props physical scales")
    p_prims.add_argument(
        "--group",
        choices=("all", "space", "radius", "shadow", "border_size", "ratio", "font_size", "font_lineheight", "font_letterspacing", "layer", "ease"),
        default="all",
    )
    p_prims.add_argument("--dark", action="store_true")
    p_prims.add_argument("--format", choices=("json", "css"), default="json")

    p_shapes = cat_subs.add_parser("shapes", help="List curated offline SVG shapes or emit a themed SVG preview")
    p_shapes.add_argument("--category", default=None)
    p_shapes.add_argument("--preview", default=None, help="Curated shape ID to emit as raw SVG")
    p_shapes.add_argument("--primary", default=None)
    p_shapes.add_argument("--secondary", default=None)

    cat_subs.add_parser("arrows", help="List offline vector arrow renderers, heads, tails, and DOM xarrow paths")

    p_ann = cat_subs.add_parser("annotations", help="List offline editorial freehand & rough sketch annotation presets")
    p_ann.add_argument("--engine", choices=("all", "freehand", "rough"), default="all")

    p_search = cat_subs.add_parser("search", help="Unified bilingual search across icons, shapes, arrows, themes, and fonts")
    p_search.add_argument("query")
    p_search.add_argument("--kind", default=None)
    p_search.add_argument("--limit", type=int, default=12)

    p_desc = cat_subs.add_parser("describe", help="Inspect detailed metadata and copy-paste usage for any asset ID")
    p_desc.add_argument("resource_id")

    p_comp = cat_subs.add_parser("components", help="List curated UI/Prose/Display components or inspect HTML template + CSS")
    p_comp.add_argument("--category", choices=("container", "typography", "display", "editorial"), default=None)
    p_comp.add_argument("--source", default=None, help="Component ID to dump template, slots, and required CSS layer snippet")

    p_charts = cat_subs.add_parser("charts", help="List 7 offline vector charts or emit a themed SVG preview")
    p_charts.add_argument("--preview", choices=("bar", "line", "donut", "gauge", "radar", "heatmap", "funnel"), default=None)
    p_charts.add_argument("--theme", choices=recipes, default="apple-minimal")

    cat_subs.add_parser("presets", help="List 7 multi-medium export canvas presets")

    p_media = cat_subs.add_parser("media", help="List local textures, backdrops, and photos (including user media)")
    p_media.add_argument("--category", default=None)
    p_media.add_argument("--preview", default=None, help="Media ID to emit as RFC 2397 data URI")

    cat_subs.add_parser("diagrams", help="List built-in and registered plugin diagram types, shapes, and styles")
    cat_subs.add_parser("agents", help="Show mainstream AI agent compatibility status and MCP tool inventory")

    p_arch = cat_subs.add_parser("archetypes", help="List 14 orthogonal parameterized scene archetypes")
    p_arch.add_argument("--preset", default=None, help="Optional canvas preset filter (e.g. slide-16x9, social-3x4)")
    cat_subs.add_parser("art-directions", help="List 8 orthogonal Art Direction recipes")


def run():
    from . import assets
    from .fonts import get_vault
    from .tokens.primitives import (
        categorical_palette,
        emit_primitives_css,
        get_open_color,
        get_open_props,
        get_radix_scale,
        list_color_scales,
    )
    from .tokens.serialize import css, pptx_theme
    from .tokens.system import RECIPES, derive_theme, get_theme

    vault = get_vault()
    recipes = tuple(RECIPES.keys())
    font_modes = tuple(vault.modes.keys())

    parser = argparse.ArgumentParser(prog="python -m iconcraft")
    subs = parser.add_subparsers(dest="action", required=True)
    subs.add_parser("doctor", help="Verify offline SHA-256 locks, icons, fonts, and optional renderers")
    _register_catalog(subs, recipes, font_modes)

    p_bundle = subs.add_parser("bundle", help="Emit tree-shaken CSS, fonts, components, shapes, and vendor tags")
    p_bundle.add_argument("--theme", choices=recipes, default="apple-minimal")
    p_bundle.add_argument("--font-mode", choices=font_modes, default=None)
    p_bundle.add_argument("--display-font", default=None)
    p_bundle.add_argument("--heading-font", default=None)
    p_bundle.add_argument("--body-font", default=None)
    p_bundle.add_argument("--icons", nargs="*", default=())
    p_bundle.add_argument("--shapes", nargs="*", default=())
    p_bundle.add_argument("--components", nargs="*", default=())
    p_bundle.add_argument("--xarrows", action="store_true")
    p_bundle.add_argument("--rough", action="store_true")
    p_bundle.add_argument("--prose", action="store_true")
    p_bundle.add_argument("--display", action="store_true")
    p_bundle.add_argument("--primitives", action="store_true")
    p_bundle.add_argument("--inline-vendor", action="store_true")
    p_bundle.add_argument("--format", choices=("json", "head-html"), default="json")

    p_export = subs.add_parser("export", help="Compile PageSpec/DeckSpec JSON or HTML into multi-medium offline artifacts")
    p_export.add_argument("source", type=Path, help="Input .json spec or .html file")
    p_export.add_argument("--out", type=Path, required=True, help="Output directory")
    p_export.add_argument(
        "--formats",
        nargs="+",
        choices=("html", "portable-html", "wechat-html", "png", "pdf", "pptx"),
        default=("html", "png"),
        help="Target output media formats",
    )
    p_export.add_argument("--preset", default=None, help="Canvas preset override (e.g. slide-16x9, social-3x4, wechat-article)")
    p_export.add_argument("--theme", choices=recipes, default=None, help="Theme override")
    p_export.add_argument("--font-mode", choices=font_modes, default=None, help="Typography mode override")
    p_export.add_argument("--display-font", default=None, help="Override display font slot")
    p_export.add_argument("--heading-font", default=None, help="Override heading font slot")
    p_export.add_argument("--body-font", default=None, help="Override body font slot")
    p_export.add_argument("--pptx-mode", choices=("image", "editable"), default="image", help="PPTX output mode (image snapshot or editable DrawingML)")
    p_export.add_argument("--scale", type=int, choices=(2, 3), default=None, help="Raster DPI scale (2 or 3)")

    p_lint = subs.add_parser("lint", help="Lint HTML/SVG/PPTX outputs against IC001-IC012, IC101-IC106, IC201-IC206 & ECMA-376 rules")
    p_lint.add_argument("target", type=Path, help="HTML/SVG/PPTX file or directory to inspect")
    p_lint.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    p_lint.add_argument("--browser", action="store_true", help="Also run offline Chromium IC101-IC106 visual/overflow/font/density audit")
    p_lint.add_argument("--wechat", action="store_true", help="Run WeChat Official Account 2026 compliance rules (IC201-IC206)")
    p_lint.add_argument("--ooxml", action="store_true", help="Validate .pptx archives against strict ECMA-376 rules")
    p_lint.add_argument("--theme", choices=recipes, default=None, help="Explicit theme for IC104 whitespace/accent budget check")
    p_lint.add_argument("--format", choices=("json", "text"), default="text")

    imp = subs.add_parser("import-svg", help="Validate and import a local SVG into ~/.iconcraft/custom")
    imp.add_argument("source", type=Path)
    imp.add_argument("--name", required=True)

    p_ingest = subs.add_parser("ingest", help="Hot-swap local icons, shapes, fonts, media, or Iconify packs into ICONCRAFT_HOME (~/.iconcraft)")
    ing_subs = p_ingest.add_subparsers(dest="ingest_kind", required=True)

    ing_icon = ing_subs.add_parser("icon", help="Ingest a single SVG icon")
    ing_icon.add_argument("source", type=Path)
    ing_icon.add_argument("--name", default=None)
    ing_icon.add_argument("--label", default="")
    ing_icon.add_argument("--terms", nargs="*", default=())
    ing_icon.add_argument("--preserve-colors", action="store_true")
    ing_icon.add_argument("--overwrite", action="store_true")

    ing_shape = ing_subs.add_parser("shape", help="Ingest an external decorative SVG shape")
    ing_shape.add_argument("source", type=Path)
    ing_shape.add_argument("--name", default=None)
    ing_shape.add_argument("--category", default="custom")
    ing_shape.add_argument("--title", default="")
    ing_shape.add_argument("--tags", nargs="*", default=())
    ing_shape.add_argument("--scope", choices=("user", "repo"), default="user")
    ing_shape.add_argument("--overwrite", action="store_true")

    ing_font = ing_subs.add_parser("font", help="Ingest a local .woff2/.ttf/.otf font file")
    ing_font.add_argument("source", type=Path)
    ing_font.add_argument("--id", dest="font_id", default=None)
    ing_font.add_argument("--label-zh", default="")
    ing_font.add_argument("--category", default="sans-modern")
    ing_font.add_argument("--weight", default=None)
    ing_font.add_argument("--overwrite", action="store_true")

    ing_media = ing_subs.add_parser("media", help="Ingest a PNG/JPG/WebP/SVG texture or photo")
    ing_media.add_argument("source", type=Path)
    ing_media.add_argument("--id", dest="media_id", default=None)
    ing_media.add_argument("--category", default="photo")
    ing_media.add_argument("--title", default="")
    ing_media.add_argument("--tags", nargs="*", default=())
    ing_media.add_argument("--license", dest="license_name", default="USER_REVIEW")
    ing_media.add_argument("--credit", default="")
    ing_media.add_argument("--scope", choices=("user", "repo"), default="user")
    ing_media.add_argument("--overwrite", action="store_true")

    ing_batch = ing_subs.add_parser("batch", help="Fault-tolerant recursive batch ingest of a directory")
    ing_batch.add_argument("directory", type=Path)
    ing_batch.add_argument("--kind", choices=("icon", "shape", "font", "media"), required=True)
    ing_batch.add_argument("--category", default="custom")
    ing_batch.add_argument("--scope", choices=("user", "repo"), default="user")
    ing_batch.add_argument("--overwrite", action="store_true")

    ing_ic = ing_subs.add_parser("iconify", help="Import an Iconify JSON pack into data/packs/")
    ing_ic_src = ing_ic.add_mutually_exclusive_group(required=True)
    ing_ic_src.add_argument("--file", type=Path, help="Local offline Iconify JSON file")
    ing_ic_src.add_argument("--prefix", help="Iconify prefix to fetch explicitly (build-time only)")
    ing_ic.add_argument("--pack-id", default=None)
    ing_ic.add_argument("--version", default="1.0.0")
    ing_ic.add_argument("--preserve-colors", action="store_true")

    ing_list = ing_subs.add_parser("list", help="List user-ingested assets")
    ing_list.add_argument("--kind", default=None)

    ing_rm = ing_subs.add_parser("remove", help="Remove a user-ingested asset")
    ing_rm.add_argument("kind", choices=("icon", "shape", "font", "media"))
    ing_rm.add_argument("id")

    p_mcp = subs.add_parser("mcp", help="Run the pure-stdlib JSON-RPC 2.0 MCP stdio server")
    p_mcp.add_argument("--self-test", action="store_true", help="Run offline loopback protocol check and exit")

    p_agent = subs.add_parser("agent", help="Manage Codex, Claude Code, Antigravity, WorkBuddy, and generic agent configs")
    ag_subs = p_agent.add_subparsers(dest="agent_cmd", required=True)
    ag_init = ag_subs.add_parser("init", help="Generate or idempotently merge agent skills & MCP configs")
    ag_init.add_argument("--target", choices=("codex", "claude-code", "antigravity", "workbuddy", "generic", "all"), default="all")
    ag_init.add_argument("--scope", choices=("project", "user"), default="project")
    ag_init.add_argument("--dir", type=Path, default=None)
    ag_init.add_argument("--no-mcp", action="store_true")
    ag_init.add_argument("--non-portable", action="store_true", help="Embed absolute python3/repo paths (recommended for global user configs)")
    ag_init.add_argument("--dry-run", action="store_true")
    ag_status = ag_subs.add_parser("status", help="Inspect agent config readiness")
    ag_status.add_argument("--dir", type=Path, default=None)
    ag_subs.add_parser("manifest", help="Print machine-readable IconCraft capability manifest JSON")

    # Stage 7 Top-Layer Director CLI: plan, compose, refine, brand
    p_plan = subs.add_parser("plan", help="Deterministically plan Markdown/outline/spec into Canonical Document IR v4")
    plan_src = p_plan.add_mutually_exclusive_group(required=True)
    plan_src.add_argument("source", nargs="?", type=Path, help="Input Markdown (.md) or JSON outline/spec file")
    plan_src.add_argument("--text", help="Inline Markdown/text outline")
    p_plan.add_argument("--intent", default=None)
    p_plan.add_argument("--preset", default=None)
    p_plan.add_argument("--art-direction", default=None)
    p_plan.add_argument("--theme", choices=recipes, default=None)
    p_plan.add_argument("--font-mode", choices=font_modes, default=None)
    p_plan.add_argument("--brand", default=None, help="Brand hex ('#006B54'), BrandKit ID, or JSON/DTCG file path")
    p_plan.add_argument("--no-paginate", action="store_true")
    p_plan.add_argument("--out", type=Path, default=None, help="Optional path to save generated IR v4 JSON")

    p_compose = subs.add_parser("compose", help="Export, lint (24 rules + OOXML), and bounded auto-heal (<=2 rounds with rollback)")
    p_compose.add_argument("source", type=Path, help="Input Markdown (.md), IR v4 (.json), or PageSpec/DeckSpec (.json)")
    p_compose.add_argument("--out", type=Path, required=True, help="Output directory")
    p_compose.add_argument("--formats", nargs="+", choices=("html", "portable-html", "wechat-html", "png", "pdf", "pptx"), default=("html", "png"))
    p_compose.add_argument("--intent", default=None)
    p_compose.add_argument("--preset", default=None)
    p_compose.add_argument("--art-direction", default=None)
    p_compose.add_argument("--theme", choices=recipes, default=None)
    p_compose.add_argument("--font-mode", choices=font_modes, default=None)
    p_compose.add_argument("--brand", default=None)
    p_compose.add_argument("--pptx-mode", choices=("image", "editable"), default="editable")
    p_compose.add_argument("--max-heal-rounds", type=int, default=2)
    p_compose.add_argument("--no-browser-lint", action="store_true")
    p_compose.add_argument("--no-paginate", action="store_true")
    p_compose.add_argument("--rasterize-display-titles", action="store_true")
    p_compose.add_argument("--wechat-rasterize", action="store_true")

    p_refine = subs.add_parser("refine", help="Surgically patch a single page or node inside IR v4 (SHA-256 Edit Locality)")
    p_refine.add_argument("ir_file", type=Path, help="Existing IR v4 JSON file")
    p_refine.add_argument("--page", default=None, help="Target page_id (e.g. p02)")
    p_refine.add_argument("--page-index", type=int, default=None, help="1-based page index")
    p_refine.add_argument("--node", default=None, help="Target node_id (e.g. p02_b_00)")
    p_refine.add_argument("--patch", required=True, help="JSON dict patch to apply")
    p_refine.add_argument("--out-ir", type=Path, default=None, help="Optional output path for refined IR (defaults to overwrite)")
    p_refine.add_argument("--export-dir", type=Path, default=None, help="Optional directory to re-export after refine")
    p_refine.add_argument("--formats", nargs="+", choices=("html", "portable-html", "wechat-html", "png", "pdf", "pptx"), default=("html", "png"))
    p_refine.add_argument("--pptx-mode", choices=("image", "editable"), default="editable")

    p_brand = subs.add_parser("brand", help="Manage Brand Kits and W3C DTCG 2025.10 tokens (isolated under ICONCRAFT_HOME)")
    br_subs = p_brand.add_subparsers(dest="brand_cmd", required=True)
    br_init = br_subs.add_parser("init", help="Create or update a Brand Kit")
    br_init.add_argument("--id", dest="brand_id", required=True)
    br_init.add_argument("--name", default="")
    br_init.add_argument("--primary", required=True, help="Brand primary hex color (e.g. '#006B54')")
    br_init.add_argument("--mood", choices=recipes, default="apple-minimal")
    br_init.add_argument("--font-mode", choices=font_modes, default=None)
    br_init.add_argument("--art-direction", default=None)
    br_init.add_argument("--footer", default="")
    br_init.add_argument("--scope", choices=("user", "project"), default="user")
    br_subs.add_parser("list", help="List workspace and user Brand Kits")
    br_show = br_subs.add_parser("show", help="Show a resolved Brand Kit and derived WCAG AA palette summary")
    br_show.add_argument("brand_ref")
    br_exp = br_subs.add_parser("export-dtcg", help="Export a Brand Kit as W3C DTCG 2025.10 JSON")
    br_exp.add_argument("brand_ref")
    br_exp.add_argument("--out", type=Path, default=None)
    br_imp = br_subs.add_parser("import-dtcg", help="Import a W3C DTCG 2025.10 JSON file as a Brand Kit")
    br_imp.add_argument("file", type=Path)
    br_imp.add_argument("--id", dest="brand_id", default=None)
    br_imp.add_argument("--name", default=None)
    br_imp.add_argument("--mood", choices=recipes, default=None)
    br_imp.add_argument("--scope", choices=("user", "project"), default="user")

    p_eval = subs.add_parser("eval", help="Run Stage 8 10-scenario golden benchmark suite offline")
    p_eval.add_argument("--suite", choices=("golden",), default="golden")
    p_eval.add_argument("--out", type=Path, default=Path("build/stage8_golden"))
    p_eval.add_argument("--scenarios", nargs="*", default=None, help="Optional subset of scenario IDs")
    p_eval.add_argument("--no-browser", action="store_true", help="Run fast stdlib-only checks without Chromium")
    p_eval.add_argument("--no-review", action="store_true", help="Skip generating review.html")

    p_rev = subs.add_parser("review", help="Generate single-file offline interactive review.html for a composed directory")
    p_rev.add_argument("target", type=Path, help="Output directory produced by compose/export")
    p_rev.add_argument("--out", type=Path, default=None, help="Destination HTML path (defaults to <target>/review.html)")

    assets.register(subs)

    diag = subs.add_parser("diagram", help="Render architectural diagrams or Mermaid sources offline")
    diag.add_argument("spec", type=Path)
    diag.add_argument("--out", type=Path, required=True)
    diag.add_argument("--png", action="store_true")
    diag.add_argument("--pptx", action="store_true")
    diag.add_argument("--brand", help="Optional custom brand hex color, e.g. #0EA5E9")
    diag.add_argument("--diagram-style", choices=("xyflow-modern", "d2-executive", "excalidraw-sketch"))
    diag.add_argument("--mermaid", action="store_true", help="Treat input file as Mermaid syntax (.mmd auto-detected)")
    diag.add_argument("--style", default="linear-dark", help="Theme style when rendering Mermaid input")
    diag.add_argument("--title", default="Mermaid 架构与流程图", help="Title when rendering Mermaid input")

    args = parser.parse_args()

    if args.action == "doctor":
        cat = Catalog()
        from .ingest import list_user_assets
        from .registry import get_registry
        registry = get_registry()
        reg_check = registry.verify_all()
        if not reg_check["ok"]:
            raise RuntimeError("DesignRegistry verification failed: " + "; ".join(reg_check["errors"]))
        scales_info = list_color_scales()
        op = get_open_props()
        from .html_engine.browser import detect_browser

        summary = reg_check["summary"]
        user_assets = {k: len(v) for k, v in list_user_assets().items()}
        return {
            "version": VERSION,
            "revision": cat.revision,
            "icons": len(cat.assets),
            "packs": cat.packs,
            "design_system": {
                "lock_verified": True,
                "locked_files": reg_check["locked_files"],
                "themes": summary["themes"],
                "fonts": summary["fonts"],
                "font_modes": summary["font_modes"],
                "radix_scales": len(scales_info["radix_scales"]),
                "open_color_hues": len(scales_info["open_color_hues"]),
                "open_props_groups": len([k for k in op if k != "_meta"]),
                "shapes": summary["shapes"],
                "media": summary["media"],
                "charts": summary["charts"],
                "diagram_types": summary["diagram_types"],
                "export_presets": summary["export_presets"],
                "components": summary["components"],
                "css_layers": summary["css_layers"],
                "lint_rules": summary["lint_rules"],
                "arrows": summary["arrows"],
                "xarrow_paths": summary["xarrow_paths"],
                "annotations": summary["annotations"],
                "vendor_bundles": summary["vendor_bundles"],
                "mcp_tools": summary["mcp_tools"],
                "agent_targets": summary["agent_targets"],
                "archetypes": summary["archetypes"],
                "art_directions": summary["art_directions"],
                "vendor_verified": reg_check["ok"],
            },
            "user_assets": user_assets,
            "system_fonts_detected": vault.detect_system_fonts(),
            "user_fonts_detected": sorted(vault.scan_user_fonts().keys()),
            "browser_renderer": detect_browser()[0],
            "optional": {m: bool(importlib.util.find_spec(m)) for m in ("playwright", "PIL", "fitz", "pptx", "fpdf", "resvg_py")},
        }

    if args.action == "catalog":
        kind = args.catalog_kind
        if kind == "icons":
            cat = Catalog()
            return rank(cat, args.query, args.family, args.domain, args.top, weight=args.weight)
        if kind == "fonts":
            return {
                "categories": vault.categories,
                "fonts": vault.list_fonts(args.category),
                "system_fonts_detected": vault.detect_system_fonts(),
                "user_fonts": sorted(vault.scan_user_fonts().keys()),
            }
        if kind == "font-modes":
            if args.mode:
                return asdict(vault.resolve_mode(args.mode))
            return {"modes": vault.list_modes()}
        if kind == "themes":
            if args.theme and args.mood:
                parser.error("--mood requires --brand")
            if not args.theme and not args.brand:
                if args.format != "json":
                    parser.error("--format css/pptx-theme requires --theme or --brand")
                return {
                    "themes": [
                        {
                            "name": name,
                            "font_mode": get_theme(name).font_mode,
                            "brand_primary": get_theme(name).brand_primary,
                            "canvas_bg": get_theme(name).canvas_bg,
                            "accent_highlight": get_theme(name).accent_highlight,
                        }
                        for name in RECIPES
                    ]
                }
            theme = (
                get_theme(args.theme, font_mode=args.font_mode)
                if args.theme
                else derive_theme(args.brand, args.mood or "apple-minimal", font_mode=args.font_mode)
            )
            return {"json": asdict, "css": css, "pptx-theme": pptx_theme}[args.format](theme)
        if kind == "colors":
            scales_info = list_color_scales()
            if args.hue:
                out = {"hue": args.hue, "dark": args.dark}
                if args.system in ("all", "radix") and args.hue in scales_info["radix_scales"]:
                    out["radix"] = get_radix_scale(args.hue, dark=args.dark)
                if args.system in ("all", "open-color") and args.hue in scales_info["open_color_hues"]:
                    out["open_color"] = get_open_color(args.hue)
                if len(out) == 2:
                    raise ValueError(f"Unknown hue {args.hue!r} for color system {args.system!r}")
                return out
            out = {}
            if args.system in ("all", "radix"):
                out["radix"] = {
                    "scales": scales_info["radix_scales"],
                    "step_roles": scales_info["radix_step_roles"],
                }
            if args.system in ("all", "open-color"):
                out["open_color"] = {
                    "hues": scales_info["open_color_hues"],
                    "categorical_6": list(categorical_palette(6, dark=args.dark)),
                    "categorical_8": list(categorical_palette(8, dark=args.dark)),
                }
            return out
        if kind == "primitives":
            if args.format == "css":
                return emit_primitives_css(dark=args.dark)
            op = get_open_props()
            if args.group == "all":
                return op
            if args.group == "shadow":
                return op["shadow_dark"] if args.dark else op["shadow"]
            return op[args.group]
        from .registry import get_registry
        registry = get_registry()
        if kind == "shapes":
            if args.preview:
                from .primitives import load_shape
                return load_shape(
                    args.preview,
                    primary=args.primary,
                    secondary=args.secondary,
                    verify=True,
                )
            return registry.list_resources("shapes", category=args.category)
        if kind == "arrows":
            return registry.list_resources("arrows")
        if kind == "annotations":
            eng = None if args.engine == "all" else args.engine
            return registry.list_resources("annotations", category=eng)
        if kind == "search":
            return registry.search(args.query, kind=args.kind, limit=args.limit)
        if kind == "describe":
            return registry.describe(args.resource_id)
        if kind == "components":
            if args.source:
                meta = dict(registry.describe(f"component:{args.source}"))
                from .components import load_component_css
                meta["css"] = load_component_css(meta.get("css_layers", ("ui-base",)), verify=True)
                return meta
            return registry.list_resources("components", category=args.category)
        if kind == "charts":
            if args.preview:
                from .charts import render_chart
                samples = {
                    "bar": {"categories": ["Q1", "Q2", "Q3", "Q4"], "values": [42, 68, 85, 96], "title": "季度营收趋势", "unit": "M"},
                    "line": {"labels": ["1月", "2月", "3月", "4月", "5月"], "series": [{"name": "增长", "values": [18, 29, 44, 62, 85]}], "title": "月度指标趋势"},
                    "donut": {"segments": [("研发", 45), ("市场", 25), ("运营", 20), ("其他", 10)], "title": "预算分布"},
                    "gauge": {"value": 88.5, "label": "SLA 目标", "thresholds": [70, 85], "title": "系统可用率"},
                    "radar": {"axes": ["性能", "安全", "扩展", "易用", "成本"], "series": [{"name": "v3.0", "values": [92, 95, 88, 90, 85]}], "title": "架构能力雷达"},
                    "heatmap": {"x_labels": ["周一", "周二", "周三", "周四"], "y_labels": ["早", "中", "晚"], "matrix": [[18, 42, 74, 51], [35, 81, 95, 68], [22, 49, 63, 88]], "title": "活跃时段热力"},
                    "funnel": {"stages": [("曝光", 10000), ("点击", 4200), ("试用", 1680), ("付费", 520)], "title": "转化漏斗"},
                }
                return render_chart(args.preview, samples[args.preview], theme=args.theme)
            return registry.list_resources("charts")
        if kind == "presets":
            return registry.list_resources("presets")
        if kind == "media":
            if args.preview:
                from .media_vault import media_data_uri
                return media_data_uri(args.preview)
            return registry.list_resources("media", category=args.category)
        if kind == "diagrams":
            return registry.list_resources("diagrams")
        if kind == "agents":
            return registry.list_resources("agents")
        if kind == "archetypes":
            return registry.list_resources("archetypes", category=args.preset)
        if kind == "art-directions":
            return registry.list_resources("art_directions")

    if args.action == "export":
        from .export import export_artifact
        return export_artifact(
            args.source,
            args.out,
            formats=args.formats,
            preset=args.preset,
            theme=args.theme,
            font_mode=args.font_mode,
            display_font=args.display_font,
            heading_font=args.heading_font,
            body_font=args.body_font,
            pptx_mode=args.pptx_mode,
            scale=args.scale,
        )

    if args.action == "bundle":
        from .registry import get_registry
        registry = get_registry()
        b = registry.resolve_bundle(
            theme=args.theme,
            font_mode=args.font_mode,
            display_font=args.display_font,
            heading_font=args.heading_font,
            body_font=args.body_font,
            icons=args.icons,
            shapes=args.shapes,
            components=args.components,
            include_xarrows=args.xarrows,
            include_rough=args.rough,
            include_prose=args.prose,
            include_display=args.display,
            include_primitives_css=args.primitives,
            inline_vendor=args.inline_vendor,
        )
        if args.format == "head-html":
            return b.render_head()
        out = b.to_dict()
        out["head_html"] = b.render_head()
        out["shapes_svg"] = b.shapes
        out["icons_svg"] = b.icons
        return out

    if args.action == "lint":
        from .lint import lint_path
        rep = lint_path(
            args.target,
            strict=args.strict,
            browser=args.browser,
            theme=args.theme,
            wechat=args.wechat,
            ooxml=args.ooxml,
        )
        if args.format == "json":
            out = rep.to_dict()
            out["status"] = "OK" if rep.ok else "REVIEW"
            return out
        print(rep.format_text())
        sys.exit(0 if rep.ok else 3)

    if args.action == "diagram":
        from .diagrams import export_diagram, export_mermaid, normalize_diagram_spec

        if args.mermaid or args.spec.suffix.lower() in (".mmd", ".mermaid"):
            return export_mermaid(
                args.spec.read_text(encoding="utf8"),
                args.out,
                title=args.title,
                style=args.style,
                diagram_style=args.diagram_style or "xyflow-modern",
                brand=args.brand,
                png=args.png,
                pptx=args.pptx,
            )
        raw_spec = json.loads(args.spec.read_bytes())
        if args.brand:
            raw_spec["brand"] = args.brand
        if args.diagram_style:
            raw_spec["diagram_style"] = args.diagram_style
        spec = normalize_diagram_spec(raw_spec)
        return export_diagram(spec, args.out, png=args.png, pptx=args.pptx)

    if args.action in ("asset", "kit"):
        return assets.export(args)

    if args.action == "import-svg":
        return import_svg(args.source, args.name)

    if args.action == "ingest":
        from .ingest import (
            fetch_and_import_iconify,
            import_iconify_json,
            ingest_directory,
            ingest_font,
            ingest_icon,
            ingest_media,
            ingest_shape,
            list_user_assets,
            remove_user_asset,
        )
        ik = args.ingest_kind
        if ik == "icon":
            return ingest_icon(args.source, args.name, label=args.label, terms=args.terms, preserve_colors=args.preserve_colors, overwrite=args.overwrite)
        if ik == "shape":
            return ingest_shape(args.source, args.name, category=args.category, title=args.title, tags=args.tags, scope=args.scope, overwrite=args.overwrite)
        if ik == "font":
            fw = int(args.weight) if (args.weight and str(args.weight).isdigit()) else args.weight
            return ingest_font(args.source, args.font_id, display_name_zh=args.label_zh, category=args.category, weight=fw, overwrite=args.overwrite)
        if ik == "media":
            return ingest_media(args.source, args.media_id, category=args.category, title=args.title, tags=args.tags, license_name=args.license_name, credit=args.credit, scope=args.scope, overwrite=args.overwrite)
        if ik == "batch":
            return ingest_directory(args.directory, args.kind, category=args.category, scope=args.scope, overwrite=args.overwrite)
        if ik == "iconify":
            if args.file:
                return import_iconify_json(args.file, pack_id=args.pack_id, version=args.version, preserve_colors=args.preserve_colors)
            return fetch_and_import_iconify(args.prefix, pack_id=args.pack_id, preserve_colors=args.preserve_colors)
        if ik == "list":
            return list_user_assets(args.kind)
        if ik == "remove":
            return remove_user_asset(args.kind, args.id)

    if args.action == "mcp":
        from .agents.mcp_server import self_test, serve_stdio
        if args.self_test:
            rep = self_test()
            if not rep.get("ok"):
                print(dump(rep), file=sys.stderr)
                sys.exit(2)
            return rep
        sys.exit(serve_stdio())

    if args.action == "agent":
        from .agents import agent_status, build_capability_manifest, init_agent_configs
        if args.agent_cmd == "init":
            return init_agent_configs(
                args.target,
                scope=args.scope,
                target_dir=args.dir,
                with_mcp=not args.no_mcp,
                dry_run=args.dry_run,
                portable=not args.non_portable,
            )
        if args.agent_cmd == "status":
            return agent_status(args.dir)
        if args.agent_cmd == "manifest":
            return build_capability_manifest()

    if args.action == "plan":
        from .director import plan_document
        src = args.text if args.text is not None else args.source
        plan = plan_document(
            src,
            intent=args.intent,
            preset=args.preset,
            art_direction=args.art_direction,
            theme=args.theme,
            font_mode=args.font_mode,
            brand_ref=args.brand,
            auto_paginate=not args.no_paginate,
        )
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(plan["ir"], ensure_ascii=False, indent=2) + "\n", encoding="utf8")
            out = {k: v for k, v in plan.items() if k != "ir"}
            out["ir_path"] = str(args.out)
            return out
        return plan

    if args.action == "compose":
        from .director import compose_and_heal
        rep = compose_and_heal(
            args.source,
            args.out,
            formats=tuple(args.formats),
            intent=args.intent,
            preset=args.preset,
            art_direction=args.art_direction,
            theme=args.theme,
            font_mode=args.font_mode,
            brand_ref=args.brand,
            pptx_mode=args.pptx_mode,
            auto_paginate=not args.no_paginate,
            max_heal_rounds=args.max_heal_rounds,
            browser_lint=not args.no_browser_lint,
            rasterize_display_titles=args.rasterize_display_titles,
            wechat_rasterize=args.wechat_rasterize,
        )
        return {k: v for k, v in rep.items() if k != "ir"}

    if args.action == "refine":
        from .director import refine_ir
        from .export import export_artifact
        ir_data = json.loads(args.ir_file.read_text(encoding="utf8"))
        patch_obj = json.loads(args.patch)
        if not isinstance(patch_obj, dict):
            raise ValueError("--patch must be a JSON object")
        res = refine_ir(
            ir_data,
            page_id=args.page,
            page_index=args.page_index,
            node_id=args.node,
            patch=patch_obj,
        )
        dest_ir = args.out_ir or args.ir_file
        dest_ir.parent.mkdir(parents=True, exist_ok=True)
        dest_ir.write_text(json.dumps(res["ir"], ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        out = {
            "ir_path": str(dest_ir),
            "modified_pages": res["modified_pages"],
            "unchanged_pages": res["unchanged_pages"],
            "content_digest": res["content_digest"],
        }
        if args.export_dir:
            exp = export_artifact(
                res["ir"],
                args.export_dir,
                formats=tuple(args.formats),
                pptx_mode=args.pptx_mode,
                auto_paginate=False,
            )
            out["export"] = {"ok": exp["ok"], "outputs": exp["outputs"], "blocked_requests": exp["blocked_requests"]}
        return out

    if args.action == "brand":
        from .director import (
            BrandKit,
            brand_to_theme,
            export_brand_dtcg,
            import_brand_dtcg,
            list_brands,
            resolve_brand,
            save_brand,
        )
        bcmd = args.brand_cmd
        if bcmd == "init":
            kit = BrandKit(
                brand_id=args.brand_id,
                name=args.name or args.brand_id,
                primary_hex=args.primary,
                mood=args.mood,
                font_mode=args.font_mode,
                art_direction=args.art_direction,
                footer_text=args.footer,
            )
            saved = save_brand(kit, scope=args.scope)
            return {"ok": True, "path": str(saved), "brand": kit.to_dict()}
        if bcmd == "list":
            return {"brands": list_brands()}
        if bcmd == "show":
            kit = resolve_brand(args.brand_ref)
            if kit is None:
                raise FileNotFoundError(f"Brand kit {args.brand_ref!r} not found")
            th = brand_to_theme(kit)
            return {
                "brand": kit.to_dict(include_source=True),
                "derived_theme": {
                    "name": th.name,
                    "font_mode": th.font_mode,
                    "brand_primary": th.brand_primary,
                    "brand_secondary": th.brand_secondary,
                    "canvas_bg": th.canvas_bg,
                    "surface_bg": th.surface_bg,
                    "ink_primary": th.ink_primary,
                    "ink_on_accent": th.ink_on_accent,
                },
            }
        if bcmd == "export-dtcg":
            kit = resolve_brand(args.brand_ref)
            if kit is None:
                raise FileNotFoundError(f"Brand kit {args.brand_ref!r} not found")
            dtcg = export_brand_dtcg(kit)
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(json.dumps(dtcg, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
                return {"ok": True, "out": str(args.out), "brand_id": kit.brand_id}
            return dtcg
        if bcmd == "import-dtcg":
            kit = import_brand_dtcg(args.file, brand_id=args.brand_id, name=args.name, mood=args.mood)
            saved = save_brand(kit, scope=args.scope)
            return {"ok": True, "path": str(saved), "brand": kit.to_dict()}

    if args.action == "eval":
        from .eval import run_golden_benchmark
        rep = run_golden_benchmark(
            args.out,
            scenarios=args.scenarios or None,
            browser=not args.no_browser,
            write_review=not args.no_review,
        )
        summary = {k: v for k, v in rep.items() if k != "scenarios"}
        summary["scenarios"] = [
            {
                "id": s["id"],
                "passed": s["passed"],
                "health_score": s["health_score"],
                "grade": s["grade"],
                "blocking_errors": s["blocking_errors"],
                "warnings": s["warnings"],
                "slide_count": s["slide_count"],
                "checks": s["checks"],
            }
            for s in rep["scenarios"]
        ]
        if not rep["passed"]:
            print(dump(summary), end="")
            sys.exit(2)
        return summary

    if args.action == "review":
        from .eval import generate_review_board
        from .lint import lint_path
        res = generate_review_board(args.target, args.out)
        rv_lint = lint_path(res["review_html"], browser=False, strict=False)
        res["offline_lint_errors"] = rv_lint.error_count
        res["offline_lint_warnings"] = rv_lint.warning_count
        return res

    raise Problem("INVALID_ACTION", str(args.action))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    sys.stderr.reconfigure(encoding="utf8")
    try:
        result = run()
    except (ValueError, KeyError, OSError, TypeError, RuntimeError) as exc:
        code = getattr(exc, "code", "INPUT_OR_IO")
        print(dump(dict(error=code, detail=str(exc))), file=sys.stderr)
        sys.exit(3 if code == "REVIEW" else 2)
    if isinstance(result, str):
        print(result)
        sys.exit(0)
    print(dump(result), end="")
    sys.exit(3 if isinstance(result, dict) and result.get("status") in ("REVIEW", "EXCLUDED") else 0)
