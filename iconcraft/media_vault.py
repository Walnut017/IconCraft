"""SHA-256 verified local Media & Texture Vault loader with ICONCRAFT_HOME user merge."""
from __future__ import annotations

import base64
from hashlib import sha256
import html
import json
from pathlib import Path
from typing import Any

from .catalog import namespace_svg_ids, validate_svg_v2
from .paths import user_media_dir

_REPO_ROOT = Path(__file__).resolve().parents[1]
_DESIGN_SYSTEM = _REPO_ROOT / "design_system"
_MEDIA_DIR = _DESIGN_SYSTEM / "media"
_MANIFEST_LOCK = _DESIGN_SYSTEM / "manifest.lock.json"


def _sha256_bytes(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def load_media_registry(media_dir: Path | None = None, *, include_user: bool = True) -> dict[str, Any]:
    """Return merged repository + user media vault registry."""
    mdir = media_dir or _MEDIA_DIR
    reg_path = mdir / "registry.json"
    if reg_path.is_file():
        reg = json.loads(reg_path.read_text("utf8"))
    else:
        reg = {"schema_version": 1, "count": 0, "categories": [], "media": {}}
    media = dict(reg.get("media", {}))

    if include_user and media_dir is None:
        udir = user_media_dir()
        ureg_path = udir / "registry.json"
        if ureg_path.is_file():
            try:
                ureg = json.loads(ureg_path.read_text("utf8"))
                for mid, meta in ureg.get("media", {}).items():
                    key = mid if mid.startswith("user/") else f"user/{mid}"
                    entry = dict(meta)
                    entry["id"] = key
                    entry["scope"] = "user"
                    entry["_base_dir"] = str(udir.resolve())
                    media[key] = entry
            except Exception:
                pass

    return {
        "schema_version": reg.get("schema_version", 1),
        "count": len(media),
        "categories": sorted({v.get("category", "photo") for v in media.values()}),
        "media": media,
    }


def load_media(
    media_id: str,
    *,
    verify: bool = True,
    include_user: bool = True,
    namespace: str | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Load raw media bytes + metadata with SHA-256 verification."""
    reg = load_media_registry(include_user=include_user)
    items = reg["media"]
    if media_id not in items:
        raise KeyError(f"Unknown media asset {media_id!r}. Available: {sorted(items)}")
    meta = dict(items[media_id])
    rel_file = meta["file"]
    is_user = meta.get("scope") == "user" or media_id.startswith("user/")

    if is_user:
        base_dir = Path(meta.pop("_base_dir", None) or user_media_dir())
        path = base_dir / rel_file
        if not path.is_file() or not path.resolve().is_relative_to(base_dir.resolve()):
            raise FileNotFoundError(f"User media missing on disk: {path}")
        raw = path.read_bytes()
        expected = meta.get("sha256")
        if verify and expected and _sha256_bytes(raw) != expected:
            raise ValueError(f"Integrity check failed for user media {media_id}")
    else:
        path = _DESIGN_SYSTEM / rel_file
        if not path.is_file() or not path.resolve().is_relative_to(_DESIGN_SYSTEM.resolve()):
            raise FileNotFoundError(f"Media asset missing on disk: {path}")
        raw = path.read_bytes()
        if verify and _MANIFEST_LOCK.is_file():
            lock = json.loads(_MANIFEST_LOCK.read_text("utf8"))
            expected = lock.get("files", {}).get(rel_file, {}).get("sha256") or meta.get("sha256")
            if expected and _sha256_bytes(raw) != expected:
                raise ValueError(f"Integrity check failed for {rel_file}")

    if meta.get("mime") == "image/svg+xml":
        svg = raw.decode("utf8")
        ns = namespace or f"ic_m_{media_id.replace('-', '_').replace('/', '_')}"
        svg = namespace_svg_ids(svg, ns)
        validate_svg_v2(svg, allow_defs=True)
        raw = svg.encode("utf8")

    return raw, meta


def media_data_uri(media_id: str, *, verify: bool = True, include_user: bool = True) -> str:
    """Return a self-contained RFC 2397 data URI for offline embedding."""
    raw, meta = load_media(media_id, verify=verify, include_user=include_user)
    mime = meta.get("mime", "application/octet-stream")
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def media_img_tag(
    media_id: str,
    *,
    alt: str = "",
    cls: str = "",
    style: str = "",
    verify: bool = True,
    include_user: bool = True,
) -> str:
    """Return an offline self-contained <img> tag backed by a verified data URI."""
    uri = media_data_uri(media_id, verify=verify, include_user=include_user)
    attrs = [f'src="{uri}"', f'alt="{html.escape(alt, quote=True)}"', f'data-ic-media="{html.escape(media_id, quote=True)}"']
    if cls:
        attrs.append(f'class="{html.escape(cls, quote=True)}"')
    if style:
        attrs.append(f'style="{html.escape(style, quote=True)}"')
    return "<img " + " ".join(attrs) + "/>"


__all__ = [
    "load_media",
    "load_media_registry",
    "media_data_uri",
    "media_img_tag",
]
