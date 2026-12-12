"""Local design workbench. Only curated geometry may enter the SVG."""
import json
import re
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from .catalog import Problem, digest
from .media import frame, paint, raster
from .pipeline import dump
from .review import contrast, score
from .search import rank

RECIPES = {
    "源网荷储": ("太阳能", "电网", "建筑", "储能"),
    "虚拟电厂": ("计算", "太阳能", "建筑", "储能"),
    "车网互动": ("汽车", "电网"),
    "电动重卡调度": ("运输", "充电", "路线"),
    "建筑垃圾资源化": ("建筑", "回收", "利用"),
    "数字档案治理": ("文件", "安全", "审核"),
}


def inspect_image(path, crop=None):
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise Problem("RENDERER_MISSING", "Pillow") from exc
    with Image.open(path) as raw:
        if raw.width*raw.height > 32000000:
            raise Problem("INVALID_IMAGE", "crop to 32MP or less")
        image = ImageOps.exif_transpose(raw).convert("RGBA")
    if crop:
        x,y,w,h = crop
        if min(x,y)<0 or min(w,h)<1 or x+w>image.width or y+h>image.height:
            raise Problem("INVALID_IMAGE","invalid x y width height")
        image = image.crop((x,y,x+w,y+h))
    image.thumbnail((360,360))
    rgb = Image.new("RGB", image.size, "white")
    rgb.paste(image, mask=image.getchannel("A"))
    pixels = list(rgb.quantize(colors=10).convert("RGB").getdata())
    colors = Counter(pixels).most_common()
    bg = colors[0][0]
    fg = [i for i,p in enumerate(pixels) if sum(abs(a-b) for a,b in zip(p,bg))>100]
    w,h = image.size
    def hexcode(c):
        return "#%02X%02X%02X" % c
    palette = [hexcode(c) for c,n in colors if contrast(hexcode(c))>=3 and c!=bg]
    data = dict(background=hexcode(bg), palette=[hexcode(c) for c,n in colors],
                coverage=round(len(fg)/len(pixels),4), status="REVIEW",
                white_canvas_colors=palette[:2])
    if not fg:
        return data
    xs,ys = [i%w for i in fg],[i//w for i in fg]
    runs = sum(1 for i in fg if i%w==0 or pixels[i-1]==bg)
    data.update(centroid=[round((sum(v)/len(v)+.5)/d,3) for v,d in [(xs,w),(ys,h)]],
                margins=[min(xs)/w,min(ys)/h,(w-1-max(xs))/w,(h-1-max(ys))/h],
                run_fraction=round(len(fg)/max(1,runs)/w,4))
    if crop and .02<data["coverage"]<.65:
        data["suggested_family"]="outline" if data["run_fraction"]<.15 else "duotone"
    return data


def compose(cat, concept, family, primary, accent, weight, shape):
    if any(not re.fullmatch("#[0-9a-fA-F]{6}",c) for c in (primary,accent)):
        raise Problem("INVALID_COLOR","use #RRGGBB")
    if family=="duotone" and weight!=2:
        raise Problem("INVALID_WEIGHT","filled paths have no editable stroke")
    terms = RECIPES.get(concept,(concept,))
    icons = []
    for term in terms:
        r = rank(cat,term,family,"建筑废弃物" if concept=="建筑垃圾资源化" else "")
        if r["status"]!="MATCH":
            raise Problem("REVIEW",term)
        icons.append(cat.icons[r["candidates"][0]["id"]])
    n = len(icons)
    layout = {1:[(80,80)],2:[(40,80),(120,80)],3:[(80,36),(32,118),(128,118)],
              4:[(80,28),(132,80),(80,132),(28,80)]}[n]
    size = {1:120,2:52,3:46,4:40}[n]
    output = ['<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 160 160">']
    if shape!="plain":
        radius = 78 if shape=="circle" else 28
        output.append(f'<rect x="2" y="2" width="156" height="156" rx="{radius}" fill="{accent}" opacity=".08"/>')
    links = {1:"",2:"M70 75H90l-5 -5M90 85H70l5 5",
             3:"M68 62L46 92M114 92L92 62M60 118H100",
             4:"M80 52V108M52 80H108"}[n]
    if concept=="虚拟电厂":
        layout = [(80,80),(80,25),(32,113),(128,113)]
        links = "M80 48V57M60 96L51 102M100 96L109 102"
    if concept=="电动重卡调度":
        layout = [(44,42),(116,42),(80,119)]
        links = "M73 42H87M116 71V85Q116 92 109 92H51Q44 92 44 85V71"
    if concept=="建筑垃圾资源化":
        size = 38
        layout = [(24,80),(80,80),(136,80)]
        links = "M46 80H56l-5 -5M56 80l-5 5M104 80H114l-5 -5M114 80l-5 5"
    if concept=="数字档案治理":
        layout = [(55,80),(125,50),(125,110)]
        links = ""
    if shape=="circle" and n>1:
        output.append('<g transform="translate(8 8) scale(.9)">')
    if links:
        output.append(f'<path d="{links}" stroke="{accent}" fill="none" stroke-width="4" stroke-linecap="round"/>')
    if n==4 and concept!="虚拟电厂":
        output.append(f'<circle cx="80" cy="80" r="8" fill="{accent}"/>')
    for idx,(icon,(x,y)) in enumerate(zip(icons,layout)):
        color = accent if idx==0 and n>1 else primary
        svg = paint(icon,color)
        if family=="outline":
            svg = svg.replace('stroke-width="2"',f'stroke-width="{weight}"')
            if n==1 and svg.count('<path d=')>1:
                svg = svg.replace('<path d=',f'<path stroke="{accent}" d=',1)
            elif n==1:
                output.append(f'<circle cx="80" cy="80" r="68" fill="{accent}" opacity=".12"/>')
        elif color!=accent:
            svg = svg.replace('opacity="0.2"',f'fill="{accent}" opacity="0.36"')
        side = 92 if concept=="数字档案治理" and idx==0 else size
        output.append(frame(svg,x-side/2,y-side/2,side))
    if shape=="circle" and n>1:
        output.append("</g>")
    output.append("</svg>")
    return "".join(output), [item.id for item in icons]


def export(cat,args):
    if args.out.exists():
        raise Problem("OUTPUT_EXISTS",str(args.out))
    a = args
    svg, ids = compose(cat,a.concept,a.family,a.primary,a.accent,a.weight,a.shape)
    record = dict(concept=a.concept,ids=ids,revision=cat.revision,visual_review="UNREVIEWED",
                  canvas="white", low_contrast=min(map(contrast,[a.primary,a.accent]))<3,
                  sha256=digest(svg.encode()),minimum_px=96 if len(ids)>1 else 24)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=a.out.parent) as tmp:
        folder = Path(tmp)/"art"
        folder.mkdir()
        (folder/"icon.svg").write_bytes(svg.encode())
        (folder/"design.json").write_bytes(dump(record).encode())
        (folder/"ATTRIBUTION.md").write_bytes(cat.notices[a.family].encode())
        if a.png:
            for width in [record["minimum_px"],640]:
                (folder/f"icon-{width}.png").write_bytes(raster(svg,width))
        folder.rename(a.out)
    return record


