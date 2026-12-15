"""Render Stage 4 Proof Boards & Exports (Chinese multi-weight ladder, 7 charts Light/Dark, 16:9 Deck, 3:4 Social Card) + run --strict --browser lint."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from iconcraft.charts import (
    bar_chart,
    donut_chart,
    funnel_chart,
    gauge_chart,
    heatmap_chart,
    line_chart,
    radar_chart,
)
from iconcraft.components import render_badge, render_display_title, render_metric_card
from iconcraft.export import export_artifact
from iconcraft.fonts import get_vault
from iconcraft.html_engine.browser import BrowserRenderer, detect_browser
from iconcraft.lint import lint_path
from iconcraft.registry import get_registry

OUT_DIR = ROOT / "build" / "stage4_proof"


def build_chinese_weights_html() -> str:
    reg = get_registry()
    vault = get_vault()
    bundle = reg.resolve_bundle(
        theme="apple-minimal",
        components=["ui/card", "ui/badge", "display/gradient-title"],
        include_ui_css=True,
        include_display=True,
    )
    extra_fonts_css = vault.render_font_face_css(["noto-sans-sc", "noto-serif-sc", "lxgw-wenkai", "jetbrains-mono"])

    def _rows(family: str, weights: list[int], tag: str) -> str:
        items = []
        for w in weights:
            items.append(
                '<div class="weight-row">'
                f'<span class="weight-pill">{tag} · {w}</span>'
                f'<span class="weight-sample" style="font-family:\'{family}\',sans-serif;font-weight:{w};">'
                '华夏山河万象 · 架构稳固行稳致远 · Design OS 2026</span>'
                "</div>"
            )
        return "\n".join(items)

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>IconCraft Stage 4 · Chinese Multi-Weight Typography Ladder</title>
  {bundle.render_head()}
  <style data-ic-weights="1">
{extra_fonts_css}
  </style>
  <style data-ic-author="1">
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 36px; background: var(--canvas-bg); color: var(--ink-primary); font-family: var(--font-body); }}
    .board {{ max-width: 1360px; margin: 0 auto; display: flex; flex-direction: column; gap: 24px; }}
    .hero {{ padding: 28px 32px; background: var(--surface-bg); border: 1px solid var(--border-hairline); border-radius: var(--radius-card); box-shadow: var(--shadow-card); display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; }}
    .badge-strip {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    .panel {{ padding: 24px 28px; background: var(--surface-bg); border: 1px solid var(--border-hairline); border-radius: var(--radius-card); box-shadow: var(--shadow-card); }}
    .panel-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; padding-bottom: 12px; border-bottom: 1px solid var(--border-hairline); }}
    .panel-title {{ margin: 0; font-size: 18px; font-weight: 700; color: var(--ink-primary); }}
    .panel-meta {{ font-size: 12px; font-family: var(--font-mono-num); color: var(--ink-muted); }}
    .weight-list {{ display: flex; flex-direction: column; gap: 12px; }}
    .weight-row {{ display: grid; grid-template-columns: 168px 1fr; align-items: baseline; gap: 16px; padding: 8px 12px; background: var(--surface-tinted); border-radius: 8px; }}
    .weight-pill {{ font-family: var(--font-mono-num); font-size: 12px; font-weight: 600; color: var(--brand-primary); }}
    .weight-sample {{ font-size: 22px; line-height: 1.35; color: var(--ink-primary); font-synthesis-weight: none; }}
  </style>
</head>
<body>
  <main class="board">
    <section class="hero">
      {render_display_title("多字重开源中文字体阶梯验证", variant="gradient", eyebrow="STAGE 4 · TRUE VARIABLE WEIGHTS (ZERO FAUX BOLD)", subtitle="Noto Sans SC 100-900 可变轴 · Noto Serif SC 200-900 可变轴 · 霞鹜文楷 Regular 400 + Bold 700", tag="h1")}
      <div class="badge-strip">
        {render_badge("17 Font Packs", variant="solid")}
        {render_badge("font-synthesis: none", variant="outline")}
        {render_badge("100% Offline WOFF2", variant="positive")}
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2 class="panel-title">思源黑体可变全字重 · Noto Sans SC Variable (IC-noto-sans-sc)</h2>
        <span class="panel-meta">woff2-variations · weight axis 100..900 · 101 slices</span>
      </div>
      <div class="weight-list">
        {_rows("IC-noto-sans-sc", [100, 300, 400, 500, 700, 900], "Sans wght")}
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2 class="panel-title">思源宋体可变全字重 · Noto Serif SC Variable (IC-noto-serif-sc)</h2>
        <span class="panel-meta">woff2-variations · weight axis 200..900 · 101 slices</span>
      </div>
      <div class="weight-list">
        {_rows("IC-noto-serif-sc", [200, 400, 600, 700, 900], "Serif wght")}
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2 class="panel-title">霞鹜文楷双字重 · LXGW WenKai Regular + Bold (IC-lxgw-wenkai)</h2>
        <span class="panel-meta">woff2 static dual-weight · 400 / 700 · 194 slices</span>
      </div>
      <div class="weight-list">
        {_rows("IC-lxgw-wenkai", [400, 700], "WenKai")}
      </div>
    </section>
  </main>
</body>
</html>
"""


