"""Render Stage 2 visual proof board (arrows, xarrows, freehand, rough.js, 18 shapes) strictly offline."""
from __future__ import annotations

from html import escape
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from iconcraft.html_engine.browser import detect_browser
from iconcraft.primitives import (
    ARROW_HEAD_STYLES,
    ARROW_TAIL_STYLES,
    freehand_arrow,
    freehand_bracket,
    freehand_circle,
    freehand_highlighter,
    freehand_underline,
    get_arrow,
    get_box_to_box_arrow,
    get_orthogonal_arrow,
    get_straight_arrow,
    load_shape,
    render_arrow_svg,
    render_arrowhead_svg,
    render_rough_overlay,
    render_tail_svg,
    xarrow_tag,
)
from iconcraft.registry import get_registry

OUT_DIR = ROOT / "build" / "stage2_proof"


def _build_python_arrows_svg() -> str:
    frags: list[str] = []
    # Generously spaced boxes so curved, tapered calligraphy, and orthogonal elbow routes are super clear
    boxes = [
        (24, 20, 126, 46, "Gateway", "#eff6ff", "#2563eb"),
        (360, 20, 126, 46, "Registry", "#f5f3ff", "#7c3aed"),
        (468, 130, 126, 46, "SVG Core", "#ecfdf5", "#059669"),
        (24, 130, 126, 46, "Render", "#fff7ed", "#d97706"),
    ]
    for bx, by, bw, bh, lbl, bg, bd in boxes:
        frags.append(
            f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="10" fill="{bg}" stroke="{bd}" stroke-width="1.6"/>'
            f'<text x="{bx + bw / 2}" y="{by + 28}" text-anchor="middle" font-size="13" font-weight="600" fill="#0f172a">{lbl}</text>'
        )

    g1 = get_box_to_box_arrow(24, 20, 126, 46, 360, 20, 126, 46, bow=0.22, pad_start=3, pad_end=4)
    frags.append(render_arrow_svg(g1, line_style="gradient", stroke="#2563eb", grad_to="#7c3aed", head="stealth", label="Schema Lock", label_bg="#ffffff", label_color="#0f172a"))

    g2 = get_orthogonal_arrow(423, 70, 531, 126, orientation="vertical", grid_break="52%", radius=10)
    frags.append(render_arrow_svg(g2, line_style="orthogonal", stroke="#7c3aed", head="triangle"))

    g3 = get_box_to_box_arrow(468, 130, 126, 46, 24, 130, 126, 46, bow=-0.22, pad_start=3, pad_end=4)
    frags.append(render_arrow_svg(g3, line_style="tapered", stroke="#059669", head="open", tail="circle", label="自由笔锋 Tapered", label_bg="#ffffff", label_color="#065f46"))

    g4 = get_straight_arrow(87, 126, 87, 70, pad_start=2, pad_end=2)
    frags.append(render_arrow_svg(g4, line_style="dashed", stroke="#d97706", head="diamond", tail="bar"))

    # Bottom mini gallery of all heads & tails
    frags.append('<text x="24" y="214" font-size="11.5" font-weight="600" fill="#475569">HEADS:</text>')
    hx = 92
    for hs in ARROW_HEAD_STYLES:
        if hs == "none":
            continue
        frags.append(f'<line x1="{hx}" y1="210" x2="{hx + 34}" y2="210" stroke="#334155" stroke-width="2" stroke-linecap="round"/>')
        frags.append(render_arrowhead_svg(hx + 34, 210, 0.0, style=hs, size=10, color="#2563eb"))
        frags.append(f'<text x="{hx + 17}" y="228" text-anchor="middle" font-size="10" fill="#64748b">{hs}</text>')
        hx += 68

    frags.append('<text x="498" y="214" font-size="11.5" font-weight="600" fill="#475569">TAILS:</text>')
    tx = 548
    for ts in ARROW_TAIL_STYLES:
        if ts == "none":
            continue
        frags.append(f'<line x1="{tx}" y1="210" x2="{tx + 28}" y2="210" stroke="#334155" stroke-width="2"/>')
        frags.append(render_tail_svg(tx, 210, 3.1416, style=ts, size=7, color="#7c3aed"))
        frags.append(f'<text x="{tx + 14}" y="228" text-anchor="middle" font-size="10" fill="#64748b">{ts}</text>')
        tx += 52

    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 710 242" style="width:100%;height:auto;display:block;">{"".join(frags)}</svg>'


