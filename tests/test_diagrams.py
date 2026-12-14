"""Phase 3 v2 verification: ELK.js solver, 7 topologies, 3 aesthetic modes, Mermaid dual-track, and OOXML PPTX."""
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from xml.etree import ElementTree as ET

from iconcraft.catalog import Catalog, validate_svg_v2
from iconcraft.diagrams import (
    DIAGRAM_STYLES,
    DIAGRAM_TYPES,
    export_diagram,
    export_mermaid,
    is_mermaid_flowchart,
    mermaid_to_diagram_spec,
    normalize_diagram_spec,
    render_diagram_html,
    render_diagram_svg,
    route_edges,
    solve_diagram,
)

ROOT = Path(__file__).resolve().parents[1]


def _boxes_overlap(a, b) -> bool:
    return not (a.right <= b.x + 0.5 or a.x >= b.right - 0.5 or a.bottom <= b.y + 0.5 or a.y >= b.bottom - 0.5)


def _point_strictly_inside(pt: tuple[float, float], box) -> bool:
    x, y = pt
    return (box.x + 2.0) < x < (box.right - 2.0) and (box.y + 2.0) < y < (box.bottom - 2.0)


class DiagramEngineV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = Catalog()

    def _base_spec(self, dtype: str, direction: str = "LR", dstyle: str = "xyflow-modern") -> dict:
        if dtype == "swimlane":
            spec = json.loads((ROOT / "examples" / "diagram_swimlane.json").read_bytes())
        elif dtype == "flywheel":
            spec = json.loads((ROOT / "examples" / "diagram_flywheel.json").read_bytes())
        elif dtype == "funnel":
            spec = json.loads((ROOT / "examples" / "diagram_funnel.json").read_bytes())
        elif dtype == "layered-arch":
            spec = json.loads((ROOT / "examples" / "diagram_arch.json").read_bytes())
        elif dtype == "dag-flow":
            spec = {
                "schema_version": 2,
                "title": "DAG 编排流水线",
                "subtitle": "ELK.js 避障路由测试",
                "style": "apple-minimal",
                "diagram_type": "dag-flow",
                "nodes": [
                    {"id": "a", "label": "输入解析", "icon": "lucide/compass", "role": "start"},
                    {"id": "b", "label": "分词匹配", "icon": "lucide/search"},
                    {"id": "c", "label": "配色生成", "icon": "lucide/palette", "role": "primary"},
                    {"id": "d", "label": "组件排版", "icon": "lucide/layers"},
                    {"id": "e", "label": "最终发布", "icon": "lucide/rocket", "role": "end"},
                ],
                "edges": [
                    {"from": "a", "to": "b", "kind": "primary"},
                    {"from": "b", "to": "c", "kind": "primary"},
                    {"from": "c", "to": "d", "kind": "primary"},
                    {"from": "a", "to": "d", "label": "直达上下文", "kind": "dashed"},
                    {"from": "d", "to": "e", "kind": "primary"},
                ],
            }
        elif dtype == "timeline":
            spec = {
                "schema_version": 2,
                "title": "演进路线图",
                "style": "editorial-warm",
                "diagram_type": "timeline",
                "nodes": [
                    {"id": "t1", "label": "Token 内核", "date": "PHASE 0", "icon": "lucide/palette"},
                    {"id": "t2", "label": "21K 图标库", "date": "PHASE 1", "icon": "lucide/sparkles"},
                    {"id": "t3", "label": "HTML 引擎", "date": "PHASE 2", "icon": "lucide/layout-grid"},
                    {"id": "t4", "label": "流程图引擎", "date": "PHASE 3", "icon": "lucide/workflow", "role": "primary"},
                ],
                "edges": [],
            }
        elif dtype == "sequence":
            spec = {
                "schema_version": 2,
                "title": "API 时序验证",
                "subtitle": "同步/自调用/异步回包",
                "style": "apple-minimal",
                "diagram_type": "sequence",
                "nodes": [
                    {"id": "c", "label": "客户端", "tag": "CALLER", "icon": "lucide/sparkles", "role": "start"},
                    {"id": "g", "label": "网关内核", "tag": "ENGINE", "icon": "lucide/cpu", "role": "primary"},
                    {"id": "d", "label": "离线渲染", "tag": "WORKER", "icon": "lucide/monitor", "role": "normal"},
                ],
                "edges": [],
                "messages": [
                    {"from": "c", "to": "g", "label": "提交任务", "kind": "sync", "activate_to": True, "step": 1},
                    {"from": "g", "to": "g", "label": "校验 Token", "kind": "self", "step": 2},
                    {"from": "g", "to": "d", "label": "异步绘制", "kind": "sync", "step": 3},
                    {"from": "d", "to": "g", "label": "返回字节流", "kind": "async", "step": 4},
                    {"from": "g", "to": "c", "label": "交付结果", "kind": "sync", "deactivate_from": True, "step": 5},
                ],
            }
        else:
            spec = {
                "schema_version": 2,
                "title": "中心辐射架构",
                "style": "glass-aurora",
                "diagram_type": "hub-spoke",
                "nodes": [
                    {"id": "hub", "label": "设计内核", "icon": "lucide/cpu", "role": "primary"},
                    {"id": "s1", "label": "PPT 交付", "icon": "lucide/presentation"},
                    {"id": "s2", "label": "矢量 PDF", "icon": "lucide/file-text"},
                    {"id": "s3", "label": "平面叠图", "icon": "lucide/image"},
                    {"id": "s4", "label": "公众号", "icon": "lucide/send"},
                ],
                "edges": [
                    {"from": "hub", "to": "s1", "kind": "primary"},
                    {"from": "hub", "to": "s2", "kind": "primary"},
                    {"from": "hub", "to": "s3", "kind": "normal"},
                    {"from": "hub", "to": "s4", "kind": "normal"},
                ],
            }
        spec["direction"] = direction
        spec["diagram_style"] = dstyle
        return spec

    def test_elk_and_all_topologies_non_overlapping(self):
        for dtype in DIAGRAM_TYPES:
            spec = normalize_diagram_spec(self._base_spec(dtype))
            layout = solve_diagram(spec)
            if dtype in ("layered-arch", "dag-flow"):
                self.assertEqual(layout.engine_name, "elkjs")
            boxes = list(layout.nodes.values())
            for i, a in enumerate(boxes):
                for b in boxes[i + 1 :]:
                    self.assertFalse(_boxes_overlap(a, b), f"Overlap in {dtype}: {a.id} vs {b.id}")
            if dtype in ("layered-arch", "swimlane"):
                for i, ca in enumerate(layout.clusters):
                    for cb in layout.clusters[i + 1 :]:
                        self.assertFalse(
                            not (ca.x + ca.w <= cb.x + 0.5 or ca.x >= cb.x + cb.w - 0.5 or ca.y + ca.h <= cb.y + 0.5 or ca.y >= cb.y + cb.h - 0.5),
                            f"Cluster overlap in {dtype}",
                        )
            routed = route_edges(layout)
            for edge in routed:
                self.assertFalse(_point_strictly_inside(edge.start, layout.nodes[edge.src]))
                self.assertFalse(_point_strictly_inside(edge.end, layout.nodes[edge.dst]))

            svg, _, _, _ = render_diagram_svg(spec, cat=self.cat, layout=layout, routed=routed)
            root = validate_svg_v2(svg, allow_text=True)
            for g in root.findall(".//{*}linearGradient"):
                self.assertTrue({"x1", "y1", "x2", "y2"} <= g.attrib.keys())

    def test_three_aesthetic_styles_html_and_handles(self):
        for dstyle in DIAGRAM_STYLES:
            spec = normalize_diagram_spec(self._base_spec("layered-arch", dstyle=dstyle))
            layout = solve_diagram(spec)
            routed = route_edges(layout)
            html, packs, needs_scripts = render_diagram_html(spec, layout, routed, cat=self.cat)
            self.assertIn(dstyle.upper(), html)
            for cls in ("shape-capsule", "shape-gradient-hero", "shape-layered-stack", "shape-diamond-gate"):
                self.assertIn(cls, html)
            if dstyle == "xyflow-modern":
                self.assertIn('class="xy-handle"', html)
                self.assertFalse(needs_scripts)
            elif dstyle == "excalidraw-sketch":
                self.assertTrue(needs_scripts)
                self.assertIn("rough.js", html)

    def test_mermaid_flowchart_upgrade_and_cli_pptx(self):
        mmd = (ROOT / "examples" / "diagram_flowchart.mmd").read_text("utf8")
        self.assertTrue(is_mermaid_flowchart(mmd))
        spec = mermaid_to_diagram_spec(mmd, style="linear-dark", diagram_style="xyflow-modern", cat=self.cat)
        self.assertGreaterEqual(len(spec["nodes"]), 5)
        self.assertEqual(len(spec["clusters"]), 2)
        self.assertTrue(any(n.get("icon") for n in spec["nodes"]))

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "mmd_out"
            subprocess.run(
                [
                    sys.executable, "-S", "-m", "iconcraft", "diagram",
                    str(ROOT / "examples" / "diagram_flowchart.mmd"),
                    "--out", str(out), "--pptx", "--diagram-style", "d2-executive",
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
            )
            self.assertTrue((out / "diagram.svg").is_file())
            self.assertTrue((out / "diagram.html").is_file())
            self.assertTrue((out / "diagram.pptx").is_file())
            with zipfile.ZipFile(out / "diagram.pptx") as zf:
                slide_xml = zf.read("ppt/slides/slide1.xml").decode("utf8")
                self.assertIn("<p:cxnSp>", slide_xml)
                ET.fromstring(slide_xml)

    @unittest.skipUnless(find_spec("playwright") and find_spec("PIL"), "browser and Pillow optional")
    def test_cli_render_xyflow_excalidraw_and_mermaid_sequence_offline(self):
        from iconcraft.html_engine.browser import detect_browser
        if detect_browser()[0] == "none":
            self.skipTest("local browser unavailable")
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            # 1. JSON -> xyflow-modern PNG
            out1 = Path(tmp) / "xy"
            spec = normalize_diagram_spec(self._base_spec("layered-arch", dstyle="xyflow-modern"))
            res1 = export_diagram(spec, out1, png=True, cat=self.cat)
            self.assertEqual(res1["render"]["blocked_requests"], [])
            with Image.open(out1 / "diagram.png") as im:
                self.assertGreaterEqual(im.width, 2000)

            # 2. Mermaid Sequence -> Native Flagship Sequence Engine PNG + PPTX
            out2 = Path(tmp) / "seq"
            seq_mmd = (ROOT / "examples" / "diagram_sequence.mmd").read_text("utf8")
            res2 = export_mermaid(seq_mmd, out2, style="apple-minimal", png=True, pptx=True, cat=self.cat)
            self.assertEqual(res2["mermaid_track"], "upgraded-to-sequence-xyflow-modern")
            self.assertEqual(res2["render"]["blocked_requests"], [])
            self.assertTrue((out2 / "diagram.png").is_file())
            self.assertTrue((out2 / "diagram.pptx").is_file())

            # 3. Remaining Mermaid family (State) -> Offline themed mermaid.min.js runtime
            out3 = Path(tmp) / "state"
            res3 = export_mermaid(
                "stateDiagram-v2\n    [*] --> Draft\n    Draft --> Review\n    Review --> Published\n",
                out3,
                style="consulting-pro",
                png=True,
                cat=self.cat,
            )
            self.assertEqual(res3["mermaid_track"], "themed-mermaid-runtime")
            self.assertEqual(res3["render"]["blocked_requests"], [])
            self.assertTrue((out3 / "diagram.png").is_file())
