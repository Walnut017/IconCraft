"""Unified asset ingestion pipeline for icons, shapes, fonts, and media (~/.iconcraft or repo)."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any, Sequence

from ..catalog import Problem, namespace_svg_ids
from ..paths import (
    ensure_user_layout,
    user_custom_dir,
    user_fonts_dir,
    user_icons_dir,
    user_media_dir,
    user_shapes_dir,
)
from .sanitizer import sanitize_svg_for_vault

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DESIGN_SYSTEM = _REPO_ROOT / "design_system"
_VALID_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")
_SAFE_FONT_EXTS = {".woff2": "woff2", ".ttf": "truetype", ".otf": "opentype"}
_SAFE_MEDIA_EXTS = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}
_WEIGHT_HINTS: list[tuple[str, int]] = [
    ("thin", 100),
    ("hairline", 100),
    ("extralight", 200),
    ("ultralight", 200),
    ("light", 300),
    ("regular", 400),
    ("normal", 400),
    ("medium", 500),
    ("semibold", 600),
    ("demibold", 600),
    ("extrabold", 800),
    ("ultrabold", 800),
    ("bold", 700),
    ("black", 900),
    ("heavy", 900),
]


def _slug(raw: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9-]+", "-", raw.strip().lower()).strip("-")
    if not s:
        raise Problem("INVALID_ID", f"Cannot derive valid slug from {raw!r}")
    return s[:62]


def _read_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.is_file():
        return dict(default)
    try:
        return json.loads(path.read_text("utf8"))
    except Exception:
        return dict(default)


def _write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf8", newline="\n")
    tmp.replace(path)


def _sha256_bytes(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def _refresh_repo_lock() -> None:
    script = _REPO_ROOT / "tools" / "build_design_system.py"
    if script.is_file():
        subprocess.run([sys.executable, str(script), "--refresh-lock"], cwd=_REPO_ROOT, check=True, capture_output=True)


def infer_font_weight(filename_stem: str) -> tuple[int | str, bool]:
    """Infer CSS font-weight (or variable range) from a font filename."""
    low = filename_stem.lower()
    if "variable" in low or "vf" in re.split(r"[-_]", low):
        return "100 900", True
    m_num = re.search(r"(?:^|[-_])([1-9]00)(?:$|[-_])", low)
    if m_num:
        return int(m_num.group(1)), False
    for hint, w in _WEIGHT_HINTS:
        if hint in low:
            return w, False
    return 400, False


def _validate_media_magic(raw: bytes, ext: str) -> None:
    if ext == ".png" and not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise Problem("INVALID_MEDIA", "Invalid PNG signature")
    if ext in (".jpg", ".jpeg") and not raw.startswith(b"\xff\xd8\xff"):
        raise Problem("INVALID_MEDIA", "Invalid JPEG signature")
    if ext == ".webp" and not (len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"):
        raise Problem("INVALID_MEDIA", "Invalid WebP signature")


def ingest_icon(
    source: Path | str,
    name: str | None = None,
    *,
    label: str = "",
    terms: Sequence[str] = (),
    preserve_colors: bool = False,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Sanitize and register a local SVG icon under ~/.iconcraft/icons/ (exposed as user/<name>)."""
    src = Path(source)
    if not src.is_file():
        raise FileNotFoundError(f"Icon source not found: {src}")
    icon_name = _slug(name or src.stem)
    if not _VALID_ID_RE.fullmatch(icon_name):
        raise Problem("INVALID_ID", icon_name)

    ensure_user_layout()
    icons_dir = user_icons_dir()
    dest = icons_dir / f"{icon_name}.svg"
    if dest.exists() and not overwrite:
        raise Problem("ALREADY_EXISTS", f"Icon user/{icon_name} already exists (pass overwrite=True to replace)")

    cleaned, meta = sanitize_svg_for_vault(
        src.read_text("utf8"),
        mode="icon",
        preserve_colors=preserve_colors,
        provenance_attr=("data-ic-asset", f"user/{icon_name}"),
    )
    namespaced = namespace_svg_ids(cleaned, f"usr-{icon_name}")
    dest.write_text(namespaced, encoding="utf8", newline="\n")

    reg_path = icons_dir / "registry.json"
    reg = _read_json(reg_path, {"schema_version": 1, "icons": {}})
    sha = _sha256_bytes(namespaced.encode("utf8"))
    rec = {
        "id": f"user/{icon_name}",
        "name": icon_name,
        "file": dest.name,
        "label": label or icon_name,
        "terms": list(dict.fromkeys([icon_name, *(t.strip() for t in terms if t.strip())])),
        "viewBox": meta["viewBox"],
        "bytes": len(namespaced.encode("utf8")),
        "sha256": sha,
        "license": "USER_REVIEW",
    }
    reg.setdefault("icons", {})[icon_name] = rec
    _write_json_atomic(reg_path, reg)
    return rec


