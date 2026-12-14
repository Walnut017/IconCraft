"""Dual-track Mermaid bridge:
1. Flowcharts/Graphs are parsed into DiagramSpec v2 (auto-enriched with Super Catalog icons)
   and upgraded directly to xyflow-modern / d2-executive / excalidraw-sketch.
2. Sequence, ER, Class, State, Gantt, Sankey, Mindmap, GitGraph use offline mermaid.min.js
   themed cleanly from IconCraft ThemeTokens (eliminating ugly Mermaid default styling).
"""
from html import escape
import json
from pathlib import Path
import re

from ..catalog import Catalog
from ..html_engine.css_tokens import document
from ..search import rank
from ..tokens.color import hex_to_srgb, luminance
from ..tokens.system import derive_theme, get_theme, mix
from ..vendor import verify_and_extract
from .schema import normalize_diagram_spec

_NODE_TOKEN_RE = re.compile(
    r"^([A-Za-z0-9_.-]+)\s*(?:"
    r"\(\((.+?)\)\)|"
    r"\(\[(.+?)\]\)|"
    r"\[\[(.+?)\]\]|"
    r"\((.+?)\)|"
    r"\[(.+?)\]|"
    r"\{(.+?)\}"
    r")?$"
)
# Longest arrow tokens MUST appear before shorter prefixes
_EDGE_LINE_RE = re.compile(
    r"^(?P<left>.+?)\s+"
    r"(?P<arrow><-+>|-\.-+->|-\.->|\.-+->|==>|-->|<--+|--+|==|-\.-\.|-\.-|\.-+\.|---)\s*"
    r"(?:\|(?P<pipe_lbl>[^|]+)\|\s*)?"
    r"(?P<right>.+?)$"
)
_ARROW_WITH_INLINE_LBL_RE = re.compile(
    r"^(?P<left>.+?)\s+"
    r"(?:--\s+(?P<lbl1>.+?)\s+-->|==\s+(?P<lbl2>.+?)\s+==>|-\.\s+(?P<lbl3>.+?)\s+\.->)"
    r"\s+(?P<right>.+?)$"
)


def is_mermaid_flowchart(text: str) -> bool:
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("%%"):
            continue
        return bool(re.match(r"^(?:flowchart|graph)\b", s, re.I))
    return False


def _pick_icon(cat: Catalog, label: str) -> str:
    """Resolve an icon from the 21,521-icon Super Catalog when Mermaid nodes omit explicit icons."""
    try:
        res = rank(cat, label, family="all", top=1)
        cands = res.get("candidates") or []
        if cands and cands[0].get("score", 0) >= 45:
            return cands[0]["id"]
    except Exception:
        pass
    return ""


def _parse_node_token(tok: str) -> tuple[str, str | None, str]:
    tok = tok.strip()
    m = _NODE_TOKEN_RE.match(tok)
    if not m:
        nid = re.sub(r"[^A-Za-z0-9_-]", "_", tok)[:32] or "node"
        return nid, tok, "normal"
    nid = m.group(1)
    groups = [g for g in m.groups()[1:] if g is not None]
    label = groups[0].strip().strip('"').strip("'") if groups else None
    role = "normal"
    if m.group(7) is not None:
        role = "decision"
    elif m.group(2) is not None or m.group(3) is not None:
        role = "start"
    elif m.group(4) is not None:
        role = "primary"
    return nid, label, role


