"""Stage 4 tests: multi-medium presets, PageSpec/DeckSpec compiler, portable HTML, WeChat inline HTML, OOXML PPTX & exporter."""
from __future__ import annotations

import base64
from importlib.util import find_spec
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
import zlib

from iconcraft.export import (
    CANVAS_PRESETS,
    build_portable_html,
    build_wechat_html,
    compile_spec,
    export_artifact,
    get_preset,
    list_presets,
    write_pptx_deck,
)
from iconcraft.html_engine.browser import detect_browser
from iconcraft.lint import lint_html

ROOT = Path(__file__).resolve().parents[1]


def _make_dummy_png(w: int = 16, h: int = 16) -> bytes:
    """Create a valid tiny RGBA PNG using stdlib zlib only (zero PIL required)."""
    raw = b"".join(b"\x00" + b"\x25\x63\xeb\xff" * w for _ in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def _sample_deck_spec() -> dict:
    return {
        "title": "IconCraft 阶段四演示文稿",
        "preset": "slide-16x9",
        "theme": "apple-minimal",
        "slides": [
            {
                "title": "第 1 页 · 架构指标概览",
                "eyebrow": "STAGE 4 EXECUTIVE DECK",
                "notes": "第一页演讲者备注：说明 17 套字体与 7 类图表完全离线。",
                "blocks": [
                    {
                        "type": "grid",
                        "columns": 3,
                        "items": [
                            {"type": "metric_card", "label": "字体包", "value": "17 套", "delta": "含可变字重", "points": [9, 12, 15, 17]},
                            {"type": "metric_card", "label": "矢量图表", "value": "7 类", "delta": "100% Vector", "points": [1, 3, 5, 7]},
                            {"type": "metric_card", "label": "质检规则", "value": "16 条", "delta": "IC001-IC104", "points": [6, 10, 12, 16]},
                        ],
                    },
                    {
                        "type": "chart",
                        "chart": "bar",
                        "title": "季度指标对比",
                        "categories": ["Q1", "Q2", "Q3", "Q4"],
                        "values": [32, 54, 71, 96],
                    },
                ],
            },
            {
                "title": "第 2 页 · 转化漏斗与架构能力",
                "eyebrow": "ANALYTICS",
                "notes": "第二页演讲者备注：多维雷达与漏斗对比。",
                "blocks": [
                    {
                        "type": "grid",
                        "columns": 2,
                        "items": [
                            {
                                "type": "chart",
                                "chart": "funnel",
                                "title": "渠道转化漏斗",
                                "stages": [("曝光", 10000), ("点击", 4200), ("转化", 840)],
                            },
                            {
                                "type": "chart",
                                "chart": "radar",
                                "title": "系统成熟度评估",
                                "axes": ["离线率", "美学", "字重", "扩展", "质检"],
                                "series": [{"name": "v3.0", "values": [100, 92, 95, 90, 96]}],
                            },
                        ],
                    },
                ],
            },
        ],
    }


class ExportEngineTests(unittest.TestCase):
    def test_presets_and_page_deck_compilation(self):
        self.assertEqual(len(CANVAS_PRESETS), 7)
        self.assertEqual(len(list_presets()), 7)
        self.assertEqual(get_preset("slide-16x9").width, 1920)
        self.assertEqual(get_preset("slide-16x9").height, 1080)
        self.assertEqual(get_preset("wechat-article").width, 780)
        self.assertFalse(get_preset("wechat-article").is_fixed_height)

        with self.assertRaises(ValueError):
            get_preset("invalid-preset")

        # Compile 2-slide DeckSpec
        deck = compile_spec(_sample_deck_spec())
        self.assertEqual(deck.kind, "deck")
        self.assertEqual(len(deck.slide_htmls), 2)
        for shtml in deck.slide_htmls:
            rep = lint_html(shtml, strict=True)
            self.assertTrue(rep.ok, msg=rep.format_text())

        # Compile social-3x4 PageSpec
        page = compile_spec({
            "title": "社媒海报卡片",
            "preset": "social-3x4",
            "theme": "xiaohongshu-pop",
            "blocks": [
                {"type": "display_title", "text": "高阶设计规范", "variant": "gradient", "eyebrow": "DESIGN SYSTEM"},
                {"type": "card", "title": "矢量图表", "body": "全系遵循 ThemeTokens 自动配色。", "variant": "elevated"},
                {"type": "chart", "chart": "donut", "title": "营收构成", "segments": [("订阅", 62), ("服务", 38)]},
            ],
        })
        self.assertEqual(page.kind, "page")
        self.assertEqual(page.preset.width, 1080)
        self.assertEqual(page.preset.height, 1440)
        self.assertTrue(lint_html(page.html, strict=True).ok)

    def test_portable_html_unicode_range_pruning_and_inlining(self):
        comp = compile_spec(_sample_deck_spec())
        raw_html = comp.slide_htmls[0]
        raw_font_faces = raw_html.count("@font-face")
        portable = build_portable_html(raw_html, prune_fonts=True)

        self.assertNotIn("file://", portable)
        self.assertNotIn("https://", portable)
        kept_font_faces = portable.count("@font-face")
        self.assertGreater(kept_font_faces, 0)
        self.assertLess(kept_font_faces, raw_font_faces)
        self.assertIn("data:font/woff2;base64,", portable)

    def test_wechat_html_inline_styles_and_var_color_mix_eval(self):
        comp = compile_spec({
            "title": "公众号排版测试",
            "preset": "wechat-article",
            "theme": "consulting-pro",
            "blocks": [
                {"type": "alert", "variant": "info", "title": "核心结论", "body": "样式全部静默计算并内联至 HTML 属性。"},
                {"type": "metric_card", "label": "转化提升", "value": "+42%", "delta": "YoY", "points": [12, 18, 25, 42]},
                {"type": "chart", "chart": "gauge", "title": "SLA", "value": 94.2, "thresholds": [70, 85]},
            ],
        })
        wc = build_wechat_html(comp.html, theme="consulting-pro")
        self.assertIn("data-ic-wechat=\"1\"", wc)
        self.assertNotIn("<style", wc)
        self.assertNotIn("<script", wc)
        self.assertNotIn("var(--", wc)
        self.assertNotIn("color-mix(", wc)
        self.assertNotIn("file://", wc)
        self.assertIn("核心结论", wc)
        self.assertIn("<svg", wc)
        self.assertIn('style="', wc)

    def test_write_pptx_deck_pure_python_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            p1 = td / "s1.png"
            p2 = td / "s2.png"
            p1.write_bytes(_make_dummy_png())
            p2.write_bytes(_make_dummy_png())
            out_pptx = td / "out.pptx"
            write_pptx_deck(
                [
                    {"png_path": p1, "title": "Slide 1", "notes": "First slide note"},
                    {"png_path": p2, "title": "Slide 2", "notes": ""},
                ],
                out_pptx,
                theme="consulting-pro",
                title="Deck Test",
            )
            self.assertTrue(out_pptx.is_file())
            with zipfile.ZipFile(out_pptx, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("[Content_Types].xml", names)
                self.assertIn("ppt/presentation.xml", names)
                self.assertIn("ppt/slides/slide1.xml", names)
                self.assertIn("ppt/slides/slide2.xml", names)
                self.assertIn("ppt/media/image1.png", names)
                self.assertIn("ppt/media/image2.png", names)
                self.assertIn("ppt/notesSlides/notesSlide1.xml", names)
                self.assertNotIn("ppt/notesSlides/notesSlide2.xml", names)
                for n in names:
                    if n.endswith((".xml", ".rels")):
                        ET.fromstring(zf.read(n))

    @unittest.skipUnless(find_spec("playwright"), "playwright optional")
    def test_export_artifact_full_pipeline_subprocess(self):
        from iconcraft.html_engine.browser import detect_browser

        if detect_browser()[0] == "none":
            self.skipTest("local browser unavailable")
        if os.environ.get("ICONCRAFT_BROWSER_TEST_CHILD") != "1":
            env = dict(os.environ, ICONCRAFT_BROWSER_TEST_CHILD="1")
            proc = subprocess.run(
                [
                    sys.executable, "-m", "unittest",
                    "tests.test_export.ExportEngineTests.test_export_artifact_full_pipeline_subprocess",
                ],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"{proc.stdout}\n{proc.stderr}")
            return

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            res = export_artifact(
                _sample_deck_spec(),
                td / "deck_out",
                formats=("html", "portable-html", "wechat-html", "png", "pdf", "pptx"),
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["blocked_requests"], [])
            self.assertEqual(res["slide_count"], 2)
            self.assertEqual(len(res["outputs"]["png"]), 2)
            for p_str in res["outputs"]["png"]:
                self.assertTrue(Path(p_str).is_file())
            pdf_p = Path(res["outputs"]["pdf"])
            self.assertTrue(pdf_p.is_file())
            self.assertTrue(pdf_p.read_bytes().startswith(b"%PDF-"))
            pptx_p = Path(res["outputs"]["pptx"])
            self.assertTrue(pptx_p.is_file())
            with zipfile.ZipFile(pptx_p, "r") as zf:
                self.assertIn("ppt/slides/slide1.xml", zf.namelist())
                self.assertIn("ppt/slides/slide2.xml", zf.namelist())
            # Also decode a base64 font slice from portable.html to ensure valid WOFF2 header
            port_txt = Path(res["outputs"]["portable-html"]).read_text("utf8")
            b64_part = port_txt.split("data:font/woff2;base64,", 1)[1].split("'", 1)[0]
            self.assertEqual(base64.b64decode(b64_part)[:4], b"wOF2")


if __name__ == "__main__":
    unittest.main()
