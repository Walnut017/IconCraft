"""Stage 2–4 tests: unified DesignRegistry & tree-shaking ResourceBundle."""
from __future__ import annotations

import unittest

from iconcraft.registry import DesignRegistry, ResourceBundle, get_registry, reset_registry


class DesignRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        reset_registry()
        cls.reg = get_registry()

    def test_verify_all_and_summary_counts(self):
        self.assertIsInstance(self.reg, DesignRegistry)
        v = self.reg.verify_all()
        self.assertTrue(v["ok"], msg=f"Errors: {v['errors']}")
        self.assertGreaterEqual(v["locked_files"], 32)
        self.assertEqual(v["locked_fonts"], 17)
        self.assertEqual(v["vendor_bundles"], 4)
        self.assertEqual(v["shapes"], 18)
        self.assertEqual(v["components"], 18)

        s = self.reg.summary()
        self.assertEqual(s["icons"], 21393)
        self.assertEqual(s["icon_packs"], 10)
        self.assertEqual(s["fonts"], 17)
        self.assertEqual(s["font_modes"], 9)
        self.assertEqual(s["themes"], 10)
        self.assertEqual(s["shapes"], 18)
        self.assertEqual(s["charts"], 7)
        self.assertEqual(s["export_presets"], 7)
        self.assertEqual(s["components"], 18)
        self.assertEqual(s["css_layers"], 3)
        self.assertEqual(s["lint_rules"], 24)
        self.assertEqual(s["archetypes"], 14)
        self.assertEqual(s["art_directions"], 8)
        self.assertEqual(s["arrows"], 6)
        self.assertEqual(s["xarrow_paths"], 4)
        self.assertEqual(s["annotations"], 15)
        self.assertEqual(s["vendor_bundles"], 4)

    def test_list_resources_filters(self):
        all_res = self.reg.list_resources()
        for key in ("shapes", "charts", "presets", "components", "arrows", "annotations", "fonts", "font_modes", "themes", "colors", "vendor", "icon_packs"):
            self.assertIn(key, all_res)

        seals = self.reg.list_resources("shapes", category="seal")["shapes"]
        self.assertEqual({x["id"] for x in seals}, {"seal/zhuwen", "seal/baiwen"})

        charts = self.reg.list_resources("charts")["charts"]
        self.assertEqual({x["id"] for x in charts}, {"bar", "line", "donut", "gauge", "radar", "heatmap", "funnel"})

        presets = self.reg.list_resources("presets")["presets"]
        self.assertEqual(len(presets), 7)

        disp_comps = self.reg.list_resources("components", category="display")["components"]
        self.assertEqual(len(disp_comps), 6)

        rough_anns = self.reg.list_resources("annotations", category="rough")["annotations"]
        self.assertEqual(len(rough_anns), 8)
        fh_anns = self.reg.list_resources("annotations", category="freehand")["annotations"]
        self.assertEqual(len(fh_anns), 7)

    def test_describe_all_prefixes(self):
        checks = [
            ("shape:bg/waves-hero", "shape"),
            ("chart:bar", "chart"),
            ("preset:slide-16x9", "preset"),
            ("component:display/magic-card", "component"),
            ("arrow:orthogonal", "arrow"),
            ("annotation:freehand-circle", "annotation"),
            ("annotation:rough-rectangle", "annotation"),
            ("theme:weibei-ink", "theme"),
            ("font:lxgw-wenkai", "font"),
            ("font:noto-sans-sc", "font"),
            ("mode:gov-official", "font_mode"),
            ("color:indigo", "color"),
            ("vendor:ic-xarrows.js.gz", "vendor"),
            ("lucide/cpu", "icon"),
        ]
        for rid, expected_kind in checks:
            info = self.reg.describe(rid)
            self.assertEqual(info["kind"], expected_kind)
            self.assertIn("python_usage", info)

        with self.assertRaises(KeyError):
            self.reg.describe("shape:nonexistent-shape")

    def test_bilingual_unified_search(self):
        res_wave = self.reg.search("wave")
        self.assertTrue(any(m["id"].startswith("bg/waves") for m in res_wave["matches"]))

        res_funnel = self.reg.search("漏斗")
        self.assertTrue(any(m["kind"] == "chart" and m["id"] == "funnel" for m in res_funnel["matches"]))

        res_zh_seal = self.reg.search("印章")
        res_zhuwen = self.reg.search("zhuwen")
        self.assertTrue(any(m["id"] == "seal/zhuwen" for m in res_zhuwen["matches"]))
        self.assertIsInstance(res_zh_seal["icons"], list)

        res_magic = self.reg.search("magic", kind="component")
        self.assertTrue(any(m["id"] == "display/magic-card" for m in res_magic["matches"]))

        res_wb = self.reg.search("weibei")
        self.assertTrue(any(m["kind"] == "theme" and m["id"] == "weibei-ink" for m in res_wb["matches"]))

        res_icon = self.reg.search("server", kind="icons")
        self.assertGreaterEqual(len(res_icon["icons"]), 1)

    def test_resolve_bundle_tree_shaking(self):
        # 1. Minimal bundle: NO vendor JS scripts, NO unrelated font faces, NO unrequested component CSS
        b1 = self.reg.resolve_bundle(
            theme="gov-redhead",
            icons=["server", "lucide/cpu"],
            shapes=["seal/zhuwen"],
            include_xarrows=False,
            include_rough=False,
        )
        self.assertIsInstance(b1, ResourceBundle)
        self.assertEqual(b1.font_mode, "gov-official")
        self.assertIn("IC-zhuque-fangsong", b1.css)
        self.assertNotIn("IC-zcool-kuaile", b1.css)
        self.assertEqual(b1.component_css, "")
        self.assertEqual(b1.vendor_tags, "")
        self.assertEqual(len(b1.icons), 2)
        self.assertIn("seal/zhuwen", b1.shapes)
        self.assertIn(b1.theme.brand_primary, b1.shapes["seal/zhuwen"])
        self.assertIn("<style", b1.render_head())

        # 2. Component tree-shaking: requesting ui/card only emits ui-base CSS (not prose/display)
        b_ui = self.reg.resolve_bundle(theme="apple-minimal", components=["ui/card"])
        self.assertEqual(b_ui.component_layers, ("ui-base",))
        self.assertIn(".ic-card", b_ui.component_css)
        self.assertNotIn(".ic-prose-gov", b_ui.component_css)
        self.assertNotIn(".ic-magic-card", b_ui.component_css)
        self.assertIn("data-ic-components=\"ui-base\"", b_ui.render_head())

        # 3. Interactive bundle: requests xarrows + rough annotation -> emits both vendor script tags
        b2 = self.reg.resolve_bundle(
            theme="weibei-ink",
            annotations=["rough-rectangle"],
            include_xarrows=True,
        )
        self.assertIn("ic-xarrows", b2.vendor_tags)
        self.assertIn("rough", b2.vendor_tags)


if __name__ == "__main__":
    unittest.main()
