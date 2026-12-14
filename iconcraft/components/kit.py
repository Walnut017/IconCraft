"""Commercial zero-framework UI/Typography/Display component builders & CSS vault loader."""
from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path
from typing import Any, Sequence

from iconcraft.html_engine.components import sparkline_svg

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_COMPONENTS_DIR = _REPO_ROOT / "design_system" / "components"
_MANIFEST_LOCK = _REPO_ROOT / "design_system" / "manifest.lock.json"

CSS_LAYERS: tuple[str, ...] = ("ui-base", "prose", "display")
CARD_VARIANTS: tuple[str, ...] = ("default", "elevated", "tinted")
ALERT_VARIANTS: tuple[str, ...] = ("info", "positive", "warning", "danger")
BADGE_VARIANTS: tuple[str, ...] = (
    "default",
    "solid",
    "secondary",
    "outline",
    "positive",
    "warning",
    "danger",
    "glass",
    "shiny",
)
TITLE_VARIANTS: tuple[str, ...] = ("gradient", "aurora", "outline", "stamp")


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def load_component_registry(components_dir: Path | None = None) -> dict[str, Any]:
    cdir = components_dir or _COMPONENTS_DIR
    reg_path = cdir / "registry.json"
    if not reg_path.is_file():
        return {"schema_version": 1, "count": 0, "components": {}}
    return json.loads(reg_path.read_text(encoding="utf8"))


def load_component_css(
    layers: Sequence[str] = ("ui-base",),
    *,
    verify: bool = True,
) -> str:
    """Load requested verified CSS layers in deterministic order without duplication."""
    wanted = set(layers)
    unknown = sorted(wanted - set(CSS_LAYERS))
    if unknown:
        raise ValueError(f"Unknown CSS component layer(s): {unknown}. Valid: {CSS_LAYERS}")

    ordered = [layer for layer in CSS_LAYERS if layer in wanted]
    if not ordered:
        return ""

    lock = (
        json.loads(_MANIFEST_LOCK.read_text(encoding="utf8")).get("files", {})
        if verify and _MANIFEST_LOCK.is_file()
        else {}
    )

    chunks: list[str] = []
    for layer in ordered:
        rel_key = f"components/{layer}.css"
        css_path = _REPO_ROOT / "design_system" / rel_key
        if not css_path.is_file():
            raise FileNotFoundError(f"Component CSS layer missing on disk: {css_path}")
        raw = css_path.read_bytes()
        expected = lock.get(rel_key, {}).get("sha256")
        if verify and expected:
            actual = hashlib.sha256(raw).hexdigest()
            if actual != expected:
                raise ValueError(
                    f"Integrity check failed for {rel_key}: expected {expected}, got {actual}"
                )
        chunks.append(raw.decode("utf8").strip())
    return "\n\n".join(chunks)


def layers_for_components(component_ids: Sequence[str]) -> list[str]:
    """Resolve minimal deduplicated CSS layers needed for a list of component IDs."""
    reg = load_component_registry().get("components", {})
    wanted: set[str] = set()
    for cid in component_ids:
        meta = reg.get(cid)
        if meta:
            wanted.update(meta.get("css_layers", ()))
    return [layer for layer in CSS_LAYERS if layer in wanted]


# ---------------------------------------------------------------------------
# UI Container Builders (shadcn-inspired, 100% XSS-escaped on text fields)
# ---------------------------------------------------------------------------

def render_card(
    title: str,
    body: str = "",
    *,
    description: str = "",
    eyebrow: str = "",
    footer: str = "",
    icon_html: str = "",
    variant: str = "default",
    extra_class: str = "",
    raw_body: bool = False,
) -> str:
    if variant not in CARD_VARIANTS:
        raise ValueError(f"Unknown card variant {variant!r}. Valid: {CARD_VARIANTS}")
    classes = ["ic-card"]
    if variant != "default":
        classes.append(f"ic-card-{variant}")
    if extra_class:
        classes.append(_esc(extra_class))

    eyebrow_html = f'<span class="eyebrow">{_esc(eyebrow)}</span>' if eyebrow else ""
    desc_html = f'<p class="ic-card-desc">{_esc(description)}</p>' if description else ""
    body_val = body if raw_body else f"<p>{_esc(body)}</p>" if body else ""
    content_html = f'<div class="ic-card-content">{body_val}</div>' if body_val else ""
    footer_html = f'<footer class="ic-card-footer">{_esc(footer)}</footer>' if footer else ""

    return (
        f'<article class="{" ".join(classes)}">'
        f'<div class="ic-card-header"><div class="ic-card-header-copy">{eyebrow_html}'
        f'<h3 class="ic-card-title">{_esc(title)}</h3>{desc_html}</div>{icon_html}</div>'
        f"{content_html}{footer_html}</article>"
    )


