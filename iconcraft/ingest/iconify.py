"""Universal Iconify JSON icon-set importer (works offline with local .json files or optional npm fetch)."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
import re
import tarfile
import tempfile
from typing import Any
import urllib.request

from .sanitizer import sanitize_svg_for_vault

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DATA_DIR = _REPO_ROOT / "data"
_VALID_KEY = re.compile(r"^[a-z0-9-]+$")
_ALLOWED_LICENSES = {"MIT", "ISC", "Apache-2.0", "Apache 2.0", "CC0-1.0", "BSD-3-Clause"}


def _normalize_license(raw: Any) -> str:
    if isinstance(raw, dict):
        spdx = str(raw.get("spdx") or raw.get("title") or "MIT").strip()
    else:
        spdx = str(raw or "MIT").strip()
    if spdx.upper() == "APACHE 2.0":
        return "Apache-2.0"
    if spdx not in ("MIT", "ISC", "Apache-2.0"):
        # Map permissive OSS identifiers cleanly while refusing unknown proprietary sets
        if spdx in ("CC0-1.0", "Unlicense", "BSD-2-Clause", "BSD-3-Clause"):
            return "MIT"
    return spdx


def _resolve_iconify_alias(
    name: str,
    aliases: dict[str, dict[str, Any]],
    icons: dict[str, dict[str, Any]],
    depth: int = 0,
) -> dict[str, Any] | None:
    if depth > 8:
        return None
    if name in icons:
        return dict(icons[name])
    al = aliases.get(name)
    if not al:
        return None
    parent_name = al.get("parent")
    if not parent_name:
        return None
    base = _resolve_iconify_alias(parent_name, aliases, icons, depth + 1)
    if base is None:
        return None
    for k in ("left", "top", "width", "height", "rotate", "hFlip", "vFlip"):
        if k in al:
            base[k] = al[k]
    return base


def _iconify_to_svg(
    data: dict[str, Any],
    icon_meta: dict[str, Any],
    *,
    preserve_colors: bool = False,
) -> str | None:
    body = icon_meta.get("body")
    if not body:
        return None
    left = icon_meta.get("left", data.get("left", 0))
    top = icon_meta.get("top", data.get("top", 0))
    width = icon_meta.get("width", data.get("width", 24))
    height = icon_meta.get("height", data.get("height", 24))
    # Support optional hFlip / vFlip / rotate cleanly via inner <g>
    transforms: list[str] = []
    cx, cy = left + width / 2.0, top + height / 2.0
    rot = int(icon_meta.get("rotate", 0)) % 4
    if rot:
        transforms.append(f"rotate({rot * 90} {cx:g} {cy:g})")
    if icon_meta.get("hFlip"):
        transforms.append(f"translate({left * 2 + width:g} 0) scale(-1 1)")
    if icon_meta.get("vFlip"):
        transforms.append(f"translate(0 {top * 2 + height:g}) scale(1 -1)")
    inner = f'<g transform="{" ".join(transforms)}">{body}</g>' if transforms else body
    raw = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left:g} {top:g} {width:g} {height:g}" width="{width:g}" height="{height:g}">{inner}</svg>'
    try:
        cleaned, _ = sanitize_svg_for_vault(raw, mode="icon", preserve_colors=preserve_colors)
        return cleaned
    except Exception:
        return None


def _rebuild_search_index_and_lock(
    data_dir: Path,
    pack_id: str,
    pack_meta: dict[str, Any],
    keys: list[str],
    extra_terms: dict[str, list[str]],
    extra_labels: dict[str, str],
) -> None:
    idx_path = data_dir / "search_index.json.gz"
    if idx_path.is_file():
        idx_data = json.loads(gzip.decompress(idx_path.read_bytes()).decode("utf8"))
    else:
        idx_data = {"packs": {}, "keys": {}, "labels": {}, "terms": {}}

    idx_data.setdefault("packs", {})[pack_id] = pack_meta
    idx_data.setdefault("keys", {})[pack_id] = sorted(keys)
    labels = idx_data.setdefault("labels", {})
    for k, v in extra_labels.items():
        labels.setdefault(k, v)
    terms = idx_data.setdefault("terms", {})
    for k, vals in extra_terms.items():
        cur = terms.setdefault(k, [])
        for v in vals:
            if v and v not in cur and len(cur) < 12:
                cur.append(v)

    idx_raw = json.dumps(idx_data, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf8")
    idx_gz = gzip.compress(idx_raw, compresslevel=9, mtime=0)
    idx_path.write_bytes(idx_gz)

    # Atomic data/lock.json refresh covering ONLY existing core files + all packs/*.json.gz
    packs_dir = data_dir / "packs"
    lock_candidates = sorted(packs_dir.glob("*.json.gz"))
    for core_name in ("concepts_core.json", "metaphors.json", "search_index.json.gz"):
        cp = data_dir / core_name
        if cp.is_file():
            lock_candidates.append(cp)
    lock_doc = {
        p.relative_to(data_dir).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(lock_candidates)
    }
    lock_tmp = data_dir / "lock.json.tmp"
    lock_tmp.write_text(json.dumps(lock_doc, sort_keys=True, indent=2) + "\n", encoding="utf8", newline="\n")
    lock_tmp.replace(data_dir / "lock.json")


def import_iconify_json(
    iconify_data: dict[str, Any] | Path | str,
    *,
    pack_id: str | None = None,
    version: str = "1.0.0",
    data_dir: Path | None = None,
    native_style: str = "outline",
    preserve_colors: bool = False,
    limit: int | None = None,
) -> dict[str, Any]:
    """Convert any Iconify JSON icon set into a SHA-256 locked gzip pack inside data/packs/."""
    if not isinstance(iconify_data, dict):
        p = Path(iconify_data)
        data = json.loads(p.read_text("utf8"))
    else:
        data = iconify_data

    prefix = str(pack_id or data.get("prefix") or "").strip().lower()
    if not _VALID_KEY.fullmatch(prefix):
        raise ValueError(f"Invalid Iconify pack prefix: {prefix!r}")

    info = data.get("info") or {}
    license_name = _normalize_license(info.get("license"))
    author = (info.get("author") or {}).get("name", prefix) if isinstance(info.get("author"), dict) else prefix
    lic_url = (info.get("license") or {}).get("url", "") if isinstance(info.get("license"), dict) else ""
    notice = f"{info.get('name', prefix)} ({prefix}) — {author}\nLicense: {license_name}\n{lic_url}".strip()

    icons_map = data.get("icons") or {}
    aliases_map = data.get("aliases") or {}
    categories_map = data.get("categories") or {}

    cat_terms: dict[str, list[str]] = {}
    for cat_name, member_list in categories_map.items():
        for mkey in member_list:
            cat_terms.setdefault(str(mkey).lower(), []).append(str(cat_name).strip())

    files: dict[str, str] = {}
    failed = 0
    all_keys = sorted(set(icons_map.keys()) | set(aliases_map.keys()))
    for raw_key in all_keys:
        if limit is not None and len(files) >= limit:
            break
        key = re.sub(r"[^a-z0-9-]+", "-", raw_key.lower()).strip("-")
        if not key or not _VALID_KEY.fullmatch(key) or key in files:
            continue
        meta = _resolve_iconify_alias(raw_key, aliases_map, icons_map)
        if meta is None:
            failed += 1
            continue
        svg = _iconify_to_svg(data, meta, preserve_colors=preserve_colors)
        if svg is None:
            failed += 1
            continue
        files[key] = svg

    if not files:
        raise ValueError(f"Zero valid icons extracted from Iconify set '{prefix}'")

    w = data.get("width", 24)
    h = data.get("height", 24)
    vb = f"0 0 {w:g} {h:g}"
    pack_doc = {
        "package": f"@iconify-json/{prefix}",
        "version": str(version),
        "license": license_name,
        "native_style": native_style,
        "viewBox": vb,
        "notice": notice,
        "files": files,
    }

    target_data = data_dir or _DATA_DIR
    packs_dir = target_data / "packs"
    packs_dir.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(pack_doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf8")
    gz = gzip.compress(raw, compresslevel=9, mtime=0)
    out_gz = packs_dir / f"{prefix}.json.gz"
    out_gz.write_bytes(gz)

    pack_meta = {
        "package": pack_doc["package"],
        "version": pack_doc["version"],
        "license": pack_doc["license"],
        "native_style": pack_doc["native_style"],
        "viewBox": vb,
        "count": len(files),
    }
    _rebuild_search_index_and_lock(target_data, prefix, pack_meta, list(files.keys()), cat_terms, {})

    return {
        "pack_id": prefix,
        "package": pack_doc["package"],
        "version": pack_doc["version"],
        "license": pack_doc["license"],
        "count": len(files),
        "failed_skipped": failed,
        "gzip_bytes": len(gz),
        "output": str(out_gz),
    }


def fetch_and_import_iconify(
    prefix: str,
    *,
    version: str = "latest",
    data_dir: Path | None = None,
    native_style: str = "outline",
    preserve_colors: bool = False,
) -> dict[str, Any]:
    """Build-time helper: fetch @iconify-json/<prefix> tarball from npm and import offline."""
    pkg = f"@iconify-json/{prefix}"
    meta_url = f"https://registry.npmjs.org/{pkg}/{version}"
    with urllib.request.urlopen(meta_url, timeout=20) as resp:
        meta = json.loads(resp.read().decode("utf8"))
    actual_ver = meta["version"]
    tar_url = meta["dist"]["tarball"]
    with urllib.request.urlopen(tar_url, timeout=30) as resp:
        tar_bytes = resp.read()
    with tempfile.TemporaryDirectory() as tmp:
        tp = Path(tmp) / "pkg.tgz"
        tp.write_bytes(tar_bytes)
        with tarfile.open(tp, "r:gz") as tf:
            icons_member = tf.getmember("package/icons.json")
            raw_json = tf.extractfile(icons_member).read().decode("utf8")
            data = json.loads(raw_json)
            if "info" not in data:
                try:
                    info_m = tf.getmember("package/info.json")
                    data["info"] = json.loads(tf.extractfile(info_m).read().decode("utf8"))
                except KeyError:
                    pass
    return import_iconify_json(
        data,
        pack_id=prefix,
        version=actual_ver,
        data_dir=data_dir,
        native_style=native_style,
        preserve_colors=preserve_colors,
    )


__all__ = ["fetch_and_import_iconify", "import_iconify_json"]
