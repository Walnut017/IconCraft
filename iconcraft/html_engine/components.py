"""Six modern adaptive gradient textboxes and reusable data-driven HTML/SVG UI components."""
from functools import lru_cache
from html import escape

from ..assets import render_asset
from ..catalog import Catalog

STYLES = (
    "solid-gradient",
    "soft-tint-border",
    "glass-frost",
    "left-accent-bar",
    "quote-callout",
    "aurora-banner",
)


@lru_cache(maxsize=1)
def _catalog() -> Catalog:
    return Catalog()


def icon(
    theme: str,
    uid: str = "lucide/sparkles",
    style: str = "tinted-squircle",
    slot: str = "component",
    brand: str | None = None,
    size: int = 48,
    cat: Catalog | None = None,
) -> str:
    svg = render_asset(cat or _catalog(), uid, theme, style, size, brand, slot)
    return f'<span class="icon" aria-hidden="true">{svg}</span>'


def sparkline_svg(points: list[float] | tuple[float, ...], slot: str = "spark", width: int = 160, height: int = 38) -> str:
    """Pure inline vector micro-sparkline with explicit linearGradient x1/y1/x2/y2 coordinates."""
    vals = [float(p) for p in points] if points and len(points) >= 2 else [32.0, 44.0, 41.0, 58.0, 66.0, 74.0, 88.0]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    pad_x, pad_y = 4.0, 5.0
    step = (width - 2 * pad_x) / max(1, len(vals) - 1)
    coords = [
        (pad_x + i * step, height - pad_y - ((v - lo) / span) * (height - 2 * pad_y))
        for i, v in enumerate(vals)
    ]
    line_d = " ".join(("M" if i == 0 else "L") + f"{x:.1f} {y:.1f}" for i, (x, y) in enumerate(coords))
    area_d = f"{line_d} L{coords[-1][0]:.1f} {height:.1f} L{coords[0][0]:.1f} {height:.1f} Z"
    lx, ly = coords[-1]
    gid = f"ic-spark-{slot}"
    return (
        f'<svg class="sparkline" viewBox="0 0 {width} {height}" width="100%" height="{height}" '
        f'preserveAspectRatio="none" aria-hidden="true">'
        f'<defs><linearGradient id="{gid}" x1="0%" y1="0%" x2="0%" y2="100%">'
        f'<stop offset="0%" stop-color="var(--brand-primary)" stop-opacity="0.28"/>'
        f'<stop offset="100%" stop-color="var(--brand-primary)" stop-opacity="0"/>'
        f"</linearGradient></defs>"
        f'<path d="{area_d}" fill="url(#{gid})"/>'
        f'<path d="{line_d}" fill="none" stroke="var(--brand-primary)" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.2" fill="var(--brand-primary)"/>'
        f"</svg>"
    )


