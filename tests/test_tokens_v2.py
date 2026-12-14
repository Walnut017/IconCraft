"""Phase 0 verification: 8-dimensional ThemeTokens, anti-muddy OKLCH solver, and palette CLI."""
import json
import math
import subprocess
import sys
import unittest
from xml.etree import ElementTree as ET

from iconcraft.catalog import Problem, namespace_svg_ids, validate_svg_v2
from iconcraft.styles.icon_renderer import Canvas
from iconcraft.tokens.color import contrast_ratio, lch
from iconcraft.tokens.gradients import (
    gradient_coords,
    min_gradient_contrast,
    pick_accessible_ink_smart,
    surface,
)
from iconcraft.tokens.system import RECIPES, derive_theme, get_theme


class TokenTestsV2(unittest.TestCase):
    def check_theme(self, t):
        self.assertEqual(len({t.ink_primary, t.ink_secondary, t.ink_muted}), 3)
        for bg in (
            t.canvas_bg,
            t.surface_bg,
            t.surface_elevated,
            t.surface_tinted,
            *t.subtle_surface_gradient,
        ):
            for ink in (t.ink_primary, t.ink_secondary, t.ink_muted_on_canvas):
                self.assertGreaterEqual(contrast_ratio(ink, bg), 4.5, (t.name, ink, bg))
        self.assertGreaterEqual(contrast_ratio(t.ink_muted, t.surface_bg), 4.5)
        self.assertGreaterEqual(t.type_scale["h1"] / t.type_scale["body"], 2.2)
        self.assertGreaterEqual(min_gradient_contrast(t.ink_on_accent, list(t.hero_gradient_stops)), 4.5)
        for pair in (t.compare_a_tokens, t.compare_b_tokens):
            self.assertGreaterEqual(min_gradient_contrast(pair.ink, list(pair.stops)), 4.5)
        for base, actual in zip((t.brand_primary, t.brand_secondary), t.hero_gradient_stops[::4]):
            self.assertGreaterEqual(lch(actual)[1], 0.78 * lch(base)[1])

    def test_builtin_and_arbitrary_brand_themes(self):
        self.assertEqual(len(RECIPES), 10)
        brands = "FACC15 FF6B8B 34D399 0F3A66 0EA5E9 10B981 E11D48 818CF8 F97316 64748B 000000 FFFFFF".split()
        for name in RECIPES:
            self.check_theme(get_theme(name))
            for h in brands:
                t = derive_theme("#" + h, name)
                self.assertEqual(t.hero_gradient_stops[0], "#" + h)
                self.check_theme(t)

    def test_keep_bright_chroma_and_dark_ink(self):
        for name, first, last, ink in [
            ("xiaohongshu-pop", "#FF6B8B", "#FF9E6D", "#1F172A"),
            ("neo-brutal", "#FDE047", "#FB923C", "#18181B"),
        ]:
            t = get_theme(name)
            self.assertEqual((t.hero_gradient_stops[0], t.hero_gradient_stops[-1], t.ink_on_accent), (first, last, ink))
        with self.assertRaises(ValueError):
            pick_accessible_ink_smart(["#000000", "#FFFFFF"])

    def test_svg_gradients_explicit_and_unmasked(self):
        for angle in (0, 35, 90, 225, -72):
            grad = ET.fromstring(f"<linearGradient {gradient_coords(angle)}/>")
            x, y, u, v = (float(grad.get(key)[:-1]) for key in ("x1", "y1", "x2", "y2"))
            self.assertAlmostEqual(math.cos(math.radians(angle)), (u - x) / math.hypot(u - x, v - y), places=4)
        for name in RECIPES:
            canvas = Canvas(None, name)
            paint_ref, _ = canvas.grad()
            body = f'<rect width="64" height="64" fill="{paint_ref}"/>'
            for svg in (canvas.finish(64, 64, body), surface(list(get_theme(name).hero_gradient_stops))):
                root = validate_svg_v2(namespace_svg_ids(svg, "again"))
                gradients = root.findall(".//{*}linearGradient")
                self.assertTrue(gradients)
                for g in gradients:
                    self.assertTrue({"x1", "x2", "y1", "y2"} <= g.attrib.keys())
                # Verify real url(#...) gradient fill without solid-color style disguise.
                self.assertNotIn("style=", svg)
        for bad in ("fill:url(https://x)", "fill:url(#x);stroke:red", "fill:url(#z)"):
            with self.assertRaises(Problem):
                validate_svg_v2(f'<svg><rect id="x" fill="#abc" style="{bad}"/></svg>')

    def test_catalog_themes_cli(self):
        def run(*args):
            return subprocess.check_output(
                [sys.executable, "-S", "-m", "iconcraft", "catalog", "themes", *args],
                encoding="utf8",
            )

        css_out = run("--theme", "linear-dark", "--format", "css")
        self.assertIn("--ink-primary:", css_out)
        self.assertIn("--hero-gradient:", css_out)
        self.assertIn("--space-3:", css_out)
        self.assertIn("--neutral-1:", css_out)
        self.assertEqual(json.loads(run("--brand", "#0EA5E9"))["brand_primary"], "#0EA5E9")
        xml = run("--brand", "#E11D48", "--mood", "editorial-warm", "--format", "pptx-theme")
        self.assertEqual(ET.fromstring(xml).find(".//{*}accent1/{*}srgbClr").get("val"), "E11D48")
