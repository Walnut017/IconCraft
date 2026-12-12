import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from . import VERSION
from .catalog import digest, Problem, FAMILIES
from .media import paint, sheet, raster, wechat, powerpoint
from .search import rank, norm


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)+"\n"


def plan(cat, brief):
    allowed = {"schema_version", "domain", "title", "concepts", "family", "color", "choices"}
    if not isinstance(brief, dict) or brief.keys()-allowed or brief.get("schema_version") != 1:
        raise Problem("INVALID_BRIEF", "unknown fields or schema_version")
    queries = brief.get("concepts")
    if not isinstance(queries, list) or not 1 <= len(queries) <= 12:
        raise Problem("INVALID_BRIEF", "1..12 concepts")
    family = brief.get("family", "outline")
    color = brief.get("color", "#164D82")
    choices = brief.get("choices", {})
    title = brief.get("title", brief.get("domain") or "IconCraft")
    norm(title)
    domain = brief.get("domain", "")
    if not isinstance(domain, str) or (domain and not norm(domain)):
        raise Problem("INVALID_BRIEF", "domain")
    if len(title)>32 or not isinstance(color, str) or not re.fullmatch("#[0-9a-fA-F]{6}", color):
        raise Problem("INVALID_BRIEF", "title <=32, color #RRGGBB")
    if not isinstance(choices, dict) or any(k not in queries for k in choices):
        raise Problem("INVALID_BRIEF", "choices must map input labels to candidate IDs")
    rows, seen = [], set()
    for query in queries:
        norm(query)
        if len(query)>16:
            raise Problem("INVALID_BRIEF", "label <=16 characters")
        row = rank(cat, query, family, domain)
        selected = row["candidates"][0]["id"] if row["status"] == "MATCH" else None
        if query in choices:
            selected = choices[query]
            if not isinstance(selected,str) or not selected.startswith(family+"/") or selected not in [x["id"] for x in row["candidates"]]:
                raise Problem("INVALID_ID", query)
            row.update(status="CHOSEN", reason="explicit_choice")
        if selected and selected in seen:
            row.update(status="REVIEW", reason="duplicate")
            selected = None
        seen.add(selected)
        rows.append(dict(row, selected=selected))
    return dict(schema_version=1, version=VERSION, title=title, family=family, color=color,
                revision=cat.revision, domain=domain, rows=rows, visual_review="UNREVIEWED",
                status="REVIEW" if None in seen else "READY")


def render(cat, brief, out, rich=False):
    decision = plan(cat, brief)
    if decision["status"] != "READY":
        raise Problem("REVIEW", dump(decision["rows"]))
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise Problem("OUTPUT_EXISTS", str(out))
    out.parent.mkdir(parents=True, exist_ok=True)
    cards = [(cat.assets[r["selected"]],r["query"]) for r in decision["rows"]]
    color, title, family = (decision[k] for k in ("color", "title", "family"))
    pkg,version = cat.packs[family]["package"],cat.packs[family]["version"]
    with TemporaryDirectory(dir=out.parent) as temp:
        folder = Path(temp)/"result"
        folder.mkdir()

        def write(name, value):
            (folder/name).write_text(value, "utf8", newline="\n")

        write("decision.json", dump(decision))
        write("preview.svg", sheet(title, cards, color))
        write("print.svg", sheet(title, cards, color, True))
        write("ATTRIBUTION.md", f"# {pkg} {version}\n\nhttps://www.npmjs.com/package/{pkg}/v/{version}\n\n"
              + "Color adapted from currentColor. Source IDs: " + ", ".join(i.id for i,_ in cards)
              + "\n\n" + cat.notices[family])
        assets, pngs = [], []
        for idx, (icon, _) in enumerate(cards, 1):
            stem = f"{idx:02}-"+icon.id.split("/")[1]
            svg = paint(icon, color)
            write(stem+".svg", svg)
            assets.append(dict(id=icon.id, source_hash=digest(icon.svg.encode()), file=stem+".svg"))
            if rich:
                pngs.append(raster(svg, 384))
                (folder/(stem+".png")).write_bytes(pngs[-1])
        if rich:
            write("wechat.html", wechat(title, cards, pngs))
            powerpoint(folder/"slides.pptx", title, cards, pngs)
            (folder/"preview.png").write_bytes(raster(sheet(title, cards, color), 1440))
        hashes = {p.name:digest(p.read_bytes()) for p in folder.iterdir()}
        write("manifest.json", dump(dict(schema_version=1, package=pkg, version=version, license=cat.packs[family]["license"],
              revision=cat.revision, assets=assets, hashes=hashes, rich=rich)))
        report = verify(cat, folder)
        folder.rename(out)
    return report


def verify(cat, out):
    root = Path(out)
    files = {}
    for p in root.iterdir():
        if p.is_symlink() or not p.is_file():
            raise Problem("INTEGRITY", p.name)
        files[p.name] = digest(p.read_bytes())
    if not files.pop("manifest.json", None):
        raise Problem("INTEGRITY", "missing manifest")
    m = json.loads((root/"manifest.json").read_bytes())
    required = {"ATTRIBUTION.md", "decision.json", "preview.svg", "print.svg"}
    if m["rich"]:
        required.update({"slides.pptx", "wechat.html", "preview.png"})
    if m["schema_version"] != 1 or m["license"] not in ("MIT","ISC","Apache-2.0"):
        raise Problem("INTEGRITY", "schema or license")
    if not required <= files.keys() or files != m["hashes"] or m["revision"] != cat.revision:
        raise Problem("INTEGRITY", "artifact set or revision")
    d = json.loads((root/"decision.json").read_bytes())
    family = d["family"]
    if (m["package"], m["version"]) != (cat.packs[family]["package"],cat.packs[family]["version"]) or m["license"]!=cat.packs[family]["license"] or cat.notices[family] not in (root/"ATTRIBUTION.md").read_text("utf8"):
        raise Problem("INTEGRITY", "source or attribution")
    if d["revision"] != cat.revision or d["version"] != VERSION:
        raise Problem("INTEGRITY", "decision version")
    if not m["assets"] or [a["id"] for a in m["assets"]] != [r["selected"] for r in d["rows"]]:
        raise Problem("INTEGRITY", "selection")
    for a in m["assets"]:
        icon = cat.assets[a["id"]]
        if digest(icon.svg.encode()) != a["source_hash"] or files.get(a["file"]) != digest(paint(icon,d["color"]).encode()):
            raise Problem("INTEGRITY", a["id"])
    return dict(status="VERIFIED", files=len(files), visual_review="UNREVIEWED")
