"""Stage 1–4 CLI verification: doctor, catalog, bundle, export, lint, diagram."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-S", "-m", "iconcraft", *args],
        cwd=ROOT,
        text=True,
        encoding="utf8",
        capture_output=True,
        check=check,
    )


class CliV3Tests(unittest.TestCase):
    def test_doctor_and_catalog_subcommands(self):
        doc = json.loads(run_cli("doctor").stdout)
        self.assertEqual(doc["icons"], 21393)
        self.assertTrue(doc["design_system"]["lock_verified"])
        self.assertEqual(doc["design_system"]["themes"], 10)
        self.assertEqual(doc["design_system"]["fonts"], 17)
        self.assertEqual(doc["design_system"]["font_modes"], 9)
        self.assertEqual(doc["design_system"]["charts"], 7)
        self.assertEqual(doc["design_system"]["export_presets"], 7)
        self.assertEqual(doc["design_system"]["lint_rules"], 24)
        self.assertEqual(doc["design_system"]["archetypes"], 14)
        self.assertEqual(doc["design_system"]["art_directions"], 8)
        self.assertEqual(doc["design_system"]["radix_scales"], 31)
        self.assertEqual(doc["design_system"]["open_color_hues"], 13)

        icons = json.loads(run_cli("catalog", "icons", "增长飞轮").stdout)
        self.assertEqual(icons["status"], "SUGGESTED")
        self.assertTrue(icons["candidates"])

        excl = run_cli("catalog", "icons", "禁止回收", check=False)
        self.assertEqual(excl.returncode, 3)
        self.assertEqual(json.loads(excl.stdout)["status"], "EXCLUDED")

        fonts = json.loads(run_cli("catalog", "fonts", "--category", "weibei-monument").stdout)
        self.assertEqual({f["id"] for f in fonts["fonts"]}, {"canger-bangshu", "jiangxi-zhuokai"})

        modes = json.loads(run_cli("catalog", "font-modes").stdout)
        self.assertEqual(len(modes["modes"]), 9)
        gov_mode = json.loads(run_cli("catalog", "font-modes", "--mode", "gov-official").stdout)
        self.assertIn("IC-zhuque-fangsong", gov_mode["body_stack"])

        themes = json.loads(run_cli("catalog", "themes").stdout)
        self.assertEqual(len(themes["themes"]), 10)
        derived = json.loads(
            run_cli(
                "catalog", "themes", "--brand", "#10B981",
                "--mood", "weibei-ink", "--font-mode", "calligraphy-editorial",
            ).stdout
        )
        self.assertEqual(derived["brand_primary"], "#10B981")
        self.assertEqual(derived["font_mode"], "calligraphy-editorial")

        css_out = run_cli("catalog", "themes", "--theme", "gov-redhead", "--format", "css").stdout
        self.assertIn("IC-zhuque-fangsong", css_out)
        self.assertIn("--neutral-12:", css_out)

        pptx_xml = run_cli("catalog", "themes", "--theme", "weibei-ink", "--format", "pptx-theme").stdout
        ET.fromstring(pptx_xml)

        radix = json.loads(run_cli("catalog", "colors", "--system", "radix", "--hue", "indigo", "--dark").stdout)
        self.assertEqual(len(radix["radix"]), 12)
        oc = json.loads(run_cli("catalog", "colors", "--system", "open-color").stdout)
        self.assertEqual(len(oc["open_color"]["categorical_6"]), 6)

        prims_css = run_cli("catalog", "primitives", "--group", "shadow", "--format", "css").stdout
        self.assertIn("--shadow-3:", prims_css)
        prims_json = json.loads(run_cli("catalog", "primitives", "--group", "ratio").stdout)
        self.assertEqual(prims_json["golden"], "1.6180/1")

    def test_legacy_removed_commands_fail_cleanly(self):
        for old_cmd in ("plan", "render", "craft", "art", "themes", "palette"):
            res = run_cli(old_cmd, check=False)
            self.assertNotEqual(res.returncode, 0, old_cmd)

    def test_stage2_doctor_and_catalog_commands(self):
        doc = json.loads(run_cli("doctor").stdout)
        ds = doc["design_system"]
        self.assertTrue(ds["lock_verified"])
        self.assertTrue(ds["vendor_verified"])
        self.assertEqual(ds["shapes"], 18)
        self.assertEqual(ds["arrows"], 6)
        self.assertEqual(ds["xarrow_paths"], 4)
        self.assertEqual(ds["annotations"], 15)
        self.assertEqual(ds["vendor_bundles"], 4)

        shapes_list = json.loads(run_cli("catalog", "shapes").stdout)
        self.assertEqual(len(shapes_list["shapes"]), 18)

        preview_svg = run_cli("catalog", "shapes", "--preview", "seal/zhuwen", "--primary", "#B91C1C").stdout
        self.assertIn("<svg", preview_svg)
        self.assertIn("#B91C1C", preview_svg)

        arrows_info = json.loads(run_cli("catalog", "arrows").stdout)
        self.assertEqual(len(arrows_info["arrows"]), 6)

        fh_info = json.loads(run_cli("catalog", "annotations", "--engine", "freehand").stdout)
        self.assertEqual(len(fh_info["annotations"]), 7)

        search_res = json.loads(run_cli("catalog", "search", "wave").stdout)
        self.assertTrue(any(m["id"].startswith("bg/waves") for m in search_res["matches"]))

        desc = json.loads(run_cli("catalog", "describe", "shape:bg/waves-hero").stdout)
        self.assertEqual(desc["kind"], "shape")
        self.assertIn("python_usage", desc)

    def test_stage3_and_stage4_cli_commands(self):
        doc = json.loads(run_cli("doctor").stdout)
        ds = doc["design_system"]
        self.assertEqual(ds["components"], 18)
        self.assertEqual(ds["css_layers"], 3)
        self.assertEqual(ds["lint_rules"], 24)
        self.assertEqual(ds["charts"], 7)
        self.assertEqual(ds["export_presets"], 7)
        self.assertEqual(ds["locked_files"], 41)
        self.assertEqual(ds["media"], 9)
        self.assertEqual(ds["diagram_types"], 8)
        self.assertEqual(ds["mcp_tools"], 17)
        self.assertEqual(ds["agent_targets"], 5)

        comps = json.loads(run_cli("catalog", "components").stdout)
        self.assertEqual(len(comps["components"]), 18)

        charts = json.loads(run_cli("catalog", "charts").stdout)
        self.assertEqual(len(charts["charts"]), 7)
        radar_svg = run_cli("catalog", "charts", "--preview", "radar", "--theme", "linear-dark").stdout
        self.assertIn('data-ic-primitive="chart/radar"', radar_svg)

        presets = json.loads(run_cli("catalog", "presets").stdout)
        self.assertEqual(len(presets["presets"]), 7)

        src = json.loads(run_cli("catalog", "components", "--source", "display/magic-card").stdout)
        self.assertIn(".ic-magic-card", src["css"])
        self.assertIn("html_template", src)

        head_html = run_cli(
            "bundle",
            "--theme", "weibei-ink",
            "--components", "ui/card", "display/stamp-title",
            "--shapes", "seal/zhuwen",
            "--format", "head-html",
        ).stdout
        self.assertIn("data-ic-bundle=\"weibei-ink\"", head_html)
        self.assertIn("data-ic-components=\"ui-base,display\"", head_html)

        with tempfile.TemporaryDirectory() as tmp:
            clean_p = Path(tmp) / "clean.html"
            clean_p.write_text(
                f"<!doctype html><html><head><meta charset='utf-8'>{head_html}</head>"
                "<body style='background:var(--canvas-bg);color:var(--ink-primary);'>"
                "<article class='ic-card'><h3>OK</h3></article></body></html>",
                encoding="utf8",
            )
            ok_res = run_cli("lint", str(clean_p), "--strict")
            self.assertEqual(ok_res.returncode, 0)

            bad_p = Path(tmp) / "bad.html"
            bad_p.write_text(
                "<!doctype html><html><head><link href='https://fonts.googleapis.com/css2?family=Inter'></head>"
                "<body><p style='color:#cbd5e1;background:#ffffff;'>bad</p></body></html>",
                encoding="utf8",
            )
            bad_res = run_cli("lint", str(bad_p), "--strict", "--format", "json", check=False)
            self.assertEqual(bad_res.returncode, 3)
            bad_json = json.loads(bad_res.stdout)
            self.assertFalse(bad_json["ok"])
            rules = {i["rule"] for i in bad_json["issues"]}
            self.assertTrue({"IC002", "IC005", "IC012"} <= rules)

            # Stage 4 export CLI offline formats (html, portable-html, wechat-html)
            spec_p = Path(tmp) / "spec.json"
            spec_p.write_text(
                json.dumps({
                    "title": "CLI 导出验证",
                    "preset": "wechat-article",
                    "theme": "apple-minimal",
                    "blocks": [
                        {"type": "card", "title": "卡片标题", "body": "内容正常展示"},
                        {"type": "chart", "chart": "bar", "categories": ["A", "B"], "values": [24, 68]},
                    ],
                }, ensure_ascii=False),
                encoding="utf8",
            )
            exp_dir = Path(tmp) / "exported"
            exp_res = json.loads(
                run_cli(
                    "export", str(spec_p), "--out", str(exp_dir),
                    "--formats", "html", "portable-html", "wechat-html",
                ).stdout
            )
            self.assertTrue(exp_res["ok"])
            self.assertTrue((exp_dir / "index.html").is_file())
            self.assertTrue((exp_dir / "portable.html").is_file())
            self.assertTrue((exp_dir / "wechat.html").is_file())