def _build_freehand_panel_svg() -> str:
    elems: list[str] = []
    # Highlight wash accurately aligned behind "底层资产离线自洽" (starts around x=66..226)
    hl = freehand_highlighter(66, 52, 226, height=24, seed=11)
    elems.append(f'<path d="{hl}" fill="#fde047" opacity="0.70"/>')

    # Circle accurately centered on "跨模型确定性" (starts around x=254..376 -> center 314)
    circ = freehand_circle(314, 52, 68, 22, size=4.6, seed=22)
    elems.append(f'<path d="{circ}" fill="#ef4444" opacity="0.92"/>')

    # Typography row 1
    elems.append(
        '<text x="24" y="58" font-size="19" font-weight="700" fill="#0f172a">'
        '坚持 <tspan fill="#b45309">底层资产离线自洽</tspan> 与 <tspan fill="#dc2626">跨模型确定性</tspan>'
        '</text>'
    )

    # Underline styles row 2
    elems.append('<text x="24" y="110" font-size="15" font-weight="600" fill="#1e293b">单笔刷强调下划线</text>')
    u1 = freehand_underline(22, 118, 165, size=5.0, style="brush", seed=31)
    elems.append(f'<path d="{u1}" fill="#2563eb" opacity="0.92"/>')

    elems.append('<text x="200" y="110" font-size="15" font-weight="600" fill="#1e293b">双线批注强调</text>')
    u2a, u2b = freehand_underline(198, 117, 312, size=4.4, style="double", seed=32)
    elems.append(f'<path d="{u2a}" fill="#7c3aed" opacity="0.92"/><path d="{u2b}" fill="#7c3aed" opacity="0.72"/>')

    elems.append('<text x="348" y="110" font-size="15" font-weight="600" fill="#1e293b">波浪批注线</text>')
    u3 = freehand_underline(346, 118, 434, size=4.0, style="wave", seed=33)
    elems.append(f'<path d="{u3}" fill="#059669" opacity="0.9"/>')

    # Bracket & freehand arrow placed cleanly without colliding with text
    br = freehand_bracket(488, 142, 200, side="right", size=4.6, seed=44)
    elems.append(f'<path d="{br}" fill="#0f766e" opacity="0.9"/>')
    elems.append('<text x="24" y="162" font-size="13.5" fill="#334155">perfect-freehand 压感闭合轮廓</text>')
    elems.append('<text x="24" y="186" font-size="13.5" fill="#334155">零手写脏 path · 随机种子完全可复现</text>')
    elems.append('<text x="506" y="176" font-size="13.5" font-weight="700" fill="#0f766e">批注花括号</text>')

    ar_s, ar_h = freehand_arrow(278, 198, 466, 174, bow=-0.16, size=4.4, seed=55)
    elems.append(f'<path d="{ar_s}" fill="#ea580c"/><path d="{ar_h}" fill="#ea580c"/>')

    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 232" style="width:100%;height:auto;display:block;">{"".join(elems)}</svg>'


