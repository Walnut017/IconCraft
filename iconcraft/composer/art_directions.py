"""Eight orthogonal Art Direction recipes binding theme, typography mode, L0/L2 layers, and icon discipline."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class ArtDirectionSpec:
    id: str
    label_zh: str
    description: str
    theme: str
    font_mode: str
    default_l0_media: str | None = None
    default_l0_shapes: tuple[str, ...] = ()
    default_l2_style: str = "clean"
    icon_weight: str = "outline"
    surface_mood: str = "light"
    recommended_presets: tuple[str, ...] = ("slide-16x9",)
    tags: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


ART_DIRECTIONS: dict[str, ArtDirectionSpec] = {
    "apple-keynote": ArtDirectionSpec(
        id="apple-keynote",
        label_zh="极简科技发布会",
        description="Clean luminous surfaces, modern sans hierarchy, subtle arrows, generous whitespace.",
        theme="apple-minimal",
        font_mode="modern-tech",
        default_l0_media=None,
        default_l0_shapes=(),
        default_l2_style="perfect-arrow",
        icon_weight="outline",
        surface_mood="light",
        recommended_presets=("slide-16x9", "social-1x1"),
        tags=("apple", "keynote", "minimal", "tech", "极简", "发布会", "科技"),
    ),
    "linear-dark-tech": ArtDirectionSpec(
        id="linear-dark-tech",
        label_zh="暗夜工程架构",
        description="High-contrast dark canvas, monospace metrics, faint grid backdrop, crisp terminal framing.",
        theme="linear-dark",
        font_mode="mono-engineering",
        default_l0_media=None,
        default_l0_shapes=("bg/grid-fade-dots",),
        default_l2_style="glow-xarrow",
        icon_weight="outline",
        surface_mood="dark",
        recommended_presets=("slide-16x9", "poster-a4"),
        tags=("dark", "linear", "engineering", "ai", "architecture", "暗色", "工程", "架构"),
    ),
    "consulting-boardroom": ArtDirectionSpec(
        id="consulting-boardroom",
        label_zh="高管咨询董事会",
        description="Crisp white boardroom discipline, navy primary, zero ornamental clutter, executive KPI clarity.",
        theme="consulting-pro",
        font_mode="executive-consult",
        default_l0_media=None,
        default_l0_shapes=(),
        default_l2_style="minimal-badge",
        icon_weight="duotone",
        surface_mood="light",
        recommended_presets=("slide-16x9", "doc-a4"),
        tags=("consulting", "executive", "boardroom", "mckinsey", "finance", "咨询", "高管", "汇报"),
    ),
    "weibei-guofeng": ArtDirectionSpec(
        id="weibei-guofeng",
        label_zh="魏碑宣纸国风",
        description="Stele calligraphy display, warm xuan-paper speckle texture, huiwen corner frames, zhuwen seal.",
        theme="weibei-ink",
        font_mode="weibei-culture",
        default_l0_media="texture/xuan-speckle",
        default_l0_shapes=("frame/corner-huiwen",),
        default_l2_style="seal/zhuwen",
        icon_weight="thin",
        surface_mood="warm",
        recommended_presets=("poster-a4", "slide-16x9", "social-3x4"),
        tags=("guofeng", "weibei", "ink", "chinese", "poster", "国风", "魏碑", "书法", "宣纸", "策展"),
    ),
    "gov-redhead-gb9704": ArtDirectionSpec(
        id="gov-redhead-gb9704",
        label_zh="国标党政红头公文",
        description="Strict GB/T 9704-2012 white-paper layout with crimson header rule, centered star, and fangsong body.",
        theme="gov-redhead",
        font_mode="gov-official",
        default_l0_media=None,
        default_l0_shapes=(),
        default_l2_style="official-seal",
        icon_weight="none",
        surface_mood="light",
        recommended_presets=("doc-a4", "poster-a4"),
        tags=("gov", "official", "redhead", "gb9704", "document", "公文", "红头", "国标", "党政"),
    ),
    "xiaohongshu-editorial": ArtDirectionSpec(
        id="xiaohongshu-editorial",
        label_zh="小红书高点击社媒",
        description="Vibrant editorial pop cards, organic blobs backdrop, punchy poster titles, freehand accents.",
        theme="xiaohongshu-pop",
        font_mode="poster-impact",
        default_l0_media=None,
        default_l0_shapes=("accent/blob-organic",),
        default_l2_style="freehand-highlight",
        icon_weight="duotone",
        surface_mood="warm",
        recommended_presets=("social-3x4", "mobile-9x16", "social-1x1"),
        tags=("xiaohongshu", "social", "carousel", "pop", "小红书", "社媒", "轮播", "种草"),
    ),
    "sketch-whiteboard": ArtDirectionSpec(
        id="sketch-whiteboard",
        label_zh="手绘白板教学拆解",
        description="Neo-brutalist dot-grid whiteboard, kuaile/wenkai mix, rough.js frames and freehand pointers.",
        theme="neo-brutal",
        font_mode="sketch-whiteboard",
        default_l0_media="texture/dot-matrix-card",
        default_l0_shapes=(),
        default_l2_style="rough-freehand",
        icon_weight="outline",
        surface_mood="warm",
        recommended_presets=("slide-16x9", "social-3x4", "poster-a4"),
        tags=("sketch", "whiteboard", "rough", "freehand", "teaching", "手绘", "白板", "教学", "草图"),
    ),
    "magazine-warm-print": ArtDirectionSpec(
        id="magazine-warm-print",
        label_zh="暖纸杂志深度长文",
        description="Warm editorial paper texture, classic serif headlines, relaxed prose cadence ideal for articles.",
        theme="editorial-warm",
        font_mode="magazine-vintage",
        default_l0_media="texture/linen-paper",
        default_l0_shapes=(),
        default_l2_style="ornament-divider",
        icon_weight="thin",
        surface_mood="warm",
        recommended_presets=("wechat-article", "doc-a4", "poster-a4"),
        tags=("magazine", "editorial", "wechat", "longform", "print", "杂志", "暖纸", "公众号", "长文"),
    ),
}


def get_art_direction(direction_id: str) -> ArtDirectionSpec:
    key = str(direction_id or "").strip().lower()
    if key not in ART_DIRECTIONS:
        raise ValueError(
            f"Unknown art direction {direction_id!r}. Available: {', '.join(ART_DIRECTIONS.keys())}"
        )
    return ART_DIRECTIONS[key]


def list_art_directions() -> list[dict[str, Any]]:
    return [ad.to_dict() for ad in ART_DIRECTIONS.values()]


__all__ = [
    "ART_DIRECTIONS",
    "ArtDirectionSpec",
    "get_art_direction",
    "list_art_directions",
]
