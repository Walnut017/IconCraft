"""Brand Kit & W3C DTCG 2025.10 resolver for IconCraft Stage 7 (pure stdlib, ICONCRAFT_HOME isolated)."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Any

from ..paths import user_brands_dir
from ..tokens.color import hex_to_srgb, srgb_to_hex
from ..tokens.serialize import json_tokens
from ..tokens.system import RECIPES, ThemeTokens, derive_theme

_HEX_RE = re.compile(r"^#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _slug_id(val: str, fallback: str = "brand") -> str:
    s = _SLUG_RE.sub("-", str(val or "").strip()).strip("-").lower()
    return s[:64] or fallback


def _normalize_hex(val: Any) -> str:
    """Normalize a hex string or W3C DTCG 2025.10 color object to uppercase #RRGGBB."""
    if isinstance(val, dict):
        if isinstance(val.get("hex"), str) and _HEX_RE.match(val["hex"].strip()):
            return srgb_to_hex(hex_to_srgb(val["hex"].strip()))
        comps = val.get("components")
        if isinstance(comps, (list, tuple)) and len(comps) >= 3:
            rgb = tuple(max(0.0, min(1.0, float(c))) for c in comps[:3])
            return srgb_to_hex(rgb)
        raise ValueError(f"Unsupported DTCG color object: {val!r}")
    raw = str(val or "").strip()
    if not _HEX_RE.match(raw):
        raise ValueError(f"Invalid brand hex color {val!r}. Expected '#RRGGBB' (e.g. '#006B54').")
    if not raw.startswith("#"):
        raw = "#" + raw
    return srgb_to_hex(hex_to_srgb(raw))


def _is_dtcg_payload(data: dict[str, Any]) -> bool:
    if "$schema" in data and "design-tokens" in str(data.get("$schema", "")):
        return True
    color = data.get("color")
    if isinstance(color, dict):
        bp = (color.get("brand") or {}).get("primary") if isinstance(color.get("brand"), dict) else None
        p = color.get("primary")
        if (isinstance(bp, dict) and "$value" in bp) or (isinstance(p, dict) and "$value" in p):
            return True
    return False


def _token_val(node: Any, default: Any = None) -> Any:
    if isinstance(node, dict) and "$value" in node:
        return node["$value"]
    return default if node is None else node


@dataclass
class BrandKit:
    brand_id: str
    name: str
    primary_hex: str
    mood: str = "apple-minimal"
    font_mode: str | None = None
    display_font: str | None = None
    heading_font: str | None = None
    body_font: str | None = None
    art_direction: str | None = None
    logo_ref: str | None = None
    seal_ref: str | None = None
    footer_text: str = ""
    extra_tokens: dict[str, Any] = field(default_factory=dict)
    source_path: str | None = None

    def __post_init__(self) -> None:
        self.brand_id = _slug_id(self.brand_id or self.name or "brand")
        self.name = str(self.name or self.brand_id)
        self.primary_hex = _normalize_hex(self.primary_hex)
        if self.mood not in RECIPES:
            raise ValueError(f"Unknown mood theme {self.mood!r}. Valid: {', '.join(RECIPES.keys())}")

    def to_dict(self, *, include_source: bool = False) -> dict[str, Any]:
        out: dict[str, Any] = {
            "brand_id": self.brand_id,
            "name": self.name,
            "primary_hex": self.primary_hex,
            "mood": self.mood,
            "font_mode": self.font_mode,
            "display_font": self.display_font,
            "heading_font": self.heading_font,
            "body_font": self.body_font,
            "art_direction": self.art_direction,
            "logo_ref": self.logo_ref,
            "seal_ref": self.seal_ref,
            "footer_text": self.footer_text,
            "extra_tokens": dict(self.extra_tokens),
        }
        if include_source and self.source_path:
            out["source_path"] = self.source_path
        return out

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, source_path: str | None = None) -> BrandKit:
        primary = data.get("primary_hex") or data.get("primary") or data.get("brand_primary")
        if not primary:
            raise ValueError("BrandKit JSON requires 'primary_hex' (e.g. '#006B54').")
        bid = str(data.get("brand_id") or data.get("id") or data.get("name") or "brand")
        name = str(data.get("name") or bid)
        mood = str(data.get("mood") or data.get("theme") or "apple-minimal")
        if mood not in RECIPES:
            mood = "apple-minimal"
        return cls(
            brand_id=bid,
            name=name,
            primary_hex=str(primary),
            mood=mood,
            font_mode=str(data["font_mode"]) if data.get("font_mode") else None,
            display_font=str(data["display_font"]) if data.get("display_font") else None,
            heading_font=str(data["heading_font"]) if data.get("heading_font") else None,
            body_font=str(data["body_font"]) if data.get("body_font") else None,
            art_direction=str(data["art_direction"]) if data.get("art_direction") else None,
            logo_ref=str(data["logo_ref"]) if data.get("logo_ref") else None,
            seal_ref=str(data["seal_ref"]) if data.get("seal_ref") else None,
            footer_text=str(data.get("footer_text") or ""),
            extra_tokens=dict(data.get("extra_tokens") or {}),
            source_path=source_path,
        )


