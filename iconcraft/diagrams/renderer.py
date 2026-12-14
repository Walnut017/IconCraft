"""Flagship Dual-Layer HTML/CSS + SVG Hybrid Diagram Renderer (xyflow-modern, d2-executive,
excalidraw-sketch, and native Sequence Diagram engine) plus standalone SVG and native OOXML .pptx export.
"""
from html import escape
import json
import math
from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET

from ..assets import render_asset
from ..catalog import Catalog, validate_svg_v2
from ..html_engine.browser import BrowserRenderer, detect_browser
from ..html_engine.css_tokens import document
from ..media import FONT, raster
from ..styles.icon_renderer import Canvas
from ..tokens.color import contrast_ratio, hex_to_srgb, luminance
from ..tokens.gradients import gradient_coords, min_gradient_contrast
from ..tokens.system import derive_theme, get_theme, mix, rgba
from ..tokens.typography import measure
from ..vendor import verify_and_extract
from .mermaid_bridge import (
    build_mermaid_themed_html,
    is_mermaid_flowchart,
    is_mermaid_sequence,
    mermaid_sequence_to_diagram_spec,
    mermaid_to_diagram_spec,
)
from .router import RoutedEdge, route_edges
from .solver import DiagramLayout, NodeBox, solve_diagram


def _svg_node_icon(canvas: Canvas, uid: str, x: float, y: float, size: float, variant: str) -> str:
    if not uid or (uid not in canvas.cat.assets and uid not in ("lucide/shield-check",)):
        return ""
    return canvas.icon(uid, x, y, size, variant, sw=max(1.5, size * 0.055))


def _html_node_icon(
    catalog: Catalog,
    uid: str,
    style_name: str,
    variant: str,
    size: int,
    slot: str,
    brand: str | None,
) -> str:
    if not uid or (uid not in catalog.assets and uid not in ("lucide/shield-check",)):
        return ""
    return (
        '<span class="dg-node-ic">'
        + render_asset(catalog, uid, style_name, variant, size=size, brand=brand, slot=slot)
        + "</span>"
    )


def _node_box_boundary_to_point(box: NodeBox, tx: float, ty: float) -> tuple[float, float]:
    dx, dy = tx - box.cx, ty - box.cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return box.cx, box.cy
    sx = (box.w / 2.0) / abs(dx) if abs(dx) > 1e-6 else 1e9
    sy = (box.h / 2.0) / abs(dy) if abs(dy) > 1e-6 else 1e9
    s = min(sx, sy)
    return round(box.cx + dx * s, 1), round(box.cy + dy * s, 1)


def _render_sequence_html(
    spec: dict,
    layout: DiagramLayout,
    *,
    cat: Catalog | None = None,
) -> tuple[str, set[str], bool]:
    """Render a Stripe / Eraser / D2-grade Sequence Diagram via dual-layer HTML/CSS + SVG."""
    catalog = cat or Catalog()
    brand = spec.get("brand")
    theme_name = spec["style"]
    t = derive_theme(brand, theme_name) if brand else get_theme(theme_name)
    dark = luminance(hex_to_srgb(t.canvas_bg)) < 0.20
    dstyle = layout.diagram_style
    seq = layout.sequence_data or {}
    used_packs: set[str] = set()

    role_accents = {
        "start": t.semantic_positive,
        "primary": t.brand_primary,
        "decision": t.accent_highlight,
        "end": t.brand_secondary,
        "normal": t.brand_secondary,
    }
    actor_cols = seq.get("actors", [])
    lifeline_top = float(seq.get("lifeline_top", 220.0))
    lifeline_bottom = float(seq.get("lifeline_bottom", layout.height - 60.0))
    footer_h = float(seq.get("footer_h", 34.0))
    autonumber = bool(seq.get("autonumber", True))

    # Build top Actor cards & bottom subtle lifeline terminal chips
    actors_html: list[str] = []
    footers_html: list[str] = []
    actor_nodes = list(layout.nodes.values())
    for i, actor in enumerate(actor_nodes):
        acc = role_accents.get(actor.role, t.brand_secondary)
        ic_html = ""
        if actor.icon:
            used_packs.add(actor.icon.split("/")[0])
            ic_var = "gradient-badge" if actor.role == "primary" else ("glass-pill" if dark else "tinted-squircle")
            ic_html = _html_node_icon(catalog, actor.icon, theme_name, ic_var, 34, f"seq_a{i}", brand)
        tag_txt = actor.tag or ("PRIMARY" if actor.role == "primary" else "SERVICE")
        actors_html.append(
            f'<article class="sq-actor role-{actor.role}" style="left:{actor.x:g}px;top:{actor.y:g}px;width:{actor.w:g}px;height:{actor.h:g}px;--sq-acc:{acc}">'
            f'<div class="sq-actor-bar"></div>'
            f'<div class="sq-actor-body">{ic_html}<div class="sq-actor-meta">'
            f'<span class="sq-actor-tag">{escape(tag_txt)}</span>'
            f'<h3>{escape(actor.label)}</h3></div></div></article>'
        )
        fw = min(actor.w, max(124.0, measure(actor.label, 11.5) + 34.0))
        fx = actor.cx - fw / 2.0
        footers_html.append(
            f'<div class="sq-footer-chip role-{actor.role}" style="left:{fx:g}px;top:{lifeline_bottom:g}px;width:{fw:g}px;height:{footer_h:g}px;--sq-acc:{acc}">'
            f'<span class="sq-dot"></span><span>{escape(actor.label)}</span></div>'
        )

    # SVG Layer: alternating row tracks, dashed lifelines, activation capsules, message arrows
    svg_layers: list[str] = []
    svg_defs: list[str] = []
    band_col = rgba("#FFFFFF", 0.026) if dark else rgba(t.ink_primary, 0.022)
    msgs = seq.get("messages", [])
    frags = seq.get("fragments", [])

    # Fragments container behind arrows
    frag_html: list[str] = []
    for fg in frags:
        else_html = ""
        if fg.get("else_y") is not None:
            rel_y = fg["else_y"] - fg["y"]
            elbl = fg.get("else_label") or "ELSE"
            else_html = (
                f'<div class="sq-frag-else" style="top:{rel_y:g}px">'
                f'<span>[{escape(elbl)}]</span></div>'
            )
        frag_html.append(
            f'<div class="sq-frag" style="left:{fg["x"]:g}px;top:{fg["y"]:g}px;width:{fg["w"]:g}px;height:{fg["h"]:g}px">'
            f'<div class="sq-frag-tab"><strong>{escape(fg["kind"])}</strong><span>{escape(fg["label"])}</span></div>'
            f'{else_html}</div>'
        )

    # Alternating row bands for effortless cross-column eye tracking
    left_band_x = max(24.0, (actor_nodes[0].x - 14.0) if actor_nodes else 40.0)
    right_band_x = min(layout.width - 24.0, (actor_nodes[-1].right + 14.0) if actor_nodes else layout.width - 40.0)
    for idx, msg in enumerate(msgs):
        if idx % 2 == 1:
            svg_layers.append(
                f'<rect x="{left_band_x:g}" y="{msg["y_top"]:g}" width="{max(100.0, right_band_x - left_band_x):g}" '
                f'height="{msg["row_h"]:g}" rx="8" fill="{band_col}"/>'
            )

    # Soft muted lifelines
    lifeline_stroke = rgba(t.ink_muted, 0.34 if dark else 0.30)
    for a in actor_cols:
        svg_layers.append(
            f'<line x1="{a["cx"]:g}" y1="{lifeline_top:g}" x2="{a["cx"]:g}" y2="{lifeline_bottom:g}" '
            f'stroke="{lifeline_stroke}" stroke-width="1.5" stroke-dasharray="5 5"/>'
        )

    # Activation Capsules (12px soft tinted bars with top/bottom circular caps)
    act_fill = rgba(t.brand_primary, 0.18 if dark else 0.12)
    act_stroke = t.brand_primary
    for act in seq.get("activations", []):
        ax = float(act["x"]) - 6.0 + int(act.get("depth", 0)) * 7.0
        ay1 = float(act["y1"])
        ay2 = float(act["y2"])
        ah = max(24.0, ay2 - ay1)
        svg_layers.append(
            f'<rect x="{ax:g}" y="{ay1:g}" width="12" height="{ah:g}" rx="6" '
            f'fill="{act_fill}" stroke="{act_stroke}" stroke-width="1.6"/>'
            f'<circle cx="{ax + 6.0:g}" cy="{ay1:g}" r="3.2" fill="{t.surface_bg}" stroke="{act_stroke}" stroke-width="1.6"/>'
            f'<circle cx="{ax + 6.0:g}" cy="{ay1 + ah:g}" r="3.2" fill="{act_stroke}"/>'
        )

    # Message Arrows & Floating Frosted Message Cards (Zero Lifeline Clashes)
    async_stroke = mix(t.canvas_bg, t.ink_secondary, 0.72 if dark else 0.65)
    msg_cards_html: list[str] = []
    notes_html: list[str] = []

    for msg in msgs:
        sx = float(msg["src_x"])
        dx = float(msg["dst_x"])
        y = float(msg["arrow_y"])
        is_self = bool(msg["is_self"])
        kind = msg["kind"]
        step = int(msg["step"])
        lbl = msg["label"]
        src_pad = 6.0 if msg["src_active_depth"] >= 0 else 0.0
        dst_pad = 6.0 if msg["dst_active_depth"] >= 0 else 0.0

        num_badge = f'<span class="sq-step-num mono">{step:02d}</span>' if autonumber else ""
        if is_self:
            x_start = sx + src_pad
            loop_r = 46.0
            yb = float(msg["loop_bottom"])
            r_arc = 11.0
            d = (
                f"M{x_start:.1f} {y:.1f} "
                f"L{x_start + loop_r - r_arc:.1f} {y:.1f} "
                f"Q{x_start + loop_r:.1f} {y:.1f} {x_start + loop_r:.1f} {y + r_arc:.1f} "
                f"L{x_start + loop_r:.1f} {yb - r_arc:.1f} "
                f"Q{x_start + loop_r:.1f} {yb:.1f} {x_start + loop_r - r_arc:.1f} {yb:.1f} "
                f"L{x_start + 8.0:.1f} {yb:.1f}"
            )
            col = t.brand_primary
            svg_layers.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2" stroke-linecap="round"/>')
            svg_layers.append(f'<circle cx="{x_start:g}" cy="{y:g}" r="3.2" fill="{col}"/>')
            svg_layers.append(
                f'<polygon points="{x_start + 9.5:g},{yb - 4.8:g} {x_start:g},{yb:g} {x_start + 9.5:g},{yb + 4.8:g}" fill="{col}"/>'
            )
            badge_x = x_start + loop_r + 14.0
            badge_y = (y + yb) / 2.0
            msg_cards_html.append(
                f'<div class="sq-msg-card is-self" style="left:{badge_x:g}px;top:{badge_y:g}px">'
                f'{num_badge}<span class="sq-msg-txt">{escape(lbl)}</span></div>'
            )
        else:
            going_right = dx > sx
            x0 = sx + (src_pad if going_right else -src_pad)
            x1 = dx - (dst_pad if going_right else -dst_pad)
            is_async = kind == "async"
            col = async_stroke if is_async else t.brand_primary
            dash = 'stroke-dasharray="5 4"' if is_async else ""
            if not is_async:
                gid = f"ic-seq-g-{step}"
                svg_defs.append(
                    f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" '
                    f'x1="{x0:g}" y1="{y:g}" x2="{x1:g}" y2="{y:g}">'
                    f'<stop offset="0%" stop-color="{t.brand_primary}"/>'
                    f'<stop offset="100%" stop-color="{t.brand_secondary}"/></linearGradient>'
                )
                stroke_ref = f"url(#{gid})"
                head_col = t.brand_secondary
            else:
                stroke_ref = col
                head_col = col

            tip_offset = -9.0 if going_right else 9.0
            svg_layers.append(
                f'<line x1="{x0:g}" y1="{y:g}" x2="{x1 + (tip_offset if not is_async else 0):g}" y2="{y:g}" '
                f'stroke="{stroke_ref}" stroke-width="{"1.65" if is_async else "2.1"}" stroke-linecap="round" {dash}/>'
            )
            svg_layers.append(f'<circle cx="{x0:g}" cy="{y:g}" r="3" fill="{t.surface_bg}" stroke="{col}" stroke-width="1.8"/>')
            if is_async:
                svg_layers.append(
                    f'<polyline points="{x1 + tip_offset:g},{y - 5:g} {x1:g},{y:g} {x1 + tip_offset:g},{y + 5:g}" '
                    f'fill="none" stroke="{head_col}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
                )
            else:
                svg_layers.append(
                    f'<polygon points="{x1 + tip_offset:g},{y - 4.8:g} {x1:g},{y:g} {x1 + tip_offset:g},{y + 4.8:g}" fill="{head_col}"/>'
                )
            mid_x = (x0 + x1) / 2.0
            pill_y = y - 20.0
            msg_cards_html.append(
                f'<div class="sq-msg-card {"is-async" if is_async else "is-sync"}" style="left:{mid_x:g}px;top:{pill_y:g}px">'
                f'{num_badge}<span class="sq-msg-txt">{escape(lbl)}</span></div>'
            )

        if msg.get("note") and msg.get("note_y") is not None:
            tgt_id = msg.get("note_target") or msg["to"]
            tgt_cx = layout.nodes[tgt_id].cx if tgt_id in layout.nodes else sx
            notes_html.append(
                f'<div class="sq-note" style="left:{tgt_cx:g}px;top:{msg["note_y"]:g}px">{escape(msg["note"])}</div>'
            )

    card_bg = "rgba(17, 22, 37, 0.94)" if dark else "rgba(255, 255, 255, 0.98)"
    pill_bg = mix(t.canvas_bg, t.surface_bg, 0.92)
    extra_css = f"""
    html, body {{
      margin: 0;
      padding: 0;
      background: var(--canvas-bg);
    }}
    .sq-canvas {{
      position: relative;
      width: {layout.width:g}px;
      height: {layout.height:g}px;
      overflow: hidden;
      background-color: var(--canvas-bg);
      background-image: radial-gradient({rgba(t.ink_primary, 0.11 if dark else 0.08)} 1px, transparent 1px);
      background-size: 24px 24px;
    }}
    .sq-ambient {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      background:
        radial-gradient(ellipse 46% 32% at 14% 4%, {rgba(t.brand_primary, 0.09 if dark else 0.055)}, transparent 62%),
        radial-gradient(ellipse 40% 30% at 88% 92%, {rgba(t.brand_secondary, 0.07 if dark else 0.04)}, transparent 62%);
    }}
    .dg-header {{
      position: absolute;
      left: 52px;
      top: 28px;
      right: 52px;
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 24px;
      z-index: 4;
    }}
    .dg-header-title {{ display: grid; gap: 6px; }}
    .dg-header h1 {{ font-size: 27px; line-height: 1.18; color: var(--ink-primary); }}
    .dg-header p {{ font-size: 13.5px; color: var(--ink-secondary); }}
    .dg-kicker {{
      display: inline-flex;
      align-items: center;
      padding: 4px 12px;
      border-radius: 999px;
      background: var(--hero-gradient);
      color: var(--ink-on-accent);
      font-family: var(--font-mono-num);
      font-size: 11px;
      font-weight: 760;
      letter-spacing: 0.06em;
      width: fit-content;
    }}
    .sq-legend {{
      display: inline-flex;
      align-items: center;
      gap: 14px;
      padding: 7px 14px;
      border-radius: 999px;
      background: {rgba('#FFFFFF', 0.06) if dark else rgba('#FFFFFF', 0.88)};
      border: 1px solid var(--border-hairline);
      font-size: 11.5px;
      font-weight: 600;
      color: var(--ink-secondary);
      white-space: nowrap;
    }}
    .sq-leg-item {{ display: inline-flex; align-items: center; gap: 6px; }}
    .sq-leg-line {{ width: 18px; height: 2px; border-radius: 2px; background: var(--brand-primary); }}
    .sq-leg-dash {{ width: 18px; height: 0; border-top: 2px dashed {async_stroke}; }}
    .sq-leg-act {{ width: 8px; height: 14px; border-radius: 4px; background: {act_fill}; border: 1.4px solid var(--brand-primary); }}
    .sq-svg {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      pointer-events: none;
      z-index: 2;
    }}
    .sq-actor {{
      position: absolute;
      z-index: 4;
      border-radius: 14px;
      background: {card_bg};
      border: 1px solid {rgba('#FFFFFF', 0.12) if dark else mix(t.surface_bg, t.ink_primary, 0.13)};
      box-shadow: var(--shadow-card);
      display: flex;
      flex-direction: column;
      justify-content: center;
    }}
    .sq-actor.role-primary {{
      border-color: {rgba(t.brand_primary, 0.48)};
      background: {mix(t.surface_bg, t.brand_primary, 0.14 if dark else 0.04)};
    }}
    .sq-actor-bar {{
      height: 4px;
      margin: 0 14px;
      border-radius: 0 0 4px 4px;
      background: var(--sq-acc);
    }}
    .sq-actor-body {{
      flex: 1;
      display: flex;
      align-items: center;
      gap: 11px;
      padding: 8px 14px 10px;
    }}
    .sq-actor-meta {{ display: grid; gap: 2px; min-width: 0; }}
    .sq-actor-tag {{
      font-family: var(--font-mono-num);
      font-size: 9.8px;
      font-weight: 760;
      letter-spacing: 0.07em;
      color: var(--sq-acc);
    }}
    .sq-actor h3 {{ font-size: 14.2px; font-weight: 740; color: var(--ink-primary); margin: 0; line-height: 1.24; }}
    .dg-node-ic {{ flex: none; display: inline-flex; }}
    .dg-node-ic svg {{ display: block; }}
    .sq-footer-chip {{
      position: absolute;
      z-index: 4;
      border-radius: 999px;
      background: {card_bg};
      border: 1px solid var(--border-hairline);
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 7px;
      font-size: 11.2px;
      font-weight: 650;
      color: var(--ink-secondary);
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
    }}
    .sq-dot {{ width: 7px; height: 7px; border-radius: 999px; background: var(--sq-acc); flex: none; }}
    .sq-msg-card {{
      position: absolute;
      z-index: 6;
      transform: translate(-50%, -50%);
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 4px 11px 4px 6px;
      border-radius: 10px;
      background: {pill_bg};
      border: 1px solid {rgba(t.brand_primary, 0.24) if not dark else rgba('#FFFFFF', 0.14)};
      box-shadow: 0 2px 8px {rgba('#0F172A', 0.28 if dark else 0.06)};
      font-size: 12px;
      font-weight: 640;
      color: var(--ink-primary);
      white-space: nowrap;
    }}
    .sq-msg-card.is-self {{
      transform: translate(0, -50%);
    }}
    .sq-msg-card.is-async {{
      border-style: dashed;
      border-color: {rgba(t.ink_secondary, 0.28)};
      color: var(--ink-secondary);
      font-weight: 580;
    }}
    .sq-step-num {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-width: 22px;
      height: 20px;
      padding: 0 5px;
      border-radius: 6px;
      background: {rgba(t.brand_primary, 0.16) if dark else t.surface_tinted};
      color: var(--brand-primary);
      font-size: 10.8px;
      font-weight: 780;
    }}
    .sq-msg-card.is-async .sq-step-num {{
      background: {rgba(t.ink_secondary, 0.14)};
      color: var(--ink-secondary);
    }}
    .sq-frag {{
      position: absolute;
      z-index: 1;
      border-radius: 14px;
      border: 1.4px dashed {rgba(t.brand_primary, 0.36)};
      background: {rgba(t.brand_primary, 0.025)};
      pointer-events: none;
    }}
    .sq-frag-tab {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 3px 12px;
      border-radius: 12px 0 10px 0;
      background: {rgba(t.brand_primary, 0.12)};
      border-right: 1px solid {rgba(t.brand_primary, 0.24)};
      border-bottom: 1px solid {rgba(t.brand_primary, 0.24)};
      font-size: 11px;
    }}
    .sq-frag-tab strong {{ font-family: var(--font-mono-num); color: var(--brand-primary); font-weight: 800; }}
    .sq-frag-tab span {{ color: var(--ink-secondary); font-weight: 600; }}
    .sq-frag-else {{
      position: absolute;
      left: 0; right: 0;
      border-top: 1px dashed {rgba(t.brand_primary, 0.30)};
      padding: 3px 12px;
      font-size: 11px;
      color: var(--ink-muted);
    }}
    .sq-note {{
      position: absolute;
      z-index: 6;
      transform: translateX(-50%);
      padding: 6px 12px;
      border-radius: 8px;
      background: var(--surface-tinted);
      border-left: 3.5px solid var(--accent-highlight);
      border-top: 1px solid var(--border-hairline);
      border-right: 1px solid var(--border-hairline);
      border-bottom: 1px solid var(--border-hairline);
      font-size: 11.5px;
      color: var(--ink-secondary);
      white-space: nowrap;
      box-shadow: 0 3px 10px rgba(0, 0, 0, 0.06);
    }}
    """
    sub_html = f"<p>{escape(layout.subtitle)}</p>" if layout.subtitle else ""
    svg_overlay = (
        f'<svg id="ic-seq-svg" class="sq-svg" viewBox="0 0 {layout.width:g} {layout.height:g}">'
        f'<defs>{"".join(svg_defs)}</defs>{"".join(svg_layers)}</svg>'
    )
    body = (
        f'<main class="sq-canvas">'
        f'<div class="sq-ambient"></div>'
        f'<header class="dg-header">'
        f'<div class="dg-header-title"><span class="dg-kicker">SEQUENCE ARCHITECTURE · {escape(dstyle.upper())}</span>'
        f'<h1>{escape(layout.title)}</h1>{sub_html}</div>'
        f'<div class="sq-legend">'
        f'<span class="sq-leg-item"><span class="sq-leg-line"></span>同步调用</span>'
        f'<span class="sq-leg-item"><span class="sq-leg-dash"></span>异步返回</span>'
        f'<span class="sq-leg-item"><span class="sq-leg-act"></span>生命周期</span>'
        f'</div></header>'
        f'{"".join(frag_html)}'
        f'{svg_overlay}'
        f'{"".join(actors_html)}'
        f'{"".join(footers_html)}'
        f'{"".join(msg_cards_html)}'
        f'{"".join(notes_html)}'
        f'</main>'
    )
    return document(body, t, title=layout.title, extra_css=extra_css), used_packs, False