def render_alert(
    title: str,
    body: str = "",
    *,
    variant: str = "info",
    icon_html: str = "",
) -> str:
    if variant not in ALERT_VARIANTS:
        raise ValueError(f"Unknown alert variant {variant!r}. Valid: {ALERT_VARIANTS}")
    icon_slot = f'<span class="ic-alert-icon" aria-hidden="true">{icon_html}</span>' if icon_html else ""
    body_html = f'<p class="ic-alert-body">{_esc(body)}</p>' if body else ""
    return (
        f'<div class="ic-alert ic-alert-{variant}" role="status">{icon_slot}'
        f'<div class="ic-alert-main"><div class="ic-alert-title">{_esc(title)}</div>{body_html}</div></div>'
    )


def render_badge(
    text: str,
    *,
    variant: str = "default",
    icon_html: str = "",
) -> str:
    if variant not in BADGE_VARIANTS:
        raise ValueError(f"Unknown badge variant {variant!r}. Valid: {BADGE_VARIANTS}")
    if variant == "shiny":
        return f'<span class="ic-shiny-badge">{icon_html}{_esc(text)}</span>'
    cls = "ic-badge" if variant == "default" else f"ic-badge ic-badge-{variant}"
    return f'<span class="{cls}">{icon_html}{_esc(text)}</span>'


def render_callout(
    title: str,
    body: str = "",
    *,
    eyebrow: str = "",
    footer: str = "",
    variant: str = "accent",
    raw_body: bool = False,
) -> str:
    if variant not in ("accent", "quote"):
        raise ValueError(f"Unknown callout variant {variant!r}. Valid: ('accent', 'quote')")
    eyebrow_html = f'<span class="eyebrow">{_esc(eyebrow)}</span>' if eyebrow else ""
    body_val = body if raw_body else _esc(body)
    footer_html = f'<footer class="ic-callout-footer">{_esc(footer)}</footer>' if footer else ""
    return (
        f'<aside class="ic-callout ic-callout-{variant}">{eyebrow_html}'
        f'<h4 class="ic-callout-title">{_esc(title)}</h4>'
        f'<p class="ic-callout-body">{body_val}</p>{footer_html}</aside>'
    )


def render_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    *,
    numeric_cols: Sequence[int] = (),
    caption: str = "",
    compact: bool = False,
) -> str:
    num_set = set(numeric_cols)
    cap_html = f"<caption>{_esc(caption)}</caption>" if caption else ""
    ths = "".join(
        f'<th class="num">{_esc(h)}</th>' if idx in num_set else f"<th>{_esc(h)}</th>"
        for idx, h in enumerate(headers)
    )
    trs = []
    for row in rows:
        tds = "".join(
            f'<td class="num">{_esc(cell)}</td>' if idx in num_set else f"<td>{_esc(cell)}</td>"
            for idx, cell in enumerate(row)
        )
        trs.append(f"<tr>{tds}</tr>")
    cls = "ic-table ic-table-compact" if compact else "ic-table"
    return (
        f'<div class="ic-table-wrap"><table class="{cls}">{cap_html}'
        f"<thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>"
    )


def render_steps(steps: Sequence[dict[str, Any]]) -> str:
    items: list[str] = []
    for idx, step in enumerate(steps, 1):
        badge = step.get("badge")
        badge_html = render_badge(str(badge), variant="outline") if badge else ""
        desc = step.get("body", "")
        desc_html = f'<p class="ic-step-desc">{_esc(desc)}</p>' if desc else ""
        items.append(
            f'<li class="ic-step"><span class="ic-step-index">{idx:02d}</span>'
            f'<div class="ic-step-body"><div class="ic-step-title">{_esc(step.get("title", ""))}{badge_html}</div>'
            f"{desc_html}</div></li>"
        )
    return f'<ol class="ic-steps">{"".join(items)}</ol>'


# ---------------------------------------------------------------------------
# Typography & Display Components (Tailwind-Prose + MagicUI / React-Bits)
# ---------------------------------------------------------------------------

def render_prose(
    inner_html: str,
    *,
    size: str = "base",
    mode: str = "default",
) -> str:
    classes = ["ic-prose"]
    if size == "sm":
        classes.append("ic-prose-sm")
    elif size == "lg":
        classes.append("ic-prose-lg")
    elif size != "base":
        raise ValueError(f"Unknown prose size {size!r}. Valid: ('sm', 'base', 'lg')")

    if mode == "gov":
        classes.append("ic-prose-gov")
    elif mode == "vertical":
        classes.append("ic-prose-vertical")
    elif mode != "default":
        raise ValueError(f"Unknown prose mode {mode!r}. Valid: ('default', 'gov', 'vertical')")

    return f'<article class="{" ".join(classes)}">{inner_html}</article>'


