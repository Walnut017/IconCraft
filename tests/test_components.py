"""Stage 3 tests: commercial component vault CSS layers, registry, and Python HTML builders."""
from __future__ import annotations

import unittest

from iconcraft.components import (
    CSS_LAYERS,
    layers_for_components,
    load_component_css,
    load_component_registry,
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
from iconcraft.lint import lint_html
from iconcraft.registry import get_registry


class ComponentVaultTests(unittest.TestCase):
    def test_css_layers_sha256_verify_and_zero_external_urls(self):
        self.assertEqual(CSS_LAYERS, ("ui-base", "prose", "display"))
        for layer in CSS_LAYERS:
            css_text = load_component_css([layer], verify=True)
            self.assertGreater(len(css_text), 500)
            self.assertNotIn("http://", css_text)
            self.assertNotIn("https://", css_text)

        combined = load_component_css(["display", "ui-base", "ui-base"], verify=True)
        # Deduplicates and keeps deterministic ui-base -> display order
        self.assertLess(combined.index(".ic-card"), combined.index(".ic-magic-card"))

        with self.assertRaises(ValueError):
            load_component_css(["unknown-layer"])

    def test_registry_18_components_and_tree_shaking_layers(self):
        reg = load_component_registry()
        self.assertEqual(reg["count"], 18)
        self.assertEqual(len(reg["components"]), 18)
        for cid, meta in reg["components"].items():
            self.assertEqual(meta["id"], cid)
            self.assertTrue(meta["css_layers"])
            self.assertTrue(meta["html_template"])

        self.assertEqual(layers_for_components(["ui/card"]), ["ui-base"])
        self.assertEqual(layers_for_components(["prose/article"]), ["ui-base", "prose"])
        self.assertEqual(layers_for_components(["ui/card", "display/magic-card"]), ["ui-base", "display"])

    def test_python_builders_escape_xss_and_pass_strict_lint(self):
        reg = get_registry()
        bundle = reg.resolve_bundle(
            theme="apple-minimal",
            components=["ui/card", "prose/article", "display/magic-card", "display/metric-ticker"],
        )

        xss = '<script>alert("xss")</script>'
        parts = [
            render_display_title("展示标题", variant="gradient", eyebrow="STAGE 3", subtitle="Offline Typography"),
            render_display_title("魏碑印章", variant="stamp", seal_text="甲辰\n印造"),
            render_card(xss, "Body content", description="Desc", footer="Foot", variant="elevated"),
            render_alert("系统正常", "所有组件均已锁定", variant="positive"),
            render_badge("Verified", variant="shiny"),
            render_callout("关键规范", "仅引用 Design Tokens。", footer="IC004"),
            render_table(["指标", "数值"], [["测试", "100%"]], numeric_cols=[1], caption="汇总"),
            render_steps([{"title": "第一步", "body": "构建树摇包", "badge": "OK"}]),
            render_prose("<h2>长文排版</h2><p>包含 <code>tabular-nums</code> 与段落节奏。</p>"),
            render_magic_card("流光边框", "双层渐变 border-box。", eyebrow="MAGIC"),
            render_bento_card("便当盒卡片", "径向聚光质感", metric="18", badge="COMPONENTS"),
            render_metric_card("对比度覆盖", "100%", delta="+12.5%", points=[70, 82, 91, 100], caption="WCAG AA"),
            render_terminal_window("python3 -m iconcraft lint out.html --strict", title="shell"),
            render_browser_frame("<p>本地安全视图</p>", url="iconcraft://local/demo"),
            render_comparison_matrix(["旧架构", "v3.0"], [["外网依赖", "是", "否"], ["静态校验", "无", "12 条"]], featured_col=1),
            render_timeline([{"date": "Stage 3", "title": "组件落盘", "body": "全量验证", "tag": "DONE"}]),
            render_gov_redhead("数字化办公厅", "数字办〔2026〕3号", main_title="关于加强离线设计资产管理的通知", seal_text="印章"),
        ]
        doc = (
            f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            f'<title>Components Lint Check</title>{bundle.render_head()}</head>'
            f'<body>{"".join(parts)}</body></html>'
        )
        self.assertIn("&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;", doc)
        self.assertNotIn('<script>alert("xss")</script>', doc)

        report = lint_html(doc, strict=True)
        self.assertTrue(report.ok, msg=report.format_text())
        self.assertEqual(report.error_count, 0)
        self.assertEqual(report.warning_count, 0)


if __name__ == "__main__":
    unittest.main()
