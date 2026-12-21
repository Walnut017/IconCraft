"""Stage 8 tests: 10-scenario golden benchmark, offline review.html, icon provenance & legacy consolidation."""
from __future__ import annotations

from importlib.util import find_spec
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings

from iconcraft.director import compose_and_heal
from iconcraft.eval import (
    GOLDEN_SCENARIOS,
    extract_pptx_geometry,
    generate_review_board,
    measure_dom_pptx_drift,
    run_golden_benchmark,
)
from iconcraft.html_engine.browser import detect_browser
from iconcraft.html_engine.craft import render_spec_with_meta, spec_v2_to_ir
from iconcraft.html_engine.layouts import (
    LEGACY_LAYOUT_TO_ARCHETYPE,
    compose,
    legacy_layout_to_archetype,
    render_layout,
)
from iconcraft.lint import lint_path

ROOT = Path(__file__).resolve().parents[1]


def _run_cli(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "iconcraft", *args],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


class Stage8EvalTests(unittest.TestCase):
    def test_legacy_html_engine_deprecation_and_archetype_bridge(self) -> None:
        self.assertEqual(len(LEGACY_LAYOUT_TO_ARCHETYPE), 7)
        self.assertEqual(legacy_layout_to_archetype("bento"), "bento-asymmetric")
        self.assertEqual(legacy_layout_to_archetype("kpi-dashboard"), "executive-kpi")

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            out = compose("bento", ["<h3>A</h3>", "<p>B</p>"])
            self.assertIn("layout bento", out)
            self.assertTrue(any(issubclass(w.category, DeprecationWarning) for w in caught))

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            out = render_layout("process-flow", [{"label": "S1", "description": "D1"}], theme="apple-minimal")
            self.assertIn("process-flow", out)
            self.assertTrue(any(issubclass(w.category, DeprecationWarning) for w in caught))

        sample_v2 = {
            "schema_version": 2,
            "scene": "ppt",
            "style": "consulting-pro",
            "palette": "#006B54",
            "layout": "kpi-dashboard",
            "title": "Legacy Spec V2",
            "items": [
                {"label": "营收", "metric": "99%", "trend": "+5%", "description": "稳步增长"},
            ],
        }
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            _, meta = render_spec_with_meta(sample_v2)
            self.assertEqual(meta["archetype"], "executive-kpi")
            self.assertTrue(any(issubclass(w.category, DeprecationWarning) for w in caught))

        ir_v4 = spec_v2_to_ir(sample_v2)
        self.assertEqual(ir_v4["schema_version"], 4)
        self.assertEqual(ir_v4["brand_ref"], "#006B54")
        self.assertEqual(ir_v4["pages"][0]["archetype"], "executive-kpi")

    def test_inline_icon_provenance_zero_ic003(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ir = {
                "schema_version": 4,
                "title": "Icon Provenance Check",
                "preset": "slide-16x9",
                "art_direction": "consulting-boardroom",
                "pages": [{
                    "page_id": "p01",
                    "archetype": "bento-asymmetric",
                    "title": "多路径图标无 IC003 误报",
                    "layers": {"L1_slots": {
                        "hero_tile": [{
                            "type": "card",
                            "title": "零损耗 MCP",
                            "body": "iconpark/auto-height-one 含 5 条路径，必须带 data-ic-icon 属性。",
                            "icon": "iconpark/auto-height-one",
                        }],
                        "tiles": [
                            {"type": "card", "title": "校验", "body": "无误报警告。", "icon": "iconpark/balance-one"},
                        ],
                    }},
                }],
            }
            rep = compose_and_heal(ir, tmp, formats=("html",), browser_lint=False)
            html_txt = (Path(tmp) / "index.html").read_text(encoding="utf8")
            self.assertIn('data-ic-icon="iconpark/auto-height-one"', html_txt)
            l_rep = lint_path(Path(tmp) / "index.html", browser=False, strict=False)
            ic003 = [i for i in l_rep.issues if i.rule == "IC003"]
            self.assertEqual(ic003, [])
            self.assertEqual(rep["blocking_errors"], 0)

    def test_review_board_offline_html_and_geometry_overlay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "deck"
            ir = {
                "schema_version": 4,
                "title": "Review Board Test",
                "preset": "slide-16x9",
                "art_direction": "apple-keynote",
                "pages": [{
                    "page_id": "p01",
                    "archetype": "hero-cover",
                    "title": "Review Test",
                    "layers": {"L1_slots": {
                        "hero_title": [{"type": "text", "text": "评审台测试"}],
                        "subtitle": [{"type": "text", "text": "离线单文件零外网"}],
                    }},
                }],
            }
            compose_and_heal(ir, out_dir, formats=("html", "pptx"), pptx_mode="editable", browser_lint=False)
            self.assertTrue((out_dir / "compose_report.json").is_file())
            pptx_geo = extract_pptx_geometry(out_dir / "slide.pptx")
            self.assertTrue(pptx_geo["available"])
            self.assertGreaterEqual(len(pptx_geo["slides"][0]["boxes"]), 1)

            # Synthetic DOM snapshot aligned to PPTX slide 1 for drift verification
            dom_fake = [{
                "canvas": {"w": 1920, "h": 1080},
                "shapes": [b for b in pptx_geo["slides"][0]["boxes"] if b["kind"] == "shape"],
                "tables": [],
                "visuals": [],
                "texts": [b for b in pptx_geo["slides"][0]["boxes"] if b["kind"] == "text"],
            }]
            (out_dir / "dom_geometry.json").write_text(json.dumps({"slides": dom_fake}), encoding="utf8")
            drift = measure_dom_pptx_drift(dom_fake, out_dir / "slide.pptx")
            self.assertTrue(drift["available"])
            self.assertLess(drift["max_drift_pct"], 0.1)

            rv = generate_review_board(out_dir)
            rv_p = Path(rv["review_html"])
            self.assertTrue(rv_p.is_file())
            rv_html = rv_p.read_text(encoding="utf8")
            self.assertIn('data-ic-primitive="review/geometry-overlay"', rv_html)
            self.assertIn("tg-dom", rv_html)
            self.assertIn("tg-pptx", rv_html)
            rv_lint = lint_path(rv_p, browser=False, strict=False)
            self.assertEqual(rv_lint.error_count, 0)
            self.assertEqual([i for i in rv_lint.issues if i.rule == "IC003"], [])

    def test_golden_benchmark_all_10_scenarios_stdlib_fast(self) -> None:
        self.assertEqual(len(GOLDEN_SCENARIOS), 10)
        with tempfile.TemporaryDirectory() as tmp:
            rep = run_golden_benchmark(tmp, browser=False, write_review=True)
            self.assertEqual(rep["scenario_count"], 10)
            self.assertTrue(rep["content_preserved_all"])
            self.assertTrue(rep["ooxml_all_valid"])
            self.assertTrue(rep["wechat_zero_violations"])
            self.assertEqual(rep["dirty_html_false_positives"], 0)
            self.assertEqual(rep["total_blocking_errors"], 0)
            self.assertEqual(rep["blocked_requests"], [])
            self.assertGreaterEqual(rep["avg_health_score"], 92.0)
            self.assertGreaterEqual(rep["min_health_score"], 85.0)
            self.assertTrue(rep["passed"], json.dumps(rep["scenarios"], ensure_ascii=False, indent=2))
            self.assertTrue(Path(rep["review_html"]).is_file())

    def test_cli_eval_and_review_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eval_dir = Path(tmp) / "g"
            res = _run_cli(
                "eval", "--suite", "golden", "--out", str(eval_dir),
                "--scenarios", "s08_custom_brand_dtcg", "s09_surgical_refine_locality",
                "--no-browser",
            )
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            data = json.loads(res.stdout)
            self.assertTrue(data["passed"])
            self.assertEqual(data["scenario_count"], 2)

            rev_res = _run_cli("review", str(eval_dir / "s08_custom_brand_dtcg"))
            self.assertEqual(rev_res.returncode, 0, rev_res.stderr + rev_res.stdout)
            rev_data = json.loads(rev_res.stdout)
            self.assertTrue(rev_data["ok"])
            self.assertEqual(rev_data["offline_lint_errors"], 0)

    @unittest.skipUnless(find_spec("playwright"), "playwright optional")
    def test_golden_benchmark_browser_gate(self) -> None:
        if not os.environ.get("ICONCRAFT_BROWSER_TEST_CHILD"):
            env = dict(os.environ, ICONCRAFT_BROWSER_TEST_CHILD="1")
            proc = subprocess.run(
                [sys.executable, "-m", "unittest", "tests.test_stage8_eval.Stage8EvalTests.test_golden_benchmark_browser_gate"],
                cwd=ROOT, env=env, text=True, capture_output=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            return
        if detect_browser()[0] == "none":
            self.skipTest("local browser not installed")
        with tempfile.TemporaryDirectory() as tmp:
            rep = run_golden_benchmark(
                tmp,
                scenarios=(
                    "s01_exec_q3_deck",
                    "s04_guofeng_poster",
                    "s05_xiaohongshu_carousel",
                    "s06_wechat_tech_article",
                    "s10_sketch_whiteboard_dirty_html",
                ),
                browser=True,
                write_review=True,
            )
            self.assertTrue(rep["passed"], json.dumps(rep["scenarios"], ensure_ascii=False, indent=2))
            self.assertTrue(rep["wechat_zero_violations"])
            self.assertEqual(rep["dirty_html_false_positives"], 0)
            self.assertIsNotNone(rep["max_dom_pptx_drift_pct"])
            self.assertLess(rep["max_dom_pptx_drift_pct"], 2.5)
            self.assertEqual(rep["blocked_requests"], [])


if __name__ == "__main__":
    unittest.main()
