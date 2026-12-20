"""Stage 1 verification: Three-tier Design Tokens (Open Props + Radix 12-step + Open Color + OKLCH) and tamper locking."""
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest

from iconcraft.catalog import Problem
from iconcraft.fonts import FontVault
from iconcraft.tokens.color import contrast_ratio
from iconcraft.tokens.gradients import min_gradient_contrast
from iconcraft.tokens.primitives import (
    categorical_palette,
    emit_primitives_css,
    get_open_color,
    get_open_props,
    get_radix_scale,
    list_color_scales,
)
from iconcraft.tokens.serialize import css
from iconcraft.tokens.system import RECIPES, derive_theme, get_theme

ROOT = Path(__file__).resolve().parents[1]
DESIGN_SYSTEM = ROOT / "design_system"
HEX_RE = re.compile(r"^#[0-9A-F]{6}$")


class DesignTokensV3Tests(unittest.TestCase):
    def test_open_props_primitives_and_concrete_shadows(self):
        op = get_open_props()
        for group in ("space", "radius", "border_size", "ratio", "font_size", "font_lineheight", "font_letterspacing", "layer", "ease", "shadow", "shadow_dark"):
            self.assertTrue(op[group], f"Empty Open Props group: {group}")
        light_css = emit_primitives_css(dark=False)
        dark_css = emit_primitives_css(dark=True)
        for text in (light_css, dark_css):
            self.assertIn("--space-3:", text)
            self.assertIn("--radius-2:", text)
            self.assertIn("--shadow-3:", text)
            self.assertIn("--ratio-golden:", text)
            # Shadow vars must be concrete (never dangling var(--shadow-color))
            self.assertNotIn("var(--shadow-color)", text)
            self.assertNotIn("var(--shadow-strength", text)
        self.assertNotEqual(light_css, dark_css)

    def test_radix_12_step_and_open_color_palettes(self):
        info = list_color_scales()
        self.assertEqual(len(info["radix_scales"]), 31)
        self.assertEqual(len(info["open_color_hues"]), 13)
        for hue in info["radix_scales"]:
            for dark in (False, True):
                scale = get_radix_scale(hue, dark=dark)
                self.assertEqual(set(scale.keys()), {str(i) for i in range(1, 13)})
                for hex_val in scale.values():
                    self.assertRegex(hex_val, HEX_RE)
        for hue in info["open_color_hues"]:
            steps = get_open_color(hue)
            self.assertEqual(len(steps), 10)
            for hex_val in steps:
                self.assertRegex(hex_val, HEX_RE)
        self.assertEqual(len(categorical_palette(6, dark=False)), 6)
        self.assertEqual(len(categorical_palette(8, dark=True)), 8)

    def test_ten_themes_and_three_tier_serialization(self):
        self.assertEqual(len(RECIPES), 10)
        self.assertIn("weibei-ink", RECIPES)
        self.assertIn("gov-redhead", RECIPES)
        for name in RECIPES:
            t = get_theme(name)
            self.assertEqual(len(t.neutral_scale), 12)
            self.assertEqual(len(t.data_palette), 6)
            self.assertTrue(t.required_fonts)
            self.assertEqual(len({t.ink_primary, t.ink_secondary, t.ink_muted}), 3)
            for bg_name in ("canvas_bg", "surface_bg", "surface_elevated", "surface_tinted"):
                bg = getattr(t, bg_name)
                for ink_name in ("ink_primary", "ink_secondary", "ink_muted", "ink_muted_on_canvas"):
                    ratio = contrast_ratio(getattr(t, ink_name), bg)
                    self.assertGreaterEqual(ratio, 4.5, f"{name}: {ink_name} on {bg_name} = {ratio:.2f}")
            self.assertGreaterEqual(min_gradient_contrast(t.ink_on_accent, list(t.hero_gradient_stops)), 4.5)

        custom = derive_theme("#0EA5E9", "weibei-ink", font_mode="calligraphy-editorial")
        self.assertEqual(custom.font_mode, "calligraphy-editorial")
        self.assertIn("IC-honglei-xingshu", custom.font_display)
        rendered_css = css(custom)
        self.assertIn("@font-face", rendered_css)
        self.assertIn("--space-4:", rendered_css)
        self.assertIn("--neutral-1:", rendered_css)
        self.assertIn("--data-0:", rendered_css)
        self.assertIn("--brand-primary: #0EA5E9;", rendered_css)

    def test_tamper_detection_against_manifest_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy_ds = Path(tmp) / "design_system"
            shutil.copytree(DESIGN_SYSTEM / "tokens", copy_ds / "tokens")
            shutil.copytree(DESIGN_SYSTEM / "fonts" / "inter", copy_ds / "fonts" / "inter")
            shutil.copy2(DESIGN_SYSTEM / "fonts" / "registry.json", copy_ds / "fonts" / "registry.json")
            lock_data = json.loads((DESIGN_SYSTEM / "manifest.lock.json").read_text("utf8"))
            # Scope lock to copied files + inter pack
            scoped_lock = {
                "schema_version": 1,
                "files": {k: v for k, v in lock_data["files"].items() if k.startswith(("tokens/", "fonts/"))},
                "fonts": {"inter": lock_data["fonts"]["inter"]},
            }
            (copy_ds / "manifest.lock.json").write_text(json.dumps(scoped_lock), encoding="utf8")

            vault = FontVault(copy_ds)
            self.assertEqual(vault.verify_all()["locked_fonts"], 1)

            # Tamper font.css and expect Problem("INTEGRITY")
            font_css = copy_ds / "fonts" / "inter" / "font.css"
            font_css.write_text(font_css.read_text("utf8") + "\n/* tampered */\n", encoding="utf8")
            vault._verified_fonts.clear()
            with self.assertRaises(Problem) as ctx:
                vault.verify_font_pack("inter")
            self.assertEqual(ctx.exception.code, "INTEGRITY")