def _render_poly_node_html(
    node: NodeBox,
    idx: int,
    *,
    catalog: Catalog,
    theme_name: str,
    brand: str | None,
    t,
    dark: bool,
    dstyle: str,
    used_packs: set[str],
) -> str:
    """Render an architecturally varied HTML node card matched to node.shape."""
    shape = node.shape
    if dstyle == "excalidraw-sketch":
        ic_var = "minimal-line"
        ic_size = 30
    elif shape == "gradient-hero":
        ic_var = "glass-pill"
        ic_size = 38
    elif shape == "capsule":
        ic_var = "minimal-line"
        ic_size = 22
    else:
        ic_var = "glass-pill" if dark else "tinted-squircle"
        ic_size = 34

    ic_html = ""
    if node.icon:
        used_packs.add(node.icon.split("/")[0])
        ic_html = _html_node_icon(catalog, node.icon, theme_name, ic_var, ic_size, f"nd{idx}", brand)

    tag_html = f'<span class="dg-node-tag">{escape(node.tag)}</span>' if node.tag else ""
    sub_html = f'<p class="dg-node-sub">{escape(node.sublabel)}</p>' if node.sublabel else ""
    met_html = f'<span class="dg-node-metric mono">{escape(node.metric)}</span>' if node.metric else ""
    date_html = f'<span class="dg-date-pill mono">{escape(node.date)}</span>' if node.date else ""
    foot_html = f'<div class="dg-node-foot">{met_html}</div>' if met_html else ""

    if dstyle == "excalidraw-sketch":
        inner = (
            f'{date_html}{tag_html}'
            f'<div class="dg-node-head">{ic_html}<h3>{escape(node.label)}</h3></div>'
            f'{sub_html}{foot_html}'
        )
        return (
            f'<article class="dg-node shape-{shape} role-{node.role}" '
            f'style="left:{node.x:g}px;top:{node.y:g}px;width:{node.w:g}px;min-height:{node.h:g}px">'
            f'<div class="dg-node-inner">{inner}</div></article>'
        )

    if shape == "capsule":
        dot_col = t.semantic_positive if node.role == "start" else t.brand_secondary
        badge = f'<span class="dg-cap-avatar" style="--cap-col:{dot_col}">{ic_html or "<span class=dg-cap-dot></span>"}</span>'
        inner = (
            f'{date_html}<div class="dg-cap-row">{badge}'
            f'<div class="dg-cap-copy">{tag_html}<h3>{escape(node.label)}</h3>{sub_html}</div>'
            f'<span class="dg-cap-live" style="background:{dot_col}"></span></div>'
        )
    elif shape == "gradient-hero":
        inner = (
            f'{date_html}<div class="dg-hero-top">{tag_html}{ic_html}</div>'
            f'<h3>{escape(node.label)}</h3>{sub_html}{foot_html}'
        )
    elif shape == "split-band":
        inner = (
            f'{date_html}<div class="dg-split-head">{tag_html or "<span class=dg-node-tag>MODULE</span>"}{ic_html}</div>'
            f'<div class="dg-split-body"><h3>{escape(node.label)}</h3>{sub_html}{foot_html}</div>'
        )
    elif shape == "layered-stack":
        inner = (
            f'<div class="dg-stack-plate plate-b" aria-hidden="true"></div>'
            f'<div class="dg-stack-plate plate-a" aria-hidden="true"></div>'
            f'<div class="dg-stack-front">{date_html}'
            f'<div class="dg-node-head">{ic_html}<div class="dg-stack-titles">{tag_html}<h3>{escape(node.label)}</h3></div></div>'
            f'{sub_html}{foot_html}</div>'
        )
    elif shape == "diamond-gate":
        cut = min(22.0, round(node.w * 0.09, 1))
        flat_y = round(node.h * 0.24, 1)
        poly_d = (
            f"M{cut:g},1 L{node.w - cut:g},1 L{node.w - 1:g},{flat_y:g} "
            f"L{node.w - 1:g},{node.h - flat_y:g} L{node.w - cut:g},{node.h - 1:g} "
            f"L{cut:g},{node.h - 1:g} L1,{node.h - flat_y:g} L1,{flat_y:g} Z"
        )
        gate_fill = rgba(t.accent_highlight, 0.14 if dark else 0.075)
        gate_stroke = rgba(t.accent_highlight, 0.72)
        gate_svg = (
            f'<svg class="dg-gate-bg" viewBox="0 0 {node.w:g} {node.h:g}" preserveAspectRatio="none" aria-hidden="true">'
            f'<path d="{poly_d}" fill="{gate_fill}" stroke="{gate_stroke}" stroke-width="1.8"/>'
            f'<circle cx="{cut:g}" cy="1" r="2.2" fill="{t.accent_highlight}"/>'
            f'<circle cx="{node.w - cut:g}" cy="1" r="2.2" fill="{t.accent_highlight}"/>'
            f'</svg>'
        )
        inner = (
            f'{gate_svg}<div class="dg-gate-body">{date_html}{tag_html}'
            f'<div class="dg-node-head dg-head-center">{ic_html}<h3>{escape(node.label)}</h3></div>'
            f'{sub_html}{foot_html}</div>'
        )
    elif shape == "metric-kpi":
        import re as _re
        m_p = _re.search(r"([0-9]+(?:\.[0-9]+)?)\s*%", node.metric or "")
        pct_val = max(22.0, min(92.0, float(m_p.group(1)))) if m_p else 64.0
        is_neg_good = "-" in (node.metric or "")
        fill_bg = t.semantic_positive if is_neg_good else "var(--hero-gradient)"
        num_col = t.semantic_positive if is_neg_good else "var(--brand-primary)"
        hero_num = f'<div class="dg-kpi-num mono" style="color:{num_col}">{escape(node.metric)}</div>' if node.metric else ""
        inner = (
            f'{date_html}<div class="dg-hero-top">{tag_html}{ic_html}</div>'
            f'{hero_num}<h3>{escape(node.label)}</h3>{sub_html}'
            f'<div class="dg-kpi-bar"><span class="dg-kpi-fill" style="width:{pct_val:g}%;background:{fill_bg}"></span></div>'
        )
    else:
        inner = (
            f'{date_html}{tag_html}'
            f'<div class="dg-node-head">{ic_html}<h3>{escape(node.label)}</h3></div>'
            f'{sub_html}{foot_html}'
        )

    return (
        f'<article class="dg-node shape-{shape} role-{node.role}" '
        f'style="left:{node.x:g}px;top:{node.y:g}px;width:{node.w:g}px;min-height:{node.h:g}px">'
        f'{inner}</article>'
    )


