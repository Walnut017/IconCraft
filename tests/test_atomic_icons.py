"""Phase 1 verification: zero-hardcode atomic icon styles, multi-point true gradient check, and kit CLI."""
from importlib.util import find_spec
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from iconcraft.assets import render_asset
from iconcraft.catalog import Catalog, Problem, validate_svg_v2
from iconcraft.html_engine.browser import detect_browser
from iconcraft.styles.presets import ICONS, STYLES
from iconcraft.tokens.color import lch
from iconcraft.tokens.system import get_theme


def cli(*args):
    return subprocess.check_output([sys.executable, "-m", "iconcraft", *args], encoding="utf8")


class AtomicIcons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = Catalog()

    def test_theme_matrix_zero_hardcode(self):
        for style in ICONS:
            color_sets = set()
            for name in STYLES:
                svg = render_asset(self.cat, "lucide/rocket", name, style)
                root = validate_svg_v2(svg)
                self.assertEqual(root.get("viewBox"), "0 0 64 64")
                self.assertNotRegex(svg.upper(), r"#(20375C|E37036|30244C)")
                self.assertNotIn("style=", svg)
                colors = frozenset(re.findall(r'="(#[0-9A-Fa-f]{6})"', svg))
                color_sets.add(colors)
                t = get_theme(name)
                for gradient in root.findall(".//{*}linearGradient"):
                    self.assertTrue({"x1", "y1", "x2", "y2"} <= gradient.attrib.keys())
                if style == "gradient-stroke":
                    g = root.find(".//{*}linearGradient")
                    self.assertEqual(g.get("gradientUnits"), "userSpaceOnUse")
                    self.assertEqual(g.get("x2"), "24")
                if style == "gradient-badge":
                    self.assertIn(t.ink_on_accent, colors)
                    self.assertTrue(set(t.hero_gradient_stops) <= colors)
                if style == "editorial-ink":
                    self.assertIn(t.accent_highlight, colors)
                if style == "glass-pill":
                    self.assertIn(t.brand_primary, colors)
                if style == "sticker-pop":
                    self.assertIn("rotate(-3 ", svg)
            if style in ("glass-pill", "editorial-ink", "sticker-pop", "gradient-badge"):
                self.assertEqual(len(color_sets), 8, style)

    def test_catalog_all_packs_and_slots(self):
        self.assertGreaterEqual(len(self.cat.assets), 20000)
        # Verify all 128 M0 paired core icons + 12 stratified icons from every super pack
        sample_uids = list(self.cat.icons.keys())
        for pack_id, keys in self.cat.assets._lazy_keys.items():
            step = max(1, len(keys) // 12)
            sample_uids.extend(f"{pack_id}/{k}" for k in keys[::step][:12])
        for uid in sample_uids:
            for style in ICONS:
                validate_svg_v2(render_asset(self.cat, uid, style=style))
        svg = render_asset(self.cat, "lucide/layers")
        self.assertEqual(svg, render_asset(self.cat, "lucide/layers"))
        validate_svg_v2("<svg>" + svg + render_asset(self.cat, "lucide/layers", slot="second") + "</svg>")
        with self.assertRaises(Problem):
            render_asset(self.cat, "../unknown")

    def test_cli_asset_and_kit_attribution(self):
        snippet = cli(
            "asset", "lucide/sparkles", "--theme", "linear-dark",
            "--style", "glass-pill", "--size", "64", "--format", "svg-snippet",
        )
        validate_svg_v2(snippet)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "icons"
            cli(
                "kit", "--icons", "lucide/shield-check", "iconpark/blockchain", "remix-fill/bank-card", "outline/truck",
                "--brand", "#0EA5E9", "--out", str(out),
            )
            manifest = json.loads((out / "kit_manifest.json").read_bytes())
            self.assertEqual(manifest["icons"][0]["sources"], ["lucide/shield-check"])
            self.assertIn("#0EA5E9", (out / "tokens.css").read_text("utf8"))
            for family in ("lucide", "iconpark", "remix-fill", "outline"):
                self.assertIn(self.cat.notices[family], (out / "ATTRIBUTION.md").read_text("utf8"))
            for item in manifest["icons"]:
                validate_svg_v2((out / item["svg"]).read_text("utf8"))

    @unittest.skipUnless(
        find_spec("PIL") and (find_spec("resvg_py") or find_spec("playwright")),
        "optional PNG renderer",
    )
    def test_transparent_kit_and_true_gradient_pixels(self):
        if not find_spec("resvg_py") and detect_browser()[0] == "none":
            self.skipTest("local browser unavailable")
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "kit"
            cli(
                "kit", "--icons", "lucide/cpu", "lucide/layers", "lucide/rocket", "lucide/shield-check",
                "--theme", "xiaohongshu-pop", "--style", "gradient-badge",
                "--out", str(out), "--png",
            )
            pngs = sorted(out.glob("*.png"))
            self.assertEqual(len(pngs), 8)
            for path in pngs:
                with Image.open(path) as im:
                    width = 128 if "@2x" in path.name else 192
                    self.assertEqual(im.size, (width, width))
                    self.assertEqual(im.mode, "RGBA")
                    self.assertEqual(im.getpixel((0, 0))[3], 0)
                    # Multi-point gradient check across top-left vs bottom-right inside squircle
                    p_tl = im.getpixel((int(width * 0.24), int(width * 0.24)))
                    p_br = im.getpixel((int(width * 0.76), int(width * 0.76)))
                    self.assertEqual(p_tl[3], 255)
                    self.assertEqual(p_br[3], 255)
                    delta = sum(abs(a - b) for a, b in zip(p_tl[:3], p_br[:3]))
                    self.assertGreater(delta, 18, f"Expected true gradient variation in {path.name}, got {p_tl} vs {p_br}")
                    # Verify bright peach-coral chroma retention (not muddy brown)
                    hex_tl = "#%02X%02X%02X" % p_tl[:3]
                    self.assertGreater(p_tl[0], 220)
                    self.assertGreater(lch(hex_tl)[1], 0.11)
