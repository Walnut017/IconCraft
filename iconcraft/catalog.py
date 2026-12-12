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
            if not path.is_file() or path.resolve().parent != root.resolve():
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