def ingest_shape(
    source: Path | str,
    name: str | None = None,
    *,
    category: str = "custom",
    title: str = "",
    tags: Sequence[str] = (),
    scope: str = "user",
    overwrite: bool = False,
) -> dict[str, Any]:
    """Sanitize and register an external decorative SVG shape into ~/.iconcraft/shapes/ or design_system/shapes/."""
    src = Path(source)
    if not src.is_file():
        raise FileNotFoundError(f"Shape source not found: {src}")
    shape_slug = _slug(name or src.stem)
    cat_slug = _slug(category or "custom")
    if scope not in ("user", "repo"):
        raise ValueError("scope must be 'user' or 'repo'")

    if scope == "user":
        ensure_user_layout()
        shapes_dir = user_shapes_dir()
        full_id = f"user/{shape_slug}"
        fname = f"{shape_slug}.svg"
    else:
        shapes_dir = _DESIGN_SYSTEM / "shapes"
        shapes_dir.mkdir(parents=True, exist_ok=True)
        full_id = f"{cat_slug}/{shape_slug}"
        fname = f"{cat_slug}-{shape_slug}.svg"

    dest = shapes_dir / fname
    if dest.exists() and not overwrite:
        raise Problem("ALREADY_EXISTS", f"Shape {full_id} already exists (pass overwrite=True to replace)")

    cleaned, meta = sanitize_svg_for_vault(
        src.read_text("utf8"),
        mode="shape",
        preserve_colors=True,
        provenance_attr=("data-ic-shape", full_id),
        max_bytes=950_000,
    )
    dest.write_text(cleaned, encoding="utf8", newline="\n")

    reg_path = shapes_dir / "registry.json"
    reg = _read_json(reg_path, {"schema_version": 1, "count": 0, "categories": [], "shapes": {}})
    rel_file = f"shapes/{fname}" if scope == "repo" else fname
    rec = {
        "id": full_id,
        "category": cat_slug,
        "title": title or shape_slug,
        "tags": list(dict.fromkeys([shape_slug, cat_slug, *(t.strip() for t in tags if t.strip())])),
        "file": rel_file,
        "viewBox": meta["viewBox"],
        "default_primary": meta["default_primary"],
        "default_secondary": meta["default_secondary"],
        "bytes": len(cleaned.encode("utf8")),
        "sha256": _sha256_bytes(cleaned.encode("utf8")),
        "scope": scope,
    }
    reg.setdefault("shapes", {})[full_id] = rec
    reg["count"] = len(reg["shapes"])
    reg["categories"] = sorted({v.get("category", "custom") for v in reg["shapes"].values()})
    _write_json_atomic(reg_path, reg)
    if scope == "repo":
        _refresh_repo_lock()
    return rec


