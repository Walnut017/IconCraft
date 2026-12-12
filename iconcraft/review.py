"""Produce a matched pair; only the host or a human may score it."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from .catalog import Problem, digest
from .media import sheet, raster
from .pipeline import plan, dump

PROFILES = {
    "projection": ("duotone", "远看主轮廓是否清楚，弱色层消失后含义是否仍成立"),
    "mobile": ("outline", "按窄屏两列查看，确保文字与图形不争抢空间"),
    "print": ("outline", "缩至实际尺寸，检查灰度、断线和小字号"),
}
AXES = {"meaning": 4, "legibility": 3, "coherence": 2, "restraint": 1}


def contrast(hex_color):
    def linear(c):
        v = int(c, 16)/255
        return v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4

    luminance = sum(w*linear(hex_color[i:i+2])
                    for w,i in zip((.2126,.7152,.0722), (1,3,5)))
    return 1.05/(luminance+.05)


def compare(cat, brief, medium, out, png=False):
    if not isinstance(brief, dict) or brief.get("choices"):
        raise Problem("INVALID_BRIEF", "compare needs a shared brief without family-specific choices")
    preferred, prompt = PROFILES[medium]
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise Problem("OUTPUT_EXISTS", str(out))
    out.parent.mkdir(parents=True, exist_ok=True)
    seed = digest(dump(brief).encode())
    order = ["outline","duotone"]
    if int(seed[0],16) % 2:
        order.reverse()
    key = {}
    files = {}
    with TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp)/"pair"
        folder.mkdir()
        for letter, family in zip("AB",order):
            decision = plan(cat,dict(brief, family=family))
            if decision["status"] != "READY":
                raise Problem("REVIEW", dump(decision["rows"]))
            cards = [(cat.icons[r["selected"]], r["query"]) for r in decision["rows"]]
            color = decision["color"]
            opts = dict(blind=True, columns=2 if medium=="mobile" else 4)
            svg = sheet(decision["title"], cards, color, medium=="print", **opts)
            files[letter+".svg"] = svg.encode()
            if png:
                width = {"mobile": 390, "projection": 1600, "print": 2126}[medium]
                files[letter+".png"] = raster(sheet(decision["title"], cards, color, **opts), width)
            key[letter] = family
        ratio = contrast(color)
        advice = dict(mapping=key, medium=medium, suggested=preferred,
                      primary_on_white=round(ratio,3), contrast_warning=ratio < 3,
                      note=prompt, revision=cat.revision, brief_sha256=seed)
        files["ATTRIBUTION.md"] = "\n\n".join(cat.notices.values()).encode()
        files["key.json"] = dump(advice).encode()
        review = dict(reviewer="", medium=medium, prompt=prompt,
                      evidence={k:digest(v) for k,v in files.items()},
                      ratings={k:dict.fromkeys(AXES) for k in key},
                      observations={"A":"","B":""})
        files["review.json"] = dump(review).encode()
        for name, raw in files.items():
            (folder/name).write_bytes(raw)
        folder.rename(out)
    return dict(status="UNREVIEWED", medium=medium, contrast_warning=ratio < 3)


def score(folder):
    folder = Path(folder)
    data = json.loads((folder/"review.json").read_bytes())
    hashes = data["evidence"]
    required = {"A.svg","B.svg","key.json","ATTRIBUTION.md"}
    if set(hashes) not in (required,required | {"A.png","B.png"}):
        raise Problem("INTEGRITY","pair file list")
    for name in hashes:
        path = folder/name
        if path.is_symlink() or digest(path.read_bytes()) != hashes[name]:
            raise Problem("INTEGRITY",name)
    key = json.loads((folder/"key.json").read_bytes())
    if data["medium"] != key["medium"]:
        raise Problem("INTEGRITY","medium")
    scores = {}
    for letter in "AB":
        rating = data["ratings"][letter]
        notes = [data["reviewer"], data["observations"][letter]]
        if not all(isinstance(s,str) and s.strip() for s in notes):
            raise Problem("REVIEW","reviewer and observations required")
        if set(rating) != set(AXES) or any(type(v) is not int or not 1<=v<=5 for v in rating.values()):
            raise Problem("REVIEW","four integer ratings 1..5 required")
        scores[letter] = sum(rating[k]*w for k,w in AXES.items())*2
    valid = [k for k in scores if min(data["ratings"][k][axis] for axis in ("meaning","legibility")) >= 3]
    best = [k for k in valid if scores[k] == max(scores[i] for i in valid)]
    winner = key["mapping"][best[0]] if len(best)==1 and not key["contrast_warning"] else None
    return dict(status="RATED" if winner else "REVIEW", scores=scores, winner=winner,
                reviewer=data["reviewer"], advice=key)