def textbox(
    style: str,
    title: str,
    body: str,
    theme: str = "apple-minimal",
    eyebrow: str = "DESIGN NOTE",
    metric: str = "",
    trend: str = "",
    icon_svg: str = "",
    author: str = "ICONCRAFT / EDITORIAL",
    brand: str | None = None,
    slot: str | None = None,
) -> str:
    """Render one of the 6 adaptive modern gradient textboxes with safe escaping and auto height."""
    if style not in STYLES:
        raise ValueError("Unknown textbox style: " + style)
    e_title = escape(title)
    e_body = escape(body)
    e_eyebrow = escape(eyebrow)
    e_metric = escape(metric)
    e_trend = escape(trend)
    e_author = escape(author)
    slot_id = slot or f"box-{style}"

    if icon_svg:
        glyph = icon_svg
    else:
        default_icon_style = {
            "solid-gradient": "glass-pill",
            "glass-frost": "glass-pill",
            "aurora-banner": "gradient-badge",
            "soft-tint-border": "tinted-squircle",
            "left-accent-bar": "tinted-squircle",
            "quote-callout": "editorial-ink",
        }[style]
        glyph = icon(theme, style=default_icon_style, slot=slot_id, brand=brand, size=48)

    if style == "quote-callout":
        eyebrow_html = f'<span class="eyebrow">{e_eyebrow}</span>' if e_eyebrow else ""
        author_html = f'<footer class="quote-footer"><span class="quote-rule"></span><small>{e_author}</small></footer>' if e_author else ""
        return (
            f'<article class="textbox quote-callout">'
            f'<span class="quote-mark" aria-hidden="true">“</span>'
            f'<div class="quote-content">{eyebrow_html}<h3>{e_title}</h3><p>{e_body}</p>{author_html}</div>'
            f"</article>"
        )

    if style == "aurora-banner":
        eyebrow_html = f'<span class="eyebrow">{e_eyebrow}</span>' if e_eyebrow else ""
        metric_block = ""
        if e_metric or e_trend:
            m_html = f'<div class="metric">{e_metric}</div>' if e_metric else ""
            t_html = f'<span class="pill pill-positive">{e_trend}</span>' if e_trend else ""
            metric_block = f'<div class="banner-value">{m_html}{t_html}</div>'
        return (
            f'<article class="textbox aurora-banner">'
            f'<div class="banner-main">{glyph}'
            f'<div class="banner-copy">{eyebrow_html}<h3>{e_title}</h3><p>{e_body}</p></div></div>'
            f"{metric_block}</article>"
        )

    eyebrow_html = f'<span class="eyebrow">{e_eyebrow}</span>' if e_eyebrow else ""
    footer_bits = []
    if e_metric:
        footer_bits.append(f'<span class="tb-metric mono">{e_metric}</span>')
    if e_trend:
        footer_bits.append(f'<span class="pill">{e_trend}</span>')
    footer_html = f'<div class="tb-foot">{"".join(footer_bits)}</div>' if footer_bits else ""
    return (
        f'<article class="textbox {style}">'
        f'<div class="box-top"><div class="box-meta">{eyebrow_html}</div>{glyph}</div>'
        f'<div class="box-body"><h3>{e_title}</h3><p>{e_body}</p></div>'
        f"{footer_html}</article>"
    )


