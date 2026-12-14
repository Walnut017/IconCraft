"""Flagship Dual-Layer HTML/CSS + SVG Hybrid Diagram Renderer (xyflow-modern, d2-executive, excalidraw-sketch)
plus standalone valid SVG and native editable OOXML .pptx export.
"""
from html import escape
import json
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
from .mermaid_bridge import build_mermaid_themed_html, is_mermaid_flowchart, mermaid_to_diagram_spec
from .router import RoutedEdge, route_edges
from .solver import DiagramLayout, NodeBox, solve_diagram


def _svg_node_icon(canvas: Canvas, uid: str, x: float, y: float, size: float, variant: str) -> str:
    if not uid or (uid not in canvas.cat.assets and uid not in ("lucide/shield-check",)):
        return ""
    return canvas.icon(uid, x, y, size, variant, sw=max(1.5, size * 0.055))


def _html_node_icon(catalog: Catalog, uid: str, style_name: str, variant: str, size: int, slot: str, brand: str | None) -> str:
    if not uid or (uid not in catalog.assets and uid not in ("lucide/shield-check",)):
        return ""
    return '<span class="dg-node-ic">' + render_asset(catalog, uid, style_name, variant, size=size, brand=brand, slot=slot) + "</span>"


# ---------------------------------------------------------------------------
# 1. Dual-Layer HTML/CSS + SVG Hybrid Renderer (xyflow / D2 / Excalidraw)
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

    # Build shared edge SVG overlay (for xyflow-modern & d2-executive; excalidraw uses rough.js SVG)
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
            else:
                stroke = normal_stroke
                arrow_col = normal_stroke
                sw = "1.75"
                dash = ""
                cls = "edge-path"

            if edge.kind == "primary" and dark:
                edge_paths.append(
                    f'<path d="{edge.path_d}" fill="none" stroke="{t.brand_primary}" '
                    f'stroke-width="6" stroke-opacity="0.16" stroke-linecap="round"/>'
                )
            edge_paths.append(
                f'<path class="{cls}" d="{edge.path_d}" fill="none" stroke="{stroke}" '
                f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" {dash}/>'
            )
            p1, p2, p3 = edge.arrow_points
            edge_paths.append(
                f'<polygon points="{p1[0]:g},{p1[1]:g} {p2[0]:g},{p2[1]:g} {p3[0]:g},{p3[1]:g}" fill="{arrow_col}"/>'
            )

        if dstyle == "xyflow-modern" and dtype in ("layered-arch", "dag-flow", "swimlane", "hub-spoke"):
            for hx, hy in sorted(handles_seen):
                handle_dots.append(f'<span class="xy-handle" style="left:{hx:g}px;top:{hy:g}px"></span>')

    # Special SVG decorations (Flywheel guide & center medallion, Funnel tapered layers, Timeline spine)
    special_svg_layers: list[str] = []
    special_html_layers: list[str] = []

    if dtype == "flywheel" and layout.center_hub:
        hub = layout.center_hub
        first = next(iter(layout.nodes.values()), None)
        if first and "rx" in first.extra:
            special_svg_layers.append(
                f'<ellipse cx="{hub["cx"]:g}" cy="{hub["cy"]:g}" rx="{first.extra["rx"]:g}" ry="{first.extra["ry"]:g}" '
                f'fill="none" stroke="{mix(t.canvas_bg, t.brand_primary, 0.24)}" stroke-width="1.5" stroke-dasharray="6 6"/>'
            )
        r = hub["r"]
        special_html_layers.append(
            f'<div class="fw-hub" style="left:{hub["cx"] - r:g}px;top:{hub["cy"] - r:g}px;width:{r * 2:g}px;height:{r * 2:g}px">'
            f'<span class="fw-hub-title">{escape(hub["label"])}</span>'
            f'<span class="fw-hub-sub">{escape(hub["sublabel"])}</span></div>'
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
            band_w = 172.0
            band_h = 56.0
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

    # Nodes HTML layer (or Funnel SVG trapezoids + HTML insight cards)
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
                f'<circle cx="{px - 6:g}" cy="{mid_y:g}" r="3.5" fill="{c_top}"/>'
            )
            ic_html = ""
            if node.icon:
                used_packs.add(node.icon.split("/")[0])
                ic_html = _html_node_icon(catalog, node.icon, theme_name, "tinted-squircle", 42, f"fn{i}", brand)
            nodes_html.append(
                f'<article class="dg-node fn-card" style="left:{px:g}px;top:{y0 + 3:g}px;width:{pw:g}px;min-height:{node.h - 6:g}px">'
                f'{ic_html}<div class="dg-node-text"><h3>{escape(node.label)}</h3>'
                f'{f"<p>{escape(node.sublabel)}</p>" if node.sublabel else ""}</div>'
                f'<span class="fn-step mono">0{i + 1}</span></article>'
            )
    else:
        for idx, node in enumerate(layout.nodes.values()):
            ic_html = ""
            if node.icon:
                used_packs.add(node.icon.split("/")[0])
                if dstyle == "excalidraw-sketch":
                    ic_var = "minimal-line"
                elif node.role == "primary":
                    ic_var = "gradient-badge"
                else:
                    ic_var = "glass-pill" if dark else "tinted-squircle"
                ic_html = _html_node_icon(catalog, node.icon, theme_name, ic_var, 38, f"nd{idx}", brand)

            role_cls = f"role-{node.role}"
            tag_html = f'<span class="dg-node-tag">{escape(node.tag)}</span>' if node.tag else ""
            sub_html = f'<p class="dg-node-sub">{escape(node.sublabel)}</p>' if node.sublabel else ""
            met_html = f'<span class="dg-node-metric mono">{escape(node.metric)}</span>' if node.metric else ""
            date_html = f'<span class="dg-date-pill mono">{escape(node.date)}</span>' if node.date else ""
            foot_html = f'<div class="dg-node-foot">{met_html}</div>' if met_html else ""
            nodes_html.append(
                f'<article class="dg-node {role_cls}" style="left:{node.x:g}px;top:{node.y:g}px;width:{node.w:g}px;min-height:{node.h:g}px">'
                f'{date_html}{tag_html}'
                f'<div class="dg-node-head">{ic_html}<h3>{escape(node.label)}</h3></div>'
                f'{sub_html}{foot_html}</article>'
            )

    # Floating HTML Edge Pill Labels
    pills_html: list[str] = []
    for edge in routed:
        if edge.label and edge.label_pos:
            lx, ly = edge.label_pos
            pcls = f"edge-pill kind-{edge.kind}"
            pills_html.append(
                f'<div class="{pcls}" style="left:{lx:g}px;top:{ly:g}px">{escape(edge.label)}</div>'
            )

    # Rough.js Excalidraw Script Injection (100% offline local file:// JS)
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
            "surface": sketch_card,
            "tinted": mix(sketch_card, t.brand_primary, 0.16),
            "decision": mix(sketch_card, t.accent_highlight, 0.18),
            "clusterFill": mix(sketch_bg, t.brand_primary, 0.08),
            "clusters": [
                {"x": c.x, "y": c.y, "w": c.w, "h": c.h}
                for c in layout.clusters
            ],
            "nodes": [
                {
                    "x": n.x, "y": n.y, "w": n.w, "h": n.h,
                    "role": n.role,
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
                roughness: 1.4,
                bowing: 1.2,
                fill: data.clusterFill,
                fillStyle: 'hachure',
                hachureGap: 14,
                fillWeight: 0.7,
                strokeLineDash: [6, 5],
              }}));
            }}
            for (const e of data.edges) {{
              const stroke = e.kind === 'primary' ? data.primary : (e.kind === 'feedback' ? data.accent : data.ink);
              const pts = e.waypoints;
              if (pts.length >= 2) {{
                const opts = {{
                  stroke,
                  strokeWidth: e.kind === 'primary' ? 2.2 : 1.7,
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
              const isPrimary = n.role === 'primary';
              const isDecision = n.role === 'decision';
              const fill = isPrimary ? data.tinted : (isDecision ? data.decision : data.surface);
              const stroke = isPrimary ? data.primary : (isDecision ? data.accent : data.ink);
              if (isDecision) {{
                svg.appendChild(rc.rectangle(n.x, n.y, n.w, n.h, {{
                  stroke, strokeWidth: 2.0, roughness: 1.5, fill, fillStyle: 'cross-hatch', hachureGap: 12, fillWeight: 0.6
                }}));
              }} else {{
                svg.appendChild(rc.rectangle(n.x, n.y, n.w, n.h, {{
                  stroke, strokeWidth: isPrimary ? 2.2 : 1.7, roughness: 1.35, bowing: 1.1,
                  fill, fillStyle: isPrimary ? 'hachure' : 'solid', hachureGap: 10, fillWeight: 0.9
                }}));
              }}
            }}
            svg.setAttribute('data-rough-ready', '1');
          }})();
        </script>
        """

    # Style-specific CSS
    canvas_bg_css = (
        f"background-color: {sketch_bg};"
        if dstyle == "excalidraw-sketch"
        else (
            f"background-color: var(--canvas-bg); "
            f"background-image: radial-gradient({rgba(t.ink_primary, 0.14 if dark else 0.12)} 1.15px, transparent 1.15px); "
            f"background-size: 22px 22px;"
            if dstyle == "xyflow-modern"
            else "background-color: var(--canvas-bg);"
        )
    )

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
          background: {rgba(sketch_card, 0.86)};
          padding: 2px 6px;
          border-radius: 6px;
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
        else (
            f"""
            .dg-node {{
              background: {t.surface_bg};
              border: 1.5px solid {mix(t.surface_bg, t.ink_primary, 0.20)};
              border-radius: 6px;
              box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
            }}
            .dg-node.role-primary {{
              border-color: var(--brand-primary);
              border-top: 3.5px solid var(--brand-primary);
              background: linear-gradient(160deg, var(--surface-bg), var(--surface-tinted));
            }}
            .dg-node.role-start {{
              border-left: 3.5px solid var(--semantic-positive);
            }}
            .dg-node.role-decision {{
              border-style: dashed;
              border-color: var(--accent-highlight);
            }}
            .dg-cluster {{
              border-radius: 8px;
              border: 1.5px dashed {mix(t.canvas_bg, t.brand_primary, 0.34)};
              background: {mix(t.canvas_bg, t.brand_primary, 0.04)};
            }}
            """
            if dstyle == "d2-executive"
            else f"""
            .dg-node {{
              background: {'rgba(17, 22, 37, 0.78)' if dark else 'rgba(255, 255, 255, 0.94)'};
              backdrop-filter: blur(18px) saturate(155%);
              -webkit-backdrop-filter: blur(18px) saturate(155%);
              border: 1px solid {rgba('#FFFFFF', 0.12) if dark else mix(t.surface_bg, t.ink_primary, 0.13)};
              border-radius: {max(12, min(16, t.radius_card))}px;
              box-shadow: inset 0 1px 0 {rgba('#FFFFFF', 0.14) if dark else rgba('#FFFFFF', 0.92)}, var(--shadow-card);
            }}
            .dg-node.role-primary {{
              background: linear-gradient(145deg, {rgba(t.brand_primary, 0.16) if dark else t.surface_tinted}, {rgba(t.surface_elevated, 0.88) if dark else t.surface_bg});
              border-color: {rgba(t.brand_primary, 0.55) if dark else mix(t.surface_bg, t.brand_primary, 0.44)};
              box-shadow: inset 0 1px 0 {rgba(t.brand_primary, 0.35)}, 0 10px 28px -8px {rgba(t.brand_primary, 0.28)};
            }}
            .dg-node.role-primary::before {{
              content: "";
              position: absolute;
              top: 0; left: 14px; right: 14px;
              height: 2.5px;
              border-radius: 0 0 4px 4px;
              background: var(--hero-gradient);
            }}
            .dg-node.role-start::before {{
              content: "";
              position: absolute;
              top: 14px; bottom: 14px; left: 0;
              width: 3.5px;
              border-radius: 0 4px 4px 0;
              background: var(--semantic-positive);
            }}
            .dg-node.role-decision {{
              border-style: dashed;
              border-width: 1.5px;
              border-color: {rgba(t.accent_highlight, 0.70)};
            }}
            .dg-cluster {{
              border-radius: 18px;
              border: 1px solid {rgba('#FFFFFF', 0.10) if dark else mix(t.canvas_bg, t.brand_primary, 0.22)};
              background: {rgba(t.brand_primary, 0.045) if dark else mix(t.canvas_bg, t.brand_primary, 0.032)};
              box-shadow: inset 0 1px 0 {rgba('#FFFFFF', 0.06) if dark else rgba('#FFFFFF', 0.7)};
            }}
            """
        )
    )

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
        radial-gradient(ellipse 46% 36% at 12% 4%, {rgba(t.brand_primary, 0.11 if dark else 0.06)}, transparent 62%),
        radial-gradient(ellipse 42% 34% at 88% 92%, {rgba(t.brand_secondary, 0.09 if dark else 0.05)}, transparent 62%);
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
    .dg-header-title {{
      display: grid;
      gap: 6px;
    }}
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
      background: {rgba('#FFFFFF', 0.06) if dark else rgba('#FFFFFF', 0.85)};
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
    .dg-cluster {{
      position: absolute;
      z-index: 1;
    }}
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
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
    }}
    .cl-dot {{
      width: 7px;
      height: 7px;
      border-radius: 999px;
      background: var(--brand-primary);
    }}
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
    .lane-accent {{
      width: 4px;
      height: 36px;
      border-radius: 4px;
      background: var(--hero-gradient);
      flex: none;
    }}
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
    }}
    .dg-node-head {{
      display: flex;
      align-items: center;
      gap: 11px;
    }}
    .dg-node-ic {{ flex: none; display: inline-flex; }}
    .dg-node-ic svg {{ display: block; }}
    .dg-node h3 {{
      font-size: 14.5px;
      font-weight: 720;
      line-height: 1.28;
      margin: 0;
    }}
    .dg-node-sub {{
      font-size: 12px;
      line-height: 1.48;
      color: var(--ink-secondary);
      margin: 0;
    }}
    .dg-node-tag {{
      font-family: var(--font-mono-num);
      font-size: 10px;
      font-weight: 740;
      letter-spacing: 0.07em;
      text-transform: uppercase;
      color: var(--brand-primary);
    }}
    .dg-node-foot {{
      display: flex;
      align-items: center;
      gap: 6px;
      margin-top: 2px;
    }}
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
    .fn-card {{
      flex-direction: row;
      align-items: center;
      justify-content: flex-start;
      gap: 14px;
      padding: 14px 18px;
    }}
    .dg-node-text {{ display: grid; gap: 3px; flex: 1; min-width: 0; }}
    .fn-step {{
      font-size: 12px;
      font-weight: 750;
      color: var(--ink-muted);
    }}
    .xy-handle {{
      position: absolute;
      z-index: 5;
      width: 9px;
      height: 9px;
      border-radius: 999px;
      transform: translate(-50%, -50%);
      background: var(--brand-primary);
      border: 2px solid {'#0F172A' if dark else '#FFFFFF'};
      box-shadow: 0 0 0 1px {rgba(t.brand_primary, 0.45)};
    }}
    .edge-pill {{
      position: absolute;
      z-index: 6;
      transform: translate(-50%, -50%);
      padding: 3px 10px;
      border-radius: 999px;
      background: {'rgba(17, 24, 39, 0.90)' if dark else 'rgba(255, 255, 255, 0.94)'};
      backdrop-filter: blur(8px);
      -webkit-backdrop-filter: blur(8px);
      border: 1px solid {rgba(t.brand_primary, 0.36)};
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
      font-size: 11.2px;
      font-weight: 660;
      color: var(--ink-primary);
      white-space: nowrap;
    }}
    .edge-pill.kind-feedback {{
      border-color: {rgba(t.accent_highlight, 0.65)};
      color: var(--accent-highlight);
    }}
    .fw-hub {{
      position: absolute;
      z-index: 4;
      border-radius: 999px;
      background: var(--hero-gradient);
      color: var(--ink-on-accent);
      box-shadow: inset 0 1px 0 rgba(255,255,255,0.4), var(--shadow-badge);
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      padding: 16px;
      gap: 5px;
    }}
    .fw-hub-title {{ font-size: 15px; font-weight: 760; line-height: 1.2; }}
    .fw-hub-sub {{ font-size: 11px; opacity: 0.88; }}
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
    solved_routed = routed or route_edges(solved_layout)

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

    # Nodes
    card_edge = mix(theme.surface_bg, theme.ink_primary, 0.16 if dark else 0.13)
    for idx, node in enumerate(solved_layout.nodes.values()):
        is_primary = node.role == "primary"
        is_decision = node.role == "decision"
        fill = theme.surface_tinted if is_primary else theme.surface_bg
        stroke = theme.brand_primary if is_primary else (theme.accent_highlight if is_decision else card_edge)
        dash = 'stroke-dasharray="5 3"' if is_decision else ""
        body.append(
            f'<rect x="{node.x:g}" y="{node.y:g}" width="{node.w:g}" height="{node.h:g}" rx="12" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.3" {dash} {canvas.shadow(48)}/>'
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
        if node.role == "primary":
            fill_xml = (
                f'<a:gradFill><a:gsLst>'
                f'<a:gs pos="0"><a:srgbClr val="{t.surface_bg[1:]}"/></a:gs>'
                f'<a:gs pos="100000"><a:srgbClr val="{t.surface_tinted[1:]}"/></a:gs>'
                f'</a:gsLst><a:lin ang="2700000" scaled="1"/></a:gradFill>'
            )
            ln_hex = t.brand_primary[1:]
        else:
            fill_xml = f'<a:solidFill><a:srgbClr val="{t.surface_bg[1:]}"/></a:solidFill>'
            ln_hex = border_hex

        sub_p = (
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="1000"><a:solidFill><a:srgbClr val="{t.ink_secondary[1:]}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(node.sublabel)}</a:t></a:r></a:p>'
            if node.sublabel
            else ""
        )
        met_p = (
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="950" b="1"><a:solidFill><a:srgbClr val="{t.brand_primary[1:]}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(node.metric)}</a:t></a:r></a:p>'
            if node.metric
            else ""
        )
        shapes_xml.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="Node_{escape(node.id)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{e(node.x)}" y="{e(node.y)}"/><a:ext cx="{e(node.w)}" cy="{e(node.h)}"/></a:xfrm>'
            f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val 10000"/></a:avLst></a:prstGeom>'
            f'{fill_xml}<a:ln w="12700"><a:solidFill><a:srgbClr val="{ln_hex}"/></a:solidFill></a:ln></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" anchor="ctr" lIns="110000" rIns="110000" tIns="70000" bIns="70000"/><a:lstStyle/>'
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="1200" b="1"><a:solidFill><a:srgbClr val="{t.ink_primary[1:]}"/></a:solidFill></a:rPr>'
            f'<a:t>{escape(node.label)}</a:t></a:r></a:p>{sub_p}{met_p}</p:txBody></p:sp>'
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
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/relationships" '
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
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/relationships" '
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
# 4. Unified Export Entrypoint (DiagramSpec JSON + Mermaid)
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
    """Dual-track Mermaid export: upgrades flowcharts into xyflow/D2/Excalidraw OR themes full Mermaid offline."""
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

    # Track 2: Full offline mermaid.min.js themed with ThemeTokens (sequence, ER, gantt, state, sankey, etc.)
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
