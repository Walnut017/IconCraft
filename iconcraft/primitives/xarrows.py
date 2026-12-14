"""Python HTML helpers for IconCraft's offline DOM-to-DOM connector runtime (ic-xarrows)."""
from __future__ import annotations

import html

from iconcraft.vendor import verify_and_extract

XARROW_PATHS: tuple[str, ...] = ("smooth", "grid", "straight", "perfect")
XARROW_ANCHORS: tuple[str, ...] = ("auto", "top", "right", "bottom", "left", "center")


def xarrows_runtime_tags(*, inline: bool = False) -> str:
    """Return a <script> tag loading the SHA-256 verified ic-xarrows runtime."""
    js_path = verify_and_extract("ic-xarrows.js.gz")
    if inline:
        code = js_path.read_text(encoding="utf8").replace("</script>", "<\\/script>")
        return f'<script data-ic-vendor="ic-xarrows">{code}</script>'
    return f'<script src="{js_path.as_uri()}" data-ic-vendor="ic-xarrows"></script>'


def xarrow_tag(
    start: str,
    end: str,
    *,
    path: str = "smooth",
    head: str = "triangle",
    tail: str = "none",
    color: str = "var(--brand-primary, #2563eb)",
    grad_to: str | None = None,
    stroke_width: float = 2.2,
    dash: bool | str = False,
    start_anchor: str = "auto",
    end_anchor: str = "auto",
    curveness: float = 0.55,
    grid_break: str = "50%",
    radius: float = 10.0,
    pad_start: float = 4.0,
    pad_end: float = 6.0,
    bow: float = 0.18,
    head_size: float = 10.0,
    tail_size: float = 6.0,
    opacity: float = 1.0,
    label: str | None = None,
    label_bg: str | None = None,
    label_color: str | None = None,
) -> str:
    """Emit a declarative <ic-arrow> DOM tag hydrated automatically in-browser."""
    if path not in XARROW_PATHS:
        raise ValueError(f"Unknown xarrow path {path!r}. Valid: {XARROW_PATHS}")
    attrs: list[str] = [
        f'from="{html.escape(start, quote=True)}"',
        f'to="{html.escape(end, quote=True)}"',
        f'path="{html.escape(path, quote=True)}"',
        f'head="{html.escape(head, quote=True)}"',
        f'tail="{html.escape(tail, quote=True)}"',
        f'color="{html.escape(color, quote=True)}"',
        f'stroke-width="{stroke_width:g}"',
        f'start-anchor="{html.escape(start_anchor, quote=True)}"',
        f'end-anchor="{html.escape(end_anchor, quote=True)}"',
        f'curveness="{curveness:g}"',
        f'grid-break="{html.escape(grid_break, quote=True)}"',
        f'radius="{radius:g}"',
        f'pad-start="{pad_start:g}"',
        f'pad-end="{pad_end:g}"',
        f'bow="{bow:g}"',
        f'head-size="{head_size:g}"',
        f'tail-size="{tail_size:g}"',
    ]
    if grad_to:
        attrs.append(f'grad-to="{html.escape(grad_to, quote=True)}"')
    if dash:
        dash_val = "6 4" if dash is True else str(dash)
        attrs.append(f'dash="{html.escape(dash_val, quote=True)}"')
    if opacity < 1.0:
        attrs.append(f'opacity="{opacity:g}"')
    if label:
        attrs.append(f'label="{html.escape(label, quote=True)}"')
    if label_bg:
        attrs.append(f'label-bg="{html.escape(label_bg, quote=True)}"')
    if label_color:
        attrs.append(f'label-color="{html.escape(label_color, quote=True)}"')
    return f'<ic-arrow {" ".join(attrs)}></ic-arrow>'


__all__ = [
    "XARROW_ANCHORS",
    "XARROW_PATHS",
    "xarrow_tag",
    "xarrows_runtime_tags",
]
