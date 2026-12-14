import argparse
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
import sys

from . import VERSION
from .catalog import Catalog, Problem
from .media import raster, sheet
from .pipeline import dump, plan, render, verify
from .review import PROFILES, compare, score
from .search import rank


def run():
    parser = argparse.ArgumentParser(prog="python -m iconcraft")
    subs = parser.add_subparsers(dest="action", required=True)
    subs.add_parser("doctor")

    templates = subs.add_parser("templates")
    template_commands = templates.add_subparsers(dest="template_action", required=True)
    template_commands.add_parser("list")
    template_show = template_commands.add_parser("show")
    template_show.add_argument("name")

    from .tokens.system import RECIPES, derive_theme, get_theme

    palette = subs.add_parser("palette")
    source = palette.add_mutually_exclusive_group(required=True)
    source.add_argument("--theme", choices=RECIPES)
    source.add_argument("--brand")
    palette.add_argument("--mood", choices=RECIPES)
    palette.add_argument("--format", choices=("json", "css", "pptx-theme"), default="json")

    for name in ("search", "preview"):
        p = subs.add_parser(name)
        p.add_argument("query")
        p.add_argument("--domain", default="")
        p.add_argument("--family", default="outline")
        p.add_argument("--weight", choices=("all", "outline", "duotone", "filled", "thin"), default=None)
        p.add_argument("--top", type=int, default=6)
        if name == "preview":
            p.add_argument("--out", type=Path, required=True)
    for name in ("plan", "render"):
        p = subs.add_parser(name)
        p.add_argument("brief", type=Path)
        if name == "render":
            p.add_argument("--out", type=Path, required=True)
            p.add_argument("--rich", action="store_true")
    subs.add_parser("verify").add_argument("folder", type=Path)
    p = subs.add_parser("compare")
    p.add_argument("brief", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--medium", choices=PROFILES, required=True)
    p.add_argument("--png", action="store_true")
    subs.add_parser("score").add_argument("folder", type=Path)

    from . import art
    art.register(subs)

    imp = subs.add_parser("import-svg")
    imp.add_argument("source", type=Path)
    imp.add_argument("--name", required=True)

    from . import studio
    studio.register(subs)

    from . import assets
    assets.register(subs)

    diag = subs.add_parser("diagram")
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

    if args.action == "templates":
        folder = Path(__file__).resolve().parents[1] / "templates" / "goldens"
        available = sorted(folder.glob("*.html"))
        if args.template_action == "list":
            return {"templates": [p.name for p in available]}
        matches = [p for p in available if args.name in (p.name, p.stem)]
        if len(matches) != 1:
            raise ValueError(f"Unknown template name: {args.name}")
        return matches[0].read_text(encoding="utf8")

    if args.action in ("asset", "kit"):
        return assets.export(args)

    if args.action == "palette":
        from .tokens.serialize import css, pptx_theme
        if args.theme and args.mood:
            parser.error("--mood requires --brand")
        theme = get_theme(args.theme) if args.theme else derive_theme(args.brand, args.mood or "apple-minimal")
        return {"json": asdict, "css": css, "pptx-theme": pptx_theme}[args.format](theme)

    if args.action in studio.ACTIONS:
        return studio.export(args)
    if args.action == "import-svg":
        from .catalog import import_svg
        return import_svg(args.source, args.name)
    if args.action == "art":
        return art.export(Catalog(), args)
    if args.action == "inspect":
        return art.inspect_image(args.path, args.crop)
    if args.action == "panel":
        return art.panel(args.folders)

    cat = Catalog()
    if args.action == "doctor":
        from .html_engine.browser import detect_browser
        return dict(
            version=VERSION,
            revision=cat.revision,
            icons=len(cat.assets),
            packs=cat.packs,
            browser_renderer=detect_browser()[0],
            optional={m: bool(importlib.util.find_spec(m)) for m in ("playwright", "PIL", "fitz", "pptx", "fpdf", "resvg_py")},
        )
    if args.action in ("search", "preview"):
        result = rank(cat, args.query, args.family, args.domain, args.top, weight=args.weight)
        if args.action == "preview":
            cards = [(cat.assets[r["id"]], r["label"]) for r in result["candidates"]]
            if not cards:
                raise Problem("REVIEW", result["reason"])
            image = sheet(args.query, cards, "#164D82")
            if args.out.suffix not in (".png", ".svg"):
                raise Problem("INVALID_OUTPUT", "choose .png or .svg")
            data = raster(image, 1440) if args.out.suffix == ".png" else image.encode()
            with args.out.open("xb") as f:
                f.write(data)
        return result
    if args.action == "score":
        return score(args.folder)
    if args.action == "compare":
        return compare(cat, json.loads(args.brief.read_bytes()), args.medium, args.out, args.png)
    if args.action == "verify":
        return verify(cat, args.folder)
    brief = json.loads(args.brief.read_bytes())
    if args.action == "plan":
        return plan(cat, brief)
    return render(cat, brief, args.out, args.rich)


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
    sys.exit(3 if result.get("status") in ("REVIEW", "EXCLUDED") and sys.argv[1] != "inspect" else 0)
