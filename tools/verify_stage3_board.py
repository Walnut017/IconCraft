"""Render Stage 3 Light & Dark Component Showcase Boards strictly offline + run --strict lint."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from iconcraft.components import (
    render_alert,
    render_badge,
    render_bento_card,
    render_browser_frame,
    render_callout,
    render_card,
    render_comparison_matrix,
    render_display_title,
    render_gov_redhead,
    render_magic_card,
    render_metric_card,
    render_prose,
    render_steps,
    render_table,
    render_terminal_window,
    render_timeline,
)
from iconcraft.html_engine.browser import detect_browser
from iconcraft.lint import lint_path
from iconcraft.primitives import load_shape
from iconcraft.registry import get_registry

OUT_DIR = ROOT / "build" / "stage3_proof"


def build_board_html(theme_name: str, font_mode: str | None = None) -> str:
    reg = get_registry()
    bundle = reg.resolve_bundle(
        theme=theme_name,
        font_mode=font_mode,
        icons=[
            "lucide/shield-check",
            "lucide/sparkles",
            "lucide/layers",
            "lucide/alert-triangle",
            "lucide/info",
            "lucide/zap",
        ],
        shapes=["bg/waves-hero", "divider/cloud-knot", "seal/zhuwen"],
        include_ui_css=True,
        include_prose=True,
        include_display=True,
        include_primitives_css=True,
    )

    seal = load_shape("seal/zhuwen", primary=bundle.theme.semantic_danger, secondary=bundle.theme.surface_bg)
    wave_bg = load_shape("bg/waves-hero", primary=bundle.theme.brand_primary, secondary=bundle.theme.brand_secondary, opacity=0.22)
    divider = load_shape("divider/cloud-knot", primary=bundle.theme.brand_primary, secondary=bundle.theme.brand_secondary)

    ic_shield = bundle.icons["lucide/shield-check"]["svg"]
    ic_spark = bundle.icons["lucide/sparkles"]["svg"]
    ic_layers = bundle.icons["lucide/layers"]["svg"]
    ic_warn = bundle.icons["lucide/alert-triangle"]["svg"]
    ic_info = bundle.icons["lucide/info"]["svg"]
    ic_zap = bundle.icons["lucide/zap"]["svg"]

    is_dark = theme_name == "linear-dark"
    mode_tag = "DARK THEME · linear-dark" if is_dark else "LIGHT THEME · apple-minimal + weibei"

    hero_badges = " ".join([
        render_badge("Stage 3 · Component Vault", variant="shiny", icon_html=f'<span class="ic-inline-svg">{ic_spark}</span>'),
        render_badge("18 Templates", variant="solid"),
        render_badge("12 Lint Rules Passing", variant="positive"),
        render_badge(mode_tag, variant="glass"),
    ])

    display_col = (
        f'<div class="showcase-stack">'
        + render_display_title("跨模型商业级设计组件仓", variant="gradient", eyebrow="MAGICUI / REACT-BITS STATIC PORT", subtitle="全量 CSS 变量自适应明暗主题与 9 套排版模式", tag="h1")
        + f'<div class="badge-row">{hero_badges}</div>'
        + render_display_title("魏碑国风印章落款", variant="stamp", eyebrow="CHINESE CULTURAL TYPOGRAPHY", subtitle="榜书标题搭配朱文印章，原生支持公文与海报混排", seal_svg=seal, seal_text="甲辰\n印造", tag="h2")
        + '</div>'
    )

    metrics_row = (
        '<div class="grid-3">'
        + render_metric_card("设计系统锁定文件", "32 Files", delta="+100% SHA-256", points=[14, 20, 28, 32], slot=f"m1-{theme_name}", caption="Tokens · Fonts · Shapes · Components")
        + render_metric_card("图标与字体离线规模", "21,393", delta="15 Fonts / 9 Modes", delta_variant="secondary", points=[512, 2400, 8600, 14500, 21393], slot=f"m2-{theme_name}", caption="10 packs + full WOFF2 unicode-range")
        + render_metric_card("静态规则审计违规", "0 Issues", delta="IC001-IC012 Strict", delta_variant="positive", points=[12, 7, 3, 1, 0], slot=f"m3-{theme_name}", caption="WCAG AA · Zero CDN · Safe SVG")
        + "</div>"
    )

    containers_row = (
        '<div class="grid-2">'
        '<div class="showcase-stack">'
        + render_card(
            "商业级标准容器 (ui/card · elevated)",
            "留白、边框透明度与层级阴影已调优至一致基准，零手写硬编码色值。",
            eyebrow="SHADCN/UI BASE",
            description="支持 header、description、content 与 footer 全插槽",
            footer="layer: ui-base · var(--surface-elevated)",
            icon_html=f'<span class="ic-card-ico">{ic_layers}</span>',
            variant="elevated",
        )
        + render_magic_card(
            "流光渐变微边框卡片 (display/magic-card)",
            "通过双层 padding-box 与 border-box 渐变合成，无需 JS 动效即可呈现高级微光描边。",
            eyebrow="MAGIC BORDER",
            footer="layer: ui-base + display",
            icon_html=f'<span class="ic-card-ico">{ic_zap}</span>',
        )
        + render_bento_card(
            "便当盒聚光灯磁贴 (display/bento-spotlight)",
            "利用主题径向微光与表面高光内描边构建模块亮点卡片。",
            metric="18x",
            badge="BENTO GRID",
            icon_html=f'<span class="ic-card-ico">{ic_shield}</span>',
        )
        + '</div>'
        '<div class="showcase-stack">'
        + render_alert("离线完整性验证通过", "全部组件 CSS 与形状均通过 SHA-256 校验。", variant="positive", icon_html=ic_shield)
        + render_alert("字体配置提示", "公文模式自动切换朱雀仿宋与细黑正文。", variant="info", icon_html=ic_info)
        + render_alert("对比度预警守护", "IC005 规则阻断低于 WCAG AA (4.5:1) 的脏配色组合。", variant="warning", icon_html=ic_warn)
        + render_callout(
            "Agent-First Linter 架构准则",
            "任何模型生成页面后执行 `python3 -m iconcraft lint out.html --strict` 即可自动定位外链、脏色阶或错误 SVG。",
            eyebrow="IC001-IC012",
            footer="iconcraft/lint/linter.py",
            variant="accent",
        )
        + render_steps([
            {"title": "检索资产 ID (catalog search)", "body": "双语模糊检索图标、形状、组件与字体模式。", "badge": "STEP 1"},
            {"title": "树摇构建头部 (bundle --format head-html)", "body": "仅注入当前主题字体与所选组件最小 CSS 层。", "badge": "STEP 2"},
            {"title": "严格规则自检 (lint --strict --browser)", "body": "校验静态规则与无头 Chromium 零外网溢出。", "badge": "STEP 3"},
        ])
        + "</div>"
        + "</div>"
    )

    typography_and_code = (
        '<div class="grid-2">'
        '<div class="showcase-stack">'
        + render_prose(
            "<h2>长文排版与公文扩展 (ic-prose)</h2>"
            "<p>基于 <strong>Typography Scale</strong> 与中英文基线微调：包含标题下划规则、行内代码 <code>var(--brand-primary)</code>、"
            "引用块左侧色条以及对齐表头。</p>"
            "<blockquote>底层设计资产统一通过 <strong>DesignRegistry</strong> 调度，杜绝不同大模型输出风格失控。</blockquote>"
            "<ul><li>标准文章：适合报告、技术白皮书与专题长文</li>"
            "<li>国标公文：启用 <code>.ic-prose-gov</code> 即自动首行缩进 <code>2em</code></li></ul>"
        )
        + render_table(
            ["层级与组件", "核心资产", "校验状态"],
            [
                ["L1 设计令牌", "Open Props + Radix + Open Color", "32 Files Locked"],
                ["L2 字体家族", "15 Packs · 9 Typography Modes", "100% Loaded"],
                ["L3 容器与组件", "ui-base · prose · display", "18 Registered"],
                ["L4 Linter", "IC001 – IC012 + Chromium", "Strict Pass"],
            ],
            numeric_cols=[2],
            caption="IconCraft v3.0 底层架构资源矩阵",
        )
        + "</div>"
        '<div class="showcase-stack">'
        + render_gov_redhead(
            "数字设计资源标准化委员会文件",
            "数设办〔2026〕03 号",
            main_title="关于全面启用离线设计组件与自动质检规范的通知",
            date="2026年12月14日",
            body_html="<p>各业务研发与智能体协同单元：为彻底消除外网依赖与排版漂移，即日起全面采用自包含组件母版及严格静态校验闭环。</p>",
            seal_svg=seal,
            seal_text="标准\n印信",
        )
        + render_terminal_window(
            "$ python3 -m iconcraft bundle --theme linear-dark --components display/magic-card --format head-html\n"
            "$ python3 -m iconcraft lint build/stage3_proof --strict --browser\n"
            "PASS (2 file(s) checked, 0 errors, 0 warnings)",
            title="iconcraft-cli · zsh",
        )
        + render_browser_frame(
            render_comparison_matrix(
                ["传统手写 HTML/SVG", "IconCraft v3.0"],
                [
                    ["外网 CDN 依赖", "依赖外链字体/图床", "100% 本地自包含"],
                    ["排版风格控制", "仅黑体兜底", "9 套中英书法/公文模式"],
                    ["质量闭环校验", "人工抽检", "12 条 Lint + Chromium"],
                ],
                featured_col=1,
            ),
            url="iconcraft://local/stage3-comparison-preview",
        )
        + "</div>"
        + "</div>"
    )

    timeline_block = (
        '<div class="panel-wrap">'
        + f'<div class="divider-slot">{divider}</div>'
        + render_timeline([
            {"date": "Stage 1", "title": "多风格字体仓与三层 Tokens 落地", "body": "15 套完整中英 WOFF2 字体包 + Radix 12 阶色标 + Open Props 物理比例尺。", "tag": "DONE"},
            {"date": "Stage 2", "title": "矢量几何原语与 DesignRegistry 调度中心", "body": "18 套主题自适应 SVG 装饰图形、6 种箭头引擎、ic-xarrows 与 rough.js 全局桥接。", "tag": "DONE"},
            {"date": "Stage 3", "title": "商业级组件母版与 Agent-First Linter", "body": "18 个 UI/Prose/Display 组件、12 条设计规范校验规则、全模型通用 SKILL.md。", "tag": "VERIFIED"},
        ])
        + "</div>"
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>IconCraft v3.0 Stage 3 · {theme_name}</title>
  {bundle.render_head()}
  <style data-ic-author="stage3-showcase">
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background: var(--canvas-bg);
      color: var(--ink-primary);
      font-family: var(--font-body);
    }}
    .board {{
      position: relative;
      max-width: 1400px;
      margin: 0 auto;
      padding: var(--space-8, 36px) var(--space-8, 40px) var(--space-9, 48px);
      display: flex;
      flex-direction: column;
      gap: var(--space-6, 24px);
    }}
    .hero-shell {{
      position: relative;
      padding: var(--space-7, 28px) var(--space-8, 32px);
      border-radius: var(--radius-card, 20px);
      background: var(--surface-elevated);
      border: var(--border-size-1, 1px) solid var(--border-hairline);
      box-shadow: inset 0 1px 0 var(--border-highlight-top), var(--shadow-card);
      overflow: hidden;
    }}
    .hero-wave-bg {{
      position: absolute;
      inset: auto 0 0 0;
      height: 110px;
      pointer-events: none;
      opacity: 0.7;
    }}
    .hero-wave-bg svg {{ width: 100%; height: 100%; display: block; }}
    .showcase-stack {{
      position: relative;
      display: flex;
      flex-direction: column;
      gap: var(--space-4, 16px);
      min-width: 0;
      z-index: 1;
    }}
    .badge-row {{
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-2, 8px);
      align-items: center;
    }}
    .ic-inline-svg svg {{ width: 14px; height: 14px; display: block; color: var(--brand-primary); }}
    .ic-card-ico {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 36px;
      height: 36px;
      border-radius: 10px;
      background: var(--surface-tinted);
      color: var(--brand-primary);
      flex: none;
    }}
    .ic-card-ico svg {{ width: 20px; height: 20px; display: block; }}
    .grid-3 {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: var(--space-5, 20px);
    }}
    .grid-2 {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: var(--space-6, 24px);
      align-items: start;
    }}
    .panel-wrap {{
      display: flex;
      flex-direction: column;
      gap: var(--space-4, 16px);
    }}
    .divider-slot svg {{ width: 100%; height: 28px; display: block; }}
  </style>
</head>
<body>
  <main class="board">
    <section class="hero-shell">
      <div class="hero-wave-bg">{wave_bg}</div>
      {display_col}
    </section>
    {metrics_row}
    {containers_row}
    {typography_and_code}
    {timeline_block}
  </main>
</body>
</html>"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    kind, executable = detect_browser()
    if kind == "none" or not executable:
        raise RuntimeError("No local headless browser available")

    from playwright.sync_api import sync_playwright

    targets = [
        ("apple-minimal", "weibei-culture", OUT_DIR / "components_light_showcase"),
        ("linear-dark", "modern-tech", OUT_DIR / "components_dark_showcase"),
    ]

    html_files: list[Path] = []
    for theme_name, fmode, stem in targets:
        html_str = build_board_html(theme_name, font_mode=fmode)
        hp = stem.with_suffix(".html")
        hp.write_text(html_str, encoding="utf8")
        html_files.append(hp)

    # Strict static + browser lint check before screenshot capture
    lint_report = lint_path(OUT_DIR, strict=True, browser=True)
    if not lint_report.ok:
        raise RuntimeError("Strict Stage 3 showcase lint failed:\n" + lint_report.format_text())

    outputs = []
    blocked: list[str] = []
    errors: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=executable,
            headless=True,
            args=["--disable-gpu", "--no-first-run", "--host-resolver-rules=MAP * ~NOTFOUND"],
        )
        for hp in html_files:
            pp = hp.with_suffix(".png")
            page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=2, offline=True, java_script_enabled=True)
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.route(
                "**/*",
                lambda r: r.continue_() if r.request.url.startswith(("file://", "data:")) else (blocked.append(r.request.url), r.abort()),
            )
            page.goto(hp.as_uri(), wait_until="load")
            page.evaluate("() => document.fonts.ready")
            page.screenshot(path=str(pp), full_page=True)
            page.close()
            outputs.append(str(pp.relative_to(ROOT)))
        browser.close()

    if blocked or errors:
        raise RuntimeError(f"Browser issues: blocked={blocked}, errors={errors}")

    print(
        json.dumps(
            {
                "lint_ok": lint_report.ok,
                "lint_errors": lint_report.error_count,
                "lint_warnings": lint_report.warning_count,
                "browser_audit_pages": len((lint_report.browser_audit or {}).get("pages", [])),
                "outputs": outputs,
                "blocked_requests": blocked,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