def import_brand_dtcg(
    source: dict[str, Any] | Path | str,
    *,
    brand_id: str | None = None,
    name: str | None = None,
    mood: str | None = None,
) -> BrandKit:
    """Import a W3C DTCG 2025.10 token JSON document into an IconCraft BrandKit."""
    src_path: str | None = None
    if isinstance(source, dict):
        data = source
    else:
        p = Path(source)
        src_path = str(p.resolve())
        data = json.loads(p.read_text(encoding="utf8"))
    if not isinstance(data, dict):
        raise ValueError("DTCG token document must be a JSON object")

    color = data.get("color") if isinstance(data.get("color"), dict) else {}
    brand_grp = color.get("brand") if isinstance(color.get("brand"), dict) else {}
    raw_primary = (
        _token_val(brand_grp.get("primary"))
        or _token_val(color.get("primary"))
        or _token_val(color.get("accent"))
    )
    if raw_primary is None:
        raise ValueError("DTCG document missing color.brand.primary.$value (or color.primary.$value)")
    primary_hex = _normalize_hex(raw_primary)

    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    eff_id = str(brand_id or _token_val(meta.get("brandId")) or _token_val(meta.get("theme")) or "dtcg-brand")
    eff_name = str(name or _token_val(meta.get("brandName")) or eff_id)
    eff_mood = str(mood or _token_val(meta.get("mood")) or _token_val(meta.get("theme")) or "apple-minimal")
    if eff_mood not in RECIPES:
        eff_mood = "apple-minimal"

    font_mode = _token_val(meta.get("fontMode"))
    art_dir = _token_val(meta.get("artDirection"))
    footer_txt = _token_val(meta.get("footerText"), "")
    display_font = _token_val(meta.get("displayFont"))
    heading_font = _token_val(meta.get("headingFont"))
    body_font = _token_val(meta.get("bodyFont"))

    extra: dict[str, Any] = {}
    if isinstance(brand_grp.get("secondary"), dict) and "$value" in brand_grp["secondary"]:
        try:
            extra["secondary_hex"] = _normalize_hex(brand_grp["secondary"]["$value"])
        except ValueError:
            pass
    if isinstance(brand_grp.get("accentHighlight"), dict) and "$value" in brand_grp["accentHighlight"]:
        try:
            extra["accent_highlight"] = _normalize_hex(brand_grp["accentHighlight"]["$value"])
        except ValueError:
            pass

    return BrandKit(
        brand_id=eff_id,
        name=eff_name,
        primary_hex=primary_hex,
        mood=eff_mood,
        font_mode=str(font_mode) if font_mode else None,
        display_font=str(display_font) if display_font else None,
        heading_font=str(heading_font) if heading_font else None,
        body_font=str(body_font) if body_font else None,
        art_direction=str(art_dir) if art_dir else None,
        footer_text=str(footer_txt or ""),
        extra_tokens=extra,
        source_path=src_path,
    )


def _load_brand_file(path: Path) -> BrandKit:
    data = json.loads(path.read_text(encoding="utf8"))
    if not isinstance(data, dict):
        raise ValueError(f"Brand file must contain a JSON object: {path}")
    if _is_dtcg_payload(data):
        return import_brand_dtcg(data, brand_id=path.stem if path.stem != "brand" else None)
    return BrandKit.from_dict(data, source_path=str(path.resolve()))


def resolve_brand(
    brand_ref: str | Path | dict[str, Any] | BrandKit | None = None,
    *,
    workspace_dir: Path | str | None = None,
) -> BrandKit | None:
    """Resolve a BrandKit from object/dict/hex/path/workspace `.iconcraft/brand.json`/global `~/.iconcraft/brands/`."""
    if isinstance(brand_ref, BrandKit):
        return brand_ref
    if isinstance(brand_ref, dict):
        if _is_dtcg_payload(brand_ref):
            return import_brand_dtcg(brand_ref)
        return BrandKit.from_dict(brand_ref)

    ws = Path(workspace_dir).resolve() if workspace_dir else Path.cwd()
    if brand_ref is None or (isinstance(brand_ref, str) and not brand_ref.strip()):
        ws_file = ws / ".iconcraft" / "brand.json"
        if ws_file.is_file():
            return _load_brand_file(ws_file)
        return None

    ref_str = str(brand_ref).strip()
    # 1. Inline hex color
    if _HEX_RE.match(ref_str):
        hx = _normalize_hex(ref_str)
        return BrandKit(brand_id=f"hex-{hx[1:].lower()}", name=f"Brand {hx}", primary_hex=hx)

    # 2. Direct file path
    cand_path = Path(ref_str).expanduser()
    if cand_path.is_file():
        return _load_brand_file(cand_path)

    # 3. Workspace discovery (.iconcraft/brands/<id>.json or .iconcraft/brand.json)
    ws_named = ws / ".iconcraft" / "brands" / f"{ref_str}.json"
    if ws_named.is_file():
        return _load_brand_file(ws_named)
    ws_default = ws / ".iconcraft" / "brand.json"
    if ws_default.is_file():
        kit = _load_brand_file(ws_default)
        if kit.brand_id == _slug_id(ref_str) or ref_str == "default":
            return kit

    # 4. Global user discovery ($ICONCRAFT_HOME/brands/<id>.json)
    user_named = user_brands_dir() / f"{ref_str}.json"
    if user_named.is_file():
        return _load_brand_file(user_named)
    slug_named = user_brands_dir() / f"{_slug_id(ref_str)}.json"
    if slug_named.is_file():
        return _load_brand_file(slug_named)

    raise FileNotFoundError(
        f"Brand kit {brand_ref!r} not found. Provide a hex color (e.g. '#006B54'), a JSON/DTCG file path, "
        f"or initialize one via `python3 -m iconcraft brand init --id {ref_str} --primary '#006B54'`."
    )


