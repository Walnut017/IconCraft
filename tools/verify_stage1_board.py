"""Render Stage 1 visual proof boards (15 fonts + 9 typography modes + 3-tier tokens & 10 themes) strictly offline."""
from html import escape
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from iconcraft.fonts import get_vault
from iconcraft.html_engine.browser import detect_browser
from iconcraft.tokens.primitives import (
    categorical_palette,
    emit_primitives_css,
    get_open_props,
    get_radix_scale,
)
from iconcraft.tokens.system import RECIPES, derive_theme, get_theme

OUT_DIR = ROOT / "build" / "stage1_proof"

FONT_SPECIMENS = {
    "lxgw-neoxihei": ("现代科技正文与界面", "面向跨媒介排版的无衬线现代黑体 · 清晰利落 12345"),
    "inter": ("Modern UI Sans", "The quick brown fox jumps over 0123456789 · SLA 99.98%"),
    "hwmct": ("复古书刊明朝铅印", "云山苍苍，江水泱泱，先生之风，山高水长。"),
    "newsreader": ("Editorial Serif", "Typography establishes hierarchy before ornament begins."),
    "zhuque-fangsong": ("国标公文正式仿宋", "各有关单位：现将《底层设计资源体系建设规范》印发你们，请结合实际认真贯彻落实。"),
    "lxgw-wenkai": ("端庄秀雅正楷正文", "地基不牢，地动山摇；以本地资产库替代脆弱手工拼装。"),
    "canger-bangshu": ("魏碑榜书雄浑大字", "华夏山河 匠造不凡"),
    "jiangxi-zhuokai": ("金石碑楷刚劲拙朴", "厚德载物 自强不息"),
    "honglei-xingshu": ("水墨行书飘逸连笔", "大江东去 气象万千"),
    "ma-shan-zheng": ("毛笔楷书传统韵味", "千磨万击还坚劲"),
    "smiley-sans": ("潮流斜黑海报标题", "2026 视觉引擎全面重铸！"),
    "youshe-biaotihei": ("重磅冲击横幅大字", "高能突破 · 拒绝平庸排版"),
    "zcool-xiaowei": ("高级杂志艺术衬线", "东方美学与现代秩序之光"),
    "zcool-kuaile": ("手绘白板批注趣味", "划重点！这里连接一条弧形箭头 →"),
    "jetbrains-mono": ("Tabular Metrics & Code", "const latency = 12.4; // 99.94% SLA #0EA5E9"),
}