def mermaid_to_diagram_spec(
    mermaid_text: str,
    *,
    title: str = "Mermaid 架构图",
    subtitle: str = "由 Mermaid 语法自动解析并升级为 IconCraft 精装排版",
    style: str = "linear-dark",
    diagram_style: str = "xyflow-modern",
    brand: str | None = None,
    cat: Catalog | None = None,
) -> dict:
    """Parse Mermaid flowchart/graph text into a rich DiagramSpec v2 dictionary."""
    catalog = cat or Catalog()
    direction = "LR"
    nodes: dict[str, dict] = {}
    clusters: list[dict] = []
    cluster_stack: list[dict] = []
    edges: list[dict] = []

    def ensure_node(nid: str, label: str | None, role: str) -> None:
        if nid not in nodes:
            clean_lbl = label or nid
            icon_match = _pick_icon(catalog, clean_lbl) if label else ""
            nodes[nid] = {
                "id": nid,
                "label": clean_lbl,
                "sublabel": "",
                "role": role,
                "icon": icon_match,
            }
        else:
            if label and nodes[nid]["label"] == nid:
                nodes[nid]["label"] = label
                if not nodes[nid]["icon"]:
                    nodes[nid]["icon"] = _pick_icon(catalog, label)
            if role != "normal" and nodes[nid]["role"] == "normal":
                nodes[nid]["role"] = role
        if cluster_stack:
            cur_c = cluster_stack[-1]
            if nid not in cur_c["nodes"]:
                if not any(nid in c["nodes"] for c in clusters):
                    cur_c["nodes"].append(nid)

    for raw_line in mermaid_text.splitlines():
        line = raw_line.strip().rstrip(";")
        if not line or line.startswith("%%") or line.startswith("classDef ") or line.startswith("style "):
            continue
        m_dir = re.match(r"^(?:flowchart|graph)\s+(LR|RL|TB|TD|BT)\b", line, re.I)
        if m_dir:
            d = m_dir.group(1).upper()
            direction = "LR" if d in ("LR", "RL") else "TB"
            continue
        if re.match(r"^subgraph\b", line, re.I):
            rest = line[8:].strip()
            m_bracket = re.match(r"^([A-Za-z0-9_.-]+)\s*\[(.+?)\]$", rest)
            if m_bracket:
                cid = m_bracket.group(1).strip()
                clabel = m_bracket.group(2).strip().strip('"').strip("'")
            else:
                clabel = rest.strip('"').strip("'") or f"cluster_{len(clusters) + 1}"
                cid = f"cluster_{len(clusters) + 1}"
            cobj = {"id": cid, "label": clabel, "nodes": []}
            clusters.append(cobj)
            cluster_stack.append(cobj)
            continue
        if line.lower() == "end":
            if cluster_stack:
                cluster_stack.pop()
            continue

        # Edge parsing (inline label first, then arrow + optional |label|)
        m_inl = _ARROW_WITH_INLINE_LBL_RE.match(line)
        if m_inl:
            left_tok = m_inl.group("left")
            right_tok = m_inl.group("right")
            elabel = (m_inl.group("lbl1") or m_inl.group("lbl2") or m_inl.group("lbl3") or "").strip()
            kind = "primary" if m_inl.group("lbl2") else ("dashed" if m_inl.group("lbl3") else "normal")
        else:
            m_edge = _EDGE_LINE_RE.match(line)
            if m_edge:
                left_tok = m_edge.group("left")
                right_tok = m_edge.group("right")
                elabel = (m_edge.group("pipe_lbl") or "").strip()
                arrow = m_edge.group("arrow")
                kind = "primary" if "=" in arrow else ("dashed" if "." in arrow else "normal")
            else:
                left_tok = None

        if left_tok is not None:
            # Handle chained edges like A --> B --> C by taking first pair or iterating
            lid, llbl, lrole = _parse_node_token(left_tok)
            rid, rlbl, rrole = _parse_node_token(right_tok)
            ensure_node(lid, llbl, lrole)
            ensure_node(rid, rlbl, rrole)
            if lid != rid:
                # If an edge jumps back to an earlier defined node, mark as feedback loop
                node_order = list(nodes.keys())
                if kind == "dashed" and node_order.index(rid) < node_order.index(lid):
                    kind = "feedback"
                edges.append({"from": lid, "to": rid, "label": elabel, "kind": kind})
        else:
            nid, nlbl, nrole = _parse_node_token(line)
            ensure_node(nid, nlbl, nrole)

    if not nodes:
        raise ValueError("Mermaid flowchart contained no nodes")

    spec = {
        "schema_version": 2,
        "title": title,
        "subtitle": subtitle,
        "style": style,
        "diagram_type": "layered-arch",
        "diagram_style": diagram_style,
        "direction": direction,
        "clusters": [c for c in clusters if c["nodes"]],
        "nodes": list(nodes.values()),
        "edges": edges,
    }
    if brand:
        spec["brand"] = brand
    return normalize_diagram_spec(spec)