# ---------------------------------------------------------------------------
# 1. Dual-Layer HTML/CSS + SVG Hybrid Renderer (xyflow / D2 / Excalidraw / Sequence)
# ---------------------------------------------------------------------------

def render_diagram_html(
    spec: dict,
    layout: DiagramLayout,
    routed: list[RoutedEdge],
    *,
    cat: Catalog | None = None,
) -> tuple[str, set[str], bool]:
    """Render a DiagramLayout into flagship dual-layer HTML/CSS + SVG (or Excalidraw Rough.js).

    Returns (html_text, used_packs, needs_local_scripts).
    """
    if layout.diagram_type == "sequence":
        return _render_sequence_html(spec, layout, cat=cat)

    catalog = cat or Catalog()
    brand = spec.get("brand")
    theme_name = spec["style"]
    t = derive_theme(brand, theme_name) if brand else get_theme(theme_name)
    dark = luminance(hex_to_srgb(t.canvas_bg)) < 0.20
    dstyle = layout.diagram_style
    dtype = layout.diagram_type
    used_packs: set[str] = set()

    # Palette adjustments for Excalidraw sketch aesthetic
    sketch_bg = "#FAF8F2" if not dark else "#131720"
    sketch_card = "#FFFFFF" if not dark else "#1B2230"
    sketch_ink = "#1E293B" if not dark else "#F1F5F9"
    sketch_muted = "#475569" if not dark else "#CBD5E1"

    edge_defs: list[str] = []
    edge_paths: list[str] = []
    handles_seen: set[tuple[float, float]] = set()
    handle_dots: list[str] = []

    normal_stroke = mix(t.canvas_bg, t.ink_secondary, 0.56 if dark else 0.62)
    feedback_stroke = t.accent_highlight

    if dstyle != "excalidraw-sketch":
        for idx, edge in enumerate(routed):
            handles_seen.add(edge.start)
            handles_seen.add(edge.end)
            if edge.kind == "primary":
                x1, y1 = edge.start
                x2, y2 = edge.end
                gid = f"ic-dg-eg-{idx}"
                edge_defs.append(
                    f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" '
                    f'x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}">'
                    f'<stop offset="0%" stop-color="{t.brand_primary}"/>'
                    f'<stop offset="100%" stop-color="{t.brand_secondary}"/>'
                    f"</linearGradient>"
                )
                stroke = f"url(#{gid})"
                arrow_col = t.brand_secondary
                sw = "2.25"
                dash = ""
                cls = "edge-path edge-primary"
                edge_paths.append(
                    f'<path d="{edge.path_d}" fill="none" stroke="{t.brand_primary}" '
                    f'stroke-width="7" stroke-opacity="{0.14 if dark else 0.11}" stroke-linecap="round"/>'
                )
            elif edge.kind == "feedback":
                stroke = feedback_stroke
                arrow_col = feedback_stroke
                sw = "1.85"
                dash = 'stroke-dasharray="6 4"'
                cls = "edge-path edge-feedback"
            elif edge.kind == "dashed":
                stroke = normal_stroke
                arrow_col = normal_stroke
                sw = "1.65"
                dash = 'stroke-dasharray="5 4"'
                cls = "edge-path edge-dashed"
                # Subtle origin diamond pip for conditional branch edges
                edge_paths.append(
                    f'<rect x="{edge.start[0] - 3.2:g}" y="{edge.start[1] - 3.2:g}" width="6.4" height="6.4" '
                    f'transform="rotate(45 {edge.start[0]:g} {edge.start[1]:g})" fill="{t.surface_bg}" stroke="{normal_stroke}" stroke-width="1.4"/>'
                )
            else:
                stroke = normal_stroke
                arrow_col = normal_stroke
                sw = "1.65"
                dash = ""
                cls = "edge-path"

            edge_paths.append(
                f'<path class="{cls}" d="{edge.path_d}" fill="none" stroke="{stroke}" '
                f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" {dash}/>'
            )
            if edge.mid_chevron:
                (mx, my), (ux, uy) = edge.mid_chevron
                px, py = -uy, ux
                sz = 4.6
                edge_paths.append(
                    f'<polyline points="{mx - ux * sz + px * sz:g},{my - uy * sz + py * sz:g} '
                    f'{mx + ux * sz * 0.7:g},{my + uy * sz * 0.7:g} '
                    f'{mx - ux * sz - px * sz:g},{my - uy * sz - py * sz:g}" '
                    f'fill="none" stroke="{t.brand_secondary}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
                )
            p1, p2, p3 = edge.arrow_points
            if edge.kind == "dashed":
                edge_paths.append(
                    f'<polyline points="{p1[0]:g},{p1[1]:g} {p2[0]:g},{p2[1]:g} {p3[0]:g},{p3[1]:g}" '
                    f'fill="none" stroke="{arrow_col}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>'
                )
            else:
                edge_paths.append(
                    f'<polygon points="{p1[0]:g},{p1[1]:g} {p2[0]:g},{p2[1]:g} {p3[0]:g},{p3[1]:g}" fill="{arrow_col}"/>'
                )

        if dstyle == "xyflow-modern" and dtype in ("layered-arch", "dag-flow", "swimlane", "hub-spoke"):
            for hx, hy in sorted(handles_seen):
                handle_dots.append(f'<span class="xy-handle" style="left:{hx:g}px;top:{hy:g}px"></span>')

    # Special SVG decorations (Integrated Flywheel Spokes & Orbital Chassis, Funnel Layers, Timeline Spine)
    special_svg_layers: list[str] = []
    special_html_layers: list[str] = []

    if dtype == "flywheel" and layout.center_hub:
        hub = layout.center_hub
        cx_h, cy_h = float(hub["cx"]), float(hub["cy"])
        r = float(hub["r"])
        outer_r = float(hub.get("outer_r", r + 24.0))
        rx_o = float(hub.get("rx", 340.0))
        ry_o = float(hub.get("ry", 258.0))

        # Subtle concentric radar tick marks + structural ring guides
        special_svg_layers.append(
            f'<ellipse cx="{cx_h:g}" cy="{cy_h:g}" rx="{rx_o:g}" ry="{ry_o:g}" '
            f'fill="none" stroke="{rgba(t.brand_primary, 0.14)}" stroke-width="10"/>'
            f'<ellipse cx="{cx_h:g}" cy="{cy_h:g}" rx="{rx_o:g}" ry="{ry_o:g}" '
            f'fill="none" stroke="{rgba(t.brand_primary, 0.30)}" stroke-width="1.4" stroke-dasharray="4 6"/>'
            f'<circle cx="{cx_h:g}" cy="{cy_h:g}" r="{outer_r:g}" fill="none" stroke="{rgba(t.brand_primary, 0.25)}" stroke-width="1.4" stroke-dasharray="3 5"/>'
        )
        for deg_tick in range(0, 360, 15):
            rad = math.radians(deg_tick)
            t1 = outer_r + 5.0
            t2 = outer_r + (11.0 if deg_tick % 45 == 0 else 8.0)
            special_svg_layers.append(
                f'<line x1="{cx_h + t1 * math.cos(rad):.1f}" y1="{cy_h + t1 * math.sin(rad):.1f}" '
                f'x2="{cx_h + t2 * math.cos(rad):.1f}" y2="{cy_h + t2 * math.sin(rad):.1f}" '
                f'stroke="{rgba(t.brand_primary, 0.32 if deg_tick % 45 == 0 else 0.18)}" stroke-width="{1.6 if deg_tick % 45 == 0 else 1.0}"/>'
            )

        # Physical Radial Spokes tying Center Hub to EVERY outer node card!
        for idx_s, node in enumerate(layout.nodes.values()):
            end_x, end_y = _node_box_boundary_to_point(node, cx_h, cy_h)
            ang = math.atan2(end_y - cy_h, end_x - cx_h)
            sx = cx_h + r * math.cos(ang)
            sy = cy_h + r * math.sin(ang)
            gid_sp = f"ic-fw-sp-{idx_s}"
            edge_defs.append(
                f'<linearGradient id="{gid_sp}" gradientUnits="userSpaceOnUse" '
                f'x1="{sx:g}" y1="{sy:g}" x2="{end_x:g}" y2="{end_y:g}">'
                f'<stop offset="0%" stop-color="{t.brand_primary}"/>'
                f'<stop offset="100%" stop-color="{t.brand_secondary}" stop-opacity="0.45"/></linearGradient>'
            )
            special_svg_layers.append(
                f'<line x1="{sx:g}" y1="{sy:g}" x2="{end_x:g}" y2="{end_y:g}" '
                f'stroke="url(#{gid_sp})" stroke-width="2.2" stroke-linecap="round"/>'
                f'<circle cx="{sx:g}" cy="{sy:g}" r="4.2" fill="{t.surface_bg}" stroke="{t.brand_primary}" stroke-width="2"/>'
                f'<circle cx="{end_x:g}" cy="{end_y:g}" r="4.2" fill="{t.brand_secondary}" stroke="{t.surface_bg}" stroke-width="1.5"/>'
            )

        hub_ic = _html_node_icon(catalog, "lucide/refresh-cw", theme_name, "tinted-squircle", 30, "fw_hub", brand)
        special_html_layers.append(
            f'<div class="fw-hub-dial" style="left:{cx_h - r:g}px;top:{cy_h - r:g}px;width:{r * 2:g}px;height:{r * 2:g}px">'
            f'<div class="fw-dial-ring">{hub_ic}'
            f'<span class="fw-hub-title">{escape(hub["label"])}</span>'
            f'<span class="fw-hub-sub">{escape(hub["sublabel"])}</span>'
            f'</div></div>'
        )

    if dtype == "timeline" and layout.spine:
        sp = layout.spine
        edge_defs.append(
            f'<linearGradient id="ic-tl-spine" gradientUnits="userSpaceOnUse" '
            f'x1="{sp["x1"]:g}" y1="{sp["y1"]:g}" x2="{sp["x2"]:g}" y2="{sp["y2"]:g}">'
            f'<stop offset="0%" stop-color="{t.brand_primary}"/><stop offset="100%" stop-color="{t.brand_secondary}"/>'
            f"</linearGradient>"
        )
        special_svg_layers.append(
            f'<line x1="{sp["x1"]:g}" y1="{sp["y1"]:g}" x2="{sp["x2"]:g}" y2="{sp["y2"]:g}" '
            f'stroke="url(#ic-tl-spine)" stroke-width="4" stroke-linecap="round"/>'
        )
        for node in layout.nodes.values():
            dx = node.extra["dot_x"]
            sy = node.extra["spine_y"]
            stem_y = node.bottom if node.extra["above"] else node.y
            special_svg_layers.append(
                f'<line x1="{dx:g}" y1="{sy:g}" x2="{dx:g}" y2="{stem_y:g}" '
                f'stroke="{t.brand_primary}" stroke-width="1.6" stroke-dasharray="4 3"/>'
                f'<circle cx="{dx:g}" cy="{sy:g}" r="8" fill="{t.surface_bg}" stroke="{t.brand_primary}" stroke-width="3.2"/>'
            )

    # Clusters / Swimlanes HTML layer
    clusters_html: list[str] = []
    if dtype == "swimlane":
        for c in layout.clusters:
            band_w = 176.0
            band_h = 58.0
            sub_h = f'<span class="lane-sub">{escape(c.sublabel)}</span>' if c.sublabel else ""
            if layout.direction == "LR":
                clusters_html.append(
                    f'<section class="dg-lane lane-lr lane-{c.lane_index % 2}" style="left:{c.x:g}px;top:{c.y:g}px;width:{c.w:g}px;height:{c.h:g}px">'
                    f'<div class="lane-head" style="width:{band_w:g}px"><span class="lane-accent"></span>'
                    f'<div class="lane-titles"><strong>{escape(c.label)}</strong>{sub_h}</div></div></section>'
                )
            else:
                clusters_html.append(
                    f'<section class="dg-lane lane-tb lane-{c.lane_index % 2}" style="left:{c.x:g}px;top:{c.y:g}px;width:{c.w:g}px;height:{c.h:g}px">'
                    f'<div class="lane-head" style="height:{band_h:g}px"><span class="lane-accent"></span>'
                    f'<div class="lane-titles"><strong>{escape(c.label)}</strong>{sub_h}</div></div></section>'
                )
    else:
        for c in layout.clusters:
            clusters_html.append(
                f'<section class="dg-cluster" style="left:{c.x:g}px;top:{c.y:g}px;width:{c.w:g}px;height:{c.h:g}px">'
                f'<div class="dg-cluster-pill"><span class="cl-dot"></span><span>{escape(c.label)}</span></div></section>'
            )

    # Nodes HTML layer (or Upgraded Funnel trapezoids + Varied Insight Cards)
    nodes_html: list[str] = []
    if dtype == "funnel":
        nodes_list = list(layout.nodes.values())
        n_count = len(nodes_list)
        ramp_colors = [
            mix(t.brand_primary, t.brand_secondary, (i / max(1, n_count - 1)) * 2.0)
            if (i / max(1, n_count - 1)) <= 0.5
            else mix(t.brand_secondary, t.accent_highlight, ((i / max(1, n_count - 1)) - 0.5) * 2.0)
            for i in range(n_count)
        ]
        for i, node in enumerate(nodes_list):
            cx = node.extra["center_x"]
            wt, wb = node.extra["w_top"], node.extra["w_bot"]
            y0, y1 = node.y, node.bottom
            x0_l, x0_r = cx - wt / 2.0, cx + wt / 2.0
            x1_l, x1_r = cx - wb / 2.0, cx + wb / 2.0
            c_top = ramp_colors[i]
            c_bot = mix(c_top, t.ink_primary if dark else t.brand_secondary, 0.16)
            gid = f"ic-fn-{i}"
            edge_defs.append(
                f'<linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="100%">'
                f'<stop offset="0%" stop-color="{c_top}"/><stop offset="100%" stop-color="{c_bot}"/></linearGradient>'
            )
            tier_ink = "#FFFFFF" if min_gradient_contrast("#FFFFFF", [c_top, c_bot]) >= 4.5 else "#14161F"
            d = (
                f"M{x0_l + 12:.1f} {y0:.1f} L{x0_r - 12:.1f} {y0:.1f} "
                f"Q{x0_r:.1f} {y0:.1f} {x0_r - 3:.1f} {y0 + 11:.1f} "
                f"L{x1_r + 3:.1f} {y1 - 11:.1f} Q{x1_r:.1f} {y1:.1f} {x1_r - 12:.1f} {y1:.1f} "
                f"L{x1_l + 12:.1f} {y1:.1f} Q{x1_l:.1f} {y1:.1f} {x1_l - 3:.1f} {y1 - 11:.1f} "
                f"L{x0_l + 3:.1f} {y0 + 11:.1f} Q{x0_l:.1f} {y0:.1f} {x0_l + 12:.1f} {y0:.1f} Z"
            )
            special_svg_layers.append(f'<path d="{d}" fill="url(#{gid})"/>')
            # Subtle specular upper rim on funnel layer
            special_svg_layers.append(
                f'<line x1="{x0_l + 16:.1f}" y1="{y0 + 1.5:.1f}" x2="{x0_r - 16:.1f}" y2="{y0 + 1.5:.1f}" '
                f'stroke="rgba(255,255,255,0.42)" stroke-width="1.5" stroke-linecap="round"/>'
            )
            special_svg_layers.append(
                f'<text x="{cx:g}" y="{y0 + 38:g}" text-anchor="middle" font-family="{FONT}" '
                f'font-size="16" font-weight="750" fill="{tier_ink}">{escape(node.label)}</text>'
            )
            if node.metric:
                special_svg_layers.append(
                    f'<text x="{cx:g}" y="{y0 + 64:g}" text-anchor="middle" font-family="{FONT}" '
                    f'font-size="13.5" font-weight="700" fill="{tier_ink}" opacity="0.92">{escape(node.metric)}</text>'
                )
            px, pw = node.extra["panel_x"], node.extra["panel_w"]
            mid_y = y0 + node.h / 2.0
            right_mid = (x0_r + x1_r) / 2.0
            special_svg_layers.append(
                f'<line x1="{right_mid + 8:g}" y1="{mid_y:g}" x2="{px - 6:g}" y2="{mid_y:g}" '
                f'stroke="{normal_stroke}" stroke-width="1.4" stroke-dasharray="4 3"/>'
                f'<circle cx="{px - 6:g}" cy="{mid_y:g}" r="3.8" fill="{c_top}"/>'
            )
            variant = node.extra.get("card_variant", "metric-step")
            bar_pct = node.extra.get("bar_pct", 50.0)
            step_rate = node.extra.get("step_rate", "")
            ic_html = ""
            if node.icon:
                used_packs.add(node.icon.split("/")[0])
                ic_var = "gradient-badge" if variant == "hero-crown" else "tinted-squircle"
                ic_html = _html_node_icon(catalog, node.icon, theme_name, ic_var, 40, f"fn{i}", brand)
            rate_chip = f'<span class="fn-rate-chip mono">{escape(step_rate)}</span>' if step_rate else '<span class="fn-rate-chip mono">TOP · 100%</span>'
            nodes_html.append(
                f'<article class="dg-node fn-card fn-{variant}" style="left:{px:g}px;top:{y0 + 2:g}px;width:{pw:g}px;min-height:{node.h - 4:g}px;--fn-col:{c_top}">'
                f'{ic_html}<div class="dg-node-text">'
                f'<div class="fn-title-row"><h3>{escape(node.label)}</h3>{rate_chip}</div>'
                f'{f"<p>{escape(node.sublabel)}</p>" if node.sublabel else ""}'
                f'<div class="fn-bar-track"><span class="fn-bar-fill" style="width:{bar_pct:g}%"></span></div>'
                f'</div><span class="fn-step mono">0{i + 1}</span></article>'
            )
    else:
        for idx, node in enumerate(layout.nodes.values()):
            nodes_html.append(
                _render_poly_node_html(
                    node,
                    idx,
                    catalog=catalog,
                    theme_name=theme_name,
                    brand=brand,
                    t=t,
                    dark=dark,
                    dstyle=dstyle,
                    used_packs=used_packs,
                )
            )

    # Floating HTML Edge Labels (Branch status-dot chips vs streamlined gap-cut badges)
    pills_html: list[str] = []
    for edge in routed:
        if edge.label and edge.label_pos:
            lx, ly = edge.label_pos
            pcls = f"edge-pill kind-{edge.kind}"
            prefix = (
                '<span class="ep-dot"></span>'
                if edge.kind == "dashed"
                else ('<span class="ep-loop">↺</span>' if edge.kind == "feedback" else "")
            )
            pills_html.append(
                f'<div class="{pcls}" style="left:{lx:g}px;top:{ly:g}px">{prefix}{escape(edge.label)}</div>'
            )

    # Rough.js Excalidraw Script Injection (with multi-shape Rough geometry!)
    needs_scripts = dstyle == "excalidraw-sketch"
    rough_script_html = ""
    if needs_scripts:
        rough_uri = verify_and_extract("rough.js.gz").as_uri()
        rough_payload = {
            "dark": dark,
            "ink": sketch_ink,
            "primary": t.brand_primary,
            "secondary": t.brand_secondary,
            "accent": t.accent_highlight,
            "positive": t.semantic_positive,
            "surface": sketch_card,
            "tinted": mix(sketch_card, t.brand_primary, 0.14),
            "decision": mix(sketch_card, t.accent_highlight, 0.16),
            "stackTint": mix(sketch_card, t.brand_secondary, 0.11),
            "clusterFill": mix(sketch_bg, t.brand_primary, 0.07),
            "clusters": [
                {"x": c.x, "y": c.y, "w": c.w, "h": c.h}
                for c in layout.clusters
            ],
            "nodes": [
                {
                    "x": n.x, "y": n.y, "w": n.w, "h": n.h,
                    "role": n.role, "shape": n.shape,
                }
                for n in layout.nodes.values()
            ] if dtype != "funnel" else [],
            "edges": [
                {
                    "kind": e.kind,
                    "waypoints": [list(pt) for pt in (e.waypoints or (e.start, e.end))],
                    "arrow": [list(pt) for pt in e.arrow_points],
                }
                for e in routed
            ],
        }
        rough_script_html = f"""
        <script src="{escape(rough_uri)}"></script>
        <script>
          (() => {{
            const data = {json.dumps(rough_payload)};
            const svg = document.getElementById('ic-rough-svg');
            if (!svg || typeof rough === 'undefined') return;
            const rc = rough.svg(svg);
            for (const c of data.clusters) {{
              svg.appendChild(rc.rectangle(c.x, c.y, c.w, c.h, {{
                stroke: data.primary,
                strokeWidth: 1.5,
                roughness: 1.35,
                bowing: 1.2,
                fill: data.clusterFill,
                fillStyle: 'hachure',
                hachureGap: 14,
                fillWeight: 0.65,
                strokeLineDash: [6, 5],
              }}));
            }}
            for (const e of data.edges) {{
              const stroke = e.kind === 'primary' ? data.primary : (e.kind === 'feedback' ? data.accent : data.ink);
              const pts = e.waypoints;
              if (pts.length >= 2) {{
                const opts = {{
                  stroke,
                  strokeWidth: e.kind === 'primary' ? 2.25 : 1.7,
                  roughness: 1.15,
                  bowing: 1.4,
                  strokeLineDash: (e.kind === 'feedback' || e.kind === 'dashed') ? [7, 5] : undefined,
                }};
                svg.appendChild(pts.length > 2 ? rc.curve(pts, opts) : rc.line(pts[0][0], pts[0][1], pts[1][0], pts[1][1], opts));
              }}
              svg.appendChild(rc.polygon(e.arrow, {{
                fill: stroke, fillStyle: 'solid', stroke, strokeWidth: 1.2, roughness: 0.6
              }}));
            }}
            for (const n of data.nodes) {{
              const shp = n.shape || 'glass-tile';
              if (shp === 'diamond-gate' || n.role === 'decision') {{
                const cx = n.x + n.w / 2, cy = n.y + n.h / 2;
                const pts = [[cx, n.y], [n.x + n.w, cy], [cx, n.y + n.h], [n.x, cy]];
                svg.appendChild(rc.polygon(pts, {{
                  stroke: data.accent, strokeWidth: 2.0, roughness: 1.4,
                  fill: data.decision, fillStyle: 'cross-hatch', hachureGap: 11, fillWeight: 0.65
                }}));
              }} else if (shp === 'capsule') {{
                svg.appendChild(rc.ellipse(n.x + n.w / 2, n.y + n.h / 2, n.w * 0.96, n.h * 0.94, {{
                  stroke: data.ink, strokeWidth: 1.85, roughness: 1.2, bowing: 1.1,
                  fill: data.surface, fillStyle: 'solid'
                }}));
              }} else if (shp === 'gradient-hero' || n.role === 'primary') {{
                svg.appendChild(rc.rectangle(n.x + 5, n.y + 5, n.w, n.h, {{
                  stroke: 'none', fill: data.tinted, fillStyle: 'hachure', hachureGap: 8, fillWeight: 1.0, roughness: 1.2
                }}));
                svg.appendChild(rc.rectangle(n.x, n.y, n.w, n.h, {{
                  stroke: data.primary, strokeWidth: 2.3, roughness: 1.3, bowing: 1.1,
                  fill: data.surface, fillStyle: 'solid'
                }}));
              }} else if (shp === 'layered-stack') {{
                svg.appendChild(rc.rectangle(n.x + 6, n.y + 6, n.w, n.h, {{
                  stroke: data.ink, strokeWidth: 1.2, roughness: 1.25, fill: data.stackTint, fillStyle: 'solid'
                }}));
                svg.appendChild(rc.rectangle(n.x, n.y, n.w, n.h, {{
                  stroke: data.ink, strokeWidth: 1.75, roughness: 1.25, bowing: 1.1, fill: data.surface, fillStyle: 'solid'
                }}));
              }} else {{
                svg.appendChild(rc.rectangle(n.x, n.y, n.w, n.h, {{
                  stroke: data.ink, strokeWidth: 1.7, roughness: 1.35, bowing: 1.1,
                  fill: data.surface, fillStyle: 'solid'
                }}));
              }}
            }}
            svg.setAttribute('data-rough-ready', '1');
          }})();
        </script>
        """

    # Style-specific CSS (Clean architectural polish, zero tacky neon clichés)
    canvas_bg_css = (
        f"background-color: {sketch_bg}; "
        f"background-image: radial-gradient(rgba(120, 100, 75, 0.14) 1px, transparent 1px); "
        f"background-size: 20px 20px;"
        if dstyle == "excalidraw-sketch"
        else (
            f"background-color: var(--canvas-bg); "
            f"background-image: radial-gradient({rgba(t.ink_primary, 0.10 if dark else 0.085)} 1.1px, transparent 1.1px); "
            f"background-size: 22px 22px;"
            if dstyle == "xyflow-modern"
            else "background-color: var(--canvas-bg);"
        )
    )

    base_card_bg = "rgba(17, 22, 37, 0.86)" if dark else "rgba(255, 255, 255, 0.96)"
    card_border_col = rgba("#FFFFFF", 0.11) if dark else mix(t.surface_bg, t.ink_primary, 0.13)

    node_css = (
        f"""
        .dg-node {{
          background: transparent !important;
          border: none !important;
          box-shadow: none !important;
          color: {sketch_ink};
        }}
        .dg-node h3 {{
          color: {sketch_ink};
          background: {rgba(sketch_card, 0.90)};
          padding: 1px 6px;
          border-radius: 5px;
        }}
        .dg-node-sub {{ color: {sketch_muted}; }}
        .dg-cluster {{ background: transparent !important; border: none !important; z-index: 4 !important; }}
        .dg-cluster-pill {{
          background: {sketch_card} !important;
          border: 1.5px solid {t.brand_primary} !important;
          color: {sketch_ink} !important;
        }}
        .edge-pill {{
          background: {sketch_card} !important;
          border: 1.5px solid {t.brand_primary} !important;
          color: {sketch_ink} !important;
        }}
        """
        if dstyle == "excalidraw-sketch"
        else f"""
        .dg-node {{
          background: {base_card_bg};
          border: 1px solid {card_border_col};
          border-radius: {6 if dstyle == 'd2-executive' else max(12, min(16, t.radius_card))}px;
          box-shadow: {'0 2px 8px rgba(15, 23, 42, 0.05)' if dstyle == 'd2-executive' else f'inset 0 1px 0 {rgba("#FFFFFF", 0.12 if dark else 0.92)}, var(--shadow-card)'};
        }}
        .dg-node.shape-capsule {{
          border-radius: 999px;
          padding: 10px 16px 10px 12px;
          background: {base_card_bg};
        }}
        .dg-cap-row {{ display: flex; align-items: center; gap: 11px; width: 100%; }}
        .dg-cap-avatar {{
          width: 36px; height: 36px; border-radius: 999px; flex: none;
          background: {rgba(t.semantic_positive, 0.12)};
          border: 1.5px solid var(--cap-col);
          display: inline-flex; align-items: center; justify-content: center;
        }}
        .dg-cap-dot {{ width: 9px; height: 9px; border-radius: 999px; background: var(--cap-col); }}
        .dg-cap-copy {{ flex: 1; min-width: 0; display: grid; gap: 1px; }}
        .dg-cap-live {{ width: 8px; height: 8px; border-radius: 999px; flex: none; opacity: 0.9; }}
        .dg-node.shape-gradient-hero {{
          background: var(--hero-gradient);
          border: 1px solid {rgba('#FFFFFF', 0.25)};
          color: var(--ink-on-accent);
          box-shadow: inset 0 1px 0 rgba(255,255,255,0.42), var(--shadow-badge);
        }}
        .dg-node.shape-gradient-hero h3 {{ color: var(--ink-on-accent); }}
        .dg-node.shape-gradient-hero .dg-node-tag {{ color: var(--ink-on-accent); opacity: 0.86; }}
        .dg-node.shape-gradient-hero .dg-node-sub {{ color: var(--ink-on-accent); opacity: 0.88; }}
        .dg-node.shape-gradient-hero .dg-node-metric {{
          background: rgba(255,255,255,0.20);
          border-color: rgba(255,255,255,0.34);
          color: var(--ink-on-accent);
        }}
        .dg-hero-top {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; width: 100%; }}
        .dg-node.shape-split-band {{
          padding: 0;
          gap: 0;
        }}
        .dg-split-head {{
          display: flex; align-items: center; justify-content: space-between; gap: 10px;
          padding: 9px 14px;
          background: {rgba(t.brand_primary, 0.11 if dark else 0.055)};
          border-bottom: 1px solid {card_border_col};
          border-radius: {6 if dstyle == 'd2-executive' else 13}px {6 if dstyle == 'd2-executive' else 13}px 0 0;
        }}
        .dg-split-body {{
          padding: 12px 15px 14px;
          display: grid; gap: 5px;
        }}
        .dg-node.shape-layered-stack {{
          background: transparent;
          border: none;
          box-shadow: none;
          padding: 0;
        }}
        .dg-stack-plate {{
          position: absolute;
          inset: 0;
          border-radius: {6 if dstyle == 'd2-executive' else 14}px;
          background: {mix(t.surface_bg, t.brand_secondary, 0.08 if not dark else 0.14)};
          border: 1px solid {card_border_col};
        }}
        .dg-stack-plate.plate-b {{ transform: translate(8px, 8px); opacity: 0.65; z-index: 1; }}
        .dg-stack-plate.plate-a {{ transform: translate(4px, 4px); opacity: 0.85; z-index: 2; }}
        .dg-stack-front {{
          position: relative;
          z-index: 3;
          height: 100%;
          padding: 14px 16px;
          border-radius: {6 if dstyle == 'd2-executive' else 14}px;
          background: {base_card_bg};
          border: 1px solid {card_border_col};
          box-shadow: var(--shadow-card);
          display: flex; flex-direction: column; justify-content: center; gap: 6px;
        }}
        .dg-stack-titles {{ display: grid; gap: 2px; min-width: 0; }}
        .dg-node.shape-diamond-gate {{
          background: transparent;
          border: none;
          box-shadow: none;
          padding: 10px 26px;
        }}
        .dg-gate-bg {{
          position: absolute;
          inset: 0;
          width: 100%;
          height: 100%;
          z-index: 1;
          pointer-events: none;
        }}
        .dg-gate-body {{
          position: relative;
          z-index: 2;
          display: grid;
          justify-items: center;
          text-align: center;
          gap: 5px;
        }}
        .dg-head-center {{ justify-content: center; }}
        .dg-node.shape-editorial-note {{
          border-radius: 10px;
          background: {mix(t.surface_bg, t.canvas_bg, 0.35)};
          border: 1px solid {card_border_col};
          border-left: 4.5px solid var(--brand-primary);
          box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        }}
        .dg-node.shape-glass-tile {{
          background:
            linear-gradient({base_card_bg}, {base_card_bg}) padding-box,
            linear-gradient(135deg, {rgba(t.brand_primary, 0.48)}, {rgba(t.brand_secondary, 0.20)}) border-box;
          border: 1.5px solid transparent;
        }}
        .dg-node.shape-metric-kpi {{
          background: linear-gradient(160deg, {base_card_bg}, {rgba(t.brand_primary, 0.08 if dark else 0.05)});
          border: 1px solid {rgba(t.brand_primary, 0.32)};
        }}
        .dg-kpi-num {{
          font-size: 20px;
          font-weight: 800;
          line-height: 1.1;
          color: var(--brand-primary);
        }}
        .dg-kpi-bar {{
          height: 4px;
          border-radius: 999px;
          background: {rgba(t.brand_primary, 0.14)};
          overflow: hidden;
          margin-top: 2px;
        }}
        .dg-kpi-fill {{
          display: block;
          width: 66%;
          height: 100%;
          border-radius: 999px;
          background: var(--hero-gradient);
        }}
        .dg-cluster {{
          border-radius: {'8px' if dstyle == 'd2-executive' else '18px'};
          border: 1.2px {'dashed' if dstyle == 'd2-executive' else 'solid'} {rgba('#FFFFFF', 0.10) if dark else mix(t.canvas_bg, t.brand_primary, 0.24)};
          background: {rgba(t.brand_primary, 0.04) if dark else mix(t.canvas_bg, t.brand_primary, 0.032)};
          box-shadow: inset 0 1px 0 {rgba('#FFFFFF', 0.05) if dark else rgba('#FFFFFF', 0.72)};
        }}
        """
    )

    pill_bg = "rgba(17, 24, 39, 0.92)" if dark else mix(t.canvas_bg, "#FFFFFF", 0.92)
    extra_css = f"""
    html, body {{
      margin: 0;
      padding: 0;
      background: {sketch_bg if dstyle == 'excalidraw-sketch' else 'var(--canvas-bg)'};
    }}
    .dg-canvas {{
      position: relative;
      width: {layout.width:g}px;
      height: {layout.height:g}px;
      overflow: hidden;
      {canvas_bg_css}
    }}
    .dg-ambient {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      background:
        radial-gradient(ellipse 46% 36% at 12% 4%, {rgba(t.brand_primary, 0.09 if dark else 0.055)}, transparent 62%),
        radial-gradient(ellipse 42% 34% at 88% 92%, {rgba(t.brand_secondary, 0.07 if dark else 0.045)}, transparent 62%);
    }}
    .dg-header {{
      position: absolute;
      left: 52px;
      top: 28px;
      right: 52px;
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 24px;
      z-index: 4;
    }}
    .dg-header-title {{ display: grid; gap: 6px; }}
    .dg-header h1 {{
      font-size: 27px;
      line-height: 1.18;
      color: {sketch_ink if dstyle == 'excalidraw-sketch' else 'var(--ink-primary)'};
    }}
    .dg-header p {{
      font-size: 13.5px;
      color: {sketch_muted if dstyle == 'excalidraw-sketch' else 'var(--ink-secondary)'};
    }}
    .dg-kicker {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 12px;
      border-radius: 999px;
      background: var(--hero-gradient);
      color: var(--ink-on-accent);
      font-family: var(--font-mono-num);
      font-size: 11px;
      font-weight: 760;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      width: fit-content;
    }}
    .dg-engine-pill {{
      padding: 5px 11px;
      border-radius: 999px;
      background: {rgba('#FFFFFF', 0.06) if dark else rgba('#FFFFFF', 0.88)};
      border: 1px solid var(--border-hairline);
      font-family: var(--font-mono-num);
      font-size: 11px;
      font-weight: 600;
      color: var(--ink-muted-on-canvas);
      white-space: nowrap;
    }}
    .dg-edges-svg {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      pointer-events: none;
      z-index: 2;
    }}
    .dg-cluster {{ position: absolute; z-index: 1; }}
    .dg-cluster-pill {{
      position: absolute;
      left: 14px;
      top: 12px;
      z-index: 4;
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 4px 12px;
      border-radius: 999px;
      background: {'rgba(17, 22, 37, 0.94)' if dark else 'rgba(255, 255, 255, 0.96)'};
      border: 1px solid {rgba(t.brand_primary, 0.30)};
      font-size: 11.5px;
      font-weight: 720;
      color: var(--brand-primary);
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
    }}
    .cl-dot {{ width: 7px; height: 7px; border-radius: 999px; background: var(--brand-primary); }}
    .dg-lane {{
      position: absolute;
      z-index: 1;
      border-radius: 14px;
      border: 1px solid var(--border-hairline);
      overflow: hidden;
    }}
    .dg-lane.lane-0 {{ background: var(--surface-bg); }}
    .dg-lane.lane-1 {{ background: {mix(t.surface_bg, t.brand_primary, 0.045 if dark else 0.03)}; }}
    .lane-head {{
      position: absolute;
      left: 0; top: 0; bottom: 0;
      background: {mix(t.surface_bg, t.brand_primary, 0.14 if dark else 0.07)};
      border-right: 1px solid var(--border-hairline);
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 16px 14px;
    }}
    .lane-tb .lane-head {{
      right: 0; bottom: auto;
      border-right: none;
      border-bottom: 1px solid var(--border-hairline);
      justify-content: center;
    }}
    .lane-accent {{ width: 4px; height: 36px; border-radius: 4px; background: var(--hero-gradient); flex: none; }}
    .lane-titles {{ display: grid; gap: 3px; }}
    .lane-titles strong {{ font-size: 14px; font-weight: 740; color: var(--ink-primary); }}
    .lane-sub {{ font-size: 11.5px; color: var(--ink-secondary); }}
    .dg-node {{
      position: absolute;
      z-index: 3;
      padding: 14px 16px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 6px;
      box-sizing: border-box;
    }}
    .dg-node-head {{ display: flex; align-items: center; gap: 10px; }}
    .dg-node-ic {{ flex: none; display: inline-flex; }}
    .dg-node-ic svg {{ display: block; }}
    .dg-node h3 {{ font-size: 14.5px; font-weight: 720; line-height: 1.28; margin: 0; }}
    .dg-node-sub {{ font-size: 12px; line-height: 1.46; color: var(--ink-secondary); margin: 0; }}
    .dg-node-tag {{
      font-family: var(--font-mono-num);
      font-size: 10px;
      font-weight: 740;
      letter-spacing: 0.07em;
      text-transform: uppercase;
      color: var(--brand-primary);
    }}
    .dg-node-foot {{ display: flex; align-items: center; gap: 6px; margin-top: 2px; }}
    .dg-node-metric {{
      display: inline-flex;
      padding: 2px 9px;
      border-radius: 999px;
      background: {rgba(t.brand_primary, 0.16) if dark else 'var(--surface-tinted)'};
      border: 1px solid {rgba(t.brand_primary, 0.30)};
      color: var(--brand-primary);
      font-size: 11px;
      font-weight: 700;
    }}
    .dg-date-pill {{
      position: absolute;
      right: 12px;
      top: -11px;
      padding: 2px 10px;
      border-radius: 999px;
      background: var(--hero-gradient);
      color: var(--ink-on-accent);
      font-size: 10.5px;
      font-weight: 740;
    }}
    /* Polished Funnel Right Cards (Polymorphic tiers + proportional bars) */
    .fn-card {{
      flex-direction: row;
      align-items: center;
      justify-content: flex-start;
      gap: 14px;
      padding: 13px 18px;
    }}
    .fn-card.fn-glass-top {{
      background:
        linear-gradient({base_card_bg}, {base_card_bg}) padding-box,
        linear-gradient(135deg, {rgba(t.brand_primary, 0.50)}, {rgba(t.brand_secondary, 0.25)}) border-box;
      border: 1.5px solid transparent;
    }}
    .fn-card.fn-split-highlight {{
      border-left: 4.5px solid var(--fn-col);
      background: linear-gradient(90deg, {rgba(t.brand_primary, 0.04)}, {base_card_bg} 36%);
    }}
    .fn-card.fn-hero-crown {{
      background: {t.ink_primary if not dark else t.surface_elevated};
      border: 1.5px solid {rgba(t.accent_highlight, 0.55)};
      box-shadow: 0 12px 28px -10px {rgba(t.accent_highlight, 0.30)};
      color: {'#FFFFFF' if not dark else t.ink_primary};
    }}
    .fn-card.fn-hero-crown h3 {{ color: {'#FFFFFF' if not dark else t.ink_primary}; }}
    .fn-card.fn-hero-crown p {{ color: {'rgba(255,255,255,0.82)' if not dark else t.ink_secondary}; }}
    .fn-card.fn-hero-crown .fn-step {{ color: {'rgba(255,255,255,0.72)' if not dark else t.ink_muted}; }}
    .fn-card.fn-hero-crown .fn-rate-chip {{ background: rgba(255,255,255,0.16); color: {'#FFFFFF' if not dark else t.accent_highlight}; }}
    .fn-card.fn-hero-crown .fn-bar-track {{ background: rgba(255,255,255,0.18); }}
    .fn-title-row {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; }}
    .fn-rate-chip {{
      font-size: 10.5px;
      font-weight: 750;
      padding: 2px 8px;
      border-radius: 999px;
      background: {rgba(t.brand_primary, 0.12)};
      color: var(--fn-col);
      white-space: nowrap;
    }}
    .fn-bar-track {{
      height: 5px;
      border-radius: 999px;
      background: {rgba(t.ink_primary, 0.07)};
      overflow: hidden;
      margin-top: 4px;
    }}
    .fn-bar-fill {{
      display: block;
      height: 100%;
      border-radius: 999px;
      background: var(--fn-col);
    }}
    .dg-node-text {{ display: grid; gap: 4px; flex: 1; min-width: 0; }}
    .fn-step {{ font-size: 12px; font-weight: 750; color: var(--ink-muted); }}
    .xy-handle {{
      position: absolute;
      z-index: 5;
      width: 9px;
      height: 9px;
      border-radius: 999px;
      transform: translate(-50%, -50%);
      background: var(--surface-bg);
      border: 2.2px solid var(--brand-primary);
      box-shadow: 0 0 0 2px {rgba(t.brand_primary, 0.22)};
    }}
    .edge-pill {{
      position: absolute;
      z-index: 6;
      transform: translate(-50%, -50%);
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 3px 10px;
      border-radius: 8px;
      background: {pill_bg};
      border: 1px solid {rgba(t.ink_primary, 0.12) if not dark else rgba('#FFFFFF', 0.14)};
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06);
      font-size: 11.2px;
      font-weight: 640;
      color: var(--ink-primary);
      white-space: nowrap;
    }}
    .edge-pill.kind-primary {{
      border-color: {rgba(t.brand_primary, 0.28)};
      color: var(--brand-primary);
    }}
    .edge-pill.kind-dashed {{
      border-style: dashed;
      border-color: {rgba(t.ink_secondary, 0.34)};
    }}
    .ep-dot {{
      width: 6px; height: 6px; border-radius: 999px;
      background: var(--brand-secondary);
      flex: none;
    }}
    .edge-pill.kind-feedback {{
      border-radius: 999px;
      border-color: {rgba(t.accent_highlight, 0.55)};
      color: var(--accent-highlight);
    }}
    .ep-loop {{ font-size: 11.5px; font-weight: 800; }}
    /* Concentric Precision Flywheel Hub */
    .fw-hub-dial {{
      position: absolute;
      z-index: 4;
      border-radius: 999px;
      padding: 6px;
      background:
        linear-gradient({base_card_bg}, {base_card_bg}) padding-box,
        var(--hero-gradient) border-box;
      border: 3px solid transparent;
      box-shadow: 0 12px 32px -10px {rgba(t.brand_primary, 0.26)};
      box-sizing: border-box;
    }}
    .fw-dial-ring {{
      width: 100%; height: 100%;
      border-radius: 999px;
      background: radial-gradient(circle at 50% 35%, {rgba(t.brand_primary, 0.10)}, transparent 72%);
      border: 1px solid {rgba(t.brand_primary, 0.20)};
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      padding: 12px;
      gap: 4px;
      box-sizing: border-box;
    }}
    .fw-hub-title {{ font-size: 14.5px; font-weight: 780; line-height: 1.22; color: var(--ink-primary); }}
    .fw-hub-sub {{
      font-family: var(--font-mono-num);
      font-size: 10.5px;
      font-weight: 680;
      color: var(--brand-primary);
      padding: 2px 8px;
      border-radius: 999px;
      background: {rgba(t.brand_primary, 0.12)};
    }}
    {node_css}
    """

    svg_id = "ic-rough-svg" if dstyle == "excalidraw-sketch" else "ic-edges-svg"
    svg_overlay = (
        f'<svg id="{svg_id}" class="dg-edges-svg" viewBox="0 0 {layout.width:g} {layout.height:g}">'
        f'<defs>{"".join(edge_defs)}</defs>{"".join(special_svg_layers)}{"".join(edge_paths)}</svg>'
    )
    kicker = f"{dtype.upper()} · {dstyle.upper()}"
    sub_html = f"<p>{escape(layout.subtitle)}</p>" if layout.subtitle else ""
    body = (
        f'<main class="dg-canvas">'
        f'{"<div class=dg-ambient></div>" if dstyle != "excalidraw-sketch" else ""}'
        f'<header class="dg-header">'
        f'<div class="dg-header-title"><span class="dg-kicker">{escape(kicker)}</span>'
        f'<h1>{escape(layout.title)}</h1>{sub_html}</div>'
        f'<span class="dg-engine-pill">{escape(layout.engine_name.upper())} · {escape(theme_name)}</span>'
        f"</header>"
        f'{"".join(clusters_html)}'
        f"{svg_overlay}"
        f'{"".join(special_html_layers)}'
        f'{"".join(nodes_html)}'
        f'{"".join(handle_dots)}'
        f'{"".join(pills_html)}'
        f"</main>"
        f"{rough_script_html}"
    )
    return document(body, t, title=layout.title, extra_css=extra_css), used_packs, needs_scripts


