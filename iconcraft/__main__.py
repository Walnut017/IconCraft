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
    p_export.add_argument("--scale", type=int, choices=(2, 3), default=None, help="Raster DPI scale (2 or 3)")

    p_lint = subs.add_parser("lint", help="Lint HTML/SVG outputs against IconCraft IC001-IC012 + browser IC101-IC104 rules")
    p_lint.add_argument("target", type=Path, help="HTML/SVG file or directory to inspect")
    p_lint.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    p_lint.add_argument("--browser", action="store_true", help="Also run offline Chromium IC101-IC104 visual/overflow/network audit")
    p_lint.add_argument("--theme", choices=recipes, default=None, help="Explicit theme for IC104 whitespace/accent budget check")
    p_lint.add_argument("--format", choices=("json", "text"), default="text")

    imp = subs.add_parser("import-svg", help="Validate and import a local SVG into ~/.iconcraft/custom")
    imp.add_argument("source", type=Path)
    imp.add_argument("--name", required=True)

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
        from .registry import get_registry
        registry = get_registry()
        reg_check = registry.verify_all()
        if not reg_check["ok"]:
            raise RuntimeError("DesignRegistry verification failed: " + "; ".join(reg_check["errors"]))
        scales_info = list_color_scales()
        op = get_open_props()
        from .html_engine.browser import detect_browser

        summary = reg_check["summary"]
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
                "charts": summary["charts"],
                "export_presets": summary["export_presets"],
                "components": summary["components"],
                "css_layers": summary["css_layers"],
                "lint_rules": summary["lint_rules"],
                "arrows": summary["arrows"],
                "xarrow_paths": summary["xarrow_paths"],
                "annotations": summary["annotations"],
                "vendor_bundles": summary["vendor_bundles"],
                "vendor_verified": reg_check["ok"],
            },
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

    if args.action == "export":
        from .export import export_artifact
        return export_artifact(
            args.source,
            args.out,
            formats=args.formats,
            preset=args.preset,
            theme=args.theme,
            font_mode=args.font_mode,
            scale=args.scale,
        )

    if args.action == "bundle":
        from .registry import get_registry
        registry = get_registry()
        b = registry.resolve_bundle(
            theme=args.theme,
            font_mode=args.font_mode,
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
        rep = lint_path(args.target, strict=args.strict, browser=args.browser, theme=args.theme)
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