def build_charts_board_html(theme_name: str) -> str:
    reg = get_registry()
    bundle = reg.resolve_bundle(
        theme=theme_name,
        components=["display/gradient-title", "display/metric-ticker", "ui/badge"],
        include_ui_css=True,
        include_display=True,
    )
    t = bundle.theme

    c_bar = bar_chart(
        ["Q1", "Q2", "Q3", "Q4"],
        [{"name": "实际营收", "values": [42, 68, 85, 112]}, {"name": "预算目标", "values": [38, 60, 78, 98]}],
        title="1. 分组柱状图 · 季度营收对比",
        subtitle="双序列对比 + Tabular Numerals",
        unit="M",
        theme=t,
        width=660,
        height=320,
    )
    c_line = line_chart(
        ["1月", "2月", "3月", "4月", "5月", "6月"],
        [{"name": "日活 DAU", "values": [28, 35, 44, 58, 72, 91]}, {"name": "月活 MAU", "values": [64, 71, 82, 94, 110, 128]}],
        title="2. 曲线趋势面积图 · 核心活跃增长",
        subtitle="Catmull-Rom 平滑曲线 + 面积渐变",
        theme=t,
        width=660,
        height=320,
    )
    c_donut = donut_chart(
        [("订阅 ARR", 48), ("企业交付", 29), ("生态插件", 15), ("技术支持", 8)],
        title="3. 环形占比图 · 营收结构拆解",
        subtitle="高精度圆弧切片 + 中心汇总 KPI",
        center_label="营收总额",
        unit="M",
        theme=t,
        width=520,
        height=320,
    )
    c_gauge = gauge_chart(
        92.4,
        title="4. KPI 径向仪表盘 · 系统可用率",
        subtitle="语义色阈值映射 (<70 险 / <85 警 / >=85 优)",
        label="核心集群 SLA",
        thresholds=(70, 85),
        theme=t,
        width=360,
        height=320,
    )
    c_radar = radar_chart(
        ["离线能力", "视觉美学", "中文排版", "并发扩展", "自动化质检"],
        [{"name": "v3.0 Stage 4", "values": [100, 93, 96, 91, 95]}, {"name": "v2.0 基线", "values": [68, 72, 60, 70, 58]}],
        title="5. 多维雷达图 · 底座能力演进",
        subtitle="多序列多边形包络与等级刻度",
        theme=t,
        width=440,
        height=320,
    )
    c_heatmap = heatmap_chart(
        ["周一", "周二", "周三", "周四", "周五"],
        ["华东区", "华北区", "华南区"],
        [[32, 54, 76, 88, 65], [45, 79, 94, 82, 71], [28, 49, 63, 74, 90]],
        title="6. 矩阵热力图 · 区域周度活跃密度",
        subtitle="WCAG AA 自动前景色适配",
        color_ramp="semantic",
        theme=t,
        width=660,
        height=320,
    )
    c_funnel = funnel_chart(
        [("首页曝光", 12000), ("详情点击", 5400), ("注册试用", 2160), ("正式签约", 756)],
        title="7. 转化漏斗图 · 商业化转化路径",
        subtitle="逐层转化率 + 全局占比自动测算",
        theme=t,
        width=660,
        height=320,
    )

    kpis = (
        '<div class="kpi-row">'
        + render_metric_card("离线图表原语", "7 Kinds", delta="100% Vector SVG", delta_variant="positive", points=[2, 4, 5, 6, 7], slot=f"ch1-{theme_name}")
        + render_metric_card("设计规范审计", "16 Rules", delta="IC001-IC104 Pass", delta_variant="positive", points=[8, 12, 14, 16], slot=f"ch2-{theme_name}")
        + render_metric_card("画布导出矩阵", "7 Presets", delta="PNG · PDF · PPTX · 公众号", delta_variant="secondary", points=[1, 3, 5, 7], slot=f"ch3-{theme_name}")
        + "</div>"
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>IconCraft Stage 4 · 7 Vector Charts ({theme_name})</title>
  {bundle.render_head()}
  <style data-ic-author="1">
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 32px; background: var(--canvas-bg); color: var(--ink-primary); font-family: var(--font-body); }}
    .board {{ max-width: 1380px; margin: 0 auto; display: flex; flex-direction: column; gap: 22px; }}
    .hero {{ padding: 26px 30px; background: var(--surface-bg); border: 1px solid var(--border-hairline); border-radius: var(--radius-card); box-shadow: var(--shadow-card); display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; }}
    .badges {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    .kpi-row {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }}
    .grid-3-asym {{ display: grid; grid-template-columns: 1.25fr 0.85fr 1.05fr; gap: 18px; }}
    .chart-card {{ width: 100%; }}
    .chart-card svg {{ width: 100%; height: auto; display: block; }}
  </style>
