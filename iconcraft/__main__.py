import argparse
import importlib.util
import json
from pathlib import Path
import sys

from . import VERSION
from .catalog import Catalog, Problem, FAMILIES
from .media import sheet, raster
from .pipeline import plan, render, verify, dump
from .search import rank
from .review import compare, score, PROFILES


def run():
    parser = argparse.ArgumentParser(prog="python -m iconcraft")
    subs = parser.add_subparsers(dest="action", required=True)
    subs.add_parser("doctor")
    for name in ("search", "preview"):
        p = subs.add_parser(name)
        p.add_argument("query")
        p.add_argument("--domain", default="")
        p.add_argument("--family",  default="outline")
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
    imp=subs.add_parser("import-svg")
    imp.add_argument("source",type=Path)
    imp.add_argument("--name",required=True)
    from . import studio
    studio.register(subs)
    args = parser.parse_args()
    if args.action in studio.ACTIONS:
        return studio.export(args)
    if args.action=="import-svg":
        from .catalog import import_svg
        return import_svg(args.source,args.name)
    if args.action == "art":
        return art.export(Catalog(), args)
    if args.action == "inspect":
        return art.inspect_image(args.path,args.crop)
    if args.action == "panel":
        return art.panel(args.folders)
    cat = Catalog()
    if args.action == "doctor":
        return dict(version=VERSION, revision=cat.revision, icons=len(cat.assets), packs=cat.packs,
                    optional={m:bool(importlib.util.find_spec(m)) for m in ("resvg_py","pptx")})
    if args.action in ("search", "preview"):
        result = rank(cat, args.query, args.family, args.domain, args.top)
        if args.action == "preview":
            cards = [(cat.assets[r["id"]],r["label"]) for r in result["candidates"]]
            if not cards:
                raise Problem("REVIEW", result["reason"])
            image = sheet(args.query, cards, "#164D82")
            if args.out.suffix not in (".png",".svg"):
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
    print(dump(result), end="")
    sys.exit(3 if result.get("status") in ("REVIEW","EXCLUDED") and sys.argv[1] != "inspect" else 0)
