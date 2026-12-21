"""Six anti-mechanical, data-driven responsive CSS Grid/Flexbox layouts."""
from html import escape
import warnings

from .components import icon, sparkline_svg

LAYOUTS = (
    "bento",
    "hero-split",
    "process-flow",
    "editorial-stack",
    "split-compare",
    "kpi-dashboard",
)

LEGACY_LAYOUT_TO_ARCHETYPE: dict[str, str] = {
    "bento": "bento-asymmetric",
    "hero-split": "split-visual",
    "process-flow": "process-chevron",
    "editorial-stack": "editorial-magazine",
    "split-compare": "comparison-matrix",
    "kpi-dashboard": "executive-kpi",
    "kpi-strip": "executive-kpi",
}


def legacy_layout_to_archetype(name: str) -> str:
    """Map a legacy html_engine layout name to its canonical Stage 6 archetype ID."""
    return LEGACY_LAYOUT_TO_ARCHETYPE.get(str(name).strip().lower(), "bento-asymmetric")

CSS = """
.layout {
  display: grid;
  gap: 18px;
  min-width: 0;
}

.layout .surface,
.layout .surface-elevated {
  padding: 26px;
}

.layout h2 {
  font-size: 24px;
  line-height: 1.22;
}

.layout h3 {
  font-size: 18px;
  line-height: 1.3;
  margin: 0;
}

.layout p {
  font-size: 14px;
  line-height: 1.64;
}

.card-stack {
  display: grid;
  gap: 10px;
  min-width: 0;
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
}

.card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: auto;
  padding-top: 12px;
}

/* 1. Asymmetric 12-column Bento Grid */
.bento {
  grid-template-columns: repeat(12, minmax(0, 1fr));
}

.bento .feature {
  grid-column: span 7;
  grid-row: span 2;
  background:
    radial-gradient(circle at 92% 10%, color-mix(in srgb, var(--ambient-glow-colors-0) 11%, transparent), transparent 50%),
    linear-gradient(140deg, var(--surface-bg), var(--surface-tinted));
  border-color: color-mix(in srgb, var(--brand-primary) 18%, var(--border-hairline));
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 20px;
}

.bento .feature h2,
.bento .feature h3 {
  font-size: 26px;
  line-height: 1.2;
}

.bento .side {
  grid-column: span 5;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.bento .tile-wide {
  grid-column: span 6;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.bento .tile-third {
  grid-column: span 4;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* 2. Hero-Split: Executive Left Thesis + Compact Right List */
.hero-split {
  grid-template-columns: minmax(0, 1.08fr) minmax(0, 1fr);
  align-items: stretch;
}

.hero-split .hero {
  background:
    radial-gradient(circle at 90% 10%, color-mix(in srgb, var(--ambient-glow-colors-0) 10%, transparent), transparent 52%),
    linear-gradient(145deg, var(--surface-bg), var(--surface-tinted));
  border-color: color-mix(in srgb, var(--brand-primary) 16%, var(--border-hairline));
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 20px;
  padding: 32px;
}

.hero-split .hero h2,
.hero-split .hero h3 {
  font-size: 28px;
  line-height: 1.2;
}

.hero-split .list {
  display: grid;
  gap: 14px;
  min-width: 0;
}

.hero-split .list .surface {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  padding: 18px 20px;
}

.hero-split .list .item-copy {
  display: grid;
  gap: 4px;
  min-width: 0;
  flex: 1;
}

/* 3. Process-Flow: Row-grouped horizontal steps with curved SVG connectors (no broken cross-row arrows) */
.process-flow {
  display: grid;
  gap: 18px;
}

.flow-row {
  display: flex;
  align-items: stretch;
  gap: 12px;
  min-width: 0;
}

.flow-step {
  flex: 1 1 0;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.flow-step-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.step-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 38px;
  height: 30px;
  padding: 0 11px;
  border-radius: 999px;
  background: var(--hero-gradient);
  color: var(--ink-on-accent);
  font-family: var(--font-mono-num);
  font-size: 12.5px;
  font-weight: 760;
  letter-spacing: 0.04em;
}

.flow-arrow {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 28px;
  color: var(--brand-primary);
}

.flow-row-turn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--ink-muted-on-canvas, var(--ink-muted));
  font-size: 12px;
  font-weight: 600;
}

.flow-row-turn::before,
.flow-row-turn::after {
  content: "";
  height: 1px;
  flex: 1;
  background: var(--border-hairline);
}

/* 4. Editorial Stack: Magazine rhythm with oversized subtle numerals */
.editorial-stack {
  gap: 0;
}

.editorial-stack .entry {
  display: grid;
  grid-template-columns: 76px minmax(0, 1fr);
  gap: 22px;
  border-top: 1px solid var(--border-hairline);
  padding: 24px 0;
  align-items: start;
}

.editorial-stack .entry:last-child {
  border-bottom: 1px solid var(--border-hairline);
}

.editorial-stack .number {
  font-family: var(--font-display);
  font-size: 46px;
  font-weight: 800;
  line-height: 0.96;
  color: var(--brand-primary);
  opacity: 0.24;
  font-variant-numeric: tabular-nums;
}

.editorial-stack .entry-body {
  display: grid;
  gap: 8px;
  min-width: 0;
}

/* 5. Split-Compare: Restrained neutral baseline vs elevated theme-derived target */
.split-compare {
  position: relative;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 22px;
  align-items: stretch;
}

.split-compare .surface {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 28px;
}

.split-compare .contrast-a {
  background: var(--surface-bg);
  border-top: 3px solid var(--border-strong);
}

.split-compare .contrast-b {
  background:
    radial-gradient(circle at 92% 8%, color-mix(in srgb, var(--ambient-glow-colors-0) 10%, transparent), transparent 52%),
    linear-gradient(145deg, var(--surface-bg), var(--surface-tinted));
  border-color: color-mix(in srgb, var(--brand-primary) 26%, var(--border-hairline));
  border-top: 3px solid var(--compare-b-tokens-stops-0);
}

.compare-chip {
  align-self: flex-start;
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 720;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.contrast-a .compare-chip {
  background: var(--compare-a-tokens-stops-1, var(--surface-tinted));
  color: var(--compare-a-tokens-ink);
  border: 1px solid var(--border-hairline);
}

.contrast-b .compare-chip {
  background: var(--compare-b-gradient);
  color: var(--compare-b-tokens-ink);
}

.compare-points {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: auto;
  padding-top: 8px;
}

/* 6. KPI Dashboard: Executive metrics + sparkline + gradient progress */
.kpi-dashboard {
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
}

.kpi-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.kpi-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.kpi-value-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.progress {
  height: 5px;
  border-radius: 999px;
  background: var(--surface-tinted);
  margin-top: 6px;
  overflow: hidden;
}

.progress i {
  display: block;
  height: 100%;
  width: var(--value, 65%);
  background: var(--hero-gradient);
  border-radius: 999px;
}

.floating-kit {
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
}

.floating-kit .kit-tile {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 14px;
  padding: 28px 20px;
}

@media (max-width: 780px) {
  .hero-split,
  .split-compare {
    grid-template-columns: 1fr;
  }
  .bento .feature,
  .bento .side,
  .bento .tile-wide,
  .bento .tile-third {
    grid-column: span 12;
    grid-row: auto;
  }
  .flow-row {
    flex-direction: column;
  }
  .flow-arrow {
    width: auto;
    height: 22px;
    transform: rotate(90deg);
  }
}
"""