</head>
<body>
  <main class="board">
    <header class="hero">
      {render_display_title("IconCraft v3 离线矢量图表矩阵", variant="gradient", eyebrow=f"STAGE 4 · THEME: {theme_name}", subtitle="7 类原生 SVG 图表 · ThemeTokens 明暗双色盘联动 · validate_svg_v2 + lint_svg 零警告通过", tag="h1")}
      <div class="badges">
        {render_badge("7 Vector Charts", variant="solid")}
        {render_badge(theme_name, variant="outline")}
        {render_badge("Zero External Deps", variant="positive")}
      </div>
    </header>
    {kpis}
    <section class="grid-2">
      <figure class="chart-card" style="margin:0;">{c_bar}</figure>
      <figure class="chart-card" style="margin:0;">{c_line}</figure>
    </section>
    <section class="grid-3-asym">
      <figure class="chart-card" style="margin:0;">{c_donut}</figure>
      <figure class="chart-card" style="margin:0;">{c_gauge}</figure>
      <figure class="chart-card" style="margin:0;">{c_radar}</figure>
    </section>
    <section class="grid-2">
      <figure class="chart-card" style="margin:0;">{c_heatmap}</figure>
      <figure class="chart-card" style="margin:0;">{c_funnel}</figure>
    </section>
  </main>
