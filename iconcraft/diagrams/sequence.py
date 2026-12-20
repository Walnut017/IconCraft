"""Modularized UML Sequence Diagram HTML/CSS + SVG dual-layer renderer."""
from html import escape
import math

from ..assets import render_asset
from ..catalog import Catalog
from ..html_engine.css_tokens import document
from ..tokens.color import contrast_ratio, hex_to_srgb, luminance
from ..tokens.gradients import gradient_coords, min_gradient_contrast
from ..tokens.system import derive_theme, get_theme, mix, rgba
from ..tokens.typography import measure
from .solver import DiagramLayout, NodeBox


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
        "<span class=\"dg-node-ic\">"
        + render_asset(catalog, uid, style_name, variant, size=size, brand=brand, slot=slot)
        + "</span>"
    )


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