def panel(paths):
    rows = []
    for folder in paths:
        result = score(folder)
        review = json.loads((folder/"review.json").read_bytes())
        rows.append((result, review["evidence"]))
    if len(rows)<2 or len({r["reviewer"].strip().casefold() for r,e in rows})!=len(rows):
        raise Problem("REVIEW","need distinct reviewers")
    if any(e!=rows[0][1] for r,e in rows):
        raise Problem("INTEGRITY","different evidence")
    wins = {r["winner"] for r,e in rows}
    return dict(status="CONSENSUS" if len(wins)==1 and None not in wins else "REVIEW",
                results=[r for r,e in rows])


def register(subs):
    p = subs.add_parser("art")
    p.add_argument("concept")
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--family",choices=["outline","duotone"],default="outline")
    p.add_argument("--shape",choices=["plain","circle","rounded"],default="plain")
    p.add_argument("--weight",type=float,choices=[1.5,2,2.5],default=2)
    p.add_argument("--primary",default="#193C61")
    p.add_argument("--accent",default="#B14726")
    p.add_argument("--png",action="store_true")
    p = subs.add_parser("inspect")
    p.add_argument("path",type=Path)
    p.add_argument("--crop",type=int,nargs=4)
    subs.add_parser("panel").add_argument("folders",nargs="+",type=Path)
