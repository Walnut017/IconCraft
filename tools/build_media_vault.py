"""Generate 8 curated offline SVG textures & backdrops and index design_system/media/registry.json."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from iconcraft.catalog import validate_svg_v2

MEDIA_DIR = ROOT / "design_system" / "media"


def _sha256_bytes(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def _linen_paper_svg() -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="320" viewBox="0 0 320 320" data-ic-media="texture/linen-paper">'
        '<defs>'
        '<pattern id="icm_linen_pat" width="16" height="16" patternUnits="userSpaceOnUse">'
        '<path d="M 0 4 H 16 M 0 12 H 16" stroke="#8C7E6D" stroke-opacity="0.065" stroke-width="0.7"/>'
        '<path d="M 4 0 V 16 M 12 0 V 16" stroke="#6E6254" stroke-opacity="0.055" stroke-width="0.7"/>'
        '</pattern>'
        '<filter id="icm_linen_noise" x="0%" y="0%" width="100%" height="100%">'
        '<feTurbulence type="fractalNoise" baseFrequency="0.82" numOctaves="3" seed="11" result="n"/>'
        '<feColorMatrix type="saturate" values="0" in="n" result="g"/>'
        '<feComponentTransfer in="g"><feFuncA type="linear" slope="0.055"/></feComponentTransfer>'
        '</filter>'
        '</defs>'
        '<rect width="320" height="320" fill="#F8F4EC"/>'
        '<rect width="320" height="320" fill="url(#icm_linen_pat)"/>'
        '<rect width="320" height="320" filter="url(#icm_linen_noise)"/>'
        '</svg>\n'
    )


def _dot_matrix_card_svg() -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="320" viewBox="0 0 480 320" data-ic-media="texture/dot-matrix-card">'
        '<defs>'
        '<pattern id="icm_dots_pat" width="20" height="20" patternUnits="userSpaceOnUse">'
        '<circle cx="2" cy="2" r="1.05" fill="#475569" fill-opacity="0.22"/>'
        '</pattern>'
        '<radialGradient id="icm_dots_fade" cx="50%" cy="42%" r="68%">'
        '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
        '<stop offset="100%" stop-color="#F8FAFC" stop-opacity="0.92"/>'
        '</radialGradient>'
        '</defs>'
        '<rect width="480" height="320" fill="#F8FAFC"/>'
        '<rect width="480" height="320" fill="url(#icm_dots_pat)"/>'
        '<rect width="480" height="320" fill="url(#icm_dots_fade)"/>'
        '</svg>\n'
    )


def _blueprint_grid_svg() -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400" viewBox="0 0 640 400" data-ic-media="texture/blueprint-grid">'
        '<defs>'
        '<pattern id="icm_bp_minor" width="16" height="16" patternUnits="userSpaceOnUse">'
        '<path d="M 16 0 L 0 0 0 16" fill="none" stroke="#2563EB" stroke-opacity="0.08" stroke-width="0.6"/>'
        '</pattern>'
        '<pattern id="icm_bp_major" width="80" height="80" patternUnits="userSpaceOnUse">'
        '<rect width="80" height="80" fill="url(#icm_bp_minor)"/>'
        '<path d="M 80 0 L 0 0 0 80" fill="none" stroke="#1D4ED8" stroke-opacity="0.16" stroke-width="1"/>'
        '</pattern>'
        '<linearGradient id="icm_bp_bg" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#F0F6FF"/>'
        '<stop offset="100%" stop-color="#E6F0FD"/>'
        '</linearGradient>'
        '</defs>'
        '<rect width="640" height="400" fill="url(#icm_bp_bg)"/>'
        '<rect width="640" height="400" fill="url(#icm_bp_major)"/>'
        '<path d="M 18 18 H 36 M 18 18 V 36 M 622 18 H 604 M 622 18 V 36 M 18 382 H 36 M 18 382 V 364 M 622 382 H 604 M 622 382 V 364" '
        'fill="none" stroke="#1D4ED8" stroke-opacity="0.28" stroke-width="1.2"/>'
        '</svg>\n'
    )


def _xuan_speckle_svg() -> str:
    rng = random.Random(2026)
    specks: list[str] = []
    for _ in range(56):
        cx = rng.uniform(8, 472)
        cy = rng.uniform(8, 312)
        rx = rng.uniform(0.6, 2.2)
        ry = rng.uniform(0.4, 1.4)
        rot = rng.uniform(0, 180)
        op = rng.uniform(0.08, 0.22)
        color = rng.choice(("#B8893A", "#C79C4E", "#8A6D3B", "#9A8259"))
        specks.append(
            f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.2f}" ry="{ry:.2f}" '
            f'transform="rotate({rot:.0f} {cx:.1f} {cy:.1f})" fill="{color}" fill-opacity="{op:.2f}"/>'
        )
    fibers: list[str] = []
    for _ in range(28):
        x1 = rng.uniform(0, 480)
        y1 = rng.uniform(0, 320)
        dx = rng.uniform(-18, 18)
        dy = rng.uniform(-7, 7)
        op = rng.uniform(0.05, 0.12)
        fibers.append(
            f'<path d="M {x1:.1f} {y1:.1f} Q {x1 + dx * 0.5:.1f} {y1 + dy * 0.2 + 2:.1f} {x1 + dx:.1f} {y1 + dy:.1f}" '
            f'fill="none" stroke="#8C7355" stroke-opacity="{op:.2f}" stroke-width="0.65"/>'
        )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="320" viewBox="0 0 480 320" data-ic-media="texture/xuan-speckle">'
        '<defs>'
        '<linearGradient id="icm_xuan_bg" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#FAF5E9"/>'
        '<stop offset="100%" stop-color="#F1E7D2"/>'
        '</linearGradient>'
        '<filter id="icm_xuan_grain" x="0%" y="0%" width="100%" height="100%">'
        '<feTurbulence type="fractalNoise" baseFrequency="0.65" numOctaves="3" seed="7" result="n"/>'
        '<feColorMatrix type="saturate" values="0" in="n" result="g"/>'
        '<feComponentTransfer in="g"><feFuncA type="linear" slope="0.045"/></feComponentTransfer>'
        '</filter>'
        '</defs>'
        '<rect width="480" height="320" fill="url(#icm_xuan_bg)"/>'
        + "".join(fibers)
        + "".join(specks)
        + '<rect width="480" height="320" filter="url(#icm_xuan_grain)"/>'
        '</svg>\n'
    )


def _aurora_mesh_light_svg() -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" preserveAspectRatio="xMidYMid slice" data-ic-media="backdrop/aurora-mesh-light">'
        '<defs>'
        '<linearGradient id="icm_al_base" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#F8FAFF"/>'
        '<stop offset="55%" stop-color="#F5F7FC"/>'
        '<stop offset="100%" stop-color="#F3F5FD"/>'
        '</linearGradient>'
        '<radialGradient id="icm_al_b1" cx="18%" cy="18%" r="48%">'
        '<stop offset="0%" stop-color="#93C5FD" stop-opacity="0.34"/>'
        '<stop offset="100%" stop-color="#93C5FD" stop-opacity="0"/>'
        '</radialGradient>'
        '<radialGradient id="icm_al_b2" cx="84%" cy="14%" r="44%">'
        '<stop offset="0%" stop-color="#C4B5FD" stop-opacity="0.30"/>'
        '<stop offset="100%" stop-color="#C4B5FD" stop-opacity="0"/>'
        '</radialGradient>'
        '<radialGradient id="icm_al_b3" cx="62%" cy="88%" r="46%">'
        '<stop offset="0%" stop-color="#99F6E4" stop-opacity="0.26"/>'
        '<stop offset="100%" stop-color="#99F6E4" stop-opacity="0"/>'
        '</radialGradient>'
        '<radialGradient id="icm_al_b4" cx="12%" cy="86%" r="36%">'
        '<stop offset="0%" stop-color="#FBCFE8" stop-opacity="0.20"/>'
        '<stop offset="100%" stop-color="#FBCFE8" stop-opacity="0"/>'
        '</radialGradient>'
        '</defs>'
        '<rect width="1280" height="720" fill="url(#icm_al_base)"/>'
        '<rect width="1280" height="720" fill="url(#icm_al_b1)"/>'
        '<rect width="1280" height="720" fill="url(#icm_al_b2)"/>'
        '<rect width="1280" height="720" fill="url(#icm_al_b3)"/>'
        '<rect width="1280" height="720" fill="url(#icm_al_b4)"/>'
        '</svg>\n'
    )


def _aurora_mesh_dark_svg() -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" preserveAspectRatio="xMidYMid slice" data-ic-media="backdrop/aurora-mesh-dark">'
        '<defs>'
        '<linearGradient id="icm_ad_base" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#070B14"/>'
        '<stop offset="52%" stop-color="#0C1324"/>'
        '<stop offset="100%" stop-color="#090F1D"/>'
        '</linearGradient>'
        '<radialGradient id="icm_ad_b1" cx="20%" cy="22%" r="46%">'
        '<stop offset="0%" stop-color="#2563EB" stop-opacity="0.34"/>'
        '<stop offset="100%" stop-color="#2563EB" stop-opacity="0"/>'
        '</radialGradient>'
        '<radialGradient id="icm_ad_b2" cx="82%" cy="18%" r="42%">'
        '<stop offset="0%" stop-color="#7C3AED" stop-opacity="0.32"/>'
        '<stop offset="100%" stop-color="#7C3AED" stop-opacity="0"/>'
        '</radialGradient>'
        '<radialGradient id="icm_ad_b3" cx="68%" cy="84%" r="44%">'
        '<stop offset="0%" stop-color="#0D9488" stop-opacity="0.24"/>'
        '<stop offset="100%" stop-color="#0D9488" stop-opacity="0"/>'
        '</radialGradient>'
        '<pattern id="icm_ad_dots" width="28" height="28" patternUnits="userSpaceOnUse">'
        '<circle cx="2" cy="2" r="0.85" fill="#94A3B8" fill-opacity="0.11"/>'
        '</pattern>'
        '</defs>'
        '<rect width="1280" height="720" fill="url(#icm_ad_base)"/>'
        '<rect width="1280" height="720" fill="url(#icm_ad_b1)"/>'
        '<rect width="1280" height="720" fill="url(#icm_ad_b2)"/>'
        '<rect width="1280" height="720" fill="url(#icm_ad_b3)"/>'
        '<rect width="1280" height="720" fill="url(#icm_ad_dots)"/>'
        '</svg>\n'
    )


def _glass_prism_svg() -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" preserveAspectRatio="xMidYMid slice" data-ic-media="backdrop/glass-prism">'
        '<defs>'
        '<linearGradient id="icm_gp_bg" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#EEF2FF"/>'
        '<stop offset="50%" stop-color="#F8FAFC"/>'
        '<stop offset="100%" stop-color="#ECFEFF"/>'
        '</linearGradient>'
        '<linearGradient id="icm_gp_r1" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#3B82F6" stop-opacity="0.18"/>'
        '<stop offset="100%" stop-color="#6366F1" stop-opacity="0.03"/>'
        '</linearGradient>'
        '<linearGradient id="icm_gp_r2" x1="100%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#06B6D4" stop-opacity="0.16"/>'
        '<stop offset="100%" stop-color="#8B5CF6" stop-opacity="0.02"/>'
        '</linearGradient>'
        '<linearGradient id="icm_gp_r3" x1="0%" y1="100%" x2="100%" y2="0%">'
        '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.62"/>'
        '<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.06"/>'
        '</linearGradient>'
        '</defs>'
        '<rect width="1280" height="720" fill="url(#icm_gp_bg)"/>'
        '<polygon points="740,0 1120,0 820,720 440,720" fill="url(#icm_gp_r1)"/>'
        '<polygon points="940,0 1280,0 1280,460 880,720 620,720" fill="url(#icm_gp_r2)"/>'
        '<polygon points="620,0 760,0 420,720 280,720" fill="url(#icm_gp_r3)" stroke="#FFFFFF" stroke-opacity="0.48" stroke-width="1"/>'
        '<line x1="740" y1="0" x2="440" y2="720" stroke="#6366F1" stroke-opacity="0.14" stroke-width="1"/>'
        '<line x1="1120" y1="0" x2="820" y2="720" stroke="#0EA5E9" stroke-opacity="0.14" stroke-width="1"/>'
        '</svg>\n'
    )


def _editorial_vignette_svg() -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" preserveAspectRatio="xMidYMid slice" data-ic-media="backdrop/editorial-vignette">'
        '<defs>'
        '<radialGradient id="icm_ev_rad" cx="50%" cy="46%" r="72%">'
        '<stop offset="0%" stop-color="#FFFDF8"/>'
        '<stop offset="68%" stop-color="#F7F2E7"/>'
        '<stop offset="100%" stop-color="#EAE0CD"/>'
        '</radialGradient>'
        '</defs>'
        '<rect width="1280" height="720" fill="url(#icm_ev_rad)"/>'
        '<rect x="28" y="28" width="1224" height="664" fill="none" stroke="#9C8A6E" stroke-opacity="0.28" stroke-width="1"/>'
        '<rect x="34" y="34" width="1212" height="652" fill="none" stroke="#9C8A6E" stroke-opacity="0.16" stroke-width="0.6"/>'
        '<path d="M 28 58 H 58 M 58 28 V 58 M 1252 58 H 1222 M 1222 28 V 58 M 28 662 H 58 M 58 692 V 662 M 1252 662 H 1222 M 1222 692 V 662" '
        'fill="none" stroke="#7A6548" stroke-opacity="0.34" stroke-width="1"/>'
        '</svg>\n'
    )


def build_media_vault() -> dict:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        ("texture/linen-paper", "texture-linen-paper.svg", "texture", "亚麻织纹纸底", ["linen", "paper", "texture", "warm", "亚麻", "纸纹"], _linen_paper_svg),
        ("texture/dot-matrix-card", "texture-dot-matrix-card.svg", "texture", "瑞士点阵卡片底", ["dot", "matrix", "swiss", "grid", "点阵", "卡片"], _dot_matrix_card_svg),
        ("texture/blueprint-grid", "texture-blueprint-grid.svg", "texture", "建筑蓝图网格", ["blueprint", "engineering", "grid", "蓝图", "工程"], _blueprint_grid_svg),
        ("texture/xuan-speckle", "texture-xuan-speckle.svg", "texture", "洒金宣纸纹理", ["xuan", "paper", "gold", "chinese", "宣纸", "洒金"], _xuan_speckle_svg),
        ("backdrop/aurora-mesh-light", "backdrop-aurora-mesh-light.svg", "backdrop", "浅色极光渐变背景", ["aurora", "mesh", "light", "hero", "极光", "浅色"], _aurora_mesh_light_svg),
        ("backdrop/aurora-mesh-dark", "backdrop-aurora-mesh-dark.svg", "backdrop", "深空极光渐变背景", ["aurora", "mesh", "dark", "obsidian", "极光", "深色"], _aurora_mesh_dark_svg),
        ("backdrop/glass-prism", "backdrop-glass-prism.svg", "backdrop", "折光玻璃棱镜背景", ["glass", "prism", "diagonal", "科技", "玻璃"], _glass_prism_svg),
        ("backdrop/editorial-vignette", "backdrop-editorial-vignette.svg", "backdrop", "刊物暖调暗角画框", ["editorial", "vignette", "magazine", "刊物", "杂志"], _editorial_vignette_svg),
    ]

    entries: dict[str, dict] = {}
    for media_id, filename, cat, title, tags, gen in specs:
        svg = gen()
        validate_svg_v2(svg, allow_defs=True)
        out = MEDIA_DIR / filename
        out.write_text(svg, encoding="utf8", newline="\n")
        raw = out.read_bytes()
        entries[media_id] = {
            "id": media_id,
            "category": cat,
            "title": title,
            "mime": "image/svg+xml",
            "file": f"media/{filename}",
            "bytes": len(raw),
            "sha256": _sha256_bytes(raw),
            "tags": tags,
            "license": "MIT",
            "credit": "IconCraft curated procedural vector backdrop",
            "scope": "repo",
        }

    earth = MEDIA_DIR / "nasa_earth.jpg"
    if earth.is_file():
        raw = earth.read_bytes()
        entries["photo/nasa-earth"] = {
            "id": "photo/nasa-earth",
            "category": "photo",
            "title": "NASA Artemis II 地球影像",
            "mime": "image/jpeg",
            "file": "media/nasa_earth.jpg",
            "bytes": len(raw),
            "sha256": _sha256_bytes(raw),
            "tags": ["earth", "space", "nasa", "photo", "地球", "航天"],
            "license": "PUBLIC_DOMAIN_NASA",
            "credit": "NASA ART002E023506 (Artemis II Orion, 2026-04-02); see PHOTO_CREDIT.md",
            "scope": "repo",
        }

    reg = {
        "schema_version": 1,
        "count": len(entries),
        "categories": sorted({v["category"] for v in entries.values()}),
        "media": entries,
    }
    (MEDIA_DIR / "registry.json").write_text(
        json.dumps(reg, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )
    subprocess.run(
        [sys.executable, str(ROOT / "tools" / "build_design_system.py"), "--refresh-lock"],
        cwd=ROOT,
        check=True,
    )
    return reg


if __name__ == "__main__":
    doc = build_media_vault()
    print(f"Built media vault with {doc['count']} assets across {doc['categories']}")