def render_display_title(
    text: str,
    *,
    variant: str = "gradient",
    eyebrow: str = "",
    subtitle: str = "",
    seal_svg: str = "",
    seal_text: str = "",
    tag: str = "h1",
) -> str:
    if variant not in TITLE_VARIANTS:
        raise ValueError(f"Unknown title variant {variant!r}. Valid: {TITLE_VARIANTS}")
    safe_tag = tag if tag in ("h1", "h2", "h3", "div") else "h1"

    if variant == "stamp":
        eyebrow_html = f'<span class="eyebrow">{_esc(eyebrow)}</span>' if eyebrow else ""
        sub_html = f'<p class="ic-card-desc">{_esc(subtitle)}</p>' if subtitle else ""
        seal_glyph = (
            f'<span class="ic-stamp-seal-glyph">{_esc(seal_text).replace(chr(10), "<br>")}</span>'
            if seal_text
            else ""
        )
        seal_block = (
            f'<div class="ic-stamp-seal-slot">{seal_svg}{seal_glyph}</div>'
            if (seal_svg or seal_text)
            else ""
        )
        return (
            f'<div class="ic-stamp-title">{seal_block}<div class="ic-stamp-title-copy">'
            f'{eyebrow_html}<{safe_tag} style="margin:0;">{_esc(text)}</{safe_tag}>{sub_html}</div></div>'
        )

    cls = {
        "gradient": "ic-gradient-text",
        "aurora": "ic-aurora-text",
        "outline": "ic-outline-title",
    }[variant]
    eyebrow_html = f'<span class="eyebrow" style="display:block;margin-bottom:6px;">{_esc(eyebrow)}</span>' if eyebrow else ""
    sub_html = f'<p class="ic-card-desc" style="margin-top:6px;">{_esc(subtitle)}</p>' if subtitle else ""
    return f'<div>{eyebrow_html}<{safe_tag} class="{cls}" style="margin:0;">{_esc(text)}</{safe_tag}>{sub_html}</div>'


def render_magic_card(
    title: str,
    body: str = "",
    *,
    eyebrow: str = "",
    footer: str = "",
    icon_html: str = "",
    raw_body: bool = False,
) -> str:
    eyebrow_html = render_badge(eyebrow, variant="default") if eyebrow else ""
    head = (
        f'<div class="ic-card-header"><div>{eyebrow_html}</div>{icon_html}</div>'
        if (eyebrow_html or icon_html)
        else ""
    )
    body_val = body if raw_body else f'<p class="ic-card-content" style="margin:0;">{_esc(body)}</p>' if body else ""
    footer_html = f'<footer class="ic-card-footer">{_esc(footer)}</footer>' if footer else ""
    return (
        f'<article class="ic-magic-card">{head}'
        f'<h3 class="ic-card-title">{_esc(title)}</h3>'
        f"{body_val}{footer_html}</article>"
    )


def render_bento_card(
    title: str,
    body: str = "",
    *,
    eyebrow: str = "",
    metric: str = "",
    badge: str = "",
    icon_html: str = "",
) -> str:
    badge_html = render_badge(badge, variant="glass") if badge else (f'<span class="eyebrow">{_esc(eyebrow)}</span>' if eyebrow else "")
    head = f'<div class="ic-bento-head">{icon_html}{badge_html}</div>' if (icon_html or badge_html) else ""
    metric_html = f'<div class="ic-bento-metric">{_esc(metric)}</div>' if metric else ""
    desc_html = f'<p class="ic-card-desc">{_esc(body)}</p>' if body else ""
    return (
        f'<article class="ic-bento-card">{head}'
        f'<div>{metric_html}<h3 class="ic-card-title">{_esc(title)}</h3>{desc_html}</div></article>'
    )


def render_metric_card(
    label: str,
    value: str,
    *,
    delta: str = "",
    delta_variant: str = "positive",
    points: Sequence[float] = (),
    slot: str = "m1",
    caption: str = "",
) -> str:
    delta_html = render_badge(delta, variant=delta_variant) if delta else ""
    spark_html = sparkline_svg(list(points), slot=slot) if points else ""
    cap_html = f'<span class="ic-metric-cap">{_esc(caption)}</span>' if caption else ""
    return (
        f'<article class="ic-metric-card"><span class="ic-metric-label">{_esc(label)}</span>'
        f'<div class="ic-metric-row"><span class="ic-metric-val">{_esc(value)}</span>{delta_html}</div>'
        f"{spark_html}{cap_html}</article>"
    )