_CURVED_ARROW_SVG = (
    '<svg class="connector" width="28" height="20" viewBox="0 0 28 20" fill="none" aria-hidden="true">'
    '<path d="M2 10 C9 10 15 10 23 10" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'
    '<path d="M18 5.5 L23.5 10 L18 14.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
    "</svg>"
)

_DOWN_TURN_SVG = (
    '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">'
    '<path d="M8 2.5 V12.5 M4 8.5 L8 13 L12 8.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
    "</svg>"
)


def page_header(
    kicker: str,
    title: str,
    description: str = "",
    variant: str = "tag",
    number: str = "01",
    icon_svg: str = "",
) -> str:
    """Render a clear typographic page header supporting all header style variants."""
    e_kicker = escape(kicker)
    e_title = escape(title)
    e_desc = escape(description)
    cls = f"page-head header-{escape(variant)}"
    lead = ""
    if variant == "number":
        lead = f'<span class="header-badge-num">{escape(number)} · {e_kicker}</span>'
    elif variant == "folio":
        lead = f'<span class="header-index">{escape(number)}</span><span class="tag">{e_kicker}</span>'
    elif variant == "icon" and icon_svg:
        lead = f'<div style="display:flex;align-items:center;gap:12px">{icon_svg}<span class="tag">{e_kicker}</span></div>'
    else:
        lead = f'<span class="tag">{e_kicker}</span>'
    sub_html = f'<p class="page-head-sub">{e_desc}</p>' if e_desc else ""
    return f'<header class="{cls}"><div class="page-head-main">{lead}<h1>{e_title}</h1></div>{sub_html}</header>'


