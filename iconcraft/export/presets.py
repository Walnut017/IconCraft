"""Multi-medium canvas dimension and scaling presets for IconCraft v3.0 export engine."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class CanvasPreset:
    name: str
    label_zh: str
    width: int
    height: int  # 0 means fluid/auto vertical scroll height
    padding_px: int
    aspect: str
    default_scale: int
    media_type: str
    notes: str

    @property
    def is_fixed_height(self) -> bool:
        return self.height > 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


CANVAS_PRESETS: dict[str, CanvasPreset] = {
    "slide-16x9": CanvasPreset(
        name="slide-16x9",
        label_zh="16:9 宽屏演示幻灯片 (1920x1080)",
        width=1920,
        height=1080,
        padding_px=56,
        aspect="16:9",
        default_scale=2,
        media_type="slide",
        notes="Executive widescreen PPT/PDF slide deck canvas matching OOXML 13.333x7.5 in.",
    ),
    "poster-a4": CanvasPreset(
        name="poster-a4",
        label_zh="A4 竖版海报 / 单页报告 (1240x1754)",
        width=1240,
        height=1754,
        padding_px=64,
        aspect="A4",
        default_scale=2,
        media_type="poster",
        notes="150-DPI A4 print-ready vertical poster or executive one-pager.",
    ),
    "social-3x4": CanvasPreset(
        name="social-3x4",
        label_zh="3:4 小红书 / 社媒竖图 (1080x1440)",
        width=1080,
        height=1440,
        padding_px=48,
        aspect="3:4",
        default_scale=2,
        media_type="social",
        notes="High-impact 3:4 social feed card with generous margins.",
    ),
    "social-1x1": CanvasPreset(
        name="social-1x1",
        label_zh="1:1 方形社媒卡片 (1080x1080)",
        width=1080,
        height=1080,
        padding_px=48,
        aspect="1:1",
        default_scale=2,
        media_type="social",
        notes="Square social graphic and compact executive KPI snapshot.",
    ),
    "wechat-article": CanvasPreset(
        name="wechat-article",
        label_zh="微信公众号长图文 (780px 流式宽度)",
        width=780,
        height=0,
        padding_px=28,
        aspect="flow",
        default_scale=2,
        media_type="article",
        notes="Optimal reading column for WeChat Official Account inline-CSS export.",
    ),
    "mobile-9x16": CanvasPreset(
        name="mobile-9x16",
        label_zh="9:16 手机竖屏长图 / 快报 (1080x1920)",
        width=1080,
        height=1920,
        padding_px=44,
        aspect="9:16",
        default_scale=2,
        media_type="mobile",
        notes="Vertical mobile story, briefing, or product release screenshot.",
    ),
    "doc-a4": CanvasPreset(
        name="doc-a4",
        label_zh="A4 文档 / 公文多页流 (1240px)",
        width=1240,
        height=0,
        padding_px=60,
        aspect="A4-flow",
        default_scale=2,
        media_type="document",
        notes="Fluid-height formal report, research brief, or official document.",
    ),
}


def get_preset(name: str) -> CanvasPreset:
    key = name.strip().lower()
    if key not in CANVAS_PRESETS:
        raise ValueError(
            f"Unknown canvas preset '{name}'. Available: {', '.join(CANVAS_PRESETS.keys())}"
        )
    return CANVAS_PRESETS[key]


def list_presets() -> list[dict[str, Any]]:
    return [p.to_dict() for p in CANVAS_PRESETS.values()]


__all__ = [
    "CANVAS_PRESETS",
    "CanvasPreset",
    "get_preset",
    "list_presets",
]