def save_brand(
    kit: BrandKit,
    *,
    scope: str = "user",
    workspace_dir: Path | str | None = None,
) -> Path:
    """Persist a BrandKit JSON to project `.iconcraft/brand.json` or global `$ICONCRAFT_HOME/brands/<id>.json`."""
    if scope not in ("user", "project"):
        raise ValueError("scope must be 'user' or 'project'")
    if scope == "project":
        ws = Path(workspace_dir).resolve() if workspace_dir else Path.cwd()
        dest = ws / ".iconcraft" / "brand.json"
    else:
        dest = user_brands_dir() / f"{kit.brand_id}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(kit.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    kit.source_path = str(dest.resolve())
    return dest


def list_brands(*, workspace_dir: Path | str | None = None) -> list[dict[str, Any]]:
    """List user and workspace Brand Kits (project scope overrides user scope on ID collision)."""
    found: dict[str, dict[str, Any]] = {}
    u_dir = user_brands_dir()
    if u_dir.is_dir():
        for p in sorted(u_dir.glob("*.json")):
            try:
                kit = _load_brand_file(p)
                entry = kit.to_dict(include_source=True)
                entry["scope"] = "user"
                found[kit.brand_id] = entry
            except Exception:
                continue

    ws = Path(workspace_dir).resolve() if workspace_dir else Path.cwd()
    ws_candidates: list[Path] = []
    if (ws / ".iconcraft" / "brand.json").is_file():
        ws_candidates.append(ws / ".iconcraft" / "brand.json")
    if (ws / ".iconcraft" / "brands").is_dir():
        ws_candidates.extend(sorted((ws / ".iconcraft" / "brands").glob("*.json")))
    for p in ws_candidates:
        try:
            kit = _load_brand_file(p)
            entry = kit.to_dict(include_source=True)
            entry["scope"] = "project"
            found[kit.brand_id] = entry
        except Exception:
            continue
    return sorted(found.values(), key=lambda x: (x["scope"] != "project", x["brand_id"]))


def brand_to_theme(kit: BrandKit) -> ThemeTokens:
    """Derive a WCAG AA calibrated ThemeTokens object from a BrandKit."""
    return derive_theme(
        kit.primary_hex,
        kit.mood,
        font_mode=kit.font_mode,
        display_font=kit.display_font,
        heading_font=kit.heading_font,
        body_font=kit.body_font,
    )


def export_brand_dtcg(kit: BrandKit) -> dict[str, Any]:
    """Export a BrandKit as a W3C DTCG 2025.10 JSON dict preserving brand metadata."""
    theme = brand_to_theme(kit)
    doc = json.loads(json_tokens(theme, format="dtcg"))
    meta = doc.setdefault("meta", {})
    meta["brandId"] = {"$value": kit.brand_id, "$type": "string"}
    meta["brandName"] = {"$value": kit.name, "$type": "string"}
    meta["mood"] = {"$value": kit.mood, "$type": "string"}
    if kit.art_direction:
        meta["artDirection"] = {"$value": kit.art_direction, "$type": "string"}
    if kit.footer_text:
        meta["footerText"] = {"$value": kit.footer_text, "$type": "string"}
    if kit.display_font:
        meta["displayFont"] = {"$value": kit.display_font, "$type": "string"}
    if kit.heading_font:
        meta["headingFont"] = {"$value": kit.heading_font, "$type": "string"}
    if kit.body_font:
        meta["bodyFont"] = {"$value": kit.body_font, "$type": "string"}
    doc["$description"] = f"IconCraft BrandKit exported as W3C DTCG 2025.10 ({kit.brand_id})"
    return doc


__all__ = [
    "BrandKit",
    "brand_to_theme",
    "export_brand_dtcg",
    "import_brand_dtcg",
    "list_brands",
    "resolve_brand",
    "save_brand",
]