def ingest_font(
    source: Path | str,
    font_id: str | None = None,
    *,
    display_name_zh: str = "",
    category: str = "sans-modern",
    weight: int | str | None = None,
    style: str = "normal",
    variable: bool | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Copy a local .woff2/.ttf/.otf font file into ~/.iconcraft/fonts/<id>/ with auto-weight font.css."""
    src = Path(source)
    if not src.is_file():
        raise FileNotFoundError(f"Font source not found: {src}")
    ext = src.suffix.lower()
    if ext not in _SAFE_FONT_EXTS:
        raise Problem("INVALID_FONT", f"Unsupported font extension '{ext}'. Use .woff2, .ttf, or .otf")
    if src.stat().st_size > 50_000_000:
        raise Problem("INVALID_FONT", "Font file exceeds 50 MB safety cap")

    inferred_w, inferred_var = infer_font_weight(src.stem)
    eff_weight = weight if weight is not None else inferred_w
    eff_var = inferred_var if variable is None else bool(variable)
    base_name = re.sub(r"[-_](thin|light|regular|normal|medium|semibold|bold|extrabold|black|heavy|variable|vf|\d{3})$", "", src.stem, flags=re.I)
    fid = _slug(font_id or base_name or src.stem)

    ensure_user_layout()
    froot = user_fonts_dir()
    fdir = froot / fid
    fdir.mkdir(parents=True, exist_ok=True)
    dest = fdir / f"{_slug(src.stem)}{ext}"
    if dest.exists() and not overwrite:
        raise Problem("ALREADY_EXISTS", f"Font file already exists: {dest}")
    shutil.copy2(src, dest)

    fmt = _SAFE_FONT_EXTS[ext]
    if ext == ".woff2" and eff_var:
        fmt = "woff2-variations"
    css_family = f"IC-user-{fid}"
    block = (
        "@font-face {\n"
        f"  font-family: '{css_family}';\n"
        f"  font-style: {style};\n"
        f"  font-weight: {eff_weight};\n"
        "  font-display: block;\n"
        f"  src: url('./{dest.name}') format('{fmt}');\n"
        "}\n"
    )
    css_path = fdir / "font.css"
    prev_css = css_path.read_text("utf8") if css_path.is_file() else ""
    if f"url('./{dest.name}')" not in prev_css:
        css_path.write_text((prev_css.rstrip() + "\n\n" + block).lstrip(), encoding="utf8", newline="\n")

    reg_path = froot / "registry.json"
    reg = _read_json(reg_path, {"schema_version": 1, "fonts": {}})
    existing = reg.setdefault("fonts", {}).get(f"user/{fid}", {})
    weights = list(existing.get("weights", []))
    if isinstance(eff_weight, int) and eff_weight not in weights:
        weights.append(eff_weight)
        weights.sort()
    elif isinstance(eff_weight, str) and not weights:
        weights = [100, 300, 400, 500, 600, 700, 800, 900]
    rec = {
        "id": f"user/{fid}",
        "css_family": css_family,
        "display_name_zh": display_name_zh or fid,
        "category": category,
        "weights": weights or [400],
        "variable": bool(existing.get("variable") or eff_var),
        "weight_range": str(eff_weight) if eff_var else existing.get("weight_range"),
        "css_path": str(css_path.resolve()),
        "files": sorted(p.name for p in fdir.iterdir() if p.suffix.lower() in _SAFE_FONT_EXTS),
        "bytes": sum(p.stat().st_size for p in fdir.iterdir() if p.suffix.lower() in _SAFE_FONT_EXTS),
        "license": "USER_REVIEW",
    }
    reg["fonts"][f"user/{fid}"] = rec
    _write_json_atomic(reg_path, reg)
    return rec


def ingest_media(
    source: Path | str,
    media_id: str | None = None,
    *,
    category: str = "photo",
    title: str = "",
    tags: Sequence[str] = (),
    license_name: str = "USER_REVIEW",
    credit: str = "",
    scope: str = "user",
    overwrite: bool = False,
) -> dict[str, Any]:
    """Validate and ingest a local PNG/JPEG/WebP/SVG texture or photo into media vault."""
    src = Path(source)
    if not src.is_file():
        raise FileNotFoundError(f"Media source not found: {src}")
    ext = src.suffix.lower()
    if ext not in _SAFE_MEDIA_EXTS:
        raise Problem("INVALID_MEDIA", f"Unsupported media format '{ext}'. Use PNG/JPG/WebP/SVG")
    raw = src.read_bytes()
    if len(raw) > 25_000_000:
        raise Problem("INVALID_MEDIA", "Media file exceeds 25 MB safety limit")
    if scope not in ("user", "repo"):
        raise ValueError("scope must be 'user' or 'repo'")

    cat_slug = _slug(category or "photo")
    name_slug = _slug(media_id or src.stem)
    if scope == "user":
        ensure_user_layout()
        mdir = user_media_dir()
        full_id = f"user/{name_slug}"
        fname = f"{name_slug}{ext}"
    else:
        mdir = _DESIGN_SYSTEM / "media"
        mdir.mkdir(parents=True, exist_ok=True)
        full_id = f"{cat_slug}/{name_slug}"
        fname = f"{cat_slug}-{name_slug}{ext}"

    dest = mdir / fname
    if dest.exists() and not overwrite:
        raise Problem("ALREADY_EXISTS", f"Media {full_id} already exists (pass overwrite=True to replace)")

    if ext == ".svg":
        cleaned, _ = sanitize_svg_for_vault(
            raw.decode("utf8"),
            mode="shape",
            preserve_colors=True,
            max_bytes=950_000,
        )
        out_bytes = cleaned.encode("utf8")
    else:
        _validate_media_magic(raw, ext)
        out_bytes = raw

    dest.write_bytes(out_bytes)
    reg_path = mdir / "registry.json"
    reg = _read_json(reg_path, {"schema_version": 1, "count": 0, "categories": [], "media": {}})
    rel_file = f"media/{fname}" if scope == "repo" else fname
    rec = {
        "id": full_id,
        "category": cat_slug,
        "title": title or name_slug,
        "mime": _SAFE_MEDIA_EXTS[ext],
        "file": rel_file,
        "bytes": len(out_bytes),
        "sha256": _sha256_bytes(out_bytes),
        "tags": list(dict.fromkeys([name_slug, cat_slug, *(t.strip() for t in tags if t.strip())])),
        "license": license_name,
        "credit": credit,
        "scope": scope,
    }
    reg.setdefault("media", {})[full_id] = rec
    reg["count"] = len(reg["media"])
    reg["categories"] = sorted({v.get("category", "photo") for v in reg["media"].values()})
    _write_json_atomic(reg_path, reg)
    if scope == "repo":
        _refresh_repo_lock()
    return rec


def ingest_directory(
    directory: Path | str,
    kind: str,
    *,
    category: str = "custom",
    scope: str = "user",
    overwrite: bool = False,
) -> dict[str, Any]:
    """Fault-tolerant batch ingestion: one bad file is isolated and logged without halting the batch."""
    src_dir = Path(directory)
    if not src_dir.is_dir():
        raise NotADirectoryError(f"Not a directory: {src_dir}")

    ext_filter = {
        "icon": {".svg"},
        "shape": {".svg"},
        "font": set(_SAFE_FONT_EXTS),
        "media": set(_SAFE_MEDIA_EXTS),
    }.get(kind)
    if ext_filter is None:
        raise ValueError(f"Unknown ingest kind: {kind!r}")

    imported: list[dict[str, Any]] = []
    failed: list[dict[str, str]] = []
    for path in sorted(src_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in ext_filter:
            continue
        try:
            if kind == "icon":
                rec = ingest_icon(path, overwrite=overwrite)
            elif kind == "shape":
                rec = ingest_shape(path, category=category, scope=scope, overwrite=overwrite)
            elif kind == "font":
                rec = ingest_font(path, category=category, overwrite=overwrite)
            else:
                rec = ingest_media(path, category=category, scope=scope, overwrite=overwrite)
            imported.append({"file": str(path), "id": rec["id"]})
        except Exception as exc:
            failed.append({"file": str(path), "error": str(exc)})
    return {
        "kind": kind,
        "scope": scope,
        "imported_count": len(imported),
        "failed_count": len(failed),
        "imported": imported,
        "failed": failed,
    }


def list_user_assets(kind: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if kind in (None, "all", "icon", "icons"):
        reg = _read_json(user_icons_dir() / "registry.json", {"icons": {}})
        items = list(reg.get("icons", {}).values())
        legacy = user_custom_dir()
        if legacy.is_dir():
            known = {x["name"] for x in items}
            for p in sorted(legacy.glob("*.svg")):
                if p.stem not in known:
                    items.append({"id": f"custom/{p.stem}", "name": p.stem, "file": p.name, "label": p.stem, "legacy": True})
        out["icons"] = items
    if kind in (None, "all", "shape", "shapes"):
        reg = _read_json(user_shapes_dir() / "registry.json", {"shapes": {}})
        out["shapes"] = list(reg.get("shapes", {}).values())
    if kind in (None, "all", "font", "fonts"):
        reg = _read_json(user_fonts_dir() / "registry.json", {"fonts": {}})
        items = list(reg.get("fonts", {}).values())
        out["fonts"] = items
    if kind in (None, "all", "media"):
        reg = _read_json(user_media_dir() / "registry.json", {"media": {}})
        out["media"] = list(reg.get("media", {}).values())
    return out


def remove_user_asset(kind: str, asset_id: str) -> dict[str, Any]:
    """Remove a user-ingested icon/shape/font/media asset cleanly."""
    key = asset_id.split("/", 1)[-1]
    norm = kind.lower().rstrip("s")
    if norm == "icon":
        reg_p = user_icons_dir() / "registry.json"
        reg = _read_json(reg_p, {"icons": {}})
        rec = reg.get("icons", {}).pop(key, None)
        p = user_icons_dir() / f"{key}.svg"
        if p.is_file():
            p.unlink()
        legacy_p = user_custom_dir() / f"{key}.svg"
        if not rec and legacy_p.is_file():
            legacy_p.unlink()
            return {"removed": f"custom/{key}"}
        if not rec and not p.exists():
            raise KeyError(f"User icon not found: {asset_id}")
        _write_json_atomic(reg_p, reg)
        return {"removed": f"user/{key}"}
    if norm == "shape":
        reg_p = user_shapes_dir() / "registry.json"
        reg = _read_json(reg_p, {"shapes": {}})
        full = f"user/{key}"
        rec = reg.get("shapes", {}).pop(full, None)
        if not rec:
            raise KeyError(f"User shape not found: {asset_id}")
        fp = user_shapes_dir() / rec["file"]
        if fp.is_file():
            fp.unlink()
        reg["count"] = len(reg["shapes"])
        _write_json_atomic(reg_p, reg)
        return {"removed": full}
    if norm == "font":
        reg_p = user_fonts_dir() / "registry.json"
        reg = _read_json(reg_p, {"fonts": {}})
        full = f"user/{key}"
        rec = reg.get("fonts", {}).pop(full, None)
        fdir = user_fonts_dir() / key
        if fdir.is_dir():
            shutil.rmtree(fdir)
        if not rec and not fdir.exists():
            raise KeyError(f"User font not found: {asset_id}")
        _write_json_atomic(reg_p, reg)
        return {"removed": full}
    if norm == "media":
        reg_p = user_media_dir() / "registry.json"
        reg = _read_json(reg_p, {"media": {}})
        full = f"user/{key}"
        rec = reg.get("media", {}).pop(full, None)
        if not rec:
            raise KeyError(f"User media not found: {asset_id}")
        fp = user_media_dir() / rec["file"]
        if fp.is_file():
            fp.unlink()
        reg["count"] = len(reg["media"])
        _write_json_atomic(reg_p, reg)
        return {"removed": full}
    raise ValueError(f"Unknown asset kind: {kind}")


__all__ = [
    "infer_font_weight",
    "ingest_directory",
    "ingest_font",
    "ingest_icon",
    "ingest_media",
    "ingest_shape",
    "list_user_assets",
    "remove_user_asset",
]
