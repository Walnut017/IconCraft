"""Phase 2 verification: open HTML/CSS engine, full-field craft CLI, process-flow, and offline browser bridge."""
from importlib.util import find_spec
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from iconcraft.html_engine.browser import detect_browser, render
from iconcraft.html_engine.components import CSS as COMPONENT_CSS, STYLES, textbox
from iconcraft.html_engine.craft import render_spec_with_meta
from iconcraft.html_engine.css_tokens import document
from iconcraft.html_engine.layouts import CSS as LAYOUT_CSS, LAYOUTS, compose, render_layout
from iconcraft.schema import normalize_spec
from iconcraft.tokens.system import get_theme

ROOT = Path(__file__).resolve().parents[1]


class HTMLComponents(unittest.TestCase):
    def test_all_textbox_styles_escape_and_auto_height(self):
        for name in STYLES:
            output = textbox(name, "<unsafe>", "长文案测试" * 60 + " SuperLongUnbrokenToken_" + "x" * 64, icon_svg="<svg></svg>")
            self.assertIn("&lt;unsafe&gt;", output)
            self.assertIn("长文案测试" * 60, output)
            self.assertIn(name, output)
        self.assertIn("backdrop-filter: blur(20px)", COMPONENT_CSS)
        textbox_rule = COMPONENT_CSS.split(".textbox {", 1)[1].split("}", 1)[0]
        self.assertNotIn("height:", textbox_rule)
        self.assertNotIn("overflow: hidden", textbox_rule)

    def test_open_layouts_and_multirow_process_flow(self):
        for name in LAYOUTS:
            result = compose(name, ["<h3>Alpha</h3>", "<p>Beta</p>"])
            self.assertIn("Alpha", result)
            self.assertIn("Beta", result)
        with self.assertRaises(ValueError):
            compose("split-compare", ["only-one"])

        # 5-step process-flow splits into 2 rows (3 + 2) with 3 intra-row arrows and 1 row-turn divider.
        five_steps = [dict(label=f"步骤 {i}", description=f"阶段 {i} 的详细执行说明") for i in range(1, 6)]
        flow_html = render_layout("process-flow", five_steps, theme="apple-minimal", slot="pf5")
        self.assertEqual(flow_html.count('class="flow-row"'), 2)
        self.assertEqual(flow_html.count('class="flow-arrow"'), 3)
        self.assertEqual(flow_html.count('class="flow-row-turn"'), 1)

    def test_full_field_craft_spec_honors_all_inputs(self):
        spec = normalize_spec(
            {
                "schema_version": 2,
                "scene": "ppt",
                "style": "linear-dark",
                "palette": "#0EA5E9",
                "surface_mode": "transparent",
                "layout": "hero-split",
                "icon_style": "glass-pill",
                "header": "rules",
                "ambient_glow": True,
                "dot_grid": True,
                "card_elevation": False,
                "title": "全字段 HTML 引擎验证",
                "subtitle": "验证自定义品牌色、图标风格、语义隐喻与视觉开关全部生效",
                "items": [
                    {"label": "普通卡片", "description": "验证 emphasis 排序", "metaphor_hint": "安全防护"},
                    {
                        "label": "核心焦点卡",
                        "description": "应自动提升为主卡并匹配火箭语义",
                        "emphasis": True,
                        "metric": "99.9%",
                        "trend": "+12%",
                        "metaphor_hint": "发射加速",
                    },
                ],
            }
        )
        html, meta = render_spec_with_meta(spec)
        self.assertEqual(meta["brand"], "#0EA5E9")
        self.assertEqual(meta["layout"], "hero-split")
        self.assertIn("#0EA5E9", html)
        self.assertIn("dot-grid", html)
        self.assertIn("no-elevation", html)
        self.assertIn("header-rules", html)
        self.assertIn("background: transparent", html)
        # Emphasized item becomes the hero card before non-emphasized item.
        self.assertLess(html.index("核心焦点卡"), html.index("普通卡片"))
        # Semantic icon lookup resolved icons automatically even without explicit item["icon"].
        self.assertIn("<svg", html)
        self.assertTrue(meta["packs"])

    def test_browser_override_and_eight_distinct_templates(self):
        with patch.dict(os.environ, {"ICONCRAFT_BROWSER": str(ROOT / "not-a-browser")}):
            self.assertEqual(detect_browser()[0], "none")
        result = subprocess.check_output(
            [sys.executable, "-m", "iconcraft", "templates", "list"],
            cwd=ROOT,
            text=True,
            encoding="utf8",
        )
        self.assertEqual(result.count(".html"), 8)
        titles = set()
        for stem in (
            "01_apple_ppt_slide",
            "02_linear_dark_bento",
            "03_consulting_executive",
            "04_editorial_magazine_card",
            "05_xiaohongshu_pop_poster",
            "06_glass_photo_overlay_poster",
            "07_wechat_article_suite",
            "08_saas_landing_section",
        ):
            text = subprocess.check_output(
                [sys.executable, "-m", "iconcraft", "templates", "show", stem],
                cwd=ROOT,
                text=True,
                encoding="utf8",
            )
            self.assertIn("<!doctype html>", text)
            titles.add(text.split("<title>", 1)[1].split("</title>", 1)[0])
        self.assertEqual(len(titles), 8)

    def test_existing_craft_spec_html_cli_and_brand_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "output"
            subprocess.run(
                [
                    sys.executable, "-m", "iconcraft", "craft",
                    str(ROOT / "examples/studio.json"),
                    "--engine", "html", "--brand", "#10B981", "--out", str(out),
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
            )
            output = (out / "design.html").read_text("utf8")
            self.assertIn("储能调度流程", output)
            self.assertIn("核对容量", output)
            self.assertIn("#10B981", output)
            self.assertIn('class="connector"', output)
            self.assertTrue((out / "ATTRIBUTION.md").exists())

    def test_svg_fallback_when_browser_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            page = folder / "page.html"
            svg = folder / "fallback.svg"
            page.write_text("<p>fallback</p>", encoding="utf8")
            svg.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10" fill="#fff"/></svg>',
                encoding="utf8",
            )
            with patch.dict(os.environ, {"ICONCRAFT_BROWSER": str(folder / "missing")}):
                result = render(page, folder / "output.png", svg_fallback=svg)
            self.assertEqual(result["renderer"], "svg-fallback")
            self.assertTrue((folder / "output.svg").exists())

    @unittest.skipUnless(find_spec("playwright") and find_spec("PIL"), "browser and Pillow optional")
    def test_render_scaled_png_pdf_overflow_and_network_isolation(self):
        if not os.environ.get("ICONCRAFT_BROWSER_TEST_CHILD"):
            env = dict(os.environ, ICONCRAFT_BROWSER_TEST_CHILD="1")
            subprocess.run(
                [
                    sys.executable, "-m", "unittest",
                    "tests.test_html_engine.HTMLComponents.test_render_scaled_png_pdf_overflow_and_network_isolation",
                ],
                cwd=ROOT,
                env=env,
                check=True,
                capture_output=True,
            )
            return
        from PIL import Image

        if detect_browser()[0] == "none":
            self.skipTest("local browser not installed")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            src = folder / "index.html"
            body = (
                '<main class="page"><h1>Vector text &amp; offline isolation</h1>'
                + textbox(
                    "soft-tint-border",
                    "Long CJK & unbroken token stress test",
                    "中文超长自然换行验证" * 20 + " https://unbroken-token-without-spaces-0123456789abcdef",
                    icon_svg="<svg></svg>",
                )
                + "</main>"
                + '<img src="https://example.invalid/blocked-img.png">'
                + '<link rel="stylesheet" href="https://example.invalid/blocked.css">'
            )
            extra = COMPONENT_CSS + "\n.probe{background:url('https://example.invalid/blocked-bg.png')}"
            src.write_text(
                document(body + '<div class="probe" style="width:4px;height:4px"></div>', get_theme("apple-minimal"), extra_css=extra),
                encoding="utf8",
            )
            for scale in (2, 3):
                png = folder / f"out{scale}.png"
                pdf = folder / f"out{scale}.pdf"
                report = render(src, png, pdf, width=640, scale=scale, inspect_dom=True)
                with Image.open(png) as image:
                    self.assertEqual(image.width, 640 * scale)
                    self.assertEqual(image.height, report["height"] * scale)
                self.assertIn("https://example.invalid/blocked-img.png", report["blocked_requests"])
                self.assertIn("https://example.invalid/blocked.css", report["blocked_requests"])
                self.assertFalse(report["dom_audit"]["horizontalOverflow"])
                self.assertEqual(report["dom_audit"]["clippedElements"], 0)
                pdf_bytes = pdf.read_bytes()
                self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
                self.assertGreater(len(pdf_bytes), 4000)
