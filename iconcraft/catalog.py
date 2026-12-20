"""Offline, SHA-256 locked multi-library SVG catalog with lazy gzip loading and SVG v2 validation."""
from collections.abc import Mapping
from dataclasses import dataclass
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

DATA = Path(__file__).resolve().parents[1] / "data"
NS = "{http://www.w3.org/2000/svg}"


class Problem(ValueError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code


def digest(raw: bytes) -> str:
    return sha256(raw).hexdigest()


@dataclass(frozen=True)
class Icon:
    id: str
    label: str
    terms: tuple
    svg: str


class _LazyNoticeMap(Mapping):
    def __init__(self, eager: dict[str, str], loader):
        self._eager = dict(eager)
        self._loader = loader

    def __getitem__(self, key: str) -> str:
        if key not in self._eager:
            self._loader(key)
        return self._eager[key]

    def __iter__(self):
        return iter(self._eager)

    def __len__(self) -> int:
        return len(self._eager)


class _LazyAssetMap(Mapping):
    """Dict-compatible mapping over 21,000+ icons that decompresses gzip packs on demand."""

    def __init__(self, eager: dict[str, Icon], lazy_keys: dict[str, list[str]], loader):
        self._eager = dict(eager)
        self._loaded_packs: set[str] = set()
        self._lazy_keys = lazy_keys
        self._loader = loader
        self._all_uids: set[str] = set(eager)
        for pack_id, keys in lazy_keys.items():
            prefix = pack_id + "/"
            self._all_uids.update(prefix + k for k in keys)

    def _ensure_pack(self, pack_id: str) -> None:
        if pack_id in self._loaded_packs or pack_id not in self._lazy_keys:
            return
        self._eager.update(self._loader(pack_id))
        self._loaded_packs.add(pack_id)

    def __contains__(self, uid: object) -> bool:
        return isinstance(uid, str) and uid in self._all_uids

    def __len__(self) -> int:
        return len(self._all_uids)

    def __getitem__(self, uid: str) -> Icon:
        if uid not in self._all_uids:
            raise KeyError(uid)
        if uid not in self._eager:
            self._ensure_pack(uid.split("/", 1)[0])
        return self._eager[uid]

    def __iter__(self):
        for uid in self._eager:
            yield uid
        for pack_id, keys in self._lazy_keys.items():
            if pack_id in self._loaded_packs:
                continue
            prefix = pack_id + "/"
            for k in keys:
                yield prefix + k

    def values(self):
        for pack_id in list(self._lazy_keys):
            self._ensure_pack(pack_id)
        return self._eager.values()

    def items(self):
        for pack_id in list(self._lazy_keys):
            self._ensure_pack(pack_id)
        return self._eager.items()

    def get(self, uid: str, default=None):
        try:
            return self[uid]
        except KeyError:
            return default


class Catalog:
    def __init__(self, root: Path = DATA, *, include_user: bool = True):
        self.root = Path(root)
        lock_bytes = (self.root / "lock.json").read_bytes()
        self.revision = digest(lock_bytes)
        hashes = json.loads(lock_bytes)
        eager_notices: dict[str, str] = {}
        self._pack_bytes: dict[str, bytes] = {}
        self._pack_is_gz: dict[str, bool] = {}

        def read_bytes_verified(name: str) -> bytes:
            path = self.root / name
            if not path.is_file() or not path.resolve().is_relative_to(self.root.resolve()):
                raise Problem("ASSET_MISSING", name)
            raw = path.read_bytes()
            if digest(raw) != hashes.get(name):
                raise Problem("INTEGRITY", name)
            return raw

        def read(name: str) -> str:
            return read_bytes_verified(name).decode("utf8")

        self.packs: dict[str, dict] = {}
        self.labels: dict[str, str] = json.loads(read("concepts_core.json"))
        self.metaphors: dict = json.loads(read("metaphors.json"))
        self.index_terms: dict[str, list[str]] = {}
        self.metadata: dict[str, dict] = {}

        # Verify ALL pack archives immediately against lock.json so tamper/missing checks never silently pass.
        pack_entries: list[tuple[str, str, bool]] = []
        for path in sorted(hashes):
            m_gz = re.fullmatch(r"packs/([a-z0-9-]+)\.json\.gz", path)
            m_js = re.fullmatch(r"packs/([a-z0-9-]+)\.json", path)
            if m_gz:
                pack_entries.append((m_gz[1], path, True))
            elif m_js:
                pack_entries.append((m_js[1], path, False))

        for family, path, is_gz in pack_entries:
            if family in self.packs:
                raise Problem("LICENSE_BLOCKED", family)
            self._pack_bytes[family] = read_bytes_verified(path)
            self._pack_is_gz[family] = is_gz

        # Fast-path lazy indexing when pre-built search_index.json.gz is locked
        lazy_keys: dict[str, list[str]] = {}
        eager_assets: dict[str, Icon] = {}
        if "search_index.json.gz" in hashes:
            idx_data = json.loads(gzip.decompress(read_bytes_verified("search_index.json.gz")).decode("utf8"))
            self.labels.update(idx_data.get("labels", {}))
            self.index_terms = idx_data.get("terms", {})
            for family, info in idx_data.get("packs", {}).items():
                if info.get("license") not in ("ISC", "MIT", "Apache-2.0"):
                    raise Problem("LICENSE_BLOCKED", family)
                self.packs[family] = dict(info)
                keys = idx_data["keys"].get(family, [])
                lazy_keys[family] = keys
                vb = info.get("viewBox", "0 0 24 24")
                meta_template = dict(info, viewBox=vb)
                prefix = family + "/"
                for key in keys:
                    self.metadata[prefix + key] = meta_template
                eager_notices.setdefault(family, "")
        else:
            # Fallback uncompressed packs/*.json eager path
            for family, _, is_gz in pack_entries:
                raw = gzip.decompress(self._pack_bytes[family]) if is_gz else self._pack_bytes[family]
                pack = json.loads(raw.decode("utf8"))
                if pack["license"] not in ("ISC", "MIT", "Apache-2.0") or not pack.get("notice"):
                    raise Problem("LICENSE_BLOCKED", family)
                eager_notices[family] = pack.pop("notice")
                files = pack.pop("files")
                self.packs[family] = pack
                for key, svg in files.items():
                    if not re.fullmatch("[a-z0-9-]+", key):
                        raise Problem("INVALID_ID", key)
                    node = validate_svg_v2(svg)
                    label = self.labels.get(key, key)
                    uid = family + "/" + key
                    eager_assets[uid] = Icon(uid, label, (key, label), svg)
                    self.metadata[uid] = dict(pack, viewBox=node.get("viewBox", "0 0 24 24"))

        def load_notice_and_pack(family: str) -> dict[str, Icon]:
            raw = gzip.decompress(self._pack_bytes[family]) if self._pack_is_gz[family] else self._pack_bytes[family]
            pack = json.loads(raw.decode("utf8"))
            if pack["license"] not in ("ISC", "MIT", "Apache-2.0") or not pack.get("notice"):
                raise Problem("LICENSE_BLOCKED", family)
            self.notices._eager[family] = pack["notice"]
            loaded: dict[str, Icon] = {}
            prefix = family + "/"
            for key, svg in pack["files"].items():
                label = self.labels.get(key, key)
                extra = tuple(self.index_terms.get(key, ()))
                terms = tuple(dict.fromkeys((key, label, *extra)))
                loaded[prefix + key] = Icon(prefix + key, label, terms, svg)
            return loaded

        def ensure_notice(family: str) -> None:
            if family in self._pack_bytes and not self.notices._eager.get(family):
                self.assets._ensure_pack(family)

        self.notices = _LazyNoticeMap(eager_notices, ensure_notice)
        self.user_packs: dict[str, dict] = {}
        self.assets = _LazyAssetMap(eager_assets, lazy_keys, load_notice_and_pack)
        self.icons = self.assets
        self._inverted_index = None
        if include_user:
            self._load_user_icons()

    def _load_user_icons(self) -> None:
        from .paths import user_custom_dir, user_icons_dir

        for folder, prefix in ((user_icons_dir(), "user"), (user_custom_dir(), "custom")):
            if not folder.is_dir():
                continue
            reg_map: dict[str, dict] = {}
            reg_path = folder / "registry.json"
            if reg_path.is_file():
                try:
                    reg_map = json.loads(reg_path.read_text("utf8")).get("icons", {})
                except Exception:
                    reg_map = {}
            count = 0
            for svg_path in sorted(folder.glob("*.svg")):
                stem = svg_path.stem
                uid = f"{prefix}/{stem}"
                if uid in self.assets._eager:
                    continue
                try:
                    svg_text = svg_path.read_text("utf8")
                    meta = reg_map.get(stem, {})
                    label = str(meta.get("label") or stem)
                    raw_terms = list(meta.get("terms") or [stem, label])
                    terms = tuple(dict.fromkeys([stem, label, *raw_terms]))
                    self.assets._eager[uid] = Icon(uid, label, terms, svg_text)
                    self.assets._all_uids.add(uid)
                    self.labels.setdefault(stem, label)
                    cur_t = self.index_terms.setdefault(stem, [])
                    for tv in terms:
                        if tv not in cur_t:
                            cur_t.append(tv)
                    self.metadata[uid] = {
                        "package": f"local/{prefix}",
                        "version": "user",
                        "license": str(meta.get("license") or "USER_REVIEW"),
                        "native_style": "outline",
                        "viewBox": str(meta.get("viewBox") or "0 0 24 24"),
                    }
                    count += 1
                except Exception:
                    continue
            if count > 0:
                self.user_packs[prefix] = {"count": count, "license": "USER_REVIEW"}
                self.packs[prefix] = {
                    "package": f"local/{prefix}",
                    "version": "user",
                    "license": "USER_REVIEW",
                    "native_style": "outline",
                    "viewBox": "0 0 24 24",
                    "count": count,
                }
                self.notices._eager[prefix] = f"User-supplied local icons from {folder}"

    def get_inverted_index(self) -> dict[str, list[str]]:
        """Build and cache a compact bilingual inverted token index over all 21,000+ icon keys."""
        if self._inverted_index is not None:
            return self._inverted_index
        inv: dict[str, list[str]] = {}
        seen_keys: set[str] = set()
        for pack_id, keys in self.assets._lazy_keys.items():
            seen_keys.update(keys)
        for uid in self.assets._eager:
            seen_keys.add(uid.split("/", 1)[1])

        def index_word(tok: str, key: str):
            bucket = inv.setdefault(tok, [])
            if not bucket or bucket[-1] != key:
                bucket.append(key)

        for key in sorted(seen_keys):
            parts = set(re.findall(r"[a-z0-9]+", key))
            label = self.labels.get(key, "")
            terms = self.index_terms.get(key, ())
            raw_tokens = list(parts)
            for txt in (label, *terms):
                if not txt:
                    continue
                low = txt.casefold()
                raw_tokens.extend(re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", low))
                # Also index 2-char Chinese bigrams for fast partial CJK matching
                for chunk in re.findall(r"[\u3400-\u9fff]{2,}", low):
                    raw_tokens.append(chunk)
                    for i in range(len(chunk) - 1):
                        raw_tokens.append(chunk[i : i + 2])
            for tok in set(raw_tokens):
                index_word(tok, key)
        self._inverted_index = inv
        return inv


_ID = r"[A-Za-z0-9_-]+"
_LOCAL = re.compile(r"url\(#(" + _ID + r")\)")
_XLINK = "{http://www.w3.org/1999/xlink}href"
_SHAPES = set("svg g path circle ellipse rect line polyline polygon".split())
_DEFS = set(
    (
        "defs linearGradient radialGradient stop clipPath mask filter pattern "
        "feGaussianBlur feDropShadow feOffset feColorMatrix feMerge feMergeNode "
        "feTurbulence feComponentTransfer feFuncA"
    ).split()
)
_PAINT = set("fill stroke color flood-color stop-color".split())
_PROVENANCE_ATTRS = {"data-ic-asset", "data-ic-primitive", "data-ic-shape", "data-ic-media"}
_ATTR = set(
    (
        "viewBox width height x y x1 y1 x2 y2 cx cy r rx ry fx fy fr d points transform "
        "opacity fill-opacity stroke-opacity stroke-width stroke-linecap stroke-linejoin "
        "stroke-dasharray stroke-dashoffset stroke-miterlimit fill-rule clip-rule "
        "gradientUnits gradientTransform patternUnits spreadMethod offset stop-opacity "
        "filterUnits stdDeviation flood-opacity in in2 result dx dy type values slope "
        "baseFrequency numOctaves stitchTiles seed marker-end marker-start "
        "maskUnits clipPathUnits preserveAspectRatio font-size font-weight font-family "
        "text-anchor dominant-baseline letter-spacing vector-effect class"
    ).split()
)


def _color(value: str) -> bool:
    if re.fullmatch(r"none|currentColor|#(?:[\da-fA-F]{3}|[\da-fA-F]{6}|[\da-fA-F]{8})", value, re.ASCII):
        return True
    m = re.fullmatch(r"rgb(a?)\(([\d., ]+)\)", value, re.ASCII)
    if not m:
        return False
    parts = [s.strip() for s in m[2].split(",")]
    return (
        len(parts) == 3 + bool(m[1])
        and all(re.fullmatch(r"[0-9]{1,3}", p) and int(p) <= 255 for p in parts[:3])
        and (not m[1] or bool(re.fullmatch(r"0|1|0?\.\d+|1\.0+", parts[3])))
    )


def validate_svg_v2(svg: str, *, allow_defs: bool = True, allow_text: bool = False) -> ET.Element:
    def reject(detail):
        raise Problem("INVALID_SVG", detail)

    if len(svg) > 1_000_000 or re.search(r"<!|<\?|&(?:#|(?!(?:amp|lt|gt|apos|quot);))", svg):
        reject("declaration, entity or size")
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        raise Problem("INVALID_SVG", str(exc)) from exc
    if root.tag not in ("svg", NS + "svg"):
        reject("root")
    allowed = _SHAPES | (_DEFS if allow_defs else set()) | ({"text", "tspan"} if allow_text else set())
    ids, refs = set(), set()
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        tag = node.tag.removeprefix(NS)
        if depth > 64 or tag not in allowed:
            reject(tag)
        stack.extend((child, depth + 1) for child in node)
        if (node.text or "").strip() and tag not in ("text", "tspan"):
            reject("unexpected text")
        for key, value in node.items():
            ref = _LOCAL.fullmatch(value)
            if key == "id":
                if not re.fullmatch(_ID, value) or value in ids:
                    reject("invalid or duplicate ID")
                ids.add(value)
            elif key in _PROVENANCE_ATTRS:
                if not re.fullmatch(r"[a-zA-Z0-9_/:.-]+", value):
                    reject(key)
            elif key in ("href", _XLINK):
                if not allow_defs or tag not in ("linearGradient", "radialGradient") or not re.fullmatch("#" + _ID, value):
                    reject("href")
                refs.add(value[1:])
            elif ref and allow_defs and key in _PAINT | {"filter", "clip-path", "mask"}:
                refs.add(ref[1])
            elif key in _PAINT:
                if not _color(value):
                    reject("paint")
            elif key not in _ATTR or not re.fullmatch(r"[a-zA-Z0-9 _.,%()+-]+", value) or re.search(r"url\s*\(", value, re.I):
                reject(key)
    if refs - ids:
        reject("missing local definition")
    return root


def namespace_svg_ids(svg_text: str, prefix: str) -> str:
    """Supply a stable, page-unique slot name for repeated identical fragments."""
    root = validate_svg_v2(svg_text, allow_text=True)
    if not re.fullmatch(_ID, prefix):
        raise Problem("INVALID_SVG", "slot name")
    start = "ic-" + digest(svg_text.encode())[:8] + "-" + prefix + "-"
    for node in root.iter():
        node.tag = node.tag.removeprefix(NS)
        for k, v in list(node.items()):
            if k == "id":
                node.set(k, start + v)
            elif k in ("href", _XLINK):
                node.set(k, "#" + start + v[1:])
            elif _LOCAL.fullmatch(v):
                node.set(k, "url(#" + start + v[5:])
    root.set("xmlns", NS[1:-1])
    return ET.tostring(root, encoding="unicode")


def import_svg(path: Path, name: str, folder=None):
    if not re.fullmatch("[a-z0-9][a-z0-9-]{0,62}", name) or path.stat().st_size > 500000:
        raise Problem("INVALID_ID", name)
    node = validate_svg_v2(path.read_text("utf8"))
    box = node.get("viewBox") or "0 0 " + node.get("width", "") + " " + node.get("height", "")
    values = [float(x) for x in box.replace(",", " ").split()]
    if len(values) != 4 or min(values[2:]) <= 0 or any(not abs(x) < 1e6 for x in values):
        raise Problem("INVALID_SVG", "viewBox")
    node.set("viewBox", " ".join(f"{n:g}" for n in values))
    for el in node.iter():
        el.tag = el.tag.removeprefix(NS)
    raw = namespace_svg_ids(ET.tostring(node, encoding="unicode"), name)
    validate_svg_v2(raw)
    folder = folder or Path.home() / ".iconcraft" / "custom"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (name + ".svg")
    with dest.open("x", encoding="utf8", newline="\n") as f:
        f.write(raw)
    return dict(id="custom/" + name, path=str(dest), license="USER_REVIEW", sha256=digest(raw.encode()))