</body>
</html>
"""


def main() -> None:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    kind, executable = detect_browser()
    if kind == "none" or not executable:
        raise RuntimeError("No local headless browser available for Stage 4 proof verification")

    # 1. Generate static HTML showcase boards
    weights_html_p = OUT_DIR / "chinese_weights_showcase.html"
    charts_light_p = OUT_DIR / "charts_light_showcase.html"
    charts_dark_p = OUT_DIR / "charts_dark_showcase.html"

    weights_html_p.write_text(build_chinese_weights_html(), encoding="utf8")
    charts_light_p.write_text(build_charts_board_html("apple-minimal"), encoding="utf8")
    charts_dark_p.write_text(build_charts_board_html("linear-dark"), encoding="utf8")

    # Render PNGs for the 3 boards via BrowserRenderer
    with BrowserRenderer() as br:
        for hp in (weights_html_p, charts_light_p, charts_dark_p):
            br.render(hp, png_path=hp.with_suffix(".png"), width=1440, scale=2)

    # 2. Export 2-slide 16:9 executive deck via unified export engine
    deck_spec = {
        "title": "IconCraft Stage 4 · 全链路离线设计与导出引擎",
        "preset": "slide-16x9",
        "theme": "consulting-pro",
        "eyebrow": "ARCHITECTURE BRIEFING",
        "footer": "IconCraft v3.0 · Consulting Pro 16:9",
        "slides": [
            {
                "title": "第一部分 · 多字重中文引擎与 KPI 总览",
                "subtitle": "思源黑体/宋体全字重可变轴 + 7 类原生矢量图表 + 16 条浏览器视觉质检",
                "notes": "第 1 页备注：全部样式与字体完全离线锁死。",
                "blocks": [
                    {
                        "type": "grid",
                        "columns": 3,
                        "items": [
                            {"type": "metric_card", "label": "离线字体家族", "value": "17 Packs", "delta": "含 100-900 可变轴", "points": [9, 12, 15, 17]},
                            {"type": "metric_card", "label": "离线矢量图表", "value": "7 Kinds", "delta": "SVG Strict Verified", "points": [1, 3, 5, 7]},
                            {"type": "metric_card", "label": "质检规则体系", "value": "16 Rules", "delta": "IC001-IC104 Pass", "points": [8, 12, 14, 16]},
                        ],
                    },
                    {
                        "type": "row",
                        "template": "1.25fr 0.75fr",
                        "items": [
                            {"type": "chart", "chart": "bar", "title": "季度交付增长曲线", "categories": ["Q1", "Q2", "Q3", "Q4"], "values": [38, 61, 84, 116], "unit": "M", "width": 860, "height": 420},
                            {"type": "chart", "chart": "donut", "title": "媒体交付占比", "segments": [("PPT/PDF", 42), ("PNG 长图", 31), ("便携网页", 18), ("公众号", 9)], "width": 520, "height": 420},
                        ],
                    },
                ],
            },
            {
                "title": "第二部分 · 渠道转化效率与能力评估矩阵",
                "subtitle": "单页规格自动编排并同步生成 PNG、PDF、16:9 OOXML PPTX、便携单文件与公众号 HTML",
                "notes": "第 2 页备注：跨媒介零网依赖交付。",
                "blocks": [
                    {
                        "type": "grid",
                        "columns": 2,
                        "items": [
                            {"type": "chart", "chart": "funnel", "title": "AI 生成闭环转化", "stages": [("资产检索", 10000), ("规范排版", 8200), ("视觉质检", 7400), ("多端导出", 6950)], "width": 780, "height": 480},
                            {"type": "chart", "chart": "radar", "title": "系统成熟度雷达", "axes": ["离线确定性", "中文字体表现", "矢量图表质量", "导出兼容性", "视觉质检力"], "series": [{"name": "Stage 4", "values": [100, 96, 94, 95, 97]}], "width": 780, "height": 480},
                        ],
                    },
                ],
            },
        ],
    }
    deck_report = export_artifact(
        deck_spec,
        OUT_DIR / "deck_demo",
        formats=("html", "portable-html", "wechat-html", "png", "pdf", "pptx"),
    )

    # 3. Export 3:4 Social Poster Card (1080x1440)
    social_spec = {
        "title": "设计工程化四大关键升级",
        "eyebrow": "ICONCRAFT STAGE 4",
        "subtitle": "从底座字体、离线图表、多端导出到真实无头浏览器质检的完整闭环",
        "badge": "3:4 Social Card",
        "footer": "100% Offline Design OS",
        "preset": "social-3x4",
        "theme": "xiaohongshu-pop",
        "blocks": [
            {
                "type": "display_title",
                "text": "拒绝空洞外壳，实打实工程交付",
                "variant": "gradient",
                "eyebrow": "FOUR ARCHITECTURAL PILLARS",
            },
            {
                "type": "grid",
                "columns": 2,
                "items": [
                    {"type": "bento_card", "title": "可变多字重中文字体", "metric": "17 Packs", "badge": "100-900", "body": "思源黑/宋可变轴 + 文楷加粗，彻底消灭伪粗体"},
                    {"type": "bento_card", "title": "7 类纯矢量离线图表", "metric": "7 Charts", "badge": "SVG v2", "body": "自动绑定 ThemeTokens 与亮暗高对比前景色"},
                ],
            },
            {
                "type": "chart",
                "chart": "line",
                "title": "研发架构质量跃迁指数",
                "labels": ["Stage 1", "Stage 2", "Stage 3", "Stage 4"],
                "series": [{"name": "工程完备度", "values": [42, 64, 83, 98]}],
                "width": 940,
                "height": 340,
            },
            {
                "type": "steps",
                "steps": [
                    {"title": "资产发现与树摇打包", "badge": "DesignRegistry", "body": "21,393 图标 + 17 字体 + 18 组件精确按需注入"},
                    {"title": "多端确定性导出与视觉质检", "badge": "IC001-IC104", "body": "无头 Chromium 自动拦截对比度、裁切与兄弟重叠"},
                ],
            },
            {
                "type": "callout",
                "eyebrow": "OFFLINE GUARANTEE",
                "title": "零外部依赖 · 即装即用",
                "body": "所有字体切片、矢量图表、组件样式与导出管线均已通过 SHA-256 校验并封装在本地仓库，Codex / DeepSeek / Qwen / Gemini 可随时调用。",
                "footer": "Verified by IconCraft IC001-IC104 Strict Gate",
            },
        ],
    }
    social_report = export_artifact(
        social_spec,
        OUT_DIR / "social_3x4_demo",
        formats=("html", "portable-html", "png"),
    )

    # 4. Strictly lint ALL showcase & slide HTML artifacts with --strict --browser
    lint_targets = [
        weights_html_p,
        charts_light_p,
        charts_dark_p,
        OUT_DIR / "deck_demo" / "slides" / "slide-01.html",
        OUT_DIR / "deck_demo" / "slides" / "slide-02.html",
        OUT_DIR / "social_3x4_demo" / "index.html",
    ]
    lint_summary = []
    for hp in lint_targets:
        rep = lint_path(hp, strict=True, browser=True)
        if not rep.ok:
            raise RuntimeError(f"Strict browser lint failed on {hp}:\n" + rep.format_text())
        lint_summary.append({
            "file": str(hp.relative_to(ROOT)),
            "ok": rep.ok,
            "errors": rep.error_count,
            "warnings": rep.warning_count,
            "pages": rep.browser_audit.get("pages", []) if rep.browser_audit else [],
        })

    print(
        json.dumps(
            {
                "lint_all_ok": True,
                "lint_targets": lint_summary,
                "deck_report": deck_report,
                "social_report": social_report,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
