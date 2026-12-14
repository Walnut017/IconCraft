"""Stage 2 tests: offline primitives (arrows, freehand, shapes, rough_bridge, ic-xarrows)."""
from __future__ import annotations

from importlib.util import find_spec
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from iconcraft.catalog import validate_svg_v2
from iconcraft.primitives import (
    ANNOTATION_STYLES,
    ARROW_HEAD_STYLES,
    ARROW_LINE_STYLES,
    ARROW_TAIL_STYLES,
    ROUGH_KINDS,
    SHAPE_GENERATORS,
    XARROW_PATHS,
    freehand_arrow,
    freehand_bracket,
    freehand_circle,
    freehand_highlighter,
    freehand_underline,
    generate_corner_frame_svg,
    generate_divider_svg,
    generate_grid_fade,
    generate_layered_waves,
    generate_low_poly_grid,
    generate_organic_blob,
    generate_paper_grain_svg,
    generate_radial_burst,
    generate_stacked_peaks,
    generate_stamp_seal_frame,
    generate_topo_contours,
    get_arrow,
    get_box_to_box_arrow,
    get_orthogonal_arrow,
    get_straight_arrow,
    get_stroke,
    load_shape,
    load_shape_registry,
    render_arrow_svg,
    render_freehand_svg,
    render_rough_overlay,
    rough_script_tag,
    svg_path_from_stroke,
    xarrow_tag,
    xarrows_runtime_tags,
)
from iconcraft.vendor import verify_and_extract

ROOT = Path(__file__).resolve().parents[1]


class ArrowPrimitivesTests(unittest.TestCase):
    def test_arrow_geometry_edge_and_box_modes(self):
        g_pt = get_arrow(10, 20, 220, 140, pad_start=6, pad_end=8)
        self.assertGreater(g_pt.sx, 10)
        self.assertLess(g_pt.ex, 220)
        self.assertIn("Q", g_pt.path_d)

        g_str = get_straight_arrow(0, 0, 100, 0, pad_start=5, pad_end=10)
        self.assertAlmostEqual(g_str.sx, 5.0, places=2)
        self.assertAlmostEqual(g_str.ex, 90.0, places=2)

        g_box = get_box_to_box_arrow(20, 20, 120, 60, 260, 160, 120, 60, pad_start=4, pad_end=6)
        self.assertGreaterEqual(g_box.sx, 20)
        self.assertLess(g_box.ex, 260)

        # Degenerate zero-distance safety
        g_zero = get_arrow(50, 50, 50, 50)
        self.assertEqual(g_zero.sx, 50)

        g_ortho = get_orthogonal_arrow(20, 20, 240, 140, grid_break="50%", radius=10)
        self.assertEqual(g_ortho.line_kind, "orthogonal")
        self.assertIn("Q", g_ortho.path_d)

    def test_all_arrow_styles_heads_tails_and_cjk_labels_validate(self):
        geom_curve = get_box_to_box_arrow(40, 40, 120, 60, 260, 180, 120, 60)
        geom_ortho = get_orthogonal_arrow(40, 40, 280, 190)

        for lstyle in ARROW_LINE_STYLES:
            g = geom_ortho if lstyle == "orthogonal" else geom_curve
            for hstyle in ARROW_HEAD_STYLES:
                for tstyle in ARROW_TAIL_STYLES:
                    frag = render_arrow_svg(
                        g,
                        line_style=lstyle,
                        head=hstyle,
                        tail=tstyle,
                        stroke="#2563eb",
                        grad_to="#7c3aed",
                    )
                    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 260">{frag}</svg>'
                    validate_svg_v2(svg, allow_defs=True)

        # CJK + ASCII label pill calculation wider than ASCII-only
        frag_cjk = render_arrow_svg(
            geom_curve,
            line_style="gradient",
            stroke="#0ea5e9",
            grad_to="#6366f1",
            label="数据同步节点",
            label_bg="#ffffff",
        )
        root = validate_svg_v2(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 260">{frag_cjk}</svg>',
            allow_defs=True,
            allow_text=True,
        )
        pill = root.find(".//{*}rect")
        self.assertIsNotNone(pill)
        self.assertGreaterEqual(float(pill.attrib["width"]), 90.0)