def build_font_showcase_html() -> tuple[str, list[str]]:
    vault = get_vault()
    all_ids = list(vault.fonts.keys())
    font_css = vault.render_font_face_css(all_ids)
    prims_css = emit_primitives_css(dark=False)

    font_cards = []
    for fid in all_ids:
        meta = vault.fonts[fid]
        cat_zh = vault.categories[meta["category"]]["name_zh"]
        tag_title, sample = FONT_SPECIMENS[fid]
        is_display = meta["category"] in ("weibei-monument", "calligraphy-brush", "art-poster", "handwritten-sketch")
        sample_size = "30px" if is_display else "19px"
        extra_cls = " vertical-pill" if fid == "canger-bangshu" else ""
        vertical_stamp = (
            '<div class="stamp-vertical" style="font-family:\'IC-canger-bangshu\',serif">甲辰匠造</div>'
            if fid == "canger-bangshu"
            else ""
        )
        font_cards.append(
            f'<article class="f-card">'
            f'<div class="f-head">'
            f'<span class="f-cat">{escape(cat_zh)}</span>'
            f'<span class="f-lic">{escape(meta["license"])}</span>'
            f'</div>'
            f'<div class="f-name">{escape(meta["display_name_zh"])} <small>{escape(meta["id"])}</small></div>'
            f'<div class="f-sample-row">'
            f'<div class="f-sample{extra_cls}" style="font-family:\'{meta["css_family"]}\', sans-serif; font-size:{sample_size};">{escape(sample)}</div>'
            f'{vertical_stamp}'
            f'</div>'
            f'<div class="f-meta">{escape(tag_title)} · {meta["slice_count"]} slices · {meta["total_bytes"]/1024/1024:.2f} MB</div>'
            f'</article>'
        )

    mode_cards = []
    for m in vault.list_modes():
        spec = vault.resolve_mode(m["id"])
        vert_badge = '<span class="m-badge">支持竖排</span>' if spec.supports_vertical else ""
        mode_cards.append(
            f'<article class="m-card">'
            f'<div class="m-top"><strong>{escape(m["id"])}</strong><span>{escape(spec.label_zh)}</span>{vert_badge}</div>'
            f'<div class="m-display" style="font-family:{escape(spec.display_stack)}">主标题：重塑底层架构</div>'
            f'<div class="m-heading" style="font-family:{escape(spec.heading_stack)}">副标题：统一调度多风格字体与组件</div>'
            f'<p class="m-body" style="font-family:{escape(spec.body_stack)}">正文示例：所有字体、色阶、图标与几何原语均自包含于本地仓库，完全离线零外网依赖，保障各模型稳定输出。</p>'
            f'<div class="m-mono" style="font-family:{escape(spec.mono_stack)}">METRIC 99.94% · 2026-12-14 · {", ".join(spec.required_fonts)}</div>'
            f'</article>'
        )

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>IconCraft v3.0 · Font &amp; Typography Showcase</title>
  <style>
    {font_css}
    {prims_css}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 40px 48px;
      background: #F8FAFC;
      color: #0F172A;
      font-family: "IC-lxgw-neoxihei", "IC-inter", sans-serif;
    }}
    .hero {{
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      padding-bottom: 22px;
      margin-bottom: 28px;
      border-bottom: 2px solid #E2E8F0;
    }}
    .hero h1 {{
      margin: 6px 0 0;
      font-family: "IC-canger-bangshu", "IC-lxgw-neoxihei", serif;
      font-size: 38px;
      letter-spacing: 0.02em;
    }}
    .eyebrow {{
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: #2563EB;
    }}
    h2.sec-title {{
      margin: 28px 0 14px;
      font-size: 20px;
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    .grid-3 {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 16px;
    }}
    .f-card, .m-card {{
      background: #FFFFFF;
      border: 1px solid #E2E8F0;
      border-radius: 14px;
      padding: 18px 20px;
      box-shadow: var(--shadow-2);
      display: flex;
      flex-direction: column;
      gap: 10px;
    }}
    .f-head {{
      display: flex;
      justify-content: space-between;
      gap: 8px;
      font-size: 11px;
    }}
    .f-cat {{
      background: #EFF6FF;
      color: #1D4ED8;
      padding: 2px 8px;
      border-radius: 999px;
      font-weight: 700;
    }}
    .f-lic {{
      color: #64748B;
      font-weight: 600;
    }}
    .f-name {{
      font-size: 15px;
      font-weight: 700;
      color: #0F172A;
    }}
    .f-name small {{
      color: #64748B;
      font-family: "IC-jetbrains-mono", monospace;
      font-size: 12px;
      font-weight: 500;
    }}
    .f-sample-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      min-height: 62px;
    }}
    .f-sample {{
      line-height: 1.42;
      color: #111827;
      overflow-wrap: anywhere;
    }}
    .stamp-vertical {{
      writing-mode: vertical-rl;
      text-orientation: upright;
      padding: 6px 4px;
      border: 2px solid #9E2A2B;
      color: #9E2A2B;
      border-radius: 4px;
      font-size: 15px;
      line-height: 1.1;
      flex: none;
    }}
    .f-meta {{
      font-size: 11.5px;
      color: #64748B;
      border-top: 1px solid #F1F5F9;
      padding-top: 8px;
      margin-top: auto;
    }}
    .m-top {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      font-size: 12px;
      color: #475569;
    }}
    .m-top strong {{
      font-family: "IC-jetbrains-mono", monospace;
      color: #0F172A;
      background: #F1F5F9;
      padding: 2px 7px;
      border-radius: 6px;
    }}
    .m-badge {{
      background: #FEF2F2;
      color: #B91C1C;
      padding: 1px 6px;
      border-radius: 4px;
      font-weight: 700;
      font-size: 11px;
    }}
    .m-display {{
      font-size: 26px;
      line-height: 1.25;
      color: #0F172A;
    }}
    .m-heading {{
      font-size: 16px;
      line-height: 1.35;
      color: #1E293B;
    }}
    .m-body {{
      margin: 0;
      font-size: 13.5px;
      line-height: 1.65;
      color: #334155;
    }}
    .m-mono {{
      font-size: 11px;
      color: #64748B;
      border-top: 1px solid #F1F5F9;
      padding-top: 8px;
    }}
  </style>
