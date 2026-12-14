"""Offline SVG, modern HTML, PNG, and PDF exports for IconCraft design components."""
import json
from pathlib import Path

from .catalog import Catalog
from .components.textbox import textbox
from .layouts.composer import layout
from .media import raster
from .schema import normalize_spec
from .styles.icon_renderer import Canvas
from .styles.presets import BOXES, ICONS, LAYOUTS, STYLES, THEMES
from .tokens.palettes import PALETTES

ACTIONS = ("themes", "textbox", "craft", "combine")
TOPOLOGIES = ("hub-spoke", "flow-horizontal", "bidirectional", "orbit-4", "badge-corner")


def register(subs):
    subs.add_parser("themes")
    for action in ACTIONS[1:]:
        p = subs.add_parser(action)
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--png", action="store_true")
        if action == "craft":
            p.add_argument("--engine", choices=("svg", "html"), default="svg")
            p.add_argument("--brand", help="Optional custom brand hex color, e.g. #0EA5E9")
            p.add_argument("--pdf", action="store_true", help="Vector PDF output for HTML engine")
            p.add_argument("spec", type=Path)
            continue
        p.add_argument("--style", choices=STYLES, default=STYLES[0])
        p.add_argument("--palette", choices=PALETTES, default="auto")
        if action == "combine":
            p.add_argument("icons", nargs="+")
            p.add_argument("--topology", choices=TOPOLOGIES, default=TOPOLOGIES[0])
        else:
            p.add_argument("--title", required=True)
            p.add_argument("--body", default="")
            p.add_argument("--metric", default="")
            p.add_argument("--icon")
            p.add_argument("--variant", choices=BOXES, default=BOXES[0])
            p.add_argument("--icon-style", choices=ICONS, default="gradient-badge")


def export(args):
    if args.action == "themes":
        return dict(
            styles=THEMES,
            icons=ICONS,
            textboxes=BOXES,
            layouts=LAYOUTS,
            palettes=PALETTES,
            topologies=TOPOLOGIES,
        )
    cat = Catalog()
    if args.action == "craft":
        spec = normalize_spec(json.loads(args.spec.read_bytes()))
        if args.engine == "html":
            from .html_engine.browser import render as render_html
            from .html_engine.craft import render_spec_with_meta

            html_text, meta = render_spec_with_meta(spec, brand=args.brand, cat=cat)
            args.out.mkdir(parents=True, exist_ok=False)
            html_file = args.out / "design.html"
            html_file.write_text(html_text, encoding="utf8")
            report = None
            if args.png or args.pdf:
                width = 780 if spec["scene"] == "wechat" else (1440 if spec["scene"] == "ppt" else 1200)
                report = render_html(
                    html_file,
                    args.out / "design.png" if args.png else None,
                    args.out / "design.pdf" if args.pdf else None,
                    width=width,
                    scale=2,
                )
            packs = meta["packs"] or sorted(cat.notices)
            notices = "\n\n".join(cat.notices[k] for k in packs if k in cat.notices)
            (args.out / "ATTRIBUTION.md").write_text(notices, encoding="utf8")
            return dict(
                output=str(args.out),
                engine="html",
                style=meta["style"],
                brand=meta["brand"],
                layout=meta["layout"],
                packs=meta["packs"],
                render=report,
            )
        if args.pdf:
            raise ValueError("--pdf requires --engine html")
        c = Canvas(cat, spec["style"], spec["palette"], brand=args.brand or spec.get("brand"))
        svg = c.finish(*layout(c, spec))
    else:
        c = Canvas(cat, args.style, args.palette)
        if args.action == "combine":
            svg = c.finish(160, 160, c.combine(args.icons, args.topology))
        else:
            item = dict(label=args.title, description=args.body, icon=args.icon, metric=args.metric)
            svg = c.finish(960, 240, textbox(c, item, args.variant, 24, 24, 912, icon_style=args.icon_style))
    data = raster(svg, 640 if args.action == "combine" else 1920) if args.png else None
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "design.svg").write_text(svg, encoding="utf8")
    if data:
        (args.out / "design.png").write_bytes(data)
    notices = "\n\n".join(cat.notices[k] for k in sorted(c.used))
    (args.out / "ATTRIBUTION.md").write_text(notices, encoding="utf8")
    return dict(output=str(args.out), style=c.style, palette=c.palette, packs=sorted(c.used))