class FreehandPrimitivesTests(unittest.TestCase):
    def test_get_stroke_and_editorial_annotations_validate(self):
        self.assertEqual(len(ANNOTATION_STYLES), 7)
        stroke = get_stroke([(0, 0), (30, 15), (60, 5), (90, 20)], size=10.0)
        self.assertGreater(len(stroke), 8)
        d = svg_path_from_stroke(stroke)
        self.assertTrue(d.startswith("M") and d.endswith("Z"))

        # Determinism check
        self.assertEqual(
            freehand_circle(100, 60, 70, 30, seed=77),
            freehand_circle(100, 60, 70, 30, seed=77),
        )

        u1 = freehand_underline(10, 40, 180, style="brush")
        u2_a, u2_b = freehand_underline(10, 40, 180, style="double")
        u3 = freehand_underline(10, 40, 180, style="wave")
        c1 = freehand_circle(100, 50, 70, 30)
        h1 = freehand_highlighter(10, 45, 180)
        b1 = freehand_bracket(30, 10, 90)
        a_s, a_h = freehand_arrow(15, 25, 175, 75)

        for name, path_d, extra in [
            ("underline", u1, ()),
            ("double", u2_a, (u2_b,)),
            ("wave", u3, ()),
            ("circle", c1, ()),
            ("highlighter", h1, ()),
            ("bracket", b1, ()),
            ("arrow", a_s, (a_h,)),
        ]:
            svg = render_freehand_svg(path_d, width=200, height=100, extra_paths=extra, primitive_id=name)
            validate_svg_v2(svg, allow_defs=True)
            self.assertIn(f'data-ic-primitive="annotation/{name}"', svg)


class ShapesVaultTests(unittest.TestCase):
    def test_all_11_parametric_generators_validate_and_are_deterministic(self):
        self.assertEqual(len(SHAPE_GENERATORS), 11)
        generated = [
            generate_layered_waves(seed=10),
            generate_layered_waves(seed=10, flip=True, smooth=False),
            generate_stacked_peaks(seed=20),
            generate_organic_blob(seed=30, gradient=True),
            generate_organic_blob(seed=30, gradient=False),
            generate_low_poly_grid(seed=40),
            generate_topo_contours(seed=50),
            generate_radial_burst(seed=60),
            generate_grid_fade(style="dots"),
            generate_grid_fade(style="lines"),
            generate_grid_fade(style="crosses"),
            generate_paper_grain_svg(seed=70),
            generate_divider_svg(style="double-hairline"),
            generate_divider_svg(style="diamond-rule"),
            generate_divider_svg(style="wave-rule"),
            generate_divider_svg(style="cloud-knot"),
            generate_corner_frame_svg(style="bracket"),
            generate_corner_frame_svg(style="chamfer"),
            generate_corner_frame_svg(style="huiwen"),
            generate_stamp_seal_frame(variant="zhuwen"),
            generate_stamp_seal_frame(variant="baiwen"),
        ]
        for svg in generated:
            validate_svg_v2(svg, allow_defs=True)
            self.assertIn("data-ic-shape=", svg)
        self.assertEqual(generate_layered_waves(seed=10), generated[0])

    def test_curated_18_shapes_vault_and_sentinel_recolor(self):
        reg = load_shape_registry()
        self.assertEqual(reg["count"], 18)
        self.assertEqual(len(reg["shapes"]), 18)
        for sid in reg["shapes"]:
            # Swap defaults with each other to verify sentinel replacement never collides
            svg = load_shape(sid, primary="#7c3aed", secondary="#2563eb", opacity=0.85, verify=True)
            validate_svg_v2(svg, allow_defs=True)
            self.assertIn('opacity="0.850"', svg)


