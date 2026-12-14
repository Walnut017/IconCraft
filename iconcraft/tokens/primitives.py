"""Tier 1 & Tier 2 Design Primitives: Open Props scales, Radix 12-step color scales, and Open Color palettes."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

from ..catalog import Problem

ROOT = Path(__file__).resolve().parents[2]
DESIGN_SYSTEM = ROOT / "design_system"


def _sha256(data: bytes) -> str:
    return sha256(data).hexdigest()


@lru_cache(maxsize=1)
def _load_tokens_bundle() -> tuple[dict, dict, dict]:
    lock_path = DESIGN_SYSTEM / "manifest.lock.json"
    if not lock_path.is_file():
        raise Problem("ASSET_MISSING", "design_system/manifest.lock.json")
    lock = json.loads(lock_path.read_text("utf8")).get("files", {})

    def read_verified(rel: str) -> dict:
        entry = lock.get(rel)
        if not entry:
            raise Problem("INTEGRITY", f"unlocked token file: {rel}")
        path = DESIGN_SYSTEM / rel
        if not path.is_file():
            raise Problem("ASSET_MISSING", rel)
        raw = path.read_bytes()
        if len(raw) != entry["bytes"] or _sha256(raw) != entry["sha256"]:
            raise Problem("INTEGRITY", rel)
        return json.loads(raw.decode("utf8"))

    return (
        read_verified("tokens/open-props.primitives.json"),
        read_verified("tokens/radix-colors.scales.json"),
        read_verified("tokens/open-color.palettes.json"),
    )


def get_open_props() -> dict:
    return _load_tokens_bundle()[0]


def get_radix_scale(hue: str, dark: bool = False) -> dict[str, str]:
    scales = _load_tokens_bundle()[1]["scales"]
    if hue not in scales:
        raise ValueError(f"Unknown Radix color scale: {hue}")
    return dict(scales[hue]["dark" if dark else "light"])


def get_radix_step_roles() -> dict[str, str]:
    return dict(_load_tokens_bundle()[1]["step_roles"])


def get_open_color(hue: str) -> list[str]:
    hues = _load_tokens_bundle()[2]["hues"]
    if hue not in hues:
        raise ValueError(f"Unknown Open Color hue: {hue}")
    return list(hues[hue])


def categorical_palette(count: int = 6, dark: bool = False) -> tuple[str, ...]:
    if count not in (6, 8):
        raise ValueError("categorical_palette supports count 6 or 8")
    cat = _load_tokens_bundle()[2]["categorical"]
    key = f"{'dark' if dark else 'light'}_{count}"
    return tuple(cat[key])


def list_color_scales() -> dict:
    _, radix, oc = _load_tokens_bundle()
    return {
        "radix_scales": sorted(radix["scales"].keys()),
        "radix_step_roles": radix["step_roles"],
        "open_color_hues": sorted(oc["hues"].keys()),
        "open_color_categorical": oc["categorical"],
    }


def emit_primitives_css(dark: bool = False, selector: str = ":root") -> str:
    op = get_open_props()
    lines = [f"{selector} {{"]
    for k, v in op["space"].items():
        lines.append(f"  --space-{k}: {v};")
    for k, v in op["radius"].items():
        lines.append(f"  --radius-{k}: {v};")
    for k, v in op["border_size"].items():
        lines.append(f"  --border-size-{k}: {v};")
    for k, v in op["ratio"].items():
        lines.append(f"  --ratio-{k}: {v};")
    for k, v in op["font_size"].items():
        lines.append(f"  --fs-{k}: {v};")
    for k, v in op["font_lineheight"].items():
        lines.append(f"  --lh-{k}: {v};")
    for k, v in op["font_letterspacing"].items():
        lines.append(f"  --ls-{k}: {v};")
    for k, v in op["layer"].items():
        lines.append(f"  --layer-{k}: {v};")
    for k, v in op["ease"].items():
        lines.append(f"  --ease-{k}: {v};")
    shadows = op["shadow_dark"] if dark else op["shadow"]
    for k, v in shadows.items():
        lines.append(f"  --{k}: {v};")
    lines.append("}")
    return "\n".join(lines)
