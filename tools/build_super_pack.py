"""Build 100% offline, SHA-256 locked, gzip-compressed super icon packs from 5 official OSS libraries:
Lucide, Phosphor (4 weights), Tabler (outline + filled), Remix Icon (line + fill), and ByteDance IconPark (with Chinese tags).
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from iconcraft.catalog import NS, Problem, validate_svg_v2

_VALID_KEY = re.compile(r"^[a-z0-9-]+$")


def _read_member(tf: tarfile.TarFile, path: str) -> str:
    m = tf.getmember(path)
    if m.size > 10_000_000 or not m.isfile():
        raise ValueError(f"Invalid tar member: {path}")
    return tf.extractfile(m).read().decode("utf8", errors="replace").replace("\r\n", "\n")


def _find_license(tf: tarfile.TarFile, members: set[str]) -> str:
    for cand in ("package/LICENSE", "package/LICENSE.md", "package/License", "package/LICENSE.txt", "package/license"):
        if cand in members:
            return _read_member(tf, cand).strip()
    return "Licensed under upstream MIT/ISC/Apache-2.0 license."


def _sanitize_svg(raw: str, *, force_fill_current: bool = False, replace_iconpark_color: bool = False) -> str | None:
    """Clean upstream SVG into a strict validate_svg_v2-compliant currentColor fragment."""
    s = re.sub(r"<\?xml.*?\?>", "", raw, flags=re.S)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S).strip()
    if replace_iconpark_color:
        s = s.replace('"#333"', '"currentColor"').replace('"#333333"', '"currentColor"')
        s = s.replace('"#000"', '"currentColor"').replace('"#000000"', '"currentColor"')
        s = s.replace('"#2F88FF"', '"currentColor"')
    try:
        root = ET.fromstring(s)
    except ET.ParseError:
        return None
    if root.tag not in ("svg", NS + "svg"):
        return None

    # Strip non-visual metadata tags (<title>, <desc>, <metadata>) and disallowed attributes
    allowed_tags = {
        "svg", "g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon",
        "defs", "clipPath", "mask",
    }
    allowed_attrs = {
        "viewBox", "width", "height", "x", "y", "cx", "cy", "r", "rx", "ry", "x1", "y1", "x2", "y2",
        "d", "points", "transform", "fill", "stroke", "opacity", "fill-opacity", "stroke-opacity",
        "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "stroke-miterlimit",
        "fill-rule", "clip-rule", "id", "clip-path", "mask",
    }

    def clean_elem(el: ET.Element) -> bool:
        tag = el.tag.removeprefix(NS)
        if tag not in allowed_tags:
            return False
        el.tag = tag
        el.text = None
        el.tail = None
        for k in list(el.attrib):
            v = el.attrib[k]
            if k not in allowed_attrs:
                del el.attrib[k]
            elif k in ("fill", "stroke") and v.lower() in ("black", "#000", "#000000", "#333", "#333333"):
                el.attrib[k] = "currentColor"
            elif k == "id" and not re.fullmatch(r"[A-Za-z0-9_-]+", v):
                del el.attrib[k]
        # Remove children that are disallowed (e.g., <title>, <desc>)
        for child in list(el):
            ctag = child.tag.removeprefix(NS)
            if ctag in ("title", "desc", "metadata"):
                el.remove(child)
            elif not clean_elem(child):
                return False
        return True

    if not clean_elem(root):
        return None

    vb = root.get("viewBox")
    if not vb:
        w = root.get("width", "24").replace("px", "")
        h = root.get("height", "24").replace("px", "")
        vb = f"0 0 {w} {h}"
        root.set("viewBox", vb)
    vb_parts = vb.split()
    if len(vb_parts) != 4:
        return None
    root.set("xmlns", "http://www.w3.org/2000/svg")
    if force_fill_current and not root.get("fill") and not root.get("stroke"):
        root.set("fill", "currentColor")

    out = ET.tostring(root, encoding="unicode")
    try:
        validate_svg_v2(out)
    except Problem:
        return None
    return out


def _write_pack_gz(dest: Path, pack: dict) -> tuple[int, int]:
    raw = json.dumps(pack, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf8")
    # Deterministic gzip header (mtime=0) for reproducible SHA-256 lock digests
    comp = gzip.compress(raw, compresslevel=9, mtime=0)
    dest.write_bytes(comp)
    return len(pack["files"]), len(comp)


def _extract_lucide(tgz: Path) -> tuple[dict, dict]:
    with tarfile.open(tgz) as tf:
        members = set(tf.getnames())
        meta = json.loads(_read_member(tf, "package/package.json"))
        notice = _find_license(tf, members)
        tags_map = json.loads(_read_member(tf, "package/tags.json")) if "package/tags.json" in members else {}
        files = {}
        terms = {}
        for name in sorted(members):
            if not (name.startswith("package/icons/") and name.endswith(".svg")):
                continue
            key = Path(name).stem.lower()
            if not _VALID_KEY.fullmatch(key):
                continue
            cleaned = _sanitize_svg(_read_member(tf, name))
            if cleaned:
                files[key] = cleaned
                t = tags_map.get(key, [])
                if t:
                    terms[key] = [str(x) for x in t[:10]]
        pack = dict(
            package=meta["name"], version=meta["version"], license=meta.get("license", "ISC"),
            native_style="outline", viewBox="0 0 24 24", notice=notice, files=files,
        )
        return pack, terms


def _extract_phosphor(tgz: Path) -> list[tuple[str, dict]]:
    variants = [
        ("phosphor", "duotone", "-duotone.svg", "duotone"),
        ("phosphor-regular", "regular", ".svg", "outline"),
        ("phosphor-fill", "fill", "-fill.svg", "filled"),
        ("phosphor-thin", "thin", "-thin.svg", "thin"),
    ]
    packs = []
    with tarfile.open(tgz) as tf:
        members = set(tf.getnames())
        meta = json.loads(_read_member(tf, "package/package.json"))
        notice = _find_license(tf, members)
        for pack_id, folder, suffix, native_style in variants:
            prefix = f"package/assets/{folder}/"
            files = {}
            for name in sorted(members):
                if not (name.startswith(prefix) and name.endswith(suffix)):
                    continue
                key = name[len(prefix) : -len(suffix)].lower()
                if not _VALID_KEY.fullmatch(key):
                    continue
                cleaned = _sanitize_svg(_read_member(tf, name), force_fill_current=True)
                if cleaned:
                    files[key] = cleaned
            packs.append((
                pack_id,
                dict(
                    package=meta["name"], version=meta["version"], license=meta.get("license", "MIT"),
                    native_style=native_style, viewBox="0 0 256 256", notice=notice, files=files,
                ),
            ))
    return packs


def _extract_tabler(tgz: Path) -> tuple[list[tuple[str, dict]], dict]:
    packs = []
    terms = {}
    with tarfile.open(tgz) as tf:
        members = set(tf.getnames())
        meta = json.loads(_read_member(tf, "package/package.json"))
        notice = _find_license(tf, members)
        if "package/icons.json" in members:
            icons_meta = json.loads(_read_member(tf, "package/icons.json"))
            for key, info in icons_meta.items():
                if not isinstance(info, dict):
                    continue
                t = []
                if info.get("category"):
                    t.append(str(info["category"]))
                t.extend(str(x) for x in info.get("tags", [])[:8])
                if t:
                    terms[key.lower()] = t
        for pack_id, sub, native_style in (
            ("tabler-outline", "outline", "outline"),
            ("tabler-filled", "filled", "filled"),
        ):
            prefix = f"package/icons/{sub}/"
            files = {}
            for name in sorted(members):
                if not (name.startswith(prefix) and name.endswith(".svg")):
                    continue
                key = name[len(prefix) : -4].lower()
                if not _VALID_KEY.fullmatch(key):
                    continue
                cleaned = _sanitize_svg(_read_member(tf, name), force_fill_current=(native_style == "filled"))
                if cleaned:
                    files[key] = cleaned
            packs.append((
                pack_id,
                dict(
                    package=meta["name"], version=meta["version"], license=meta.get("license", "MIT"),
                    native_style=native_style, viewBox="0 0 24 24", notice=notice, files=files,
                ),
            ))
    return packs, terms


def _extract_remix(tgz: Path) -> tuple[list[tuple[str, dict]], dict]:
    line_files, fill_files, terms = {}, {}, {}
    with tarfile.open(tgz) as tf:
        members = set(tf.getnames())
        meta = json.loads(_read_member(tf, "package/package.json"))
        notice = _find_license(tf, members)
        for name in sorted(members):
            if not (name.startswith("package/icons/") and name.endswith(".svg")):
                continue
            parts = name.split("/")
            if len(parts) < 4:
                continue
            category = parts[2]
            stem = Path(name).stem.lower()
            if stem.endswith("-line"):
                key = stem[:-5]
                target = line_files
            elif stem.endswith("-fill"):
                key = stem[:-5]
                target = fill_files
            else:
                key = stem
                target = line_files
            if not _VALID_KEY.fullmatch(key):
                continue
            cleaned = _sanitize_svg(_read_member(tf, name), force_fill_current=True)
            if cleaned:
                target[key] = cleaned
                terms.setdefault(key, [])
                if category not in terms[key]:
                    terms[key].append(category)
        packs = [
            ("remix-line", dict(package=meta["name"], version=meta["version"], license=meta.get("license", "Apache-2.0"),
                                native_style="outline", viewBox="0 0 24 24", notice=notice, files=line_files)),
            ("remix-fill", dict(package=meta["name"], version=meta["version"], license=meta.get("license", "Apache-2.0"),
                                native_style="filled", viewBox="0 0 24 24", notice=notice, files=fill_files)),
        ]
    return packs, terms


def _extract_iconpark(tgz: Path) -> tuple[dict, dict, dict]:
    """Render all ByteDance IconPark icons offline via Node.js and harvest official Chinese titles & tags."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        with tarfile.open(tgz) as tf:
            tf.extractall(tmp_path, filter="data")
        pkg_dir = tmp_path / "package"
        meta = json.loads((pkg_dir / "package.json").read_text("utf8"))
        notice = ""
        for cand in ("LICENSE", "LICENSE.md", "License"):
            p = pkg_dir / cand
            if p.is_file():
                notice = p.read_text("utf8").strip()
                break
        if not notice:
            notice = "Apache License 2.0 - ByteDance IconPark (@icon-park/svg)"
        icons_json = json.loads((pkg_dir / "icons.json").read_text("utf8"))

        # Render all IconPark SVGs in a single fast Node.js invocation
        script = r"""
const fs = require('fs');
const path = require('path');
const pkg = process.argv[1];
const outPath = process.argv[2];
const iconsDir = path.join(pkg, 'lib', 'icons');
const files = fs.readdirSync(iconsDir).filter(f => f.endsWith('.js') && f !== 'index.js');
const result = {};
for (const file of files) {
  try {
    const full = path.join(iconsDir, file);
    const src = fs.readFileSync(full, 'utf8');
    const m = src.match(/IconWrapper\)\(['"]([a-z0-9-]+)['"]/);
    const mod = require(full);
    const fn = mod.default || mod;
    if (typeof fn === 'function') {
      const name = m ? m[1] : file.replace(/\.js$/, '').replace(/([a-z0-9])([A-Z])/g, '$1-$2').toLowerCase();
      const svg = fn({ theme: 'outline', size: 48, strokeWidth: 4, strokeLinecap: 'round', strokeLinejoin: 'round', fill: 'currentColor' });
      if (typeof svg === 'string' && svg.includes('<svg')) {
        result[name] = svg;
      }
    }
  } catch (e) {}
}
fs.writeFileSync(outPath, JSON.stringify(result));
"""
        raw_out = tmp_path / "rendered.json"
        res = subprocess.run(["node", "-e", script, str(pkg_dir), str(raw_out)], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"IconPark node render failed: {res.stderr}")
        rendered = json.loads(raw_out.read_text("utf8"))

        # Map icons.json official Chinese labels & tags by canonical kebab name
        zh_labels: dict[str, str] = {}
        zh_terms: dict[str, list[str]] = {}
        for row in icons_json:
            key = str(row.get("name", "")).lower().strip()
            if not _VALID_KEY.fullmatch(key):
                continue
            title = str(row.get("title", "")).strip()
            if title:
                zh_labels[key] = title
            t = []
            if title:
                t.append(title)
            if row.get("categoryCN"):
                t.append(str(row["categoryCN"]).strip())
            if row.get("category"):
                t.append(str(row["category"]).strip())
            for tag in row.get("tag") or []:
                ts = str(tag).strip()
                if ts and ts not in t:
                    t.append(ts)
            if t:
                zh_terms[key] = t

        files = {}
        for key, raw_svg in sorted(rendered.items()):
            # Prefer exact name from icons.json when camelCase conversion differs slightly
            if not _VALID_KEY.fullmatch(key):
                continue
            cleaned = _sanitize_svg(raw_svg, replace_iconpark_color=True)
            if cleaned:
                files[key] = cleaned

        pack = dict(
            package=meta["name"], version=meta["version"], license=meta.get("license", "Apache-2.0"),
            native_style="outline", viewBox="0 0 48 48", notice=notice, files=files,
        )
        return pack, zh_labels, zh_terms