def render_terminal_window(code: str, *, title: str = "terminal") -> str:
    return (
        '<div class="ic-terminal"><div class="ic-terminal-bar">'
        '<span class="ic-terminal-dots" aria-hidden="true">'
        '<i class="ic-terminal-dot is-red"></i>'
        '<i class="ic-terminal-dot is-amber"></i>'
        '<i class="ic-terminal-dot is-green"></i>'
        f'</span><span class="ic-terminal-title">{_esc(title)}</span></div>'
        f'<pre class="ic-terminal-body"><code>{_esc(code)}</code></pre></div>'
    )


def render_browser_frame(
    inner_html: str,
    *,
    url: str = "iconcraft://local/preview",
) -> str:
    return (
        '<div class="ic-browser-frame"><div class="ic-browser-bar">'
        '<span class="ic-terminal-dots" aria-hidden="true">'
        '<i class="ic-terminal-dot is-red"></i>'
        '<i class="ic-terminal-dot is-amber"></i>'
        '<i class="ic-terminal-dot is-green"></i>'
        f'</span><span class="ic-browser-url">{_esc(url)}</span></div>'
        f'<div class="ic-browser-viewport">{inner_html}</div></div>'
    )


def render_comparison_matrix(
    columns: Sequence[str],
    rows: Sequence[Sequence[str]],
    *,
    featured_col: int | None = None,
    dim_header: str = "对比维度",
) -> str:
    label_cells = [f'<div class="ic-comparison-head">{_esc(dim_header)}</div>']
    for row in rows:
        label_cells.append(f'<div class="ic-comparison-cell ic-comparison-label">{_esc(row[0] if row else "")}</div>')
    cols_html = [f'<div class="ic-comparison-col">{"".join(label_cells)}</div>']

    for ci, col_title in enumerate(columns):
        cls = "ic-comparison-col is-featured" if featured_col == ci else "ic-comparison-col"
        cells = [f'<div class="ic-comparison-head">{_esc(col_title)}</div>']
        for row in rows:
            val = row[ci + 1] if len(row) > ci + 1 else ""
            cells.append(f'<div class="ic-comparison-cell">{_esc(val)}</div>')
        cols_html.append(f'<div class="{cls}">{"".join(cells)}</div>')

    return f'<div class="ic-comparison">{"".join(cols_html)}</div>'


def render_timeline(items: Sequence[dict[str, Any]]) -> str:
    lis: list[str] = []
    for item in items:
        date_str = item.get("date", "")
        tag = item.get("tag", "")
        tag_html = render_badge(str(tag), variant="outline") if tag else ""
        meta_html = (
            f'<div class="ic-timeline-meta"><span>{_esc(date_str)}</span>{tag_html}</div>'
            if (date_str or tag_html)
            else ""
        )
        body = item.get("body", "")
        body_html = f'<p class="ic-timeline-body">{_esc(body)}</p>' if body else ""
        lis.append(
            f'<li class="ic-timeline-item">{meta_html}'
            f'<h4 class="ic-timeline-title">{_esc(item.get("title", ""))}</h4>{body_html}</li>'
        )
    return f'<ol class="ic-timeline">{"".join(lis)}</ol>'


def render_gov_redhead(
    org_title: str,
    doc_number: str,
    *,
    main_title: str = "",
    date: str = "",
    body_html: str = "",
    seal_svg: str = "",
    seal_text: str = "",
) -> str:
    seal_glyph = (
        f'<span class="ic-stamp-seal-glyph">{_esc(seal_text).replace(chr(10), "<br>")}</span>'
        if seal_text
        else ""
    )
    seal_slot = (
        f'<div class="ic-stamp-seal-slot">{seal_svg}{seal_glyph}</div>'
        if (seal_svg or seal_text)
        else ""
    )
    title_block = f'<h2 class="ic-gov-title">{_esc(main_title)}</h2>' if main_title else "<div></div>"
    prose_block = render_prose(body_html, mode="gov") if body_html else ""
    return (
        f'<section class="ic-gov-redhead">'
        f'<div class="ic-gov-org">{_esc(org_title)}</div>'
        f'<div class="ic-gov-docnum-row"><span>{_esc(doc_number)}</span><span>{_esc(date)}</span></div>'
        f'<div class="ic-gov-rule"></div>'
        f'<div class="ic-gov-headline-row">{title_block}{seal_slot}</div>'
        f"{prose_block}</section>"
    )


__all__ = [
    "ALERT_VARIANTS",
    "BADGE_VARIANTS",
    "CARD_VARIANTS",
    "CSS_LAYERS",
    "TITLE_VARIANTS",
    "layers_for_components",
    "load_component_css",
    "load_component_registry",
    "render_alert",
    "render_badge",
    "render_bento_card",
    "render_browser_frame",
    "render_callout",
    "render_card",
    "render_comparison_matrix",
    "render_display_title",
    "render_gov_redhead",
    "render_magic_card",
    "render_metric_card",
    "render_prose",
    "render_steps",
    "render_table",
    "render_terminal_window",
    "render_timeline",
]