def _default_icon_style(theme: str) -> str:
    return {
        "editorial-warm": "editorial-ink",
        "linear-dark": "glass-pill",
        "glass-aurora": "glass-pill",
        "xiaohongshu-pop": "sticker-pop",
        "consulting-pro": "minimal-line",
        "gov-classic": "tinted-squircle",
        "neo-brutal": "sticker-pop",
    }.get(theme, "tinted-squircle")


def render_layout(
    kind: str,
    items: list[dict],
    theme: str = "apple-minimal",
    brand: str | None = None,
    icon_style: str = "auto",
    slot: str = "layout",
    cat=None,
) -> str:
    """Open, data-driven layout renderer converting structured items into responsive HTML."""
    if kind not in (*LAYOUTS, "floating-kit"):
        raise ValueError("Unknown layout: " + kind)
    if not items:
        raise ValueError("At least one item is required")
    warnings.warn(
        f"iconcraft.html_engine.layouts.render_layout({kind!r}) is deprecated; "
        f"use Stage 6 archetype {legacy_layout_to_archetype(kind)!r} via iconcraft.composer instead.",
        DeprecationWarning,
        stacklevel=2,
    )

    resolved_icon_style = _default_icon_style(theme) if icon_style == "auto" else icon_style

    def badge(item: dict, idx: int, size: int = 46, override_style: str | None = None) -> str:
        uid = item.get("icon")
        if not uid:
            return ""
        return icon(
            theme,
            uid,
            style=override_style or resolved_icon_style,
            slot=f"{slot}-{idx}",
            brand=brand,
            size=size,
            cat=cat,
        )

    if kind == "floating-kit":
        cards = []
        for i, item in enumerate(items):
            g = badge(item, i, size=76)
            desc = f'<p>{escape(item["description"])}</p>' if item.get("description") else ""
            cards.append(f'<article class="surface kit-tile">{g}<h3>{escape(item["label"])}</h3>{desc}</article>')
        return '<div class="layout floating-kit">' + "".join(cards) + "</div>"

    if kind == "bento":
        ordered = sorted(items, key=lambda x: not x.get("emphasis", False))
        lead = ordered[0]
        rest = ordered[1:]
        pieces = []

        lead_tag = f'<span class="tag">{escape(lead.get("tag") or "FOCUS / 01")}</span>'
        lead_icon = badge(lead, 0, size=54, override_style="gradient-badge" if icon_style == "auto" else resolved_icon_style)
        lead_metric = (
            f'<div class="metric">{escape(lead["metric"])}'
            f'{f"""<span class="metric-unit">{escape(lead["unit"])}</span>""" if lead.get("unit") else ""}</div>'
            if lead.get("metric")
            else ""
        )
        lead_trend = f'<span class="pill pill-positive">{escape(lead["trend"])}</span>' if lead.get("trend") else ""
        lead_desc = f'<p>{escape(lead.get("description", ""))}</p>' if lead.get("description") else ""
        pieces.append(
            f'<article class="surface feature">'
            f'<div class="card-stack"><div class="card-head">{lead_tag}{lead_icon}</div>'
            f'<h2>{escape(lead["label"])}</h2>{lead_desc}</div>'
            f'<div class="card-foot">{lead_metric}{lead_trend}</div>'
            f"</article>"
        )

        for idx, item in enumerate(rest, start=1):
            cls = "side" if idx <= 2 else ("tile-wide" if len(rest) - 2 == 2 else "tile-third")
            tag_html = f'<span class="eyebrow">{escape(item["tag"])}</span>' if item.get("tag") else ""
            g = badge(item, idx, size=46)
            metric_html = (
                f'<div class="metric" style="font-size:34px">{escape(item["metric"])}'
                f'{f"""<span class="metric-unit">{escape(item["unit"])}</span>""" if item.get("unit") else ""}</div>'
                if item.get("metric")
                else ""
            )
            trend_html = f'<span class="pill">{escape(item["trend"])}</span>' if item.get("trend") else ""
            desc_html = f'<p>{escape(item.get("description", ""))}</p>' if item.get("description") else ""
            pieces.append(
                f'<article class="surface {cls}">'
                f'<div class="card-head"><div class="card-stack">{tag_html}<h3>{escape(item["label"])}</h3></div>{g}</div>'
                f"{metric_html}{desc_html}"
                f'{f"""<div class="card-foot">{trend_html}</div>""" if trend_html else ""}'
                f"</article>"
            )
        return '<div class="layout bento">' + "".join(pieces) + "</div>"

    if kind == "hero-split":
        ordered = sorted(items, key=lambda x: not x.get("emphasis", False))
        hero = ordered[0]
        rows = ordered[1:]
        hero_tag = f'<span class="tag">{escape(hero.get("tag") or "CORE THESIS")}</span>'
        hero_icon = badge(hero, 0, size=56, override_style="gradient-badge" if icon_style == "auto" else resolved_icon_style)
        hero_desc = f'<p>{escape(hero.get("description", ""))}</p>' if hero.get("description") else ""
        hero_foot_items = []
        if hero.get("metric"):
            hero_foot_items.append(f'<div class="metric" style="font-size:36px">{escape(hero["metric"])}</div>')
        if hero.get("trend"):
            hero_foot_items.append(f'<span class="pill pill-positive">{escape(hero["trend"])}</span>')
        hero_html = (
            f'<article class="surface hero">'
            f'<div class="card-stack"><div class="card-head">{hero_tag}{hero_icon}</div>'
            f'<h2>{escape(hero["label"])}</h2>{hero_desc}</div>'
            f'{f"""<div class="card-foot">{"".join(hero_foot_items)}</div>""" if hero_foot_items else ""}'
            f"</article>"
        )
        row_cards = []
        for idx, item in enumerate(rows, start=1):
            g = badge(item, idx, size=46)
            tag_html = f'<span class="eyebrow">{escape(item["tag"])}</span>' if item.get("tag") else ""
            desc_html = f'<p>{escape(item.get("description", ""))}</p>' if item.get("description") else ""
            metric_pill = f'<span class="pill">{escape(item["metric"])}</span>' if item.get("metric") else ""
            row_cards.append(
                f'<article class="surface">{g}'
                f'<div class="item-copy"><div class="card-head">{tag_html}{metric_pill}</div>'
                f'<h3>{escape(item["label"])}</h3>{desc_html}</div></article>'
            )
        return f'<div class="layout hero-split">{hero_html}<div class="list">{"".join(row_cards)}</div></div>'

    if kind == "process-flow":
        per_row = 4 if len(items) == 4 else 3
        rows = [items[i : i + per_row] for i in range(0, len(items), per_row)]
        blocks = []
        step_idx = 0
        for row_idx, row in enumerate(rows):
            row_parts = []
            for col_idx, item in enumerate(row):
                step_num = escape(item.get("tag") or f"{step_idx + 1:02d}")
                g = badge(item, step_idx, size=42)
                desc_html = f'<p>{escape(item.get("description", ""))}</p>' if item.get("description") else ""
                metric_html = f'<div class="card-foot"><span class="pill">{escape(item["metric"])}</span></div>' if item.get("metric") else ""
                row_parts.append(
                    f'<article class="surface flow-step">'
                    f'<div class="flow-step-top"><span class="step-badge">{step_num}</span>{g}</div>'
                    f'<h3>{escape(item["label"])}</h3>{desc_html}{metric_html}</article>'
                )
                if col_idx + 1 < len(row):
                    row_parts.append(f'<div class="flow-arrow">{_CURVED_ARROW_SVG}</div>')
                step_idx += 1
            blocks.append(f'<div class="flow-row">{"".join(row_parts)}</div>')
            if row_idx + 1 < len(rows):
                blocks.append(f'<div class="flow-row-turn">{_DOWN_TURN_SVG}<span>进入下一阶段</span></div>')
        return '<div class="layout process-flow">' + "".join(blocks) + "</div>"

    if kind == "editorial-stack":
        entries = []
        for idx, item in enumerate(items):
            num = f"{idx + 1:02d}"
            tag_html = f'<span class="tag">{escape(item["tag"])}</span>' if item.get("tag") else ""
            g = badge(item, idx, size=44)
            desc_html = f'<p>{escape(item.get("description", ""))}</p>' if item.get("description") else ""
            entries.append(
                f'<article class="entry"><div class="number">{num}</div>'
                f'<div class="entry-body"><div class="card-head"><div>{tag_html}<h3>{escape(item["label"])}</h3></div>{g}</div>'
                f"{desc_html}</div></article>"
            )
        return '<div class="layout editorial-stack">' + "".join(entries) + "</div>"

    if kind == "split-compare":
        if len(items) != 2:
            raise ValueError("Comparison requires exactly two items")
        panels = []
        for idx, (side, item) in enumerate(zip(("a", "b"), items)):
            chip = escape(item.get("tag") or ("BEFORE" if side == "a" else "AFTER"))
            g = badge(item, idx, size=48)
            desc_html = f'<p>{escape(item.get("description", ""))}</p>' if item.get("description") else ""
            metric_html = f'<div class="metric" style="font-size:32px">{escape(item["metric"])}</div>' if item.get("metric") else ""
            trend_html = f'<div class="compare-points"><span class="pill">{escape(item["trend"])}</span></div>' if item.get("trend") else ""
            panels.append(
                f'<article class="surface contrast-{side}">'
                f'<div class="card-head"><span class="compare-chip">{chip}</span>{g}</div>'
                f'<h2>{escape(item["label"])}</h2>{metric_html}{desc_html}{trend_html}</article>'
            )
        return '<div class="layout split-compare">' + "".join(panels) + "</div>"

    # kpi-dashboard
    cards = []
    for idx, item in enumerate(items):
        eyebrow = escape(item.get("tag") or item["label"])
        g = badge(item, idx, size=44)
        metric_val = escape(item.get("metric") or "—")
        unit_html = f'<span class="metric-unit">{escape(item["unit"])}</span>' if item.get("unit") else ""
        trend_html = f'<span class="pill pill-positive">{escape(item["trend"])}</span>' if item.get("trend") else ""
        desc_html = f'<p>{escape(item.get("description", ""))}</p>' if item.get("description") else ""
        visual_html = ""
        if item.get("sparkline"):
            visual_html = sparkline_svg(item["sparkline"], slot=f"{slot}-kpi-{idx}")
        elif item.get("progress") is not None:
            pct = max(0, min(100, float(item["progress"])))
            visual_html = f'<div class="progress" style="--value:{pct:g}%"><i></i></div>'
        cards.append(
            f'<article class="surface kpi-card">'
            f'<div class="kpi-head"><div class="card-stack"><span class="eyebrow">{eyebrow}</span><h3>{escape(item["label"])}</h3></div>{g}</div>'
            f'<div class="kpi-value-row"><div class="metric">{metric_val}{unit_html}</div>{trend_html}</div>'
            f"{desc_html}{visual_html}</article>"
        )
    return '<div class="layout kpi-dashboard">' + "".join(cards) + "</div>"