# ---------------------------------------------------------------------------
# 2. Standalone Pure-SVG Renderer (100% validate_svg_v2 compliant)
# ---------------------------------------------------------------------------

def render_diagram_svg(
    spec: dict,
    *,
    cat: Catalog | None = None,
    slot: str = "diagram",
    layout: DiagramLayout | None = None,
    routed: list[RoutedEdge] | None = None,
) -> tuple[str, DiagramLayout, list[RoutedEdge], set[str]]:
    """Render any DiagramSpec v2 into a validated, deterministic-ID standalone SVG document."""
    catalog = cat or Catalog()
    brand = spec.get("brand")
    style = spec["style"]
    theme = derive_theme(brand, style) if brand else get_theme(style)
    canvas = Canvas(catalog, style, spec.get("palette", "auto"), brand=brand)
    dark = luminance(hex_to_srgb(theme.canvas_bg)) < 0.20

    solved_layout = layout or solve_diagram(spec)
    solved_routed = routed if routed is not None else route_edges(solved_layout)

    body: list[str] = []
    if dark:
        canvas.defs["diag-glow"] = (
            '<radialGradient id="diag-glow" cx="15%" cy="10%" r="65%">'
            f'<stop offset="0%" stop-color="{theme.brand_primary}" stop-opacity="0.13"/>'
            f'<stop offset="100%" stop-color="{theme.brand_primary}" stop-opacity="0"/>'
            "</radialGradient>"
        )
        body.append(f'<rect x="0" y="0" width="{solved_layout.width:g}" height="{solved_layout.height:g}" fill="url(#diag-glow)"/>')

    kicker = f'{spec["diagram_type"].upper()} · {solved_layout.diagram_style.upper()}'
    kicker_w = max(145.0, measure(kicker, 11) + 28.0)
    grad_paint, on_accent = canvas.grad()
    body.append(f'<rect x="52" y="28" width="{kicker_w:g}" height="24" rx="12" fill="{grad_paint}"/>')
    body.append(
        f'<text x="{52 + kicker_w / 2:g}" y="44" text-anchor="middle" font-family="{FONT}" '
        f'font-size="11" font-weight="700" fill="{on_accent}">{escape(kicker)}</text>'
    )
    body.append(
        f'<text x="52" y="84" font-family="{FONT}" font-size="26" font-weight="700" fill="{theme.ink_primary}">'
        f'{escape(solved_layout.title)}</text>'
    )
    if solved_layout.subtitle:
        body.append(
            f'<text x="52" y="109" font-family="{FONT}" font-size="14" fill="{theme.ink_secondary}">'
            f'{escape(solved_layout.subtitle)}</text>'
        )

    # Sequence SVG fallback
    if solved_layout.diagram_type == "sequence" and solved_layout.sequence_data:
        seq = solved_layout.sequence_data
        ll_top = float(seq["lifeline_top"])
        ll_bot = float(seq["lifeline_bottom"])
        ll_col = mix(theme.canvas_bg, theme.ink_muted, 0.35)
        for a in seq["actors"]:
            body.append(
                f'<line x1="{a["cx"]:g}" y1="{ll_top:g}" x2="{a["cx"]:g}" y2="{ll_bot:g}" '
                f'stroke="{ll_col}" stroke-width="1.5" stroke-dasharray="5 5"/>'
            )
        act_fill = mix(theme.canvas_bg, theme.brand_primary, 0.16)
        for act in seq.get("activations", []):
            ax = float(act["x"]) - 6.0 + int(act.get("depth", 0)) * 7.0
            ah = max(24.0, float(act["y2"]) - float(act["y1"]))
            body.append(
                f'<rect x="{ax:g}" y="{act["y1"]:g}" width="12" height="{ah:g}" rx="6" '
                f'fill="{act_fill}" stroke="{theme.brand_primary}" stroke-width="1.5"/>'
            )
        card_edge = mix(theme.surface_bg, theme.ink_primary, 0.15)
        for idx, node in enumerate(solved_layout.nodes.values()):
            body.append(
                f'<rect x="{node.x:g}" y="{node.y:g}" width="{node.w:g}" height="{node.h:g}" rx="12" '
                f'fill="{theme.surface_bg}" stroke="{theme.brand_primary if node.role == "primary" else card_edge}" stroke-width="1.4" {canvas.shadow(44)}/>'
            )
            ip = 0.0
            if node.icon:
                ip = 40.0
                body.append(_svg_node_icon(canvas, node.icon, node.x + 12, node.y + 20, 32, "tinted-squircle"))
            body.append(
                f'<text x="{node.x + 14 + ip:g}" y="{node.cy + 5:g}" font-family="{FONT}" font-size="14" font-weight="700" fill="{theme.ink_primary}">'
                f'{escape(node.label)}</text>'
            )
        for msg in seq.get("messages", []):
            sx, dx, y = float(msg["src_x"]), float(msg["dst_x"]), float(msg["arrow_y"])
            if msg["is_self"]:
                yb = float(msg["loop_bottom"])
                body.append(
                    f'<path d="M{sx + 6:g} {y:g} H{sx + 48:g} V{yb:g} H{sx + 6:g}" fill="none" stroke="{theme.brand_primary}" stroke-width="1.8"/>'
                )
                body.append(
                    f'<text x="{sx + 58:g}" y="{(y + yb) / 2 + 4:g}" font-family="{FONT}" font-size="11.5" font-weight="600" fill="{theme.ink_primary}">'
                    f'{escape(msg["label"])}</text>'
                )
            else:
                col = theme.ink_secondary if msg["kind"] == "async" else theme.brand_primary
                dash = 'stroke-dasharray="5 4"' if msg["kind"] == "async" else ""
                body.append(f'<line x1="{sx:g}" y1="{y:g}" x2="{dx:g}" y2="{y:g}" stroke="{col}" stroke-width="1.8" {dash}/>')
                body.append(
                    f'<text x="{(sx + dx) / 2:g}" y="{y - 10:g}" text-anchor="middle" font-family="{FONT}" font-size="11.5" font-weight="600" fill="{theme.ink_primary}">'
                    f'{escape(msg["label"])}</text>'
                )
        svg = canvas.finish(solved_layout.width, solved_layout.height, "".join(body), slot=slot)
        validate_svg_v2(svg, allow_text=True)
        return svg, solved_layout, solved_routed, set(canvas.used)

    # Clusters
    cluster_fill = mix(theme.canvas_bg, theme.brand_primary, 0.055 if dark else 0.035)
    cluster_edge = mix(theme.canvas_bg, theme.brand_primary, 0.28)
    for c in solved_layout.clusters:
        body.append(
            f'<rect x="{c.x:g}" y="{c.y:g}" width="{c.w:g}" height="{c.h:g}" rx="16" '
            f'fill="{cluster_fill}" stroke="{cluster_edge}" stroke-width="1.2" stroke-dasharray="6 4"/>'
        )
        pw = max(84.0, measure(c.label, 11.5) + 24.0)
        body.append(
            f'<rect x="{c.x + 14:g}" y="{c.y + 11:g}" width="{pw:g}" height="22" rx="11" '
            f'fill="{theme.surface_bg}" stroke="{cluster_edge}" stroke-width="1"/>'
        )
        body.append(
            f'<text x="{c.x + 26:g}" y="{c.y + 26:g}" font-family="{FONT}" font-size="11.5" '
            f'font-weight="700" fill="{theme.brand_primary}">{escape(c.label)}</text>'
        )

    # Flywheel spokes in standalone SVG
    if solved_layout.diagram_type == "flywheel" and solved_layout.center_hub:
        hub = solved_layout.center_hub
        cx_h, cy_h, hr = float(hub["cx"]), float(hub["cy"]), float(hub["r"])
        for node in solved_layout.nodes.values():
            ex, ey = _node_box_boundary_to_point(node, cx_h, cy_h)
            body.append(f'<line x1="{cx_h:g}" y1="{cy_h:g}" x2="{ex:g}" y2="{ey:g}" stroke="{cluster_edge}" stroke-width="1.6"/>')
        body.append(f'<circle cx="{cx_h:g}" cy="{cy_h:g}" r="{hr:g}" fill="{theme.surface_bg}" stroke="{theme.brand_primary}" stroke-width="2.5"/>')
        body.append(
            f'<text x="{cx_h:g}" y="{cy_h + 4:g}" text-anchor="middle" font-family="{FONT}" font-size="14" font-weight="700" fill="{theme.ink_primary}">'
            f'{escape(hub["label"])}</text>'
        )

    # Edges
    normal_stroke = mix(theme.canvas_bg, theme.ink_secondary, 0.65 if dark else 0.72)
    pill_border = mix(theme.surface_bg, theme.ink_primary, 0.22)
    for idx, edge in enumerate(solved_routed):
        if edge.kind == "primary":
            x1, y1 = edge.start
            x2, y2 = edge.end
            gid = f"edge-grad-{idx}"
            canvas.defs[gid] = (
                f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" '
                f'x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}">'
                f'<stop offset="0%" stop-color="{theme.brand_primary}"/><stop offset="100%" stop-color="{theme.brand_secondary}"/>'
                f"</linearGradient>"
            )
            stroke, arrow_fill, sw, dash = f"url(#{gid})", theme.brand_secondary, "2.2", ""
        elif edge.kind == "feedback":
            stroke, arrow_fill, sw, dash = theme.accent_highlight, theme.accent_highlight, "1.8", 'stroke-dasharray="6 4"'
        elif edge.kind == "dashed":
            stroke, arrow_fill, sw, dash = normal_stroke, normal_stroke, "1.6", 'stroke-dasharray="5 4"'
        else:
            stroke, arrow_fill, sw, dash = normal_stroke, normal_stroke, "1.7", ""

        body.append(
            f'<path d="{edge.path_d}" fill="none" stroke="{stroke}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round" {dash}/>'
        )
        p1, p2, p3 = edge.arrow_points
        body.append(f'<polygon points="{p1[0]:g},{p1[1]:g} {p2[0]:g},{p2[1]:g} {p3[0]:g},{p3[1]:g}" fill="{arrow_fill}"/>')

    # Nodes with polymorphic shapes
    card_edge = mix(theme.surface_bg, theme.ink_primary, 0.16 if dark else 0.13)
    for idx, node in enumerate(solved_layout.nodes.values()):
        is_primary = node.role == "primary"
        is_decision = node.role == "decision"
        fill = theme.surface_tinted if is_primary else theme.surface_bg
        stroke = theme.brand_primary if is_primary else (theme.accent_highlight if is_decision else card_edge)
        if node.shape == "diamond-gate" or is_decision:
            cut = min(22.0, round(node.w * 0.09, 1))
            fy = round(node.h * 0.24, 1)
            pts = (
                f"{node.x + cut:g},{node.y:g} {node.right - cut:g},{node.y:g} "
                f"{node.right:g},{node.y + fy:g} {node.right:g},{node.bottom - fy:g} "
                f"{node.right - cut:g},{node.bottom:g} {node.x + cut:g},{node.bottom:g} "
                f"{node.x:g},{node.bottom - fy:g} {node.x:g},{node.y + fy:g}"
            )
            body.append(f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="1.5" {canvas.shadow(48)}/>')
        else:
            if node.shape == "layered-stack":
                body.append(
                    f'<rect x="{node.x + 6:g}" y="{node.y + 6:g}" width="{node.w:g}" height="{node.h:g}" rx="12" '
                    f'fill="{theme.surface_tinted}" stroke="{card_edge}" stroke-width="1"/>'
                )
            rx = "36" if node.shape == "capsule" else "12"
            body.append(
                f'<rect x="{node.x:g}" y="{node.y:g}" width="{node.w:g}" height="{node.h:g}" rx="{rx}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="1.3" {canvas.shadow(48)}/>'
            )
        icon_pad = 0.0
        if node.icon:
            icon_pad = 44.0
            body.append(_svg_node_icon(canvas, node.icon, node.x + 14, node.y + 13, 36, "gradient-badge" if is_primary else ("glass-pill" if dark else "tinted-squircle")))
        tx = node.x + 16.0 + icon_pad
        yc = node.y + 30.0
        for line in node.label_lines:
            body.append(f'<text x="{tx:g}" y="{yc:g}" font-family="{FONT}" font-size="14.5" font-weight="700" fill="{theme.ink_primary}">{escape(line)}</text>')
            yc += 20.0
        sy = max(yc + 8.0, node.y + (64.0 if node.icon else 42.0))
        for line in node.sublabel_lines:
            body.append(f'<text x="{node.x + 16:g}" y="{sy:g}" font-family="{FONT}" font-size="11.8" fill="{theme.ink_secondary}">{escape(line)}</text>')
            sy += 17.0

    for edge in solved_routed:
        if edge.label and edge.label_pos:
            lx, ly = edge.label_pos
            pw, ph = edge.label_w, edge.label_h
            body.append(
                f'<rect x="{lx - pw / 2:g}" y="{ly - ph / 2:g}" width="{pw:g}" height="{ph:g}" rx="12" '
                f'fill="{theme.surface_elevated}" stroke="{pill_border}" stroke-width="1"/>'
            )
            body.append(
                f'<text x="{lx:g}" y="{ly + 4:g}" text-anchor="middle" font-family="{FONT}" '
                f'font-size="11.2" font-weight="600" fill="{theme.ink_primary}">{escape(edge.label)}</text>'
            )

    svg = canvas.finish(solved_layout.width, solved_layout.height, "".join(body), slot=slot)
    validate_svg_v2(svg, allow_text=True)
    return svg, solved_layout, solved_routed, set(canvas.used)


# ---------------------------------------------------------------------------
# 3. Native Editable OOXML PPTX Exporter
# ---------------------------------------------------------------------------

def _export_diagram_pptx(pptx_path: Path, layout: DiagramLayout, routed: list[RoutedEdge], spec: dict) -> None:
    brand = spec.get("brand")
    t = derive_theme(brand, spec["style"]) if brand else get_theme(spec["style"])
    dark = luminance(hex_to_srgb(t.canvas_bg)) < 0.20

    slide_w_in = 13.3333
    slide_h_in = max(7.5, round(slide_w_in * (layout.height / layout.width), 4))
    emu_per_in = 914400
    slide_cx = int(round(slide_w_in * emu_per_in))
    slide_cy = int(round(slide_h_in * emu_per_in))
    scale_emu = slide_cx / layout.width

    def e(px: float) -> int:
        return int(round(px * scale_emu))

    shapes_xml: list[str] = []
    sp_id = 2

    shapes_xml.append(
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="Title"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{e(52)}" y="{e(26)}"/><a:ext cx="{e(layout.width - 104)}" cy="{e(46)}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square"/><a:lstStyle/><a:p><a:r><a:rPr lang="zh-CN" sz="2200" b="1">'
        f'<a:solidFill><a:srgbClr val="{t.ink_primary[1:]}"/></a:solidFill></a:rPr>'
        f'<a:t>{escape(layout.title)}</a:t></a:r></a:p></p:txBody></p:sp>'
    )
    sp_id += 1

    if layout.subtitle:
        shapes_xml.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="Subtitle"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{e(52)}" y="{e(76)}"/><a:ext cx="{e(layout.width - 104)}" cy="{e(30)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square"/><a:lstStyle/><a:p><a:r><a:rPr lang="zh-CN" sz="1200">'
            f'<a:solidFill><a:srgbClr val="{t.ink_secondary[1:]}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(layout.subtitle)}</a:t></a:r></a:p></p:txBody></p:sp>'
        )
        sp_id += 1

    for c in layout.clusters:
        c_fill = mix(t.canvas_bg, t.brand_primary, 0.08 if dark else 0.05)
        c_line = mix(t.canvas_bg, t.brand_primary, 0.28)
        shapes_xml.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="Cluster_{escape(c.id)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{e(c.x)}" y="{e(c.y)}"/><a:ext cx="{e(c.w)}" cy="{e(c.h)}"/></a:xfrm>'
            f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val 4000"/></a:avLst></a:prstGeom>'
            f'<a:solidFill><a:srgbClr val="{c_fill[1:]}"/></a:solidFill>'
            f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{c_line[1:]}"/></a:solidFill><a:prstDash val="dash"/></a:ln></p:spPr>'
            f'<p:txBody><a:bodyPr anchor="t" lIns="140000" tIns="90000"/><a:lstStyle/><a:p><a:r><a:rPr lang="zh-CN" sz="1050" b="1">'
            f'<a:solidFill><a:srgbClr val="{t.brand_primary[1:]}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(c.label)}</a:t></a:r></a:p></p:txBody></p:sp>'
        )
        sp_id += 1

    border_hex = mix(t.surface_bg, t.ink_primary, 0.18)[1:]
    for node in layout.nodes.values():
        if node.shape == "gradient-hero" or node.role == "primary":
            fill_xml = (
                f'<a:gradFill><a:gsLst>'
                f'<a:gs pos="0"><a:srgbClr val="{t.brand_primary[1:]}"/></a:gs>'
                f'<a:gs pos="100000"><a:srgbClr val="{t.brand_secondary[1:]}"/></a:gs>'
                f'</a:gsLst><a:lin ang="2700000" scaled="1"/></a:gradFill>'
            )
            ln_hex = t.brand_primary[1:]
            title_hex = t.ink_on_accent[1:]
            sub_hex = t.ink_on_accent[1:]
        else:
            fill_xml = f'<a:solidFill><a:srgbClr val="{t.surface_bg[1:]}"/></a:solidFill>'
            ln_hex = border_hex
            title_hex = t.ink_primary[1:]
            sub_hex = t.ink_secondary[1:]

        prst_xml = (
            '<a:prstGeom prst="octagon"><a:avLst><a:gd name="adj" fmla="val 18000"/></a:avLst></a:prstGeom>'
            if node.shape == "diamond-gate"
            else (
                '<a:prstGeom prst="flowChartTerminator"><a:avLst/></a:prstGeom>'
                if node.shape == "capsule"
                else '<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val 10000"/></a:avLst></a:prstGeom>'
            )
        )
        sub_p = (
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="1000"><a:solidFill><a:srgbClr val="{sub_hex}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(node.sublabel)}</a:t></a:r></a:p>'
            if node.sublabel
            else ""
        )
        met_p = (
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="950" b="1"><a:solidFill><a:srgbClr val="{title_hex}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(node.metric)}</a:t></a:r></a:p>'
            if node.metric
            else ""
        )
        shapes_xml.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="Node_{escape(node.id)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{e(node.x)}" y="{e(node.y)}"/><a:ext cx="{e(node.w)}" cy="{e(node.h)}"/></a:xfrm>'
            f'{prst_xml}{fill_xml}<a:ln w="12700"><a:solidFill><a:srgbClr val="{ln_hex}"/></a:solidFill></a:ln></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" anchor="ctr" lIns="110000" rIns="110000" tIns="70000" bIns="70000"/><a:lstStyle/>'
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="1200" b="1"><a:solidFill><a:srgbClr val="{title_hex}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(node.label)}</a:t></a:r></a:p>{sub_p}{met_p}</p:txBody></p:sp>'
        )
        sp_id += 1

    if layout.diagram_type == "sequence" and layout.sequence_data:
        seq = layout.sequence_data
        ll_top, ll_bot = float(seq["lifeline_top"]), float(seq["lifeline_bottom"])
        for a in seq["actors"]:
            shapes_xml.append(
                f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{sp_id}" name="Lifeline_{escape(a["id"])}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
                f'<p:spPr><a:xfrm><a:off x="{e(a["cx"])}" y="{e(ll_top)}"/><a:ext cx="12700" cy="{max(12700, e(ll_bot - ll_top))}"/></a:xfrm>'
                f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
                f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill><a:prstDash val="dash"/></a:ln></p:spPr></p:cxnSp>'
            )
            sp_id += 1
        for msg in seq.get("messages", []):
            sx, dx, y = float(msg["src_x"]), float(msg["dst_x"]), float(msg["arrow_y"])
            if not msg["is_self"]:
                flip_h = ' flipH="1"' if dx < sx else ""
                shapes_xml.append(
                    f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{sp_id}" name="Msg_{msg["step"]}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
                    f'<p:spPr><a:xfrm{flip_h}><a:off x="{e(min(sx, dx))}" y="{e(y)}"/><a:ext cx="{max(12700, e(abs(dx - sx)))}" cy="12700"/></a:xfrm>'
                    f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
                    f'<a:ln w="19050"><a:solidFill><a:srgbClr val="{t.brand_primary[1:]}"/></a:solidFill>'
                    f'{"<a:prstDash val=\"dash\"/>" if msg["kind"] == "async" else ""}<a:tailEnd type="triangle"/></a:ln></p:spPr></p:cxnSp>'
                )
                sp_id += 1
            shapes_xml.append(
                f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="MsgLbl_{msg["step"]}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
                f'<p:spPr><a:xfrm><a:off x="{e((sx + dx) / 2 - 110)}" y="{e(y - 26)}"/><a:ext cx="{e(220)}" cy="{e(22)}"/></a:xfrm>'
                f'<a:prstGeom prst="roundRect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="{t.surface_elevated[1:]}"/></a:solidFill></p:spPr>'
                f'<p:txBody><a:bodyPr anchor="ctr"/><a:lstStyle/><a:p><a:pPr algn="ctr"/><a:r><a:rPr lang="zh-CN" sz="950">'
                f'<a:solidFill><a:srgbClr val="{t.ink_primary[1:]}"/></a:solidFill></a:rPr><a:t>{escape(msg["label"])}</a:t></a:r></a:p></p:txBody></p:sp>'
            )
            sp_id += 1

    for idx, edge in enumerate(routed):
        x1, y1 = edge.start
        x2, y2 = edge.end
        off_x, off_y = e(min(x1, x2)), e(min(y1, y2))
        ext_x, ext_y = max(12700, e(abs(x2 - x1))), max(12700, e(abs(y2 - y1)))
        flip_h = ' flipH="1"' if x2 < x1 else ""
        flip_v = ' flipV="1"' if y2 < y1 else ""
        ln_col = t.brand_primary[1:] if edge.kind == "primary" else (t.accent_highlight[1:] if edge.kind == "feedback" else t.ink_secondary[1:])
        dash_xml = '<a:prstDash val="dash"/>' if edge.kind in ("feedback", "dashed") else ""
        shapes_xml.append(
            f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{sp_id}" name="Edge_{idx}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
            f'<p:spPr><a:xfrm{flip_h}{flip_v}><a:off x="{off_x}" y="{off_y}"/><a:ext cx="{ext_x}" cy="{ext_y}"/></a:xfrm>'
            f'<a:prstGeom prst="bentConnector3"><a:avLst/></a:prstGeom>'
            f'<a:ln w="19050"><a:solidFill><a:srgbClr val="{ln_col}"/></a:solidFill>{dash_xml}<a:tailEnd type="triangle"/></a:ln></p:spPr></p:cxnSp>'
        )
        sp_id += 1
        if edge.label and edge.label_pos:
            lx, ly = edge.label_pos
            shapes_xml.append(
                f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="EdgePill_{idx}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
                f'<p:spPr><a:xfrm><a:off x="{e(lx - edge.label_w / 2)}" y="{e(ly - edge.label_h / 2)}"/><a:ext cx="{e(edge.label_w)}" cy="{e(edge.label_h)}"/></a:xfrm>'
                f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val 50000"/></a:avLst></a:prstGeom>'
                f'<a:solidFill><a:srgbClr val="{t.surface_elevated[1:]}"/></a:solidFill>'
                f'<a:ln w="9525"><a:solidFill><a:srgbClr val="{ln_col}"/></a:solidFill></a:ln></p:spPr>'
                f'<p:txBody><a:bodyPr anchor="ctr" lIns="40000" rIns="40000" tIns="20000" bIns="20000"/><a:lstStyle/>'
                f'<a:p><a:pPr algn="ctr"/><a:r><a:rPr lang="zh-CN" sz="950" b="1"><a:solidFill><a:srgbClr val="{t.ink_primary[1:]}"/></a:solidFill></a:rPr>'
                f'<a:t>{escape(edge.label)}</a:t></a:r></a:p></p:txBody></p:sp>'
            )
            sp_id += 1

    slide_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:bg><p:bgPr>'
        f'<a:solidFill><a:srgbClr val="{t.canvas_bg[1:]}"/></a:solidFill>'
        '<a:effectLst/></p:bgPr></p:bg>'
        '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        + "".join(shapes_xml)
        + "</p:spTree></p:cSld></p:sld>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
        '<Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-package.slideLayout+xml"/>'
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-package.slideMaster+xml"/>'
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        "</Relationships>"
    )
    pres_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        '<p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst>'
        f'<p:sldSz cx="{slide_cx}" cy="{slide_cy}" type="screen16x9"/>'
        '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    )
    pres_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>'
        "</Relationships>"
    )
    slide_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        "</Relationships>"
    )
    layout_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
        '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr/></p:spTree></p:cSld></p:sldLayout>'
    )
    layout_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        "</Relationships>"
    )
    master_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr/></p:spTree></p:cSld>'
        '<p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'
    )
    master_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        "</Relationships>"
    )
    from ..tokens.serialize import pptx_theme

    theme_xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + pptx_theme(t)

    ET.fromstring(slide_xml)
    with zipfile.ZipFile(pptx_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("ppt/presentation.xml", pres_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/slides/slide1.xml", slide_xml)
        zf.writestr("ppt/slides/_rels/slide1.xml.rels", slide_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", layout_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)


# ---------------------------------------------------------------------------
# 4. Unified Export Entrypoint (DiagramSpec JSON + Mermaid Dual-Track)
# ---------------------------------------------------------------------------

def export_diagram(
    spec: dict,
    out_dir: Path,
    *,
    png: bool = False,
    pptx: bool = False,
    cat: Catalog | None = None,
    renderer: BrowserRenderer | None = None,
) -> dict:
    """Export a DiagramSpec v2 directory containing diagram.svg, diagram.html, optional 2x PNG, and native PPTX."""
    catalog = cat or Catalog()
    out = Path(out_dir)
    if out.exists():
        raise ValueError(f"Choose a new diagram output directory: {out}")

    layout = solve_diagram(spec)
    routed = route_edges(layout)
    svg, layout, routed, svg_packs = render_diagram_svg(spec, cat=catalog, layout=layout, routed=routed)
    html, html_packs, needs_local_scripts = render_diagram_html(spec, layout, routed, cat=catalog)
    used_packs = svg_packs | html_packs

    out.mkdir(parents=True, exist_ok=False)
    svg_path = out / "diagram.svg"
    html_path = out / "diagram.html"
    svg_path.write_text(svg, encoding="utf8")
    html_path.write_text(html, encoding="utf8")

    packs = sorted(used_packs) or sorted(catalog.notices)
    notices = "\n\n".join(catalog.notices[k] for k in packs if k in catalog.notices)
    (out / "ATTRIBUTION.md").write_text(notices, encoding="utf8")

    wait_sel = '[data-rough-ready="1"]' if needs_local_scripts else None
    render_report = None
    if png:
        png_path = out / "diagram.png"
        w_px = int(round(layout.width))
        if renderer is not None and renderer.executable:
            render_report = renderer.render(
                html_path, png_path=png_path, width=w_px, scale=2,
                inspect_dom=True, allow_local_scripts=needs_local_scripts, wait_selector=wait_sel,
            )
        elif detect_browser()[0] != "none":
            with BrowserRenderer() as br:
                render_report = br.render(
                    html_path, png_path=png_path, width=w_px, scale=2,
                    inspect_dom=True, allow_local_scripts=needs_local_scripts, wait_selector=wait_sel,
                )
        else:
            png_path.write_bytes(raster(svg, w_px * 2))
            render_report = {"renderer": "resvg", "width": w_px, "scale": 2}

    pptx_path = None
    if pptx:
        pptx_path = out / "diagram.pptx"
        _export_diagram_pptx(pptx_path, layout, routed, spec)

    summary = {
        "output": str(out),
        "diagram_type": spec["diagram_type"],
        "diagram_style": layout.diagram_style,
        "engine": layout.engine_name,
        "style": spec["style"],
        "nodes": len(layout.nodes),
        "edges": len(routed),
        "clusters": len(layout.clusters),
        "svg": str(svg_path),
        "html": str(html_path),
        "png": str(out / "diagram.png") if png else None,
        "pptx": str(pptx_path) if pptx_path else None,
        "packs": sorted(used_packs),
        "render": render_report,
    }
    (out / "diagram_meta.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf8")
    return summary


def export_mermaid(
    mermaid_text: str,
    out_dir: Path,
    *,
    title: str = "Mermaid 架构与流程图",
    subtitle: str = "IconCraft ThemeTokens 自动美化渲染",
    style: str = "linear-dark",
    diagram_style: str = "xyflow-modern",
    brand: str | None = None,
    png: bool = False,
    pptx: bool = False,
    cat: Catalog | None = None,
    renderer: BrowserRenderer | None = None,
) -> dict:
    """Dual-track Mermaid export: upgrades flowcharts AND sequences into native IconCraft engines OR themes remaining Mermaid offline."""
    catalog = cat or Catalog()
    if is_mermaid_flowchart(mermaid_text):
        spec = mermaid_to_diagram_spec(
            mermaid_text,
            title=title,
            subtitle=subtitle,
            style=style,
            diagram_style=diagram_style,
            brand=brand,
            cat=catalog,
        )
        res = export_diagram(spec, out_dir, png=png, pptx=pptx, cat=catalog, renderer=renderer)
        res["mermaid_track"] = "upgraded-to-" + diagram_style
        return res

    if is_mermaid_sequence(mermaid_text):
        spec = mermaid_sequence_to_diagram_spec(
            mermaid_text,
            title=title,
            subtitle=subtitle,
            style=style,
            diagram_style=diagram_style,
            brand=brand,
            cat=catalog,
        )
        res = export_diagram(spec, out_dir, png=png, pptx=pptx, cat=catalog, renderer=renderer)
        res["mermaid_track"] = "upgraded-to-sequence-" + diagram_style
        return res

    # Track 2: Full offline mermaid.min.js themed with ThemeTokens (ER, gantt, state, sankey, mindmap, etc.)
    out = Path(out_dir)
    if out.exists():
        raise ValueError(f"Choose a new diagram output directory: {out}")
    out.mkdir(parents=True, exist_ok=False)
    html = build_mermaid_themed_html(mermaid_text, title=title, subtitle=subtitle, style=style, brand=brand)
    html_path = out / "diagram.html"
    html_path.write_text(html, encoding="utf8")

    render_report = None
    if png:
        png_path = out / "diagram.png"
        if renderer is not None and renderer.executable:
            render_report = renderer.render(
                html_path, png_path=png_path, width=1280, scale=2,
                inspect_dom=True, allow_local_scripts=True, wait_selector='[data-mermaid-ready="1"]',
            )
        else:
            with BrowserRenderer() as br:
                render_report = br.render(
                    html_path, png_path=png_path, width=1280, scale=2,
                    inspect_dom=True, allow_local_scripts=True, wait_selector='[data-mermaid-ready="1"]',
                )

    summary = {
        "output": str(out),
        "mermaid_track": "themed-mermaid-runtime",
        "style": style,
        "html": str(html_path),
        "png": str(out / "diagram.png") if png else None,
        "render": render_report,
    }
    (out / "diagram_meta.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf8")
    return summary