def build_showcase_html() -> str:
    reg = get_registry()
    bundle = reg.resolve_bundle(
        theme="apple-minimal",
        font_mode="weibei-culture",
        icons=["lucide/layers", "lucide/git-branch", "lucide/pen-tool", "lucide/sparkles"],
        shapes=[
            "bg/waves-hero",
            "bg/peaks-hero",
            "bg/low-poly-dark",
            "bg/topo-subtle",
            "bg/grid-fade-dots",
            "accent/blob-soft",
            "accent/radial-burst",
            "texture/paper-grain",
            "divider/cloud-knot",
            "frame/corner-huiwen",
            "seal/zhuwen",
            "seal/baiwen",
        ],
        include_xarrows=True,
        include_rough=True,
        include_primitives_css=True,
    )

    py_arrows = _build_python_arrows_svg()
    fh_panel = _build_freehand_panel_svg()

    rough_overlay = render_rough_overlay(
        container_selector="#rough-stage",
        svg_id="rough-stage-svg",
        elements=[
            {"kind": "rectangle", "target": "#rough-card-1", "pad": 6, "stroke": "var(--brand-primary)", "strokeWidth": 2.4},
            {"kind": "circle", "target": "#rough-badge", "pad": 8, "stroke": "#d97706", "fill": "rgba(251, 191, 36, 0.22)", "fillStyle": "hachure", "strokeWidth": 2.0},
            {"kind": "arrow", "from": "#rough-card-1", "to": "#rough-card-2", "stroke": "var(--brand-secondary)", "strokeWidth": 2.2, "bow": 0.22, "headSize": 12},
            {"kind": "rectangle", "target": "#rough-card-2", "pad": 6, "stroke": "#059669", "strokeWidth": 2.2},
        ],
    )

    # Override colors cleanly for crisp thumbnail previews
    shapes_cards = [
        ("bg/waves-hero", "波浪层叠背景", "", load_shape("bg/waves-hero", primary="#2563eb", secondary="#7c3aed")),
        ("bg/peaks-hero", "山峰层峦天际", "", load_shape("bg/peaks-hero", primary="#0f766e", secondary="#0ea5e9")),
        ("bg/low-poly-dark", "低多边形晶格", "", load_shape("bg/low-poly-dark", primary="#1e293b", secondary="#3b82f6")),
        ("bg/topo-subtle", "等高地形线框", "", load_shape("bg/topo-subtle", primary="#0284c7", secondary="#6366f1")),
        ("bg/grid-fade-dots", "径向渐隐点阵", " dark-well", load_shape("bg/grid-fade-dots", primary="#38bdf8", secondary="#818cf8", opacity=0.95)),
        ("accent/blob-soft", "有机流体色块", "", load_shape("accent/blob-soft", primary="#f59e0b", secondary="#ef4444")),
        ("accent/radial-burst", "聚光放射射线", "", load_shape("accent/radial-burst", primary="#ea580c", secondary="#eab308")),
        ("texture/paper-grain", "宣纸噪点纹理", " paper-well", load_shape("texture/paper-grain", primary="#92400e", secondary="#b45309", opacity=1.0)),
        ("divider/cloud-knot", "云纹中式分割", " zoom-center", load_shape("divider/cloud-knot", primary="#0f766e", secondary="#d97706")),
        ("frame/corner-huiwen", "回纹四角装饰", "", load_shape("frame/corner-huiwen", primary="#1e293b", secondary="#b91c1c")),
    ]

    seal_zhu = load_shape("seal/zhuwen", primary="#b91c1c", secondary="#fff1f2")
    seal_bai = load_shape("seal/baiwen", primary="#b91c1c", secondary="#fff1f2")

    shape_tiles_html = []
    for sid, title, extra_cls, svg in shapes_cards:
        shape_tiles_html.append(
            f'<div class="shape-tile">'
            f'<div class="shape-preview{extra_cls}">{svg}</div>'
            f'<div class="shape-cap"><strong>{escape(title)}</strong><code>{escape(sid)}</code></div>'
            f'</div>'
        )
    # Add two traditional Chinese seals with typographic chop glyphs inside!
    shape_tiles_html.append(
        f'<div class="shape-tile"><div class="shape-preview seal-wrap">{seal_zhu}'
        f'<span class="seal-text" style="color:#b91c1c;font-family:var(--font-display)">甲辰<br>印造</span></div>'
        f'<div class="shape-cap"><strong>朱文印章边框</strong><code>seal/zhuwen</code></div></div>'
    )
    shape_tiles_html.append(
        f'<div class="shape-tile"><div class="shape-preview seal-wrap">{seal_bai}'
        f'<span class="seal-text" style="color:#fff1f2;font-family:var(--font-display)">离线<br>可控</span></div>'
        f'<div class="shape-cap"><strong>白文阴刻印章</strong><code>seal/baiwen</code></div></div>'
    )

    stats = reg.summary()
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>IconCraft v3.0 Stage 2 · Vector Primitives &amp; DesignRegistry Showcase</title>
  {bundle.render_head()}
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 36px 44px 48px;
      background: #f1f5f9;
      color: #0f172a;
      font-family: var(--font-body, 'IC-lxgw-wenkai', sans-serif);
    }}
    .hero {{
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      padding: 24px 28px;
      border-radius: 20px;
      background: linear-gradient(135deg, #0f172a 0%, #1e293b 55%, #1d4ed8 100%);
      color: #f8fafc;
      margin-bottom: 24px;
      position: relative;
      overflow: hidden;
    }}
    .hero h1 {{
      margin: 0 0 6px;
      font-family: var(--font-display, 'IC-canger-bangshu', serif);
      font-size: 32px;
      letter-spacing: 0.03em;
    }}
    .hero p {{ margin: 0; font-size: 14px; color: #cbd5e1; }}
    .stats-bar {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .stat-pill {{
      background: rgba(255,255,255,0.12);
      border: 1px solid rgba(255,255,255,0.2);
      border-radius: 10px;
      padding: 6px 12px;
      font-size: 12px;
      font-family: var(--font-mono-num, monospace);
    }}
    .grid-2 {{
      display: grid;
      grid-template-columns: 1.05fr 0.95fr;
      gap: 20px;
      margin-bottom: 20px;
    }}
    .panel {{
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 18px;
      padding: 20px 22px;
      box-shadow: 0 6px 20px rgba(15, 23, 42, 0.05);
    }}
    .panel-title {{
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 16px;
      font-weight: 700;
      margin: 0 0 14px;
      color: #0f172a;
    }}
    .panel-title svg {{ width: 20px; height: 20px; color: #2563eb; flex: none; }}
    .panel-sub {{ font-size: 12px; font-weight: 500; color: #64748b; margin-left: auto; }}

    /* Section 1: Live DOM ic-xarrows stage */
    #xarrows-stage {{
      position: relative;
      height: 244px;
      background: #f8fafc;
      border: 1px dashed #cbd5e1;
      border-radius: 14px;
    }}
    .xa-node {{
      position: absolute;
      width: 126px;
      height: 52px;
      background: #ffffff;
      border: 1.5px solid #cbd5e1;
      border-radius: 12px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      font-size: 13px;
      font-weight: 700;
      box-shadow: 0 2px 8px rgba(15,23,42,0.06);
      z-index: 2;
    }}
    .xa-node small {{ font-size: 10px; font-weight: 500; color: #64748b; }}
    #xn-1 {{ left: 20px; top: 24px; border-color: #2563eb; }}
    #xn-2 {{ left: 266px; top: 20px; border-color: #7c3aed; }}
    #xn-3 {{ left: 506px; top: 24px; border-color: #059669; }}
    #xn-4 {{ left: 130px; top: 158px; border-color: #d97706; }}
    #xn-5 {{ left: 400px; top: 158px; border-color: #db2777; }}

    /* Section 3: Rough stage */
    #rough-stage {{
      position: relative;
      height: 210px;
      margin-top: 12px;
      background: #fffbeb;
      border-radius: 12px;
      padding: 16px;
    }}
    .rcard {{
      position: absolute;
      width: 158px;
      height: 76px;
      background: #ffffff;
      border-radius: 8px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      font-size: 13px;
      font-weight: 700;
    }}
    #rough-card-1 {{ left: 28px; top: 56px; }}
    #rough-card-2 {{ left: 378px; top: 68px; }}
    #rough-badge {{
      position: absolute;
      left: 242px;
      top: 18px;
      width: 68px;
      height: 68px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 12px;
      font-weight: 700;
      color: #92400e;
    }}

    /* Section 4: Curated shapes showcase */
    .shapes-grid {{
      display: grid;
      grid-template-columns: repeat(6, 1fr);
      gap: 14px;
    }}
    .shape-tile {{
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}
    .shape-preview {{
      height: 92px;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 8px;
      background: #ffffff;
      overflow: hidden;
    }}
    .shape-preview svg {{ max-width: 100%; max-height: 100%; display: block; }}
    .shape-preview.dark-well {{ background: #0f172a; }}
    .shape-preview.paper-well {{ background: #f5efe4; }}
    .shape-preview.zoom-center svg {{ width: 320%; max-width: none; height: 48px; flex-shrink: 0; }}
    .seal-wrap {{ position: relative; }}
    .seal-wrap svg {{ width: 74px; height: 74px; }}
    .seal-text {{
      position: absolute;
      font-size: 18px;
      line-height: 1.08;
      text-align: center;
      font-weight: 700;
      letter-spacing: 0.08em;
    }}
    .shape-cap {{
      padding: 8px 10px;
      display: flex;
      flex-direction: column;
      gap: 2px;
      border-top: 1px solid #e2e8f0;
    }}
    .shape-cap strong {{ font-size: 12px; color: #0f172a; }}
    .shape-cap code {{ font-size: 10.5px; color: #64748b; font-family: var(--font-mono-num, monospace); }}
  </style>
</head>
<body>
  <header class="hero">
    <div>
      <h1>IconCraft v3.0 Stage 2 · 几何原语与统一调度中心</h1>
      <p>100% 离线矢量引擎：DOM 动态连接线 · perfect-arrows · perfect-freehand · rough.js · Haikei/中式装饰图形库 · DesignRegistry</p>
    </div>
    <div class="stats-bar">
      <div class="stat-pill">icons: {stats["icons"]}</div>
      <div class="stat-pill">fonts: {stats["fonts"]} / {stats["font_modes"]} modes</div>
      <div class="stat-pill">shapes: {stats["shapes"]} locked</div>
      <div class="stat-pill">arrows: {stats["arrows"]} + {stats["xarrow_paths"]} DOM</div>
      <div class="stat-pill">annotations: {stats["annotations"]}</div>
      <div class="stat-pill">vendor: {stats["vendor_bundles"]} sha256</div>
    </div>
  </header>

  <section class="grid-2">
    <div class="panel">
      <h2 class="panel-title">
        {bundle.icons["lucide/git-branch"]["svg"]}
        1. 零框架 DOM 实时连接线 (ic-xarrows)
        <span class="panel-sub">smooth · grid · straight · perfect</span>
      </h2>
      <div id="xarrows-stage" data-ic-xarrows-root="1">
        <div id="xn-1" class="xa-node">需求与意图<small>#xn-1</small></div>
        <div id="xn-2" class="xa-node">设计注册表<small>#xn-2</small></div>
        <div id="xn-3" class="xa-node">多风格导出<small>#xn-3</small></div>
        <div id="xn-4" class="xa-node">颜色与字体<small>#xn-4</small></div>
        <div id="xn-5" class="xa-node">矢量几何层<small>#xn-5</small></div>
        {xarrow_tag("#xn-1", "#xn-2", path="smooth", color="#2563eb", grad_to="#7c3aed", label="树摇调度", head="triangle")}
        {xarrow_tag("#xn-2", "#xn-3", path="grid", color="#059669", grid_break="50%", radius=10, label="SVG/HTML", head="stealth")}
        {xarrow_tag("#xn-1", "#xn-4", path="perfect", color="#d97706", bow=0.22, dash=True, label="Tokens")}
        {xarrow_tag("#xn-4", "#xn-5", path="straight", color="#db2777", tail="circle", head="diamond", label="同步渲染 Sync")}
        {xarrow_tag("#xn-5", "#xn-3", path="smooth", color="#0284c7", head="open")}
      </div>
    </div>

    <div class="panel">
      <h2 class="panel-title">
        {bundle.icons["lucide/sparkles"]["svg"]}
        2. 纯 Python 几何箭头与起止标记库 (arrows.py)
        <span class="panel-sub">6 line styles · 6 heads · 3 tails</span>
      </h2>
      {py_arrows}
    </div>
  </section>

  <section class="grid-2">
    <div class="panel">
      <h2 class="panel-title">
        {bundle.icons["lucide/pen-tool"]["svg"]}
        3A. 手写批注原语 (perfect-freehand port)
        <span class="panel-sub">7 editorial SVG strokes</span>
      </h2>
      {fh_panel}
    </div>

    <div class="panel">
      <h2 class="panel-title">
        {bundle.icons["lucide/layers"]["svg"]}
        3B. 全局 rough.js 草图与 CSS 变量实时桥接
        <span class="panel-sub">target selector + var(--brand-primary)</span>
      </h2>
      <div id="rough-stage">
        <div id="rough-card-1" class="rcard">草图节点 A<small style="color:#64748b;font-weight:500;">rough rectangle + target</small></div>
        <div id="rough-badge">重点<br>Sketch</div>
        <div id="rough-card-2" class="rcard">草图节点 B<small style="color:#64748b;font-weight:500;">var(--brand-secondary)</small></div>
        {rough_overlay}
      </div>
    </div>
  </section>

  <section class="panel">
    <h2 class="panel-title">
      {bundle.icons["lucide/layers"]["svg"]}
      4. 主题自适应离线形状母版与中式装饰库 (design_system/shapes/ · 18 SVG Locked)
      <span class="panel-sub">SHA-256 锁定 · 实时重着色</span>
    </h2>
    <div class="shapes-grid">
      {"".join(shape_tiles_html)}
    </div>
  </section>
</body>
</html>"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    kind, executable = detect_browser()
    if kind == "none" or not executable:
        raise RuntimeError("No local headless browser available")

    from playwright.sync_api import sync_playwright

    html = build_showcase_html()
    html_path = OUT_DIR / "primitives_showcase.html"
    png_path = OUT_DIR / "primitives_showcase.png"
    html_path.write_text(html, encoding="utf8")

    blocked: list[str] = []
    errors: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=executable,
            headless=True,
            args=["--disable-gpu", "--no-first-run", "--host-resolver-rules=MAP * ~NOTFOUND"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=2, offline=True, java_script_enabled=True)
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.route(
            "**/*",
            lambda r: r.continue_() if r.request.url.startswith(("file://", "data:")) else (blocked.append(r.request.url), r.abort()),
        )
        page.goto(html_path.as_uri(), wait_until="load")
        page.wait_for_selector("html[data-ic-xarrows-ready='1']", timeout=6000)
        page.wait_for_selector("svg[data-ic-rough-ready='1']", timeout=6000)
        audit = page.evaluate(
            """async () => {
                await document.fonts.ready;
                if (window.IconCraftXArrows) window.IconCraftXArrows.renderAll();
                return {
                    xarrowGroups: document.querySelectorAll("svg[data-ic-xarrows-layer='1'] g[data-ic-primitive='xarrow']").length,
                    roughChildren: document.querySelectorAll("svg[data-ic-rough-ready='1'] > *").length,
                    overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
                    height: document.documentElement.scrollHeight,
                };
            }"""
        )
        if audit["overflow"]:
            raise RuntimeError(f"Horizontal overflow on showcase board: {audit}")
        page.screenshot(path=str(png_path), full_page=True)
        browser.close()

    if blocked or errors:
        raise RuntimeError(f"Browser issues - blocked={blocked}, errors={errors}")

    print(json.dumps({"png": str(png_path.relative_to(ROOT)), "audit": audit, "blocked_requests": blocked}, indent=2))


if __name__ == "__main__":
    main()
