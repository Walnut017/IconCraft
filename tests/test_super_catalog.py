"""Super offline catalog tests: 5 libraries (21,000+ icons), multi-weight search, Chinese IconPark metadata, and cold latency."""
import time
import unittest

from iconcraft.assets import render_asset
from iconcraft.catalog import Catalog, validate_svg_v2
from iconcraft.search import rank


class SuperCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t0 = time.perf_counter()
        cls.cat = Catalog()
        cls.init_ms = (time.perf_counter() - t0) * 1000.0

    def test_five_libraries_and_scale(self):
        expected = {
            "lucide", "phosphor", "phosphor-regular", "phosphor-fill", "phosphor-thin",
            "tabler-outline", "tabler-filled", "remix-line", "remix-fill", "iconpark",
        }
        self.assertEqual(set(self.cat.packs.keys()), expected)
        self.assertNotIn("outline", self.cat.packs)
        self.assertNotIn("duotone", self.cat.packs)
        self.assertEqual(len(self.cat.assets), 21393)
        self.assertLess(self.init_ms, 1500.0, f"Catalog init too slow: {self.init_ms:.1f}ms")

    def test_cross_library_bilingual_and_weight_search(self):
        # Chinese enterprise queries hit ByteDance IconPark and multi-library packs cleanly
        for query in ("区块链", "仪表盘", "数据", "数据库", "人工智能", "钱包"):
            res = rank(self.cat, query, family="all", top=8)
            self.assertTrue(res["candidates"], f"No results for {query}")

        # English cross-library search returns multiple distinct packs
        res_en = rank(self.cat, "database", family="all", top=10)
        packs_found = {c["pack"] for c in res_en["candidates"]}
        self.assertGreaterEqual(len(packs_found), 4, packs_found)

        # Multi-weight filtering works accurately
        for weight in ("outline", "duotone", "filled", "thin"):
            rw = rank(self.cat, "chart", family="all", weight=weight, top=6)
            self.assertTrue(rw["candidates"], f"Empty weight search: {weight}")
            for hit in rw["candidates"]:
                self.assertEqual(hit["weight"], weight)

    def test_iconpark_48x48_renders_and_scales_cleanly(self):
        svg = render_asset(self.cat, "iconpark/blockchain", theme="linear-dark", style="glass-pill", size=64)
        validate_svg_v2(svg)
        self.assertIn("scale(", svg)
        # Ensure 48x48 scaling isn't mistakenly divided by 256
        self.assertNotIn("scale(0.1", svg)
