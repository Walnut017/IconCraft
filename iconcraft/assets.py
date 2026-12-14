"""Offline standalone atomic SVG assets and attributed icon kits."""
from contextlib import contextmanager
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .catalog import Catalog, Problem
from .media import raster
from .styles.icon_renderer import COMPOSITES, Canvas
from .styles.presets import ICONS, STYLES
from .tokens.icon_paints import resolve
from .tokens.serialize import css


def register(subs):
    for action in ("asset", "kit"):
        parser = subs.add_parser(action)
        parser.add_argument("--theme", choices=STYLES, default="apple-minimal")
        parser.add_argument("--brand")
        parser.add_argument("--style", choices=ICONS, default="gradient-badge")
        parser.add_argument("--size", type=int, default=64)
        if action == "asset":
            parser.add_argument("icon")
            parser.add_argument("--format", choices=("svg-snippet", "svg"), default="svg-snippet")
            parser.add_argument("--slot", default="asset", help="Unique slot for repeated inline copies")
            parser.add_argument("--out", type=Path)
        else:
            parser.add_argument("--icons", required=True, nargs="+")
            parser.add_argument("--out", type=Path, required=True)
            parser.add_argument("--png", action="store_true")


def render_asset(
    cat: Catalog,
    uid: str,
    theme: str = "apple-minimal",
    style: str = "gradient-badge",
    size: int = 64,
    brand: str | None = None,
    slot: str = "asset",
) -> str:
    if not 16 <= size <= 1024:
        raise ValueError("Size must be between 16 and 1024 CSS pixels")
    if uid not in cat.assets and uid not in COMPOSITES:
        raise Problem("INVALID_ID", uid)
    canvas = Canvas(cat, theme, brand=brand)
    padding = size * (0.115 if style in ("gradient-badge", "sticker-pop") else 0.065)
    side = size - 2 * padding
    weight = max(1.05, side * (0.046 if style in ("gradient-badge", "glass-pill", "tinted-squircle") else 0.058))
    body = canvas.icon(uid, padding, padding, side, style, weight)
    return canvas.finish(size, size, body, slot, transparent=True)


@contextmanager
def local_chromium():
    from .html_engine.browser import browser_session
    with browser_session() as browser:
        yield browser


def write_pngs(folder: Path, names: list[str], size: int) -> str:
    if find_spec("resvg_py"):
        for stem in names:
            svg = (folder / f"{stem}.svg").read_text("utf8")
            for scale in (2, 3):
                (folder / f"{stem}@{scale}x.png").write_bytes(raster(svg, size * scale))
        return "resvg"
    if not find_spec("playwright"):
        raise Problem("RENDERER_MISSING", "--png needs resvg_py or Playwright with a local Chromium browser")
    with local_chromium() as browser:
        for scale in (2, 3):
            page = browser.new_page(
                viewport={"width": size, "height": size},
                offline=True,
                device_scale_factor=scale,
                java_script_enabled=False,
            )
            page.route(
                "**/*",
                lambda route: route.continue_() if route.request.url.startswith("file:") else route.abort(),
            )
            for stem in names:
                svg = (folder / f"{stem}.svg").read_text("utf8")
                doc = folder / "render.html"
                doc.write_text(
                    '<!doctype html><meta charset="utf-8"><style>'
                    "html,body{margin:0;background:transparent}svg{display:block}</style>" + svg,
                    encoding="utf8",
                )
                page.goto(doc.resolve().as_uri() + "?icon=" + stem)
                page.screenshot(path=str(folder / f"{stem}@{scale}x.png"), omit_background=True)
                doc.unlink()
            page.close()
    return "chromium"


def export(args):
    cat = Catalog()
    options = dict(theme=args.theme, style=args.style, size=args.size, brand=args.brand)
    if args.action == "asset":
        svg = render_asset(cat, args.icon, slot=args.slot, **options)
        if not args.out:
            return svg
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf8") as stream:
            stream.write(svg)
        return dict(output=str(args.out))
    if args.out.exists():
        raise ValueError("Choose a new kit directory")
    if len(set(args.icons)) != len(args.icons):
        raise ValueError("Duplicate icon in kit")
    theme, _ = resolve(args.theme, args.brand)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    records, families, names = [], set(), []
    with TemporaryDirectory(dir=args.out.parent) as tmp:
        folder = Path(tmp) / "kit"
        folder.mkdir()
        for uid in args.icons:
            svg = render_asset(cat, uid, **options)
            stem = uid.replace("/", "--")
            names.append(stem)
            (folder / f"{stem}.svg").write_text(svg, encoding="utf8")
            families.add(uid.split("/")[0])
            records.append(
                dict(
                    id=uid,
                    sources=[uid] if uid in cat.assets else list(COMPOSITES.get(uid, [uid])),
                    svg=stem + ".svg",
                    png=[f"{stem}@{s}x.png" for s in (2, 3)] if args.png else [],
                )
            )
        backend = write_pngs(folder, names, args.size) if args.png else None
        manifest = dict(
            **options,
            revision=cat.revision,
            renderer=backend,
            icons=records,
            packs={k: cat.packs[k] for k in sorted(families)},
        )
        (folder / "kit_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
        (folder / "tokens.css").write_text(css(theme), encoding="utf8")
        notices = [f"## {k} {cat.packs[k]['version']}\n\n{cat.notices[k]}" for k in sorted(families)]
        (folder / "ATTRIBUTION.md").write_text("\n\n".join(notices), encoding="utf8")
        folder.rename(args.out)
    return dict(output=str(args.out), count=len(records), renderer=backend)