def main():
    parser = argparse.ArgumentParser(description="Build 5-library offline gzipped IconCraft super packs or add any Iconify JSON set.")
    parser.add_argument("--archives-dir", type=Path, help="Directory holding lucide/phosphor/tabler/remix/iconpark .tgz files")
    parser.add_argument("--add-iconify", metavar="PREFIX", help="Fetch and add an @iconify-json/<PREFIX> pack (e.g. mdi, heroicons, carbon)")
    parser.add_argument("--iconify-file", type=Path, help="Offline: import a local Iconify icons.json file into data/packs/")
    parser.add_argument("--pack-id", help="Optional custom pack ID override when using --iconify-file")
    parser.add_argument("--version", default="latest", help="Upstream version for --add-iconify or label for --iconify-file")
    parser.add_argument("--native-style", choices=("outline", "filled", "duotone", "thin"), default="outline")
    parser.add_argument("--preserve-colors", action="store_true", help="Keep original SVG colors instead of flattening to currentColor")
    args = parser.parse_args()

    if args.iconify_file or args.add_iconify:
        from iconcraft.ingest.iconify import fetch_and_import_iconify, import_iconify_json

        if args.iconify_file:
            res = import_iconify_json(
                args.iconify_file,
                pack_id=args.pack_id,
                version=args.version if args.version != "latest" else "1.0.0",
                data_dir=ROOT / "data",
                native_style=args.native_style,
                preserve_colors=args.preserve_colors,
            )
        else:
            res = fetch_and_import_iconify(
                args.add_iconify,
                version=args.version,
                data_dir=ROOT / "data",
                native_style=args.native_style,
                preserve_colors=args.preserve_colors,
            )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    if not args.archives_dir:
        parser.error("Provide --archives-dir, --add-iconify, or --iconify-file")

    data = ROOT / "data"
    packs_dir = data / "packs"
    packs_dir.mkdir(parents=True, exist_ok=True)
    # Remove old tiny uncompressed packs replaced by full .json.gz packs
    for old in packs_dir.glob("*.json"):
        old.unlink()
    for old in packs_dir.glob("*.json.gz"):
        old.unlink()

    concepts_core = json.loads((data / "concepts_core.json").read_text("utf8"))
    all_terms: dict[str, list[str]] = {}
    all_zh_labels: dict[str, str] = dict(concepts_core)

    def merge_terms(src: dict[str, list[str]]):
        for k, vals in src.items():
            cur = all_terms.setdefault(k, [])
            for v in vals:
                v_clean = str(v).strip()
                if v_clean and v_clean not in cur:
                    cur.append(v_clean)

    # 1. Lucide
    luc_pack, luc_terms = _extract_lucide(args.archives_dir / "lucide.tgz")
    merge_terms(luc_terms)

    # 2. Phosphor (4 weights)
    ph_packs = _extract_phosphor(args.archives_dir / "phosphor.tgz")

    # 3. Tabler (outline + filled)
    tab_packs, tab_terms = _extract_tabler(args.archives_dir / "tabler.tgz")
    merge_terms(tab_terms)

    # 4. Remix Icon (line + fill)
    rmx_packs, rmx_terms = _extract_remix(args.archives_dir / "remix.tgz")
    merge_terms(rmx_terms)

    # 5. ByteDance IconPark (with official Chinese titles & tags)
    ip_pack, ip_labels, ip_terms = _extract_iconpark(args.archives_dir / "iconpark.tgz")
    for k, v in ip_labels.items():
        all_zh_labels.setdefault(k, v)
    merge_terms(ip_terms)

    built_packs = [
        ("lucide", luc_pack),
        *ph_packs,
        *tab_packs,
        *rmx_packs,
        ("iconpark", ip_pack),
    ]

    index_packs = {}
    index_keys: dict[str, list[str]] = {}
    total_icons = 0
    total_bytes = 0
    for pack_id, pack in built_packs:
        count, nbytes = _write_pack_gz(packs_dir / f"{pack_id}.json.gz", pack)
        total_icons += count
        total_bytes += nbytes
        index_packs[pack_id] = {
            "package": pack["package"],
            "version": pack["version"],
            "license": pack["license"],
            "native_style": pack["native_style"],
            "viewBox": pack["viewBox"],
            "count": count,
        }
        index_keys[pack_id] = sorted(pack["files"].keys())
        print(f"Built {pack_id:18s} icons={count:5d}  gzip={nbytes/1024:6.1f} KB  ({pack['package']}@{pack['version']} {pack['license']})")

    # Save compact pre-built bilingual search index (gz) so Catalog() loads in < 100ms
    used_keys = {k for keys in index_keys.values() for k in keys}
    search_index = {
        "packs": index_packs,
        "keys": index_keys,
        "labels": {k: all_zh_labels[k] for k in sorted(used_keys) if k in all_zh_labels},
        "terms": {k: all_terms[k][:12] for k in sorted(used_keys) if k in all_terms},
    }
    idx_raw = json.dumps(search_index, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf8")
    idx_gz = gzip.compress(idx_raw, compresslevel=9, mtime=0)
    (data / "search_index.json.gz").write_bytes(idx_gz)
    print(f"\nTOTAL new pack icons: {total_icons:,} | packs gzip: {total_bytes/1e6:.2f} MB | search_index.json.gz: {len(idx_gz)/1024:.1f} KB")

    # Update lock.json with SHA-256 hashes of all existing core + gz pack files
    core_files = [
        "concepts_core.json", "metaphors.json", "search_index.json.gz",
    ]
    paths = sorted(packs_dir.glob("*.json.gz")) + [data / n for n in core_files if (data / n).is_file()]
    lock = {p.relative_to(data).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    (data / "lock.json").write_text(json.dumps(lock, sort_keys=True, indent=2) + "\n", encoding="utf8", newline="\n")
    print(f"Updated data/lock.json with {len(lock)} SHA-256 locked entries.")


if __name__ == "__main__":
    main()
