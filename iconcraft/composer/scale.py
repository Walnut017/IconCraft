"""Calibrated canvas-proportional typography scale system for all 7 IconCraft export presets."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from typing import Any


@dataclass(frozen=True)
class CanvasTypeScale:
    preset: str
    scale_factor: float
    h1_px: int
    h2_px: int
    body_px: int
    caption_px: int
    eyebrow_px: int
    metric_px: int
    pad_x_px: int
    pad_y_px: int
    gap_px: int
    min_body_error_px: int
    min_body_warn_px: int
    max_cjk_chars: int
    safe_top_px: int = 0
    safe_bottom_px: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_BASE_SCALES: dict[str, CanvasTypeScale] = {
    "slide-16x9": CanvasTypeScale(
        preset="slide-16x9",
        scale_factor=1.45,
        h1_px=54,
        h2_px=28,
        body_px=24,
        caption_px=18,
        eyebrow_px=16,
        metric_px=52,
        pad_x_px=72,
        pad_y_px=52,
        gap_px=24,
        min_body_error_px=18,
        min_body_warn_px=21,
        max_cjk_chars=600,
    ),
    "poster-a4": CanvasTypeScale(
        preset="poster-a4",
        scale_factor=1.20,
        h1_px=48,
        h2_px=26,
        body_px=19,
        caption_px=15,
        eyebrow_px=14,
        metric_px=46,
        pad_x_px=64,
        pad_y_px=56,
        gap_px=22,
        min_body_error_px=15,
        min_body_warn_px=17,
        max_cjk_chars=900,
    ),
    "social-3x4": CanvasTypeScale(
        preset="social-3x4",
        scale_factor=1.28,
        h1_px=46,
        h2_px=28,
        body_px=22,
        caption_px=16,
        eyebrow_px=15,
        metric_px=48,
        pad_x_px=56,
        pad_y_px=56,
        gap_px=22,
        min_body_error_px=18,
        min_body_warn_px=20,
        max_cjk_chars=450,
        safe_top_px=96,
        safe_bottom_px=140,
    ),
    "social-1x1": CanvasTypeScale(
        preset="social-1x1",
        scale_factor=1.22,
        h1_px=44,
        h2_px=26,
        body_px=20,
        caption_px=15,
        eyebrow_px=14,
        metric_px=44,
        pad_x_px=52,
        pad_y_px=48,
        gap_px=20,
        min_body_error_px=16,
        min_body_warn_px=18,
        max_cjk_chars=360,
    ),
    "mobile-9x16": CanvasTypeScale(
        preset="mobile-9x16",
        scale_factor=1.30,
        h1_px=52,
        h2_px=28,
        body_px=22,
        caption_px=16,
        eyebrow_px=15,
        metric_px=48,
        pad_x_px=52,
        pad_y_px=64,
        gap_px=22,
        min_body_error_px=18,
        min_body_warn_px=20,
        max_cjk_chars=520,
        safe_top_px=108,
        safe_bottom_px=160,
    ),
    "wechat-article": CanvasTypeScale(
        preset="wechat-article",
        scale_factor=1.00,
        h1_px=24,
        h2_px=19,
        body_px=15,
        caption_px=13,
        eyebrow_px=12,
        metric_px=32,
        pad_x_px=24,
        pad_y_px=24,
        gap_px=16,
        min_body_error_px=13,
        min_body_warn_px=14,
        max_cjk_chars=99999,
    ),
    "doc-a4": CanvasTypeScale(
        preset="doc-a4",
        scale_factor=1.00,
        h1_px=32,
        h2_px=22,
        body_px=16,
        caption_px=13,
        eyebrow_px=12,
        metric_px=36,
        pad_x_px=64,
        pad_y_px=56,
        gap_px=18,
        min_body_error_px=14,
        min_body_warn_px=15,
        max_cjk_chars=99999,
    ),
}

VALID_DENSITIES: tuple[str, ...] = ("airy", "balanced", "compact")


def get_canvas_scale(preset_name: str, density: str = "balanced") -> CanvasTypeScale:
    """Return calibrated typography scale for a preset & density without breaching readability floor."""
    key = str(preset_name or "slide-16x9").strip().lower()
    base = _BASE_SCALES.get(key, _BASE_SCALES["slide-16x9"])
    d = str(density or "balanced").strip().lower()
    if d == "airy":
        return replace(
            base,
            h1_px=base.h1_px + (4 if base.scale_factor >= 1.2 else 2),
            h2_px=base.h2_px + (2 if base.scale_factor >= 1.2 else 1),
            body_px=base.body_px + (2 if base.scale_factor >= 1.2 else 1),
            gap_px=round(base.gap_px * 1.2),
            pad_x_px=round(base.pad_x_px * 1.1),
            pad_y_px=round(base.pad_y_px * 1.1),
        )
    if d == "compact":
        # Tighten spacing first, trim font slightly without ever dropping below min_body_error_px
        new_body = max(base.min_body_error_px, base.body_px - (3 if base.scale_factor >= 1.2 else 1))
        new_h2 = max(new_body + 2, base.h2_px - (3 if base.scale_factor >= 1.2 else 1))
        new_h1 = max(new_h2 + 6, base.h1_px - (6 if base.scale_factor >= 1.2 else 2))
        return replace(
            base,
            h1_px=new_h1,
            h2_px=new_h2,
            body_px=new_body,
            caption_px=max(12, base.caption_px - 2),
            metric_px=max(28, base.metric_px - 6),
            gap_px=max(10, round(base.gap_px * 0.78)),
            pad_x_px=max(20, round(base.pad_x_px * 0.85)),
            pad_y_px=max(20, round(base.pad_y_px * 0.82)),
        )
    return base


def emit_canvas_scale_css(scale: CanvasTypeScale, *, density: str = "balanced") -> str:
    """Emit zero-raw-hex CSS custom properties and scaled component typography rules."""
    card_pad = max(14, round(24 * scale.scale_factor * (0.82 if density == "compact" else 1.0)))
    metric_pad = max(14, round(20 * scale.scale_factor * (0.80 if density == "compact" else 1.0)))
    top_pad = max(scale.pad_y_px, scale.safe_top_px)
    bot_pad = max(scale.pad_y_px, scale.safe_bottom_px)
    return (
        "<style data-ic-scale=\"1\">\n"
        ".ic-stage-canvas {\n"
        f"  --ic-canvas-scale: {scale.scale_factor:g};\n"
        f"  --ic-h1-size: {scale.h1_px}px;\n"
        f"  --ic-h2-size: {scale.h2_px}px;\n"
        f"  --ic-body-size: {scale.body_px}px;\n"
        f"  --ic-caption-size: {scale.caption_px}px;\n"
        f"  --ic-eyebrow-size: {scale.eyebrow_px}px;\n"
        f"  --ic-metric-size: {scale.metric_px}px;\n"
        f"  --ic-pad-x: {scale.pad_x_px}px;\n"
        f"  --ic-pad-y: {scale.pad_y_px}px;\n"
        f"  --ic-gap: {scale.gap_px}px;\n"
        f"  --ic-card-pad: {card_pad}px;\n"
        f"  --ic-metric-pad: {metric_pad}px;\n"
        f"  padding: {top_pad}px {scale.pad_x_px}px {bot_pad}px {scale.pad_x_px}px;\n"
        "  position: relative;\n"
        "  font-size: var(--ic-body-size);\n"
        "}\n"
        ".ic-stage-eyebrow { font-size: var(--ic-eyebrow-size); line-height: 1.3; }\n"
        ".ic-stage-title { font-size: var(--ic-h1-size); line-height: 1.18; text-wrap: balance; line-break: strict; }\n"
        ".ic-stage-subtitle { font-size: calc(var(--ic-body-size) * 1.02); line-height: 1.48; line-break: strict; }\n"
        ".ic-stage-footer { font-size: var(--ic-caption-size); line-height: 1.3; }\n"
        ".ic-stage-body { gap: var(--ic-gap); }\n"
        ".ic-card, .ic-magic-card, .ic-bento-card { padding: var(--ic-card-pad); }\n"
        ".ic-card-title, .ic-bento-title { font-size: var(--ic-h2-size); line-height: 1.28; text-wrap: balance; line-break: strict; }\n"
        ".ic-card-content, .ic-card-content p, .ic-card-desc, .ic-alert-body, .ic-callout-body, .ic-step-body { "
        "font-size: var(--ic-body-size); line-height: 1.56; line-break: strict; }\n"
        ".ic-card-header .eyebrow, .ic-card-footer, .ic-diagram-caption, .ic-media-caption { font-size: var(--ic-caption-size); }\n"
        ".ic-alert-title, .ic-callout-title, .ic-step-title { font-size: calc(var(--ic-h2-size) * 0.92); line-height: 1.32; }\n"
        ".ic-metric-card { padding: var(--ic-metric-pad); }\n"
        ".ic-metric-label { font-size: var(--ic-caption-size); }\n"
        ".ic-metric-value { font-size: var(--ic-metric-size); font-variant-numeric: tabular-nums; line-height: 1.08; }\n"
        ".ic-metric-delta { font-size: var(--ic-caption-size); font-variant-numeric: tabular-nums; }\n"
        ".ic-table thead th, .ic-table th, .ic-table tbody td, .ic-table td { font-size: calc(var(--ic-body-size) * 0.92); line-height: 1.45; font-variant-numeric: tabular-nums; }\n"
        ".ic-badge, .ic-shiny-badge { font-size: var(--ic-caption-size); }\n"
        ".ic-layer-backdrop { position: absolute; inset: 0; z-index: 0; pointer-events: none; overflow: hidden; }\n"
        ".ic-layer-content { position: relative; z-index: 10; display: flex; flex-direction: column; flex: 1 1 auto; gap: var(--ic-gap); min-height: 0; justify-content: space-between; }\n"
        ".ic-layer-overlay { position: absolute; inset: 0; z-index: 20; pointer-events: none; overflow: hidden; }\n"
        "</style>"
    )


__all__ = [
    "CanvasTypeScale",
    "VALID_DENSITIES",
    "emit_canvas_scale_css",
    "get_canvas_scale",
]
