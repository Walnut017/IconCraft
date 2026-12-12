"""Only locked, path-only SVGs are accepted."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

DATA = Path(__file__).resolve().parents[1] / "data"
FAMILIES = {"outline": ("@tabler/icons", "3.46.0", 24),
            "duotone": ("@phosphor-icons/core", "2.1.1", 256)}
NS = "{http://www.w3.org/2000/svg}"


class Problem(ValueError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code


def digest(raw):
    return sha256(raw).hexdigest()


def validate(svg, size):
    if len(svg) > 32000 or any(c in svg for c in ("<!", "<?", "&")):
        raise Problem("INVALID_SVG", "declaration or oversized document")
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        raise Problem("INVALID_SVG", str(exc)) from exc
    if root.tag != NS+"svg" or root.get("viewBox") != f"0 0 {size} {size}" or not len(root):
        raise Problem("INVALID_SVG", "geometry")
    for node in root.iter():
        if node is not root and (node.tag != NS+"path" or len(node) or not node.get("d")):
            raise Problem("INVALID_SVG", "only paths supported")
        rules = {"fill": "currentColor|none", "stroke": "currentColor|none",
                 "opacity": r"0\.[0-9]+|1", "d": r"[MmZzLlHhVvCcSsQqTtAaEe0-9, .+-]+"}
        if node is root:
            rules.update({"viewBox": "[0-9 ]+", "class": "[a-z0-9 -]+", "width": "24",
                          "height": "24", "stroke-width": "2", "stroke-linecap": "round",
                          "stroke-linejoin": "round"})
        if any(k not in rules or not re.fullmatch(rules[k], v) for k,v in node.items()):
            raise Problem("INVALID_SVG", "attribute outside allowlist")


@dataclass(frozen=True)
class Icon:
    id: str
    label: str
    terms: tuple
    svg: str


class Catalog:
    def __init__(self, root=DATA):
        lock = (root/"lock.json").read_bytes()
        self.revision = digest(lock)
        hashes = json.loads(lock)
        self.icons, self.notices = {}, {}

        def read(name):
            path = root/name
            if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
                raise Problem("ASSET_MISSING", name)
            raw = path.read_bytes()
            if digest(raw) != hashes.get(name):
                raise Problem("INTEGRITY", name)
            return raw.decode("utf8")

        rows = [r.split() for r in read("concepts.txt").splitlines() if r and not r.startswith("#")]
        for index, (family, (pkg, version, size)) in enumerate(FAMILIES.items()):
            pack = json.loads(read(family+".json"))
            notice = read(family+".LICENSE")
            if (pack["package"], pack["version"], pack["license"]) != (pkg, version, "MIT") or "MIT License" not in notice:
                raise Problem("LICENSE_BLOCKED", family)
            self.notices[family] = notice
            keys = {row[index] for row in rows}
            if len(keys) != len(rows) or keys != pack["files"].keys():
                raise Problem("INTEGRITY", "unpaired assets")
            for row in rows:
                key, label = row[index], row[2]
                if not re.fullmatch("[a-z0-9-]+", key):
                    raise Problem("INVALID_ID", key)
                svg = pack["files"][key]
                validate(svg, size)
                uid = family + "/" + key
                self.icons[uid] = Icon(uid, label, tuple(dict.fromkeys(row)), svg)

        self.assets = dict(self.icons)
        self.packs = {f:dict(package=p,version=v,license="MIT",native_style=f)
                      for f,(p,v,_) in FAMILIES.items()}
        self.labels = json.loads(read("concepts_core.json"))
        self.metaphors = json.loads(read("metaphors.json"))
        for path in hashes:
            if not re.fullmatch(r"packs/[a-z0-9-]+\.json",path):
                continue
            family = Path(path).stem
            pack = json.loads(read(path))
            if family in self.packs or pack["license"] not in ("ISC","MIT","Apache-2.0") or not pack["notice"]:
                raise Problem("LICENSE_BLOCKED",family)
            self.notices[family] = pack.pop("notice")
            files = pack.pop("files")
            self.packs[family] = pack
            for key,svg in files.items():
                if not re.fullmatch("[a-z0-9-]+",key):
                    raise Problem("INVALID_ID",key)
                validate_svg_v2(svg)
                label = self.labels.get(key,key)
                uid = family+"/"+key
                self.assets[uid] = Icon(uid,label,(key,label),svg)
        self.metadata = {uid:dict(self.packs[uid.split("/")[0]],
                              viewBox=validate_svg_v2(item.svg).get("viewBox"))
                         for uid,item in self.assets.items()}


_ID = r"[A-Za-z0-9_-]+"
_LOCAL = re.compile(r"url\(#("+_ID+r")\)")
_XLINK = "{http://www.w3.org/1999/xlink}href"
_SHAPES = set("svg g path circle ellipse rect line polyline polygon".split())
_DEFS = set(("defs linearGradient radialGradient stop clipPath mask filter "
             "feGaussianBlur feDropShadow feOffset feColorMatrix feMerge feMergeNode").split())
_PAINT = set("fill stroke color flood-color stop-color".split())
_ATTR = set(("viewBox width height x y x1 y1 x2 y2 cx cy r rx ry fx fy fr d points transform "
             "opacity fill-opacity stroke-opacity stroke-width stroke-linecap stroke-linejoin "
             "stroke-dasharray stroke-dashoffset stroke-miterlimit fill-rule clip-rule "
             "gradientUnits gradientTransform spreadMethod offset stop-opacity "
             "filterUnits stdDeviation flood-opacity in in2 result dx dy type values "
             "maskUnits clipPathUnits preserveAspectRatio font-size font-weight font-family "
             "text-anchor dominant-baseline letter-spacing vector-effect class").split())


def _color(value: str) -> bool:
    if re.fullmatch(r"none|currentColor|#(?:[\da-fA-F]{3}|[\da-fA-F]{6}|[\da-fA-F]{8})", value, re.ASCII):
        return True
    m = re.fullmatch(r"rgb(a?)\(([\d., ]+)\)", value, re.ASCII)
    if not m:
        return False
    parts = [s.strip() for s in m[2].split(",")]
    return (len(parts) == 3 + bool(m[1])
            and all(re.fullmatch(r"[0-9]{1,3}", p) and int(p)<=255 for p in parts[:3])
            and (not m[1] or bool(re.fullmatch(r"0|1|0?\.\d+|1\.0+", parts[3]))))


def validate_svg_v2(svg: str, *, allow_defs: bool=True, allow_text: bool=False) -> ET.Element:
    def reject(detail):
        raise Problem("INVALID_SVG", detail)

    if len(svg)>1_000_000 or re.search(r"<!|<\?|&(?:#|(?!(?:amp|lt|gt|apos|quot);))",svg):
        reject("declaration, entity or size")
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        raise Problem("INVALID_SVG",str(exc)) from exc
    if root.tag not in ("svg", NS+"svg"):
        reject("root")
    allowed = _SHAPES | (_DEFS if allow_defs else set()) | ({"text","tspan"} if allow_text else set())
    ids, refs = set(), set()
    stack = [(root,0)]
    while stack:
        node, depth = stack.pop()
        tag = node.tag.removeprefix(NS)
        if depth>64 or tag not in allowed:
            reject(tag)
        stack.extend((child, depth+1) for child in node)
        if (node.text or "").strip() and tag not in ("text","tspan"):
            reject("unexpected text")
        for key,value in node.items():
            ref = _LOCAL.fullmatch(value)
            if key=="id":
                if not re.fullmatch(_ID,value) or value in ids:
                    reject("invalid or duplicate ID")
                ids.add(value)
            elif key in ("href",_XLINK):
                if not allow_defs or tag not in ("linearGradient","radialGradient") or not re.fullmatch("#"+_ID,value):
                    reject("href")
                refs.add(value[1:])
            elif ref and allow_defs and key in _PAINT | {"filter","clip-path","mask"}:
                refs.add(ref[1])
            elif key in _PAINT:
                if not _color(value):
                    reject("paint")
            elif key not in _ATTR or not re.fullmatch(r"[a-zA-Z0-9 _.,%()+-]+",value) or re.search(r"url\s*\(",value,re.I):
                reject(key)
    if refs-ids:
        reject("missing local definition")
    return root


def namespace_svg_ids(svg_text: str, prefix: str) -> str:
    """Supply a stable, page-unique slot name for repeated identical fragments."""
    root = validate_svg_v2(svg_text, allow_text=True)
    if not re.fullmatch(_ID,prefix):
        raise Problem("INVALID_SVG","slot name")
    start = "ic-"+digest(svg_text.encode())[:8]+"-"+prefix+"-"
    for node in root.iter():
        node.tag = node.tag.removeprefix(NS)
        for k,v in list(node.items()):
            if k=="id":
                node.set(k,start+v)
            elif k in ("href",_XLINK):
                node.set(k,"#"+start+v[1:])
            elif _LOCAL.fullmatch(v):
                node.set(k,"url(#"+start+v[5:])
    root.set("xmlns",NS[1:-1])
    return ET.tostring(root, encoding="unicode")

def import_svg(path: Path, name: str, folder=None):
    if not re.fullmatch("[a-z0-9][a-z0-9-]{0,62}",name) or path.stat().st_size>500000:
        raise Problem("INVALID_ID",name)
    node = validate_svg_v2(path.read_text("utf8"))
    box = node.get("viewBox") or "0 0 "+node.get("width","")+" "+node.get("height","")
    values = [float(x) for x in box.replace(","," ").split()]
    if len(values)!=4 or min(values[2:])<=0 or any(not abs(x)<1e6 for x in values):
        raise Problem("INVALID_SVG","viewBox")
    node.set("viewBox"," ".join(f"{n:g}" for n in values))
    for el in node.iter():
        el.tag = el.tag.removeprefix(NS)
    raw = namespace_svg_ids(ET.tostring(node,encoding="unicode"),name)
    validate_svg_v2(raw)
    folder = folder or Path.home()/".iconcraft"/"custom"
    folder.mkdir(parents=True,exist_ok=True)
    dest = folder/(name+".svg")
    with dest.open("x",encoding="utf8",newline="\n") as f:
        f.write(raw)
    return dict(id="custom/"+name,path=str(dest),license="USER_REVIEW",sha256=digest(raw.encode()))
