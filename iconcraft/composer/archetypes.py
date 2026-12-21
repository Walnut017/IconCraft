"""Fourteen orthogonal parameterized scene archetypes for IconCraft middle-layer composition."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import html as html_mod
from typing import TYPE_CHECKING, Any, Callable

from .ir import PageIR
from .typography_guard import balance_zh_headline

if TYPE_CHECKING:
    from ..export.presets import CanvasPreset
    from ..registry import DesignRegistry


@dataclass(frozen=True)
class ArchetypeSpec:
    id: str
    label_zh: str
    description: str
    presets: tuple[str, ...]
    slots: tuple[str, ...]
    balanced_cjk_cap: int
    compact_cjk_cap: int
    max_items: int
    antimonotony_group: str
    is_breathing: bool = False
    supports_vertical_title: bool = False
    tags: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


ARCHETYPES: dict[str, ArchetypeSpec] = {
    "hero-cover": ArchetypeSpec(
        id="hero-cover",
        label_zh="黄金封面页",
        description="Asymmetric 38:62 or vertical calligraphy cover with optional visual anchor and meta pills.",
        presets=("slide-16x9", "poster-a4", "social-3x4", "social-1x1"),
        slots=("hero_title", "subtitle", "meta_pills", "visual"),
        balanced_cjk_cap=90,
        compact_cjk_cap=130,
        max_items=5,
        antimonotony_group="opening",
        is_breathing=True,
        supports_vertical_title=True,
        tags=("cover", "hero", "title", "opening", "封面", "首页", "竖排"),
    ),
    "section-divider": ArchetypeSpec(
        id="section-divider",
        label_zh="章节过渡呼吸页",
        description="Monumental chapter number watermark with clean breathing space and key takeaway.",
        presets=("slide-16x9", "poster-a4"),
        slots=("chapter_num", "title", "takeaway"),
        balanced_cjk_cap=65,
        compact_cjk_cap=95,
        max_items=3,
        antimonotony_group="divider",
        is_breathing=True,
        tags=("divider", "section", "chapter", "breath", "章节", "过渡页"),
    ),
    "executive-kpi": ArchetypeSpec(
        id="executive-kpi",
        label_zh="高管 KPI 数据总览",
        description="Compact top KPI strip paired with primary visual chart/table and supporting insight cards.",
        presets=("slide-16x9", "social-1x1", "poster-a4"),
        slots=("kpis", "primary", "insights"),
        balanced_cjk_cap=420,
        compact_cjk_cap=540,
        max_items=8,
        antimonotony_group="data",
        tags=("kpi", "executive", "metrics", "dashboard", "高管", "指标", "数据"),
    ),
    "bento-asymmetric": ArchetypeSpec(
        id="bento-asymmetric",
        label_zh="非对称 Bento 网格",
        description="12-column editorial bento layout with one hero spotlight tile and supporting tiles.",
        presets=("slide-16x9", "poster-a4", "social-1x1"),
        slots=("hero_tile", "tiles"),
        balanced_cjk_cap=460,
        compact_cjk_cap=600,
        max_items=6,
        antimonotony_group="grid",
        tags=("bento", "grid", "asymmetric", "features", "网格", "特性"),
    ),
    "split-visual": ArchetypeSpec(
        id="split-visual",
        label_zh="图文双栏对照（支持左右翻转）",
        description="Balanced 58:42 split showcasing one hero visual beside 2-4 crisp insight points.",
        presets=("slide-16x9", "social-3x4", "poster-a4"),
        slots=("visual", "points"),
        balanced_cjk_cap=380,
        compact_cjk_cap=500,
        max_items=5,
        antimonotony_group="visual",
        tags=("split", "visual", "two-column", "flip", "图文", "分栏"),
    ),
    "architecture-stage": ArchetypeSpec(
        id="architecture-stage",
        label_zh="架构图主舞台",
        description="Wide stage reserving ~70% area for vector diagram/flowchart plus concise bottom annotation strip.",
        presets=("slide-16x9", "poster-a4"),
        slots=("diagram", "callout_strip"),
        balanced_cjk_cap=320,
        compact_cjk_cap=420,
        max_items=4,
        antimonotony_group="diagram",
        tags=("architecture", "diagram", "flowchart", "stage", "架构图", "流程图"),
    ),
    "comparison-matrix": ArchetypeSpec(
        id="comparison-matrix",
        label_zh="双阵营对比矩阵",
        description="High-contrast A vs B dual panels or structured comparison table bound to theme tokens.",
        presets=("slide-16x9", "poster-a4", "social-3x4"),
        slots=("left_panel", "right_panel", "table"),
        balanced_cjk_cap=500,
        compact_cjk_cap=650,
        max_items=8,
        antimonotony_group="compare",
        tags=("comparison", "matrix", "versus", "table", "对比", "矩阵"),
    ),
    "timeline-roadmap": ArchetypeSpec(
        id="timeline-roadmap",
        label_zh="时间轴路线图",
        description="Horizontal milestone rail on widescreen canvases, vertical spine on portrait canvases.",
        presets=("slide-16x9", "mobile-9x16", "poster-a4"),
        slots=("milestones",),
        balanced_cjk_cap=420,
        compact_cjk_cap=540,
        max_items=6,
        antimonotony_group="flow",
        tags=("timeline", "roadmap", "milestone", "时间轴", "路线图"),
    ),
    "process-chevron": ArchetypeSpec(
        id="process-chevron",
        label_zh="阶段推进流程",
        description="Equal-height multi-step flow strip with directional chevrons and optional summary bar.",
        presets=("slide-16x9", "poster-a4"),
        slots=("steps", "summary_callout"),
        balanced_cjk_cap=400,
        compact_cjk_cap=520,
        max_items=6,
        antimonotony_group="flow",
        tags=("process", "steps", "chevron", "workflow", "流程", "步骤"),
    ),
    "quote-manifesto": ArchetypeSpec(
        id="quote-manifesto",
        label_zh="金句宣言页",
        description="Expressive oversized quotation or vertical calligraphy manifesto with generous breathing margin.",
        presets=("slide-16x9", "social-3x4", "social-1x1", "poster-a4"),
        slots=("quote", "attribution", "context"),
        balanced_cjk_cap=140,
        compact_cjk_cap=190,
        max_items=3,
        antimonotony_group="breath",
        is_breathing=True,
        supports_vertical_title=True,
        tags=("quote", "manifesto", "calligraphy", "金句", "宣言"),
    ),
    "editorial-magazine": ArchetypeSpec(
        id="editorial-magazine",
        label_zh="杂志长图文排版",
        description="Fluid editorial article flow combining lead paragraph, prose sections, pull quotes, and figures.",
        presets=("wechat-article", "doc-a4", "poster-a4"),
        slots=("lead", "sections", "pullquote", "figure"),
        balanced_cjk_cap=99999,
        compact_cjk_cap=99999,
        max_items=999,
        antimonotony_group="editorial",
        tags=("editorial", "magazine", "article", "wechat", "杂志", "长文", "公众号"),
    ),
    "social-card-cover": ArchetypeSpec(
        id="social-card-cover",
        label_zh="小红书 3:4 爆款封面",
        description="High-legibility social cover with >=64px hook headline and locked top/bottom HUD safe zones.",
        presets=("social-3x4", "mobile-9x16"),
        slots=("hook_headline", "sub_badge", "hero_visual", "bottom_tag"),
        balanced_cjk_cap=72,
        compact_cjk_cap=96,
        max_items=4,
        antimonotony_group="social-cover",
        is_breathing=True,
        tags=("social", "xiaohongshu", "cover", "3x4", "小红书", "封面"),
    ),
    "social-listicle": ArchetypeSpec(
        id="social-listicle",
        label_zh="小红书干货清单页",
        description="Numbered vertical card stack (max 5 items) optimized for mobile swiping and auto-pagination.",
        presets=("social-3x4", "mobile-9x16"),
        slots=("items", "takeaway_box"),
        balanced_cjk_cap=360,
        compact_cjk_cap=450,
        max_items=5,
        antimonotony_group="social-body",
        tags=("social", "listicle", "carousel", "xiaohongshu", "清单", "干货"),
    ),
    "gov-redhead-official": ArchetypeSpec(
        id="gov-redhead-official",
        label_zh="GB/T 9704-2012 红头公文",
        description="Chinese official document layout (156x225mm print area, 22pt title, 16pt fangsong, 28pt leading, crimson star rule).",
        presets=("doc-a4", "poster-a4"),
        slots=("issuer", "doc_no", "title", "addressee", "paragraphs", "signoff", "seal"),
        balanced_cjk_cap=99999,
        compact_cjk_cap=99999,
        max_items=999,
        antimonotony_group="official",
        is_breathing=True,
        tags=("gov", "official", "gb9704", "redhead", "document", "公文", "红头", "国标"),
    ),
}


def get_archetype(archetype_id: str) -> ArchetypeSpec:
    key = str(archetype_id or "").strip().lower()
    if key not in ARCHETYPES:
        raise ValueError(
            f"Unknown archetype {archetype_id!r}. Available: {', '.join(ARCHETYPES.keys())}"
        )
    return ARCHETYPES[key]


def list_archetypes(*, preset: str | None = None) -> list[dict[str, Any]]:
    rows = list(ARCHETYPES.values())
    if preset:
        p_key = preset.strip().lower()
        rows = [a for a in rows if p_key in a.presets]
    return [a.to_dict() for a in rows]


def _esc(val: Any) -> str:
    return html_mod.escape("" if val is None else str(val), quote=True)


def _node_attrs(node: dict[str, Any]) -> str:
    nid = _esc(node.get("node_id", ""))
    role = _esc(node.get("role", "content"))
    parts = []
    if nid:
        parts.append(f'data-ic-node="{nid}"')
    if role:
        parts.append(f'data-ic-role="{role}"')
    return (" " + " ".join(parts)) if parts else ""


def _flatten_all_nodes(l1_slots: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for v in l1_slots.values():
        if isinstance(v, list):
            for item in v:
                if isinstance(item, dict):
                    out.append(item)
    return out


def _render_headline_lines(text: str, *, max_units: float = 16.0) -> str:
    lines = balance_zh_headline(text, max_units=max_units)
    return "<br>".join(_esc(ln) for ln in lines)


def _render_single(
    node: dict[str, Any],
    *,
    theme: Any,
    registry: DesignRegistry,
    resolved_shapes: dict[str, str],
    render_block_fn: Callable[..., str],
) -> str:
    raw = render_block_fn(node, theme=theme, registry=registry, resolved_shapes=resolved_shapes)
    nid = str(node.get("node_id") or "")
    role = str(node.get("role") or "content")
    if nid or role:
        return f'<div class="ic-node-wrap" data-ic-node="{_esc(nid)}" data-ic-role="{_esc(role)}">{raw}</div>'
    return raw


def _auto_bucket_executive_kpi(nodes: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    kpis: list[dict[str, Any]] = []
    primary: list[dict[str, Any]] = []
    insights: list[dict[str, Any]] = []
    for n in nodes:
        bt = str(n.get("type", "")).lower()
        if bt == "grid" and all(str(c.get("type", "")).lower() == "metric_card" for c in (n.get("items") or [])):
            kpis.extend(n.get("items") or [])
        elif bt == "metric_card":
            kpis.append(n)
        elif bt in ("chart", "diagram", "table", "media"):
            primary.append(n)
        else:
            insights.append(n)
    return kpis, primary, insights


def emit_archetype_css() -> str:
    """Emit zero-raw-hex CSS for all 14 orthogonal scene archetypes."""
    return (
        "<style data-ic-archetypes=\"1\">\n"
        ".ic-node-wrap { min-width: 0; min-height: 0; display: flex; flex-direction: column; }\n"
        ".ic-node-wrap > * { flex: 1 1 auto; }\n"
        # 1. hero-cover
        ".ic-arch-hero-cover { flex: 1 1 auto; display: grid; grid-template-columns: minmax(0, 1.45fr) minmax(0, 1fr); gap: calc(var(--ic-gap) * 1.4); align-items: center; min-height: 0; }\n"
        ".ic-arch-hero-cover.is-single { grid-template-columns: minmax(0, 1fr); justify-items: start; }\n"
        ".ic-arch-hero-cover.is-vertical { grid-template-columns: minmax(0, 1fr) auto; align-items: center; }\n"
        ".ic-arch-hero-copy { display: flex; flex-direction: column; gap: calc(var(--ic-gap) * 0.75); min-width: 0; }\n"
        ".ic-arch-hero-title { font-family: var(--font-display); font-size: calc(var(--ic-h1-size) * 1.55); font-weight: 800; line-height: 1.12; margin: 0; color: var(--ink-primary); text-wrap: balance; line-break: strict; }\n"
        ".ic-arch-vertical-title { font-family: var(--font-display); font-size: calc(var(--ic-h1-size) * 1.65); line-height: 1.25; writing-mode: vertical-rl; text-orientation: upright; letter-spacing: 0.14em; margin: 0; color: var(--ink-primary); max-height: 720px; }\n"
        ".ic-arch-hero-sub { font-size: calc(var(--ic-body-size) * 1.16); line-height: 1.55; color: var(--ink-secondary); margin: 0; max-width: 40ch; text-wrap: pretty; line-break: strict; }\n"
        ".ic-arch-meta-pills { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 8px; }\n"
        ".ic-arch-hero-visual { display: flex; align-items: center; justify-content: center; min-width: 0; }\n"
        # 2. section-divider
        ".ic-arch-section-divider { flex: 1 1 auto; display: flex; flex-direction: column; justify-content: center; align-items: flex-start; gap: 20px; position: relative; }\n"
        ".ic-arch-chapter-num { font-family: var(--font-display); font-size: calc(var(--ic-h1-size) * 3.1); line-height: 0.92; font-weight: 800; color: var(--brand-primary); opacity: 0.20; letter-spacing: -0.04em; }\n"
        ".ic-arch-divider-title { font-family: var(--font-heading, var(--font-display)); font-size: calc(var(--ic-h1-size) * 1.4); font-weight: 800; margin: 0; color: var(--ink-primary); line-height: 1.15; }\n"
        ".ic-arch-divider-takeaway { font-size: calc(var(--ic-body-size) * 1.15); color: var(--ink-secondary); margin: 0; max-width: 48ch; line-height: 1.55; }\n"
        # 3. executive-kpi
        ".ic-arch-kpi-grid { display: grid; gap: var(--ic-gap); align-items: stretch; flex: 0 0 auto; }\n"
        ".ic-arch-kpi-main { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr); gap: var(--ic-gap); align-items: stretch; flex: 1 1 auto; min-height: 0; }\n"
        ".ic-arch-kpi-main.is-single { grid-template-columns: minmax(0, 1fr); }\n"
        ".ic-arch-kpi-insights { display: flex; flex-direction: column; gap: var(--ic-gap); min-width: 0; }\n"
        ".ic-arch-kpi-insights > .ic-node-wrap { flex: 1 1 0; }\n"
        # 4. bento-asymmetric
        ".ic-arch-bento { flex: 1 1 auto; display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); grid-auto-rows: minmax(0, 1fr); gap: var(--ic-gap); align-items: stretch; min-height: 0; }\n"
        ".ic-arch-bento-hero { grid-column: span 6; grid-row: span 2; display: flex; flex-direction: column; min-width: 0; min-height: 0; }\n"
        ".ic-arch-bento-hero > .ic-node-wrap, .ic-arch-bento-tile > .ic-node-wrap, .ic-arch-bento-tile-wide > .ic-node-wrap { flex: 1 1 auto; }\n"
        ".ic-arch-bento-tile { grid-column: span 3; display: flex; flex-direction: column; min-width: 0; min-height: 0; }\n"
        ".ic-arch-bento-tile-wide { grid-column: span 6; display: flex; flex-direction: column; min-width: 0; min-height: 0; }\n"
        # 5. split-visual
        ".ic-arch-split { flex: 1 1 auto; display: grid; grid-template-columns: minmax(0, 1.38fr) minmax(0, 1fr); gap: calc(var(--ic-gap) * 1.2); align-items: center; min-height: 0; }\n"
        ".ic-arch-split.is-flip { grid-template-columns: minmax(0, 1fr) minmax(0, 1.38fr); }\n"
        ".ic-arch-split.is-portrait { grid-template-columns: minmax(0, 1fr); align-content: start; }\n"
        ".ic-arch-split-col { display: flex; flex-direction: column; gap: var(--ic-gap); min-width: 0; }\n"
        # 6. architecture-stage
        ".ic-arch-stage { flex: 1 1 auto; display: flex; flex-direction: column; gap: var(--ic-gap); min-height: 0; }\n"
        ".ic-arch-stage-diagram { flex: 1 1 70%; display: flex; align-items: center; justify-content: center; background: var(--surface-bg); border: 1px solid var(--border-hairline); border-radius: var(--radius-card); padding: calc(var(--ic-card-pad) * 0.7); min-height: 0; overflow: hidden; }\n"
        ".ic-arch-stage-strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(0, 1fr)); gap: var(--ic-gap); flex: 0 0 auto; }\n"
        # 7. comparison-matrix
        ".ic-arch-compare-pair { flex: 1 1 auto; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: calc(var(--ic-gap) * 1.2); align-items: stretch; }\n"
        ".ic-arch-compare-panel { background: var(--surface-bg); border: 1px solid var(--border-hairline); border-radius: var(--radius-card); padding: var(--ic-card-pad); display: flex; flex-direction: column; gap: calc(var(--ic-gap) * 0.65); border-top: 6px solid var(--brand-primary); }\n"
        ".ic-arch-compare-panel > .ic-node-wrap { flex: 1 1 auto; }\n"
        ".ic-arch-compare-panel.is-b { border-top-color: var(--brand-secondary); }\n"
        # 8. timeline-roadmap
        ".ic-arch-timeline-h { flex: 1 1 auto; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: var(--ic-gap); align-items: center; position: relative; }\n"
        ".ic-arch-timeline-h::before { content: ''; position: absolute; left: 0; right: 0; top: 50%; height: 3px; background: var(--border-hairline); z-index: 0; }\n"
        ".ic-arch-milestone { position: relative; z-index: 1; background: var(--surface-bg); border: 1px solid var(--border-hairline); border-radius: var(--radius-card); padding: var(--ic-card-pad); display: flex; flex-direction: column; gap: 10px; }\n"
        ".ic-arch-milestone-dot { width: 16px; height: 16px; border-radius: 999px; background: var(--brand-primary); display: inline-block; margin-bottom: 4px; }\n"
        ".ic-arch-timeline-v { flex: 1 1 auto; display: flex; flex-direction: column; gap: var(--ic-gap); border-left: 3px solid var(--border-hairline); padding-left: 28px; justify-content: center; }\n"
        # 9. process-chevron
        ".ic-arch-process { flex: 1 1 auto; display: flex; flex-direction: column; justify-content: center; gap: calc(var(--ic-gap) * 1.1); }\n"
        ".ic-arch-process-row { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: var(--ic-gap); align-items: stretch; }\n"
        ".ic-arch-process-step { background: var(--surface-bg); border: 1px solid var(--border-hairline); border-radius: var(--radius-card); padding: var(--ic-card-pad); display: flex; flex-direction: column; gap: 12px; position: relative; border-left: 5px solid var(--brand-primary); }\n"
        ".ic-arch-step-num { display: inline-flex; align-items: center; justify-content: center; align-self: flex-start; min-width: 48px; padding: 2px 12px; border-radius: 999px; background: var(--brand-primary); color: var(--ink-on-accent); font-family: var(--font-mono-num); font-size: calc(var(--ic-h2-size) * 0.85); font-weight: 800; line-height: 1.3; font-variant-numeric: tabular-nums; }\n"
        # 10. quote-manifesto
        ".ic-arch-quote { flex: 1 1 auto; display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; gap: 24px; padding: 0 48px; }\n"
        ".ic-arch-quote-mark { font-family: var(--font-display); font-size: calc(var(--ic-h1-size) * 2.4); line-height: 0.5; color: var(--brand-primary); opacity: 0.35; }\n"
        ".ic-arch-quote-text { font-family: var(--font-display); font-size: calc(var(--ic-h1-size) * 1.15); line-height: 1.4; color: var(--ink-primary); margin: 0; max-width: 28ch; text-wrap: balance; line-break: strict; }\n"
        ".ic-arch-quote-attr { font-size: var(--ic-body-size); color: var(--ink-secondary); margin: 0; }\n"
        # 11. editorial-magazine
        ".ic-arch-editorial { display: flex; flex-direction: column; gap: var(--ic-gap); }\n"
        ".ic-arch-editorial-lead { font-size: calc(var(--ic-body-size) * 1.2); line-height: 1.72; color: var(--ink-primary); border-left: 4px solid var(--brand-primary); padding-left: 18px; margin: 0; }\n"
        ".ic-arch-editorial-pull { font-family: var(--font-display); font-size: calc(var(--ic-h2-size) * 1.2); line-height: 1.5; color: var(--brand-primary); text-align: center; padding: 20px 24px; border-top: 1px solid var(--border-hairline); border-bottom: 1px solid var(--border-hairline); margin: 8px 0; }\n"
        # 12. social-card-cover
        ".ic-arch-social-cover { flex: 1 1 auto; display: flex; flex-direction: column; justify-content: space-between; align-items: flex-start; gap: 28px; padding: 12px 0; }\n"
        ".ic-arch-social-cover .ic-badge { font-size: 26px; padding: 10px 24px; }\n"
        ".ic-arch-social-hook { font-family: var(--font-display); font-size: 88px; font-weight: 800; line-height: 1.18; color: var(--ink-primary); margin: 0; text-wrap: balance; line-break: strict; }\n"
        ".ic-arch-social-cover .ic-arch-hero-sub { font-size: 34px; line-height: 1.5; max-width: 24ch; }\n"
        ".ic-arch-social-visual { width: 100%; flex: 1 1 auto; display: flex; align-items: center; justify-content: center; min-height: 0; }\n"
        ".ic-arch-social-tag { font-size: 26px; font-weight: 700; color: var(--ink-muted-canvas, var(--ink-secondary)); letter-spacing: 0.04em; padding-top: 20px; border-top: 2px solid var(--border-hairline); width: 100%; }\n"
        # 13. social-listicle
        ".ic-arch-listicle { flex: 1 1 auto; display: flex; flex-direction: column; gap: var(--ic-gap); justify-content: flex-start; }\n"
        ".ic-arch-listicle-item { display: grid; grid-template-columns: 56px minmax(0, 1fr); gap: 18px; align-items: start; background: var(--surface-bg); border: 1px solid var(--border-hairline); border-radius: var(--radius-card); padding: var(--ic-card-pad); }\n"
        ".ic-arch-listicle-idx { width: 52px; height: 52px; border-radius: 999px; background: var(--brand-primary); color: var(--ink-on-accent); font-family: var(--font-mono-num); font-size: 24px; font-weight: 800; display: flex; align-items: center; justify-content: center; font-variant-numeric: tabular-nums; }\n"
        ".ic-arch-listicle-title { font-family: var(--font-heading, var(--font-display)); font-size: var(--ic-h2-size); font-weight: 700; margin: 0 0 8px; color: var(--ink-primary); line-height: 1.28; }\n"
        ".ic-arch-listicle-body { font-size: var(--ic-body-size); line-height: 1.56; color: var(--ink-secondary); margin: 0; }\n"
        # 14. gov-redhead-official (GB/T 9704-2012 strict print area 156mm x 225mm; scaled cleanly on poster-a4)
        ".ic-arch-gov { --ic-gov-scale: 1; width: calc(156mm * var(--ic-gov-scale)); max-width: 100%; margin: 0 auto; color: var(--ink-primary); position: relative; font-family: var(--font-body); }\n"
        '.ic-stage-canvas[data-ic-preset="poster-a4"] .ic-arch-gov { --ic-gov-scale: 1.54; }\n'
        ".ic-arch-gov-issuer { font-family: var(--font-display); font-size: calc(32pt * var(--ic-gov-scale)); font-weight: 700; color: var(--brand-primary); text-align: center; letter-spacing: 0.14em; margin: calc(12pt * var(--ic-gov-scale)) 0 calc(26pt * var(--ic-gov-scale)); line-height: 1.2; }\n"
        ".ic-arch-gov-docno { font-family: var(--font-body); font-size: calc(16pt * var(--ic-gov-scale)); text-align: center; color: var(--ink-primary); margin: 0 0 calc(4mm * var(--ic-gov-scale)); }\n"
        ".ic-arch-gov-rule { position: relative; height: calc(2.2pt * var(--ic-gov-scale)); background: var(--brand-primary); margin: 0 0 calc(28pt * var(--ic-gov-scale)); }\n"
        ".ic-arch-gov-star { position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); background: var(--canvas-bg); color: var(--brand-primary); font-size: calc(16pt * var(--ic-gov-scale)); padding: 0 calc(10pt * var(--ic-gov-scale)); line-height: 1; }\n"
        ".ic-arch-gov-title { font-family: var(--font-heading, var(--font-display)); font-size: calc(22pt * var(--ic-gov-scale)); font-weight: 700; text-align: center; line-height: calc(30pt * var(--ic-gov-scale)); margin: 0 0 calc(22pt * var(--ic-gov-scale)); color: var(--ink-primary); text-wrap: balance; line-break: strict; }\n"
        ".ic-arch-gov-addressee { font-size: calc(16pt * var(--ic-gov-scale)); line-height: calc(28pt * var(--ic-gov-scale)); margin: 0 0 calc(4pt * var(--ic-gov-scale)); text-align: left; }\n"
        ".ic-arch-gov-p { font-size: calc(16pt * var(--ic-gov-scale)); line-height: calc(28pt * var(--ic-gov-scale)); margin: 0; text-indent: 2em; text-align: justify; line-break: strict; }\n"
        ".ic-arch-gov-signoff { margin-top: calc(38pt * var(--ic-gov-scale)); text-align: right; font-size: calc(16pt * var(--ic-gov-scale)); line-height: calc(28pt * var(--ic-gov-scale)); padding-right: 4em; position: relative; }\n"
        ".ic-arch-gov-seal-slot { position: absolute; right: calc(12pt * var(--ic-gov-scale)); top: calc(-22pt * var(--ic-gov-scale)); width: calc(118px * var(--ic-gov-scale)); height: calc(118px * var(--ic-gov-scale)); opacity: 0.88; pointer-events: none; }\n"
        "</style>"
    )


def render_archetype_body(
    page: PageIR,
    *,
    preset: CanvasPreset,
    theme: Any,
    registry: DesignRegistry,
    resolved_shapes: dict[str, str],
    render_block_fn: Callable[..., str],
) -> tuple[str, bool]:
    """Render a PageIR's L1 content using its archetype.

    Returns ``(html, suppresses_standard_header)`` so full-bleed covers, dividers,
    quotes, social covers, and GB/T 9704 redhead documents control their own title placement.
    """
    arch_id = page.archetype
    slots = page.l1_slots or {}
    all_nodes = _flatten_all_nodes(slots)

    def _r(n: dict[str, Any]) -> str:
        return _render_single(
            n, theme=theme, registry=registry, resolved_shapes=resolved_shapes, render_block_fn=render_block_fn
        )

    if arch_id == "hero-cover":
        title_node = (slots.get("hero_title") or [{}])[0]
        title_txt = str(title_node.get("text") or title_node.get("title") or page.header.get("title") or "")
        sub_node = (slots.get("subtitle") or [{}])[0]
        sub_txt = str(sub_node.get("text") or page.header.get("subtitle") or "")
        eyebrow = str(title_node.get("eyebrow") or page.header.get("eyebrow") or "")
        pills = slots.get("meta_pills") or []
        visuals = slots.get("visual") or [n for n in all_nodes if str(n.get("type", "")).lower() in ("chart", "diagram", "media", "shape")]
        pills_html = "".join(
            f'<span class="ic-badge ic-badge-outline"{_node_attrs(p)}>{_esc(p.get("text") or p.get("label") or "")}</span>'
            for p in pills
        )
        is_vert = bool(page.extra.get("vertical_title") or title_node.get("vertical"))
        if is_vert:
            cls = "ic-arch-hero-cover is-vertical"
            title_html = f'<h1 class="ic-arch-vertical-title"{_node_attrs(title_node)}>{_esc(title_txt)}</h1>'
            copy_html = (
                '<div class="ic-arch-hero-copy">'
                + (f'<p class="ic-stage-eyebrow">{_esc(eyebrow)}</p>' if eyebrow else "")
                + (f'<p class="ic-arch-hero-sub">{_esc(sub_txt)}</p>' if sub_txt else "")
                + (f'<div class="ic-arch-meta-pills">{pills_html}</div>' if pills_html else "")
                + (f'<div class="ic-arch-hero-visual">{_r(visuals[0])}</div>' if visuals else "")
                + "</div>"
            )
            return f'<section class="{cls}">{copy_html}{title_html}</section>', True
        cls = "ic-arch-hero-cover" if visuals else "ic-arch-hero-cover is-single"
        copy_html = (
            '<div class="ic-arch-hero-copy">'
            + (f'<p class="ic-stage-eyebrow">{_esc(eyebrow)}</p>' if eyebrow else "")
            + f'<h1 class="ic-arch-hero-title"{_node_attrs(title_node)}>{_render_headline_lines(title_txt, max_units=14)}</h1>'
            + (f'<p class="ic-arch-hero-sub">{_esc(sub_txt)}</p>' if sub_txt else "")
            + (f'<div class="ic-arch-meta-pills">{pills_html}</div>' if pills_html else "")
            + "</div>"
        )
        vis_html = f'<div class="ic-arch-hero-visual">{_r(visuals[0])}</div>' if visuals else ""
        return f'<section class="{cls}">{copy_html}{vis_html}</section>', True

    if arch_id == "section-divider":
        c_node = (slots.get("chapter_num") or [{}])[0]
        c_num = str(c_node.get("text") or page.extra.get("chapter_num") or "01")
        t_node = (slots.get("title") or [{}])[0]
        t_txt = str(t_node.get("text") or t_node.get("title") or page.header.get("title") or "")
        tk_node = (slots.get("takeaway") or [{}])[0]
        tk_txt = str(tk_node.get("text") or tk_node.get("body") or page.header.get("subtitle") or "")
        return (
            '<section class="ic-arch-section-divider">'
            f'<div class="ic-arch-chapter-num"{_node_attrs(c_node)}>{_esc(c_num)}</div>'
            f'<h1 class="ic-arch-divider-title"{_node_attrs(t_node)}>{_render_headline_lines(t_txt, max_units=15)}</h1>'
            + (f'<p class="ic-arch-divider-takeaway"{_node_attrs(tk_node)}>{_esc(tk_txt)}</p>' if tk_txt else "")
            + "</section>",
            True,
        )

    if arch_id == "executive-kpi":
        kpis = list(slots.get("kpis") or [])
        primary = list(slots.get("primary") or [])
        insights = list(slots.get("insights") or slots.get("secondary") or [])
        if not (kpis or primary or insights):
            kpis, primary, insights = _auto_bucket_executive_kpi(all_nodes)
        parts: list[str] = []
        if kpis:
            cols = min(4, max(1, len(kpis)))
            parts.append(
                f'<div class="ic-arch-kpi-grid" style="grid-template-columns:repeat({cols},minmax(0,1fr));">'
                + "".join(_r(k) for k in kpis)
                + "</div>"
            )
        if primary or insights:
            cls = "ic-arch-kpi-main" if (primary and insights) else "ic-arch-kpi-main is-single"
            p_html = "".join(_r(p) for p in primary)
            i_html = f'<div class="ic-arch-kpi-insights">{"".join(_r(it) for it in insights)}</div>' if insights else ""
            parts.append(f'<div class="{cls}">{p_html}{i_html}</div>')
        return "\n".join(parts), False

    if arch_id == "bento-asymmetric":
        heroes = list(slots.get("hero_tile") or [])
        tiles = list(slots.get("tiles") or [])
        if not heroes and not tiles and all_nodes:
            # Fault-tolerant: unpack single grid node or promote first node
            flat = []
            for n in all_nodes:
                if str(n.get("type", "")).lower() == "grid":
                    flat.extend(n.get("items") or n.get("blocks") or [])
                else:
                    flat.append(n)
            heroes = flat[:1]
            tiles = flat[1:]
        items_html: list[str] = []
        if heroes:
            items_html.append(f'<div class="ic-arch-bento-hero">{_r(heroes[0])}</div>')
        for idx, tile in enumerate(tiles):
            n = len(tiles)
            if n <= 2 or (n == 3 and idx == 2):
                cls = "ic-arch-bento-tile-wide"
            elif n >= 5 and idx >= 4:
                cls = "ic-arch-bento-tile-wide" if (n - 4) <= 2 else "ic-arch-bento-tile"
            else:
                cls = "ic-arch-bento-tile"
            items_html.append(f'<div class="{cls}">{_r(tile)}</div>')
        return f'<section class="ic-arch-bento">{"".join(items_html)}</section>', False

    if arch_id == "split-visual":
        visuals = list(slots.get("visual") or [])
        points = list(slots.get("points") or [])
        if not visuals and not points:
            for n in all_nodes:
                if str(n.get("type", "")).lower() in ("chart", "diagram", "media", "shape", "table") and not visuals:
                    visuals.append(n)
                else:
                    points.append(n)
        is_portrait = preset.height > preset.width if preset.is_fixed_height else False
        flip = bool(page.extra.get("flip"))
        cls = "ic-arch-split is-portrait" if is_portrait else ("ic-arch-split is-flip" if flip else "ic-arch-split")
        v_col = f'<div class="ic-arch-split-col">{"".join(_r(v) for v in visuals)}</div>'
        p_col = f'<div class="ic-arch-split-col">{"".join(_r(pt) for pt in points)}</div>'
        return f'<section class="{cls}">{p_col + v_col if (flip and not is_portrait) else v_col + p_col}</section>', False

    if arch_id == "architecture-stage":
        diagrams = list(slots.get("diagram") or [])
        strips = list(slots.get("callout_strip") or [])
        if not diagrams and not strips:
            for n in all_nodes:
                if str(n.get("type", "")).lower() in ("diagram", "chart", "media") and not diagrams:
                    diagrams.append(n)
                else:
                    strips.append(n)
        d_html = f'<div class="ic-arch-stage-diagram">{"".join(_r(d) for d in diagrams)}</div>' if diagrams else ""
        s_html = f'<div class="ic-arch-stage-strip">{"".join(_r(s) for s in strips)}</div>' if strips else ""
        return f'<section class="ic-arch-stage">{d_html}{s_html}</section>', False

    if arch_id == "comparison-matrix":
        tables = list(slots.get("table") or [])
        left_p = list(slots.get("left_panel") or [])
        right_p = list(slots.get("right_panel") or [])
        if tables:
            return "".join(_r(tb) for tb in tables), False
        if not left_p and not right_p and all_nodes:
            left_p = all_nodes[:1]
            right_p = all_nodes[1:2]
        def _panel_html(nodes: list[dict[str, Any]], cls_extra: str) -> str:
            if not nodes:
                return ""
            return f'<div class="ic-arch-compare-panel {cls_extra}">{"".join(_r(n) for n in nodes)}</div>'
        return f'<section class="ic-arch-compare-pair">{_panel_html(left_p, "is-a")}{_panel_html(right_p, "is-b")}</section>', False

    if arch_id == "timeline-roadmap":
        milestones = list(slots.get("milestones") or [])
        if not milestones:
            for n in all_nodes:
                if str(n.get("type", "")).lower() in ("timeline", "steps"):
                    milestones.extend(n.get("items") or n.get("steps") or [])
                else:
                    milestones.append(n)
        is_portrait = preset.height > preset.width if preset.is_fixed_height else False
        cls = "ic-arch-timeline-v" if is_portrait else "ic-arch-timeline-h"
        cards = []
        for idx, ms in enumerate(milestones, 1):
            label = str(ms.get("date") or ms.get("step") or f"M{idx}")
            title = str(ms.get("title") or "")
            body = str(ms.get("body") or ms.get("desc") or "")
            cards.append(
                f'<article class="ic-arch-milestone"{_node_attrs(ms)}>'
                '<span class="ic-arch-milestone-dot" aria-hidden="true"></span>'
                f'<div class="ic-arch-step-num">{_esc(label)}</div>'
                f'<h3 class="ic-card-title">{_esc(title)}</h3>'
                + (f'<p class="ic-card-content">{_esc(body)}</p>' if body else "")
                + "</article>"
            )
        return f'<section class="{cls}">{"".join(cards)}</section>', False

    if arch_id == "process-chevron":
        steps = list(slots.get("steps") or [])
        summary = list(slots.get("summary_callout") or [])
        if not steps:
            for n in all_nodes:
                if str(n.get("type", "")).lower() in ("steps", "timeline"):
                    steps.extend(n.get("steps") or n.get("items") or [])
                elif str(n.get("type", "")).lower() in ("callout", "alert"):
                    summary.append(n)
                else:
                    steps.append(n)
        cards = []
        for idx, st in enumerate(steps, 1):
            num = str(st.get("step") or f"{idx:02d}")
            title = str(st.get("title") or "")
            body = str(st.get("body") or st.get("desc") or "")
            cards.append(
                f'<article class="ic-arch-process-step"{_node_attrs(st)}>'
                f'<div class="ic-arch-step-num">{_esc(num)}</div>'
                f'<h3 class="ic-card-title">{_esc(title)}</h3>'
                + (f'<p class="ic-card-content">{_esc(body)}</p>' if body else "")
                + "</article>"
            )
        sum_html = "".join(_r(s) for s in summary)
        return f'<section class="ic-arch-process"><div class="ic-arch-process-row">{"".join(cards)}</div>{sum_html}</section>', False

    if arch_id == "quote-manifesto":
        q_node = (slots.get("quote") or [{}])[0]
        q_txt = str(q_node.get("text") or q_node.get("quote") or page.header.get("title") or "")
        a_node = (slots.get("attribution") or [{}])[0]
        a_txt = str(a_node.get("text") or a_node.get("attribution") or page.header.get("subtitle") or "")
        c_node = (slots.get("context") or [{}])[0]
        c_txt = str(c_node.get("text") or c_node.get("context") or "")
        if page.extra.get("vertical_title"):
            return (
                '<section class="ic-arch-quote">'
                f'<p class="ic-arch-vertical-title"{_node_attrs(q_node)}>{_esc(q_txt)}</p>'
                + (f'<p class="ic-arch-quote-attr"{_node_attrs(a_node)}>—— {_esc(a_txt)}</p>' if a_txt else "")
                + "</section>",
                True,
            )
        return (
            '<section class="ic-arch-quote">'
            '<div class="ic-arch-quote-mark" aria-hidden="true">“</div>'
            f'<blockquote class="ic-arch-quote-text"{_node_attrs(q_node)}>{_render_headline_lines(q_txt, max_units=18)}</blockquote>'
            + (f'<p class="ic-arch-quote-attr"{_node_attrs(a_node)}>—— {_esc(a_txt)}</p>' if a_txt else "")
            + (f'<p class="ic-stage-eyebrow"{_node_attrs(c_node)}>{_esc(c_txt)}</p>' if c_txt else "")
            + "</section>",
            True,
        )

    if arch_id == "editorial-magazine":
        parts = []
        for ld in slots.get("lead") or ():
            parts.append(f'<p class="ic-arch-editorial-lead"{_node_attrs(ld)}>{_esc(ld.get("text") or ld.get("body") or "")}</p>')
        for sec in slots.get("sections") or slots.get("blocks") or ():
            parts.append(_r(sec))
        for pq in slots.get("pullquote") or ():
            parts.append(f'<blockquote class="ic-arch-editorial-pull"{_node_attrs(pq)}>{_esc(pq.get("text") or pq.get("quote") or "")}</blockquote>')
        for fg in slots.get("figure") or ():
            parts.append(_r(fg))
        return f'<article class="ic-arch-editorial">{"".join(parts)}</article>', False

    if arch_id == "social-card-cover":
        h_node = (slots.get("hook_headline") or [{}])[0]
        h_txt = str(h_node.get("text") or h_node.get("title") or page.header.get("title") or "")
        b_node = (slots.get("sub_badge") or [{}])[0]
        b_txt = str(b_node.get("text") or page.header.get("eyebrow") or "")
        vis = list(slots.get("hero_visual") or [])
        tag_node = (slots.get("bottom_tag") or [{}])[0]
        tag_txt = str(tag_node.get("text") or page.footer or "")
        sub_txt = page.header.get("subtitle", "")
        return (
            '<section class="ic-arch-social-cover">'
            + (f'<span class="ic-badge ic-badge-solid"{_node_attrs(b_node)}>{_esc(b_txt)}</span>' if b_txt else "")
            + f'<h1 class="ic-arch-social-hook"{_node_attrs(h_node)}>{_render_headline_lines(h_txt, max_units=10)}</h1>'
            + (f'<p class="ic-arch-hero-sub">{_esc(sub_txt)}</p>' if sub_txt else "")
            + (f'<div class="ic-arch-social-visual">{_r(vis[0])}</div>' if vis else "")
            + (f'<div class="ic-arch-social-tag"{_node_attrs(tag_node)}>{_esc(tag_txt)}</div>' if tag_txt else "")
            + "</section>",
            True,
        )

    if arch_id == "social-listicle":
        items = list(slots.get("items") or [])
        if not items:
            for n in all_nodes:
                if str(n.get("type", "")).lower() == "grid":
                    items.extend(n.get("items") or [])
                elif str(n.get("type", "")).lower() not in ("callout", "alert"):
                    items.append(n)
        rows_html = []
        for idx, it in enumerate(items, 1):
            label = str(it.get("step") or f"{idx:02d}")
            title = str(it.get("title") or "")
            body = str(it.get("body") or it.get("text") or "")
            rows_html.append(
                f'<article class="ic-arch-listicle-item"{_node_attrs(it)}>'
                f'<div class="ic-arch-listicle-idx">{_esc(label)}</div>'
                f'<div><h3 class="ic-arch-listicle-title">{_esc(title)}</h3>'
                + (f'<p class="ic-arch-listicle-body">{_esc(body)}</p>' if body else "")
                + "</div></article>"
            )
        takeaway = "".join(_r(tk) for tk in (slots.get("takeaway_box") or ()))
        return f'<section class="ic-arch-listicle">{"".join(rows_html)}{takeaway}</section>', False

    if arch_id == "gov-redhead-official":
        issuer = str(((slots.get("issuer") or [{}])[0]).get("text") or "机关发文单位")
        doc_no = str(((slots.get("doc_no") or [{}])[0]).get("text") or "〔2026〕1 号")
        g_title = str(((slots.get("title") or [{}])[0]).get("text") or page.header.get("title") or "")
        addressee = str(((slots.get("addressee") or [{}])[0]).get("text") or "")
        paras = list(slots.get("paragraphs") or [])
        signoff = str(((slots.get("signoff") or [{}])[0]).get("text") or "")
        seal_node = (slots.get("seal") or [{}])[0]
        seal_html = ""
        if seal_node.get("svg") or seal_node.get("ref"):
            s_svg = str(seal_node.get("svg") or resolved_shapes.get(str(seal_node.get("ref")), ""))
            if s_svg:
                seal_html = f'<div class="ic-arch-gov-seal-slot" data-ic-layer="overlay" aria-hidden="true">{s_svg}</div>'
        p_html = "".join(
            f'<p class="ic-arch-gov-p"{_node_attrs(p)}>{_esc(p.get("text") or p.get("body") or "")}</p>'
            for p in paras
        )
        signoff_html = "<br>".join(
            _esc(ln.strip()) for ln in signoff.replace("\r\n", "\n").splitlines() if ln.strip()
        )
        return (
            '<article class="ic-arch-gov">'
            f'<div class="ic-arch-gov-issuer">{_esc(issuer)}</div>'
            f'<div class="ic-arch-gov-docno">{_esc(doc_no)}</div>'
            '<div class="ic-arch-gov-rule"><span class="ic-arch-gov-star" aria-hidden="true">★</span></div>'
            f'<h1 class="ic-arch-gov-title">{_render_headline_lines(g_title, max_units=20)}</h1>'
            + (f'<p class="ic-arch-gov-addressee">{_esc(addressee)}</p>' if addressee else "")
            + p_html
            + (f'<div class="ic-arch-gov-signoff">{signoff_html}{seal_html}</div>' if (signoff_html or seal_html) else "")
            + "</article>",
            True,
        )

    # Default legacy-stack: render blocks sequentially with node IDs
    rendered = "\n".join(_r(n) for n in all_nodes)
    return rendered, False


__all__ = [
    "ARCHETYPES",
    "ArchetypeSpec",
    "emit_archetype_css",
    "get_archetype",
    "list_archetypes",
    "render_archetype_body",
]