class VendorAndBrowserPrimitivesTests(unittest.TestCase):
    def test_vendor_bundles_and_bridges(self):
        p_x = verify_and_extract("ic-xarrows.js.gz")
        self.assertTrue(p_x.is_file())
        p_r = verify_and_extract("rough.js.gz")
        self.assertTrue(p_r.is_file())

        self.assertEqual(len(XARROW_PATHS), 4)
        self.assertEqual(len(ROUGH_KINDS), 10)
        tag = xarrow_tag("#node-a", "#node-b", path="smooth", grad_to="#7c3aed", label="异步回调")
        self.assertIn('from="#node-a"', tag)
        self.assertIn('grad-to="#7c3aed"', tag)

        r_tag = rough_script_tag()
        x_tag = xarrows_runtime_tags()
        self.assertIn("rough.js", r_tag)
        self.assertIn("ic-xarrows.js", x_tag)

        overlay = render_rough_overlay(
            elements=[
                {"kind": "rectangle", "target": "#card", "stroke": "var(--brand-primary)"},
                {"kind": "arrow", "from": "#a", "to": "#b", "stroke": "var(--brand-secondary)", "bow": 0.2},
            ],
        )
        self.assertIn('data-ic-primitive="rough-overlay"', overlay)

    @unittest.skipUnless(find_spec("playwright"), "playwright optional")
    def test_ic_xarrows_and_rough_bridge_live_offline_chromium(self):
        from iconcraft.html_engine.browser import detect_browser

        kind, executable = detect_browser()
        if kind == "none" or not executable:
            self.skipTest("local chromium unavailable")

        # Isolate Chromium socket activity in a subprocess so tools/offline_check.py audit hook stays clean
        if os.environ.get("ICONCRAFT_BROWSER_TEST_CHILD") != "1":
            env = dict(os.environ, ICONCRAFT_BROWSER_TEST_CHILD="1")
            cmd = [
                sys.executable,
                "-m",
                "unittest",
                "tests.test_primitives.VendorAndBrowserPrimitivesTests.test_ic_xarrows_and_rough_bridge_live_offline_chromium",
            ]
            proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, msg=f"Chromium child failed:\n{proc.stdout}\n{proc.stderr}")
            return

        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as tmp:
            html_path = Path(tmp) / "connectors.html"
            overlay_html = render_rough_overlay(
                container_selector="#board",
                elements=[
                    {"kind": "rectangle", "target": "#box-a", "pad": 6, "stroke": "var(--brand-primary)", "strokeWidth": 2.2},
                    {"kind": "arrow", "from": "#box-c", "to": "#box-d", "stroke": "var(--brand-secondary)", "bow": 0.25},
                ],
                include_script=True,
            )
            html_doc = f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    :root {{ --brand-primary: #2563eb; --brand-secondary: #7c3aed; }}
    body {{ margin: 0; padding: 24px; background: #fff; font-family: sans-serif; }}
    #board {{ position: relative; width: 760px; height: 340px; }}
    .box {{ position: absolute; width: 140px; height: 64px; border: 1px solid #cbd5e1; border-radius: 10px;
            display: flex; align-items: center; justify-content: center; background: #f8fafc; }}
    #box-a {{ left: 30px; top: 30px; }}
    #box-b {{ left: 340px; top: 40px; }}
    #box-c {{ left: 40px; top: 210px; }}
    #box-d {{ left: 360px; top: 220px; }}
  </style>
  {xarrows_runtime_tags()}
</head>
<body>
  <div id="board" data-ic-xarrows-root="1">
    <div id="box-a" class="box">网关 Gateway</div>
    <div id="box-b" class="box">引擎 Engine</div>
    <div id="box-c" class="box">渲染 Render</div>
    <div id="box-d" class="box">交付 Export</div>
    {xarrow_tag("#box-a", "#box-b", path="smooth", grad_to="var(--brand-secondary)", label="数据同步Sync")}
    {xarrow_tag("#box-a", "#box-d", path="grid", dash=True, label="异步调度")}
    {xarrow_tag("#box-b", "#box-d", path="perfect", head="stealth")}
    {overlay_html}
  </div>
</body>
</html>"""
            html_path.write_text(html_doc, encoding="utf8")

            blocked: list[str] = []
            errors: list[str] = []
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=executable,
                    headless=True,
                    args=["--disable-gpu", "--no-first-run", "--host-resolver-rules=MAP * ~NOTFOUND"],
                )
                page = browser.new_page(viewport={"width": 900, "height": 500}, offline=True, java_script_enabled=True)
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.route(
                    "**/*",
                    lambda r: r.continue_() if r.request.url.startswith(("file://", "data:")) else (blocked.append(r.request.url), r.abort()),
                )
                page.goto(html_path.as_uri(), wait_until="load")
                page.wait_for_selector("html[data-ic-xarrows-ready='1']", timeout=5000)
                page.wait_for_selector("svg[data-ic-rough-ready='1']", timeout=5000)
                metrics = page.evaluate(
                    """() => ({
                        xarrowGroups: document.querySelectorAll("svg[data-ic-xarrows-layer='1'] g[data-ic-primitive='xarrow']").length,
                        xarrowPaths: document.querySelectorAll("svg[data-ic-xarrows-layer='1'] path").length,
                        roughChildren: document.querySelectorAll("svg[data-ic-rough-ready='1'] > *").length,
                        firstStroke: document.querySelector("svg[data-ic-rough-ready='1'] path")?.getAttribute("stroke") || "",
                    })"""
                )
                browser.close()

            self.assertEqual(blocked, [])
            self.assertEqual(errors, [])
            self.assertEqual(metrics["xarrowGroups"], 3)
            self.assertGreaterEqual(metrics["xarrowPaths"], 3)
            self.assertGreaterEqual(metrics["roughChildren"], 2)
            # Verified CSS variable var(--brand-primary) was resolved to hex!
            self.assertEqual(metrics["firstStroke"].lower(), "#2563eb")


if __name__ == "__main__":
    unittest.main()