def compose(kind: str, children) -> str:
    """Compose caller-provided trusted HTML fragments using one of the 6 responsive layouts."""
    if kind not in LAYOUTS:
        raise ValueError("Unknown layout: " + kind)
    children = list(children)
    if not children:
        raise ValueError("At least one child is required")
    warnings.warn(
        f"iconcraft.html_engine.layouts.compose({kind!r}) is deprecated; "
        f"use Stage 6 archetype {legacy_layout_to_archetype(kind)!r} via iconcraft.composer instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    if kind == "bento":
        pieces = [f'<article class="surface feature">{children[0]}</article>']
        for i, child in enumerate(children[1:], start=1):
            cls = "side" if i <= 2 else "tile-wide"
            pieces.append(f'<article class="surface {cls}">{child}</article>')
        return '<div class="layout bento">' + "".join(pieces) + "</div>"
    if kind == "hero-split":
        return (
            '<div class="layout hero-split">'
            f'<article class="surface hero">{children[0]}</article>'
            '<div class="list">' + "".join(f'<article class="surface">{c}</article>' for c in children[1:]) + "</div>"
            "</div>"
        )
    if kind == "process-flow":
        per_row = 4 if len(children) == 4 else 3
        rows = [children[i : i + per_row] for i in range(0, len(children), per_row)]
        blocks = []
        idx = 0
        for row_idx, row in enumerate(rows):
            parts = []
            for col_idx, child in enumerate(row):
                parts.append(f'<article class="surface flow-step"><span class="step-badge">{idx + 1:02d}</span>{child}</article>')
                if col_idx + 1 < len(row):
                    parts.append(f'<div class="flow-arrow">{_CURVED_ARROW_SVG}</div>')
                idx += 1
            blocks.append(f'<div class="flow-row">{"".join(parts)}</div>')
            if row_idx + 1 < len(rows):
                blocks.append(f'<div class="flow-row-turn">{_DOWN_TURN_SVG}</div>')
        return '<div class="layout process-flow">' + "".join(blocks) + "</div>"
    if kind == "editorial-stack":
        pieces = [
            f'<article class="entry"><div class="number">{i + 1:02d}</div><div class="entry-body">{c}</div></article>'
            for i, c in enumerate(children)
        ]
        return '<div class="layout editorial-stack">' + "".join(pieces) + "</div>"
    if kind == "split-compare":
        if len(children) != 2:
            raise ValueError("Comparison requires exactly two children")
        pieces = [f'<article class="surface contrast-{side}">{child}</article>' for side, child in zip(("a", "b"), children)]
        return '<div class="layout split-compare">' + "".join(pieces) + "</div>"
    return '<div class="layout kpi-dashboard">' + "".join(f'<article class="surface kpi-card">{c}</article>' for c in children) + "</div>"


def layout(kind: str, theme: str = "apple-minimal", brand: str | None = None, slot: str = "layout") -> str:
    """Showcase sample for each of the 6 layouts using real structured items via render_layout."""
    samples = {
        "bento": [
            dict(
                tag="ORCHESTRATION / 01",
                label="多智能体任务路由与上下文协同",
                description="将规划、检索、渲染与离线视觉校验解耦为可组合节点，单次请求端到端延迟稳定在毫秒级。",
                icon="lucide/layers",
                metric="99.94%",
                unit="SLA",
                trend="P99 延迟 -38%",
                emphasis=True,
            ),
            dict(
                tag="TOKENS",
                label="任意品牌色零泥化推导",
                description="在 OKLCH 空间实时生成五阶表面与四阶墨色，自动守护 4.5:1 对比度。",
                icon="lucide/sparkles",
            ),
            dict(
                tag="VELOCITY",
                label="端到端交付周期",
                description="从结构化规格到多媒介成品一次构建完成。",
                metric="2.6×",
                trend="审核返工率 -64%",
                icon="lucide/zap",
            ),
        ],
        "hero-split": [
            dict(
                tag="ARCHITECTURE / 01",
                label="让每一套设计系统都能被模型精准驾驭",
                description="把隐性的审美经验沉淀为强类型 Token、原子图标与响应式版式组件，彻底告别脆弱的手写坐标。",
                icon="lucide/compass",
                metric="8 主题",
                trend="100% 离线零外网",
                emphasis=True,
            ),
            dict(
                tag="STEP 01",
                label="语义检索与隐喻匹配",
                description="内置 498 枚合规离线图标与 216 条中英视觉隐喻图谱，精准理解抽象业务概念。",
                icon="lucide/search",
            ),
            dict(
                tag="STEP 02",
                label="自适应现代 HTML/CSS 排版",
                description="Flexbox 与 Grid 随真实长短文案自然撑开，杜绝死高度空洞与溢出裁切。",
                icon="lucide/layout-grid",
            ),
            dict(
                tag="STEP 03",
                label="像素级视觉体检闭环",
                description="自动校验留白、高饱和面积比、彩度保真与跨渲染器矢量兼容性。",
                icon="lucide/shield-check",
            ),
        ],
        "process-flow": [
            dict(tag="01", label="意图拆解", description="解析场景、受众、品牌色与信息层级约束。", icon="lucide/compass"),
            dict(tag="02", label="Token 推导", description="生成防泥化渐变、表面阶梯与四级墨色体系。", icon="lucide/palette"),
            dict(tag="03", label="版式铸造", description="装配原子图标与自适应组件，产出离线 HTML。", icon="lucide/layers"),
            dict(tag="04", label="多媒介交付", description="无头导出 2x/3x PNG、矢量 PDF 与可编辑 PPTX。", icon="lucide/rocket"),
        ],
        "editorial-stack": [
            dict(
                tag="PRINCIPLE 01",
                label="信息秩序先于视觉装饰",
                description="先用清晰的字阶比例与留白建立阅读路径，再让色彩和图标承担明确的视觉锚点职责。",
                icon="lucide/book-open",
            ),
            dict(
                tag="PRINCIPLE 02",
                label="克制的 60-30-10 面积纪律",
                description="将高饱和品牌渐变收敛于焦点卡片与关键指标，大面积阅读容器始终保持通透呼吸感。",
                icon="lucide/palette",
            ),
            dict(
                tag="PRINCIPLE 03",
                label="跨媒介一致且可二次编辑",
                description="无论是汇报幻灯片、矢量印刷文档还是移动端长文，都应保持同一套设计语言的精准还原。",
                icon="lucide/circle-check",
            ),
        ],
        "split-compare": [
            dict(
                tag="LEGACY / 手工拼装",
                label="脆弱坐标与硬编码配色",
                description="固定卡片高度导致底部大片空洞，跨主题复用死蓝色与硬编码对比块，长文案极易重叠溢出。",
                metric="3.5h / 页",
                trend="手工返工率高",
                icon="lucide/triangle-alert",
            ),
            dict(
                tag="ICONCRAFT 2.0 / 设计操作系统",
                label="开放 Token 与流式组件引擎",
                description="主题派生双栏对比色、OKLCH 彩度守护与内容自适应网格，一次输入稳定输出多媒介生产级成品。",
                metric="12s / 页",
                trend="效率提升 18×",
                icon="lucide/sparkles",
            ),
        ],
        "kpi-dashboard": [
            dict(
                tag="DESIGN THROUGHPUT",
                label="单页交付提速",
                metric="3.4",
                unit="×",
                trend="+42.8%",
                description="相比传统手工排版，复杂数据汇报页平均制作耗时显著缩短。",
                sparkline=[28, 35, 39, 52, 61, 74, 88],
                icon="lucide/zap",
            ),
            dict(
                tag="ACCESSIBILITY PASS",
                label="首轮对比度达标率",
                metric="99.6",
                unit="%",
                trend="+18.4%",
                description="8 套主题与任意品牌色均满足 WCAG AA 4.5:1 与彩度 >= 0.78。",
                progress=96,
                icon="lucide/shield-check",
            ),
            dict(
                tag="TEAM ADOPTION",
                label="跨端复用覆盖",
                metric="86.2",
                unit="%",
                trend="+24.1%",
                description="同一套 Design Token 无缝驱动 PPT、PDF、海报与公众号输出。",
                sparkline=[40, 46, 51, 58, 69, 78, 86],
                icon="lucide/layers",
            ),
        ],
    }
    return render_layout(kind, samples[kind], theme=theme, brand=brand, slot=slot)
