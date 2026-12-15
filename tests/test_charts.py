"""Stage 4 tests: 7 offline ThemeTokens-aware vector chart primitives."""
from __future__ import annotations

import unittest

from iconcraft.catalog import validate_svg_v2
from iconcraft.charts import (
    CHART_KINDS,
    CHART_METADATA,
    bar_chart,
    donut_chart,
    funnel_chart,
    gauge_chart,
    heatmap_chart,
    line_chart,
    radar_chart,
    render_chart,
)
from iconcraft.lint import lint_svg


class OfflineChartsTests(unittest.TestCase):
    def test_all_7_chart_kinds_light_and_dark_themes(self):
        self.assertEqual(len(CHART_KINDS), 7)
        self.assertEqual(set(CHART_METADATA.keys()), set(CHART_KINDS))

        for theme_name in ("apple-minimal", "linear-dark", "weibei-ink", "gov-redhead"):
            cases = {
                "bar": bar_chart(["Q1", "Q2", "Q3", "Q4"], [42, 68, 85, 96], title="营收季度分布", theme=theme_name, unit="M"),
                "bar_grouped_h": bar_chart(
                    ["研发", "销售", "运营"],
                    [{"name": "2025", "values": [40, 55, 32]}, {"name": "2026", "values": [72, 64, 48]}],
                    horizontal=True,
                    title="部门对比",
                    theme=theme_name,
                ),
                "line": line_chart(
                    ["1月", "2月", "3月", "4月", "5月"],
                    [{"name": "DAU", "values": [12, 24, 38, 52, 78]}, {"name": "MAU", "values": [44, 52, 63, 74, 96]}],
                    title="用户趋势",
                    theme=theme_name,
                ),
                "donut": donut_chart([("核心产品", 48), ("生态工具", 32), ("云服务", 20)], title="收入结构", theme=theme_name),
                "gauge": gauge_chart(88.5, label="SLA 达成", thresholds=(70, 85), title="可用率", theme=theme_name),
                "radar": radar_chart(
                    ["性能", "稳定性", "拓展性", "安全", "成本"],
                    [{"name": "v3.0", "values": [92, 95, 88, 90, 84]}, {"name": "v2.0", "values": [70, 76, 65, 75, 72]}],
                    title="架构评分",
                    theme=theme_name,
                ),
                "heatmap": heatmap_chart(
                    ["周一", "周二", "周三", "周四"],
                    ["早班", "午班", "晚班"],
                    [[12, 35, 68, 45], [28, 74, 91, 62], [18, 40, 55, 83]],
                    color_ramp="semantic",
                    title="时段热力",
                    theme=theme_name,
                ),
                "funnel": funnel_chart([("曝光", 10000), ("点击", 4200), ("试用", 1680), ("成交", 520)], title="转化漏斗", theme=theme_name),
            }
            for name, svg in cases.items():
                validate_svg_v2(svg, allow_defs=True, allow_text=True)
                rep = lint_svg(svg, strict=True)
                self.assertTrue(rep.ok, msg=f"{theme_name}/{name} failed lint: {rep.format_text()}")
                self.assertNotIn("var(--", svg)
                self.assertNotIn("https://", svg)
                # Ensure no external http:// except standard SVG namespace
                without_ns = svg.replace("http://www.w3.org/2000/svg", "")
                self.assertNotIn("http://", without_ns)

    def test_determinism_and_edge_cases(self):
        s1 = bar_chart(["A", "B", "C"], [10, 20, 30], title="Deterministic", highlight_index=2)
        s2 = bar_chart(["A", "B", "C"], [10, 20, 30], title="Deterministic", highlight_index=2)
        self.assertEqual(s1, s2)

        # Edge cases: zeros, single slice donut, empty fallbacks, polyline (smooth=False, area=False)
        for edge_svg in (
            bar_chart([], []),
            bar_chart(["Neg", "Zero", "Pos"], [-15, 0, 25], horizontal=False),
            line_chart(["OnlyOne"], [42], area=False, smooth=False),
            donut_chart([("Only", 100)], title="Single"),
            donut_chart([("ZeroA", 0), ("ZeroB", 0)], title="AllZero"),
            heatmap_chart(["X1", "X2"], ["Y1"], [[5, 5]]),
            radar_chart(["A", "B"], [40, 80]),
            funnel_chart([]),
        ):
            validate_svg_v2(edge_svg, allow_defs=True, allow_text=True)
            self.assertTrue(lint_svg(edge_svg, strict=True).ok)

    def test_render_chart_dispatcher_all_kinds(self):
        specs = {
            "bar": {"categories": ["X", "Y"], "values": [12, 34]},
            "line": {"labels": ["D1", "D2", "D3"], "values": [10, 22, 19]},
            "donut": {"segments": [("A", 60), ("B", 40)]},
            "gauge": {"value": 76.4, "label": "Target"},
            "radar": {"axes": ["Speed", "Scale", "Safety"], "values": [80, 90, 95]},
            "heatmap": {"x_labels": ["C1", "C2"], "y_labels": ["R1", "R2"], "matrix": [[1, 2], [3, 4]]},
            "funnel": {"stages": [("Visit", 500), ("Sign", 120)]},
        }
        for kind in CHART_KINDS:
            svg = render_chart(kind, specs[kind], theme="consulting-pro")
            self.assertIn(f'data-ic-primitive="chart/{kind}"', svg)
            validate_svg_v2(svg, allow_defs=True, allow_text=True)

        with self.assertRaises(ValueError):
            render_chart("unknown-chart", {})


if __name__ == "__main__":
    unittest.main()