CSS = """
.textbox {
  position: relative;
  padding: 26px 28px;
  border-radius: var(--radius-card);
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.textbox h3 {
  font-size: 20px;
  line-height: 1.24;
  margin: 0;
}

.textbox p {
  font-size: 14.5px;
  line-height: 1.68;
  margin: 0;
}

.box-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
}

.box-meta {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.box-body {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.tb-foot {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 6px;
}

.tb-metric {
  font-size: 24px;
  font-weight: 760;
  line-height: 1.1;
}

/* 1. Solid Gradient: vibrant anti-muddy ramp + 1px glass top rim + corner sheen */
.solid-gradient {
  background:
    radial-gradient(circle at 92% 8%, rgba(255, 255, 255, 0.28), transparent 42%),
    radial-gradient(circle at 10% 95%, rgba(255, 255, 255, 0.14), transparent 48%),
    var(--hero-gradient);
  color: var(--ink-on-accent);
  border: 1px solid rgba(255, 255, 255, 0.22);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.42), var(--shadow-badge);
}

.solid-gradient h3,
.solid-gradient .tb-metric {
  color: var(--ink-on-accent);
}

.solid-gradient p,
.solid-gradient .eyebrow {
  color: var(--ink-on-accent);
  opacity: 0.88;
}

.solid-gradient .pill {
  background: color-mix(in srgb, var(--ink-on-accent) 14%, transparent);
  border-color: color-mix(in srgb, var(--ink-on-accent) 24%, transparent);
  color: var(--ink-on-accent);
}

/* 2. Soft Tint Border: subtle 3-7% tinted fill + true CSS 1.5px rounded gradient border */
.soft-tint-border {
  border: 1.5px solid transparent;
  background:
    linear-gradient(135deg, var(--subtle-surface-gradient)) padding-box,
    linear-gradient(135deg, var(--hero-gradient-stops)) border-box;
  box-shadow: var(--shadow-card);
}

/* 3. Glass Frost: real backdrop-filter blur + luminous top rim + restrained corner sheen */
.glass-frost {
  background:
    radial-gradient(circle at 12% 8%, color-mix(in srgb, var(--ambient-glow-colors-0) 11%, transparent), transparent 54%),
    var(--surface-glass);
  backdrop-filter: blur(20px) saturate(160%);
  -webkit-backdrop-filter: blur(20px) saturate(160%);
  border: 1px solid color-mix(in srgb, var(--border-highlight-top) 55%, var(--border-hairline));
  box-shadow: inset 0 1px 0 var(--border-highlight-top), var(--shadow-card);
}

/* 4. Left Accent Bar: crisp surface + vertical rounded gradient indicator */
.left-accent-bar {
  background: var(--surface-bg);
  border: 1px solid var(--border-hairline);
  box-shadow: var(--shadow-card);
  padding-left: 34px;
}

.left-accent-bar::before {
  content: "";
  position: absolute;
  left: 10px;
  top: 18px;
  bottom: 18px;
  width: 4.5px;
  background: var(--hero-gradient);
  border-radius: 999px;
}

/* 5. Quote Callout: magazine-grade pull quote with balanced attribution footer */
.quote-callout {
  flex-direction: row;
  align-items: flex-start;
  gap: 18px;
  background: var(--surface-bg);
  border: 1px solid var(--border-hairline);
  padding-left: 34px;
  box-shadow: var(--shadow-card);
}

.quote-callout::before {
  content: "";
  position: absolute;
  left: 12px;
  top: 20px;
  bottom: 20px;
  width: 3.5px;
  background: var(--hero-gradient);
  border-radius: 999px;
}

.quote-mark {
  font-family: Georgia, "Songti SC", serif;
  font-size: 76px;
  line-height: 0.78;
  color: var(--brand-primary);
  opacity: 0.24;
  flex: none;
  margin-top: 4px;
}

.quote-content {
  display: grid;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.quote-footer {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 8px;
}

.quote-rule {
  width: 22px;
  height: 1.5px;
  background: var(--hero-gradient);
  border-radius: 2px;
  flex: none;
}

/* 6. Aurora Banner: executive conclusion strip with mesh aurora + tabular hero KPI */
.aurora-banner {
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 28px;
  background:
    radial-gradient(ellipse 48% 90% at 8% 12%, color-mix(in srgb, var(--ambient-glow-colors-0) 14%, transparent), transparent 68%),
    radial-gradient(ellipse 42% 85% at 92% 88%, color-mix(in srgb, var(--ambient-glow-colors-1) 12%, transparent), transparent 68%),
    var(--surface-bg);
  border: 1px solid var(--border-hairline);
  box-shadow: inset 0 1px 0 var(--border-highlight-top), var(--shadow-card);
}

.banner-main {
  display: flex;
  align-items: center;
  gap: 18px;
  min-width: 0;
  flex: 1;
}

.banner-copy {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.banner-value {
  display: grid;
  justify-items: end;
  gap: 8px;
  flex: none;
  padding-left: 20px;
  border-left: 1px solid var(--border-hairline);
}

.banner-value .metric {
  color: var(--brand-primary);
  font-size: 40px;
}

.sparkline {
  display: block;
  margin-top: 8px;
}

@media (max-width: 680px) {
  .aurora-banner {
    flex-direction: column;
    align-items: flex-start;
  }
  .banner-value {
    justify-items: start;
    padding-left: 0;
    padding-top: 12px;
    border-left: none;
    border-top: 1px solid var(--border-hairline);
    width: 100%;
  }
}
"""