</head>
<body>
  <header class="hero">
    <div>
      <div class="eyebrow">ICONCRAFT v3.0 · LAYER 2 OFFLINE FONT VAULT (15 FAMILIES / 9 STYLES)</div>
      <h1>中英文全风格开源字体库与九大排版模式总览</h1>
    </div>
    <div style="text-align:right;font-size:13px;color:#475569;">
      100% 本地 WOFF2 切片 + 系统字体自动探测<br>零外网请求 · SHA-256 锁定验证
    </div>
  </header>

  <h2 class="sec-title">一、15 套离线开源字体全风格字样（黑体 / 明朝 / 公文仿宋 / 楷体 / 魏碑榜书 / 行书毛笔 / 艺术标题 / 手写 / 等宽）</h2>
  <section class="grid-3">{''.join(font_cards)}</section>

  <h2 class="sec-title">二、9 大内置排版模式（Typography Modes · 自动配齐 Display / Heading / Body / Mono）</h2>
  <section class="grid-3">{''.join(mode_cards)}</section>
</body>
</html>"""
    return html, [vault.fonts[fid]["css_family"] for fid in all_ids]


def build_token_color_showcase_html() -> str:
    vault = get_vault()
    required = []
    for name in RECIPES:
        for fid in get_theme(name).required_fonts:
            if fid not in required:
                required.append(fid)
    font_css = vault.render_font_face_css(required)
    prims_css = emit_primitives_css(dark=False)
    op = get_open_props()

    space_bars = []
    for k in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
        val = op["space"][k]
        space_bars.append(
            f'<div class="sp-row"><span class="mono">--space-{k} ({val})</span>'
            f'<div class="sp-bar" style="width:var(--space-{k})"></div></div>'
        )

    radius_boxes = []
    for k in ("1", "2", "3", "4", "round"):
        radius_boxes.append(
            f'<div class="rad-box" style="border-radius:var(--radius-{k})">--radius-{k}</div>'
        )

    shadow_boxes = []
    for k in ("1", "2", "3", "4", "5"):
        shadow_boxes.append(
            f'<div class="sh-box" style="box-shadow:var(--shadow-{k})">--shadow-{k}</div>'
        )

    radix_rows = []
    for hue in ("slate", "sand", "indigo", "crimson", "grass", "amber"):
        for dark in (False, True):
            scale = get_radix_scale(hue, dark=dark)
            swatches = "".join(
                f'<div class="sw" style="background:{scale[str(i)]};color:{scale["12"] if i <= 5 else "#FFF"}">{i}</div>'
                for i in range(1, 13)
            )
            radix_rows.append(
                f'<div class="rx-row"><span class="rx-lbl">{hue} ({"dark" if dark else "light"})</span>{swatches}</div>'
            )

    oc_light = categorical_palette(8, dark=False)
    oc_dark = categorical_palette(8, dark=True)
    oc_html = (
        '<div class="oc-strip">' + "".join(f'<span class="oc-dot" style="background:{c}">{c}</span>' for c in oc_light) + "</div>"
        + '<div class="oc-strip dark">' + "".join(f'<span class="oc-dot dark" style="background:{c}">{c}</span>' for c in oc_dark) + "</div>"
    )

    theme_cards = []
    samples = [*[(n, get_theme(n)) for n in RECIPES], ("derived (#0EA5E9 + weibei-ink)", derive_theme("#0EA5E9", "weibei-ink"))]
    for label, t in samples:
        grad = f"linear-gradient(125deg, {', '.join(t.hero_gradient_stops)})"
        theme_cards.append(
            f'<article class="th-card" style="background:{t.canvas_bg};border:1px solid {t.border_hairline};border-radius:{t.radius_card}px;color:{t.ink_primary};box-shadow:{t.shadow_card}">'
            f'<div class="th-top">'
            f'<span class="th-badge" style="background:{grad};color:{t.ink_on_accent}">{escape(label)}</span>'
            f'<span class="th-mode" style="color:{t.ink_muted_on_canvas}">{escape(t.font_mode)}</span>'
            f'</div>'
            f'<div class="th-surface" style="background:{t.surface_bg};border:1px solid {t.border_hairline};border-radius:{max(4, t.radius_card - 6)}px">'
            f'<div style="font-family:{escape(t.font_display)};font-size:21px;color:{t.ink_primary}">主题标题 · 视觉秩序优先</div>'
            f'<div style="font-family:{escape(t.font_body)};font-size:13px;color:{t.ink_secondary};margin-top:4px">正文对比度 ≥ 4.5:1，绑定 {escape(t.font_mode)} 字体体系。</div>'
            f'<div class="th-swatches">'
            f'<span style="background:{t.brand_primary}"></span>'
            f'<span style="background:{t.brand_secondary}"></span>'
            f'<span style="background:{t.accent_highlight}"></span>'
            f'<span style="background:{t.semantic_positive}"></span>'
            f'<span style="background:{t.semantic_warning}"></span>'
            f'<span style="background:{t.semantic_danger}"></span>'
            f'</div>'
            f'</div>'
            f'</article>'
        )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>IconCraft v3.0 · Three-Tier Tokens &amp; Color Showcase</title>
  <style>
    {font_css}
    {prims_css}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 38px 48px;
      background: #F8FAFC;
      color: #0F172A;
      font-family: "IC-lxgw-neoxihei", "IC-inter", sans-serif;
    }}
    .hero {{
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      padding-bottom: 18px;
      margin-bottom: 24px;
      border-bottom: 2px solid #E2E8F0;
    }}
    .hero h1 {{ margin: 4px 0 0; font-size: 32px; }}
    .eyebrow {{ font-size: 12px; font-weight: 700; letter-spacing: 0.08em; color: #2563EB; text-transform: uppercase; }}
    h2 {{ margin: 24px 0 12px; font-size: 18px; }}
    .mono {{ font-family: "IC-jetbrains-mono", monospace; font-size: 12px; }}
    .row-3 {{ display: grid; grid-template-columns: 1.2fr 1fr 1fr; gap: 16px; }}
    .panel {{ background: #FFF; border: 1px solid #E2E8F0; border-radius: 14px; padding: 18px; box-shadow: var(--shadow-2); }}
    .sp-row {{ display: grid; grid-template-columns: 150px 1fr; align-items: center; gap: 10px; margin-bottom: 6px; }}
    .sp-bar {{ height: 12px; background: linear-gradient(90deg, #2563EB, #06B6D4); border-radius: 4px; }}
    .rad-grid {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }}
    .rad-box {{ width: 96px; height: 64px; background: #EFF6FF; border: 2px solid #3B82F6; display: flex; align-items: center; justify-content: center; font-size: 11px; font-family: "IC-jetbrains-mono", monospace; font-weight: 700; }}
    .sh-grid {{ display: flex; flex-wrap: wrap; gap: 16px; }}
    .sh-box {{ width: 100px; height: 64px; background: #FFF; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-size: 11px; font-family: "IC-jetbrains-mono", monospace; }}
    .rx-row {{ display: grid; grid-template-columns: 130px repeat(12, 1fr); gap: 4px; align-items: center; margin-bottom: 4px; }}
    .rx-lbl {{ font-family: "IC-jetbrains-mono", monospace; font-size: 11.5px; color: #475569; }}
    .sw {{ height: 24px; border-radius: 4px; display: flex; align-items: center; justify-content: center; font-size: 10px; font-weight: 700; font-family: "IC-jetbrains-mono", monospace; }}
    .oc-strip {{ display: grid; grid-template-columns: repeat(8, 1fr); gap: 8px; margin-top: 8px; padding: 10px; border-radius: 10px; background: #FFF; border: 1px solid #E2E8F0; }}
    .oc-strip.dark {{ background: #0F172A; border-color: #1E293B; }}
    .oc-dot {{ height: 32px; border-radius: 8px; color: #FFF; font-family: "IC-jetbrains-mono", monospace; font-size: 11px; font-weight: 700; display: flex; align-items: center; justify-content: center; }}
    .oc-dot.dark {{ color: #0F172A; }}
    .th-grid {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }}
    .th-card {{ padding: 14px; display: flex; flex-direction: column; gap: 10px; }}
    .th-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
    .th-badge {{ padding: 3px 10px; border-radius: 999px; font-size: 11.5px; font-weight: 700; font-family: "IC-jetbrains-mono", monospace; }}
    .th-mode {{ font-size: 11px; font-family: "IC-jetbrains-mono", monospace; }}
    .th-surface {{ padding: 14px; }}
    .th-swatches {{ display: flex; gap: 6px; margin-top: 10px; }}
    .th-swatches span {{ width: 22px; height: 12px; border-radius: 3px; border: 1px solid rgba(0,0,0,0.08); }}
  </style>
</head>
<body>
  <header class="hero">
    <div>
      <div class="eyebrow">ICONCRAFT v3.0 · LAYER 1 THREE-TIER DESIGN TOKENS</div>
      <h1>Open Props 物理标尺 · Radix 12 阶色阶 · Open Color · 10 套校准主题</h1>
    </div>
    <div class="mono">31 Radix Scales × 2 Modes · 13 Open Color Hues · OKLCH Contrast Guard</div>
  </header>

  <h2>一、Tier 1 Open Props 物理标尺（Spacing / Radius / Concrete Shadows）</h2>
  <section class="row-3">
    <div class="panel">{''.join(space_bars)}</div>
    <div class="panel"><div class="rad-grid">{''.join(radius_boxes)}</div></div>
    <div class="panel"><div class="sh-grid">{''.join(shadow_boxes)}</div></div>
  </section>

  <h2>二、Tier 2 Radix 12 阶无障碍色阶（Light / Dark）与 Open Color 等明度分类色板</h2>
  <section class="panel">
    {''.join(radix_rows)}
    {oc_html}
  </section>

  <h2>三、Tier 3 10 套校准主题 + OKLCH 任意品牌色实时派生</h2>
  <section class="th-grid">{''.join(theme_cards)}</section>
</body>
</html>"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    kind, executable = detect_browser()
    if not executable:
        raise RuntimeError("Local Chromium browser required for Stage 1 proof boards")

    from playwright.sync_api import sync_playwright

    font_html, expected_families = build_font_showcase_html()
    token_html = build_token_color_showcase_html()

    font_html_path = OUT_DIR / "font_showcase.html"
    token_html_path = OUT_DIR / "token_color_showcase.html"
    font_html_path.write_text(font_html, encoding="utf8")
    token_html_path.write_text(token_html, encoding="utf8")

    font_png = OUT_DIR / "font_showcase.png"
    token_png = OUT_DIR / "token_color_showcase.png"

    blocked: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=executable,
            headless=True,
            args=["--disable-gpu", "--no-first-run", "--host-resolver-rules=MAP * ~NOTFOUND"],
        )
        for html_path, png_path, check_fonts in (
            (font_html_path, font_png, True),
            (token_html_path, token_png, False),
        ):
            page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2, offline=True, java_script_enabled=True)
            page.route(
                "**/*",
                lambda r: r.continue_() if r.request.url.startswith(("file://", "data:")) else (blocked.append(r.request.url), r.abort()),
            )
            page.goto(html_path.as_uri(), wait_until="load")
            loaded = page.evaluate(
                """async () => {
                    await document.fonts.ready;
                    const s = new Set();
                    for (const f of document.fonts) {
                        if (f.status === 'loaded') s.add(f.family.replace(/^['"]|['"]$/g, ''));
                    }
                    return {
                        loaded: Array.from(s),
                        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
                        height: document.documentElement.scrollHeight,
                    };
                }"""
            )
            if check_fonts:
                missing = [f for f in expected_families if f not in loaded["loaded"]]
                if missing:
                    raise RuntimeError(f"Fonts not loaded in Chromium: {missing}")
            if loaded["overflow"]:
                raise RuntimeError(f"Horizontal overflow in {html_path.name}")
            page.screenshot(path=str(png_path), full_page=True)
            page.close()
        browser.close()

    if blocked:
        raise RuntimeError(f"Blocked non-local requests: {blocked}")

    report = {
        "renderer": kind,
        "blocked_requests": blocked,
        "loaded_fonts_count": len(expected_families),
        "outputs": [str(font_png.relative_to(ROOT)), str(token_png.relative_to(ROOT))],
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