def build_mermaid_themed_html(
    mermaid_text: str,
    *,
    title: str = "Mermaid Diagram",
    subtitle: str = "",
    style: str = "linear-dark",
    brand: str | None = None,
) -> str:
    """Build a 100% offline HTML page running locked mermaid.min.js with full ThemeTokens skinning."""
    theme = derive_theme(brand, style) if brand else get_theme(style)
    dark = luminance(hex_to_srgb(theme.canvas_bg)) < 0.20
    mermaid_js_uri = verify_and_extract("mermaid.min.js.gz").as_uri()

    theme_vars = {
        "darkMode": dark,
        "background": theme.canvas_bg,
        "fontFamily": theme.font_body,
        "fontSize": "14px",
        "primaryColor": theme.surface_elevated if dark else theme.surface_bg,
        "primaryTextColor": theme.ink_primary,
        "primaryBorderColor": theme.brand_primary,
        "secondaryColor": theme.surface_tinted,
        "secondaryTextColor": theme.ink_primary,
        "secondaryBorderColor": theme.brand_secondary,
        "tertiaryColor": theme.surface_bg,
        "tertiaryTextColor": theme.ink_secondary,
        "tertiaryBorderColor": mix(theme.surface_bg, theme.ink_primary, 0.25),
        "lineColor": theme.brand_primary,
        "textColor": theme.ink_primary,
        "mainBkg": theme.surface_bg,
        "nodeBorder": theme.brand_primary,
        "clusterBkg": mix(theme.canvas_bg, theme.brand_primary, 0.08 if dark else 0.04),
        "clusterBorder": mix(theme.canvas_bg, theme.brand_primary, 0.30),
        "edgeLabelBackground": theme.surface_elevated,
        "actorBkg": theme.surface_elevated,
        "actorBorder": theme.brand_primary,
        "actorTextColor": theme.ink_primary,
        "actorLineColor": mix(theme.canvas_bg, theme.ink_muted, 0.45),
        "signalColor": theme.ink_primary,
        "signalTextColor": theme.ink_primary,
        "labelBoxBkgColor": theme.surface_tinted,
        "labelBoxBorderColor": theme.brand_primary,
        "noteBkgColor": theme.surface_tinted,
        "noteBorderColor": theme.accent_highlight,
        "noteTextColor": theme.ink_primary,
        "activationBkgColor": mix(theme.surface_bg, theme.brand_primary, 0.16),
        "activationBorderColor": theme.brand_primary,
    }
    config = {
        "startOnLoad": False,
        "theme": "base",
        "securityLevel": "strict",
        "themeVariables": theme_vars,
        "flowchart": {"curve": "basis", "htmlLabels": True, "padding": 18},
        "sequence": {"mirrorActors": False, "actorMargin": 60, "boxMargin": 14, "messageMargin": 42},
    }

    extra_css = """
    .mmd-stage {
      padding: 40px 48px 44px;
      max-width: 1440px;
      margin: 0 auto;
      display: grid;
      gap: 24px;
    }
    .mmd-card {
      padding: 32px;
      border-radius: var(--radius-card);
      background: var(--surface-bg);
      border: 1px solid var(--border-hairline);
      box-shadow: inset 0 1px 0 var(--border-highlight-top), var(--shadow-card);
      display: flex;
      justify-content: center;
      overflow: hidden;
    }
    .mmd-card svg {
      max-width: 100%;
      height: auto;
    }
    """
    sub_html = f'<p class="page-head-sub">{escape(subtitle)}</p>' if subtitle else ""
    body = f"""
    <main class="mmd-stage mesh">
      <header class="page-head" style="margin-bottom:0">
        <div class="page-head-main">
          <span class="header-badge-num">MERMAID THEMED · {escape(style.upper())}</span>
          <h1>{escape(title)}</h1>
        </div>
        {sub_html}
      </header>
      <section class="mmd-card" id="mmd-root">
        <pre class="mermaid" id="mmd-src">{escape(mermaid_text)}</pre>
      </section>
    </main>
    <script src="{escape(mermaid_js_uri)}"></script>
    <script>
      (async () => {{
        const cfg = {json.dumps(config, ensure_ascii=False)};
        mermaid.initialize(cfg);
        const src = document.getElementById('mmd-src').textContent;
        const {{ svg }} = await mermaid.render('ic-mermaid-svg', src);
        const root = document.getElementById('mmd-root');
        root.innerHTML = svg;
        root.setAttribute('data-mermaid-ready', '1');
      }})();
    </script>
    """
    return document(body, theme, title=title, extra_css=extra_css)
