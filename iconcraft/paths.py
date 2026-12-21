"""Canonical local user-extension directories (respects ICONCRAFT_HOME for isolation)."""
from __future__ import annotations

import os
from pathlib import Path


def iconcraft_home() -> Path:
    """Return the user asset directory (~/.iconcraft by default, or $ICONCRAFT_HOME)."""
    override = os.environ.get("ICONCRAFT_HOME", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".iconcraft"


def user_icons_dir() -> Path:
    return iconcraft_home() / "icons"


def user_custom_dir() -> Path:
    """Legacy icon drop-in directory created by earlier `iconcraft import-svg` releases."""
    return iconcraft_home() / "custom"


def user_fonts_dir() -> Path:
    return iconcraft_home() / "fonts"


def user_shapes_dir() -> Path:
    return iconcraft_home() / "shapes"


def user_media_dir() -> Path:
    return iconcraft_home() / "media"


def user_brands_dir() -> Path:
    return iconcraft_home() / "brands"


def ensure_user_layout() -> dict[str, Path]:
    dirs = {
        "home": iconcraft_home(),
        "icons": user_icons_dir(),
        "custom": user_custom_dir(),
        "fonts": user_fonts_dir(),
        "shapes": user_shapes_dir(),
        "media": user_media_dir(),
        "brands": user_brands_dir(),
    }
    for p in dirs.values():
        p.mkdir(parents=True, exist_ok=True)
    return dirs


__all__ = [
    "ensure_user_layout",
    "iconcraft_home",
    "user_brands_dir",
    "user_custom_dir",
    "user_fonts_dir",
    "user_icons_dir",
    "user_media_dir",
    "user_shapes_dir",
]
