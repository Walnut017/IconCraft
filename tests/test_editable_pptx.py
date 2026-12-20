"""Tests for Stage 5 native editable DrawingML OOXML PPTX export mode."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

from iconcraft.export import write_editable_pptx_deck

_MINIMAL_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c\x4d\x00\x00\x00\x0bIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
)

_SAMPLE_DECK = {
    "title": "IconCraft Stage 5 Editable Deck",
    "preset": "slide-16x9",
    "theme": "apple-minimal",
    "slides": [
        {
            "eyebrow": "EXECUTIVE SUMMARY",
            "title": "可编辑 DrawingML 架构汇报",
            "subtitle": "所有标题、卡片、指标与表格均为原生可选中对象",
            "badge": "01 / 02",
            "notes": "演讲者备注：第一页展示核心 KPI 与说明卡片。",
            "blocks": [
                {
                    "type": "grid",
                    "columns": 2,
                    "items": [
                        {"type": "metric_card", "label": "离线图标数", "value": "21,393", "delta": "+100% 本地", "delta_variant": "positive"},
                        {"type": "card", "eyebrow": "架构", "title": "纯标准库 OOXML", "body": "无需 python-pptx，直接生成合法 DrawingML 幻灯片。"},
                    ],
                },
                {"type": "callout", "title": "重点提示", "body": "支持 PowerPoint / WPS / Keynote 原生编辑。", "variant": "accent"},
                {"type": "chart", "chart": "bar", "categories": ["Q1", "Q2", "Q3"], "values": [40, 72, 95], "title": "季度增长"},
            ],
        },
        {
            "title": "原生表格与步骤清单",
            "notes": "演讲者备注：第二页为原生表格与步骤。",
            "blocks": [
                {"type": "table", "headers": ["模块", "状态", "说明"], "rows": [["Media Vault", "完成", "9 个本地纹理背景"], ["MCP Server", "完成", "14 个类型化工具"]]},
                {"type": "steps", "steps": [{"title": "检索资产", "body": "iconcraft search"}, {"title": "导出交付", "body": "iconcraft export --pptx-mode editable"}]},
            ],
        },
    ],
}


class EditablePptxTest(unittest.TestCase):
    def test_editable_pptx_structure_text_tables_notes_and_assets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "editable.pptx"
            # Path key "1" is the chart block on slide 1 (index 1 in blocks list is "2")
            write_editable_pptx_deck(_SAMPLE_DECK, out, asset_pngs={(1, "2"): _MINIMAL_PNG}, theme="apple-minimal")
            self.assertTrue(out.is_file())

            with zipfile.ZipFile(out, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("ppt/slides/slide1.xml", names)
                self.assertIn("ppt/slides/slide2.xml", names)
                self.assertIn("ppt/notesSlides/notesSlide1.xml", names)
                self.assertIn("ppt/media/asset1.png", names)

                for name in names:
                    if name.endswith((".xml", ".rels")):
                        ET.fromstring(zf.read(name))

                s1 = zf.read("ppt/slides/slide1.xml").decode("utf8")
                s2 = zf.read("ppt/slides/slide2.xml").decode("utf8")
                n1 = zf.read("ppt/notesSlides/notesSlide1.xml").decode("utf8")

                self.assertIn("可编辑 DrawingML 架构汇报", s1)
                self.assertIn("21,393", s1)
                self.assertIn("纯标准库 OOXML", s1)
                self.assertIn("<p:pic>", s1)
                self.assertIn("<a:tbl>", s2)
                self.assertIn("Media Vault", s2)
                self.assertIn("14 个类型化工具", s2)
                self.assertIn("第一页展示核心 KPI", n1)

    def test_export_artifact_editable_mode_subprocess(self) -> None:
        if os.environ.get("ICONCRAFT_OFFLINE_AUDIT") == "1":
            self.skipTest("Playwright subprocess verified outside audit hook")
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, ICONCRAFT_BROWSER_TEST_CHILD="1")
            script = (
                "import json; from pathlib import Path; from iconcraft.export import export_artifact; "
                f"spec = {repr(_SAMPLE_DECK)}; "
                f"rep = export_artifact(spec, Path({repr(tmp)}) / 'out', formats=('html', 'pptx'), pptx_mode='editable'); "
                "assert rep['ok'], rep; assert rep['outputs']['pptx_mode'] == 'editable'; "
                "assert Path(rep['outputs']['pptx']).is_file(); print('OK')"
            )
            res = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            self.assertIn("OK", res.stdout)


if __name__ == "__main__":
    unittest.main()
