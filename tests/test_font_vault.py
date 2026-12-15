"""Stage 1 & Stage 4 verification: 17 bundled Chinese/Latin font packs (with variable Noto Sans/Serif SC & Bold WenKai), 9 Typography Modes, offline @font-face loading, and OS/user discovery."""
from importlib.util import find_spec
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from iconcraft.fonts import FontVault, get_vault
from iconcraft.html_engine.browser import detect_browser

ROOT = Path(__file__).resolve().parents[1]
DESIGN_SYSTEM = ROOT / "design_system"
URL_RE = re.compile(r"url\(\s*'(\./[^']+)'\s*\)")


class FontVaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vault = get_vault()

    def test_all_17_fonts_locked_and_strictly_offline(self):
        self.assertEqual(len(self.vault.fonts), 17)
        self.assertEqual(len(self.vault.categories), 9)
        self.assertEqual(len(self.vault.modes), 9)
        verified = self.vault.verify_all()
        self.assertEqual(verified["locked_fonts"], 17)
        self.assertGreaterEqual(verified["locked_files"], 32)

        # Stage 4 multi-weight CJK variable & bold guarantees
        noto_sans = self.vault.fonts["noto-sans-sc"]
        self.assertTrue(noto_sans["variable"])
        self.assertEqual(noto_sans["weight_range"], "100 900")
        noto_serif = self.vault.fonts["noto-serif-sc"]
        self.assertTrue(noto_serif["variable"])
        self.assertEqual(noto_serif["weight_range"], "200 900")
        wenkai = self.vault.fonts["lxgw-wenkai"]
        self.assertIn(400, wenkai["weights"])
        self.assertIn(700, wenkai["weights"])

        for fid, meta in self.vault.fonts.items():
            fdir = DESIGN_SYSTEM / "fonts" / fid
            css_text = (fdir / "font.css").read_text("utf8")
            self.assertIn(f"'{meta['css_family']}'", css_text)
            self.assertNotIn("http://", css_text)
            self.assertNotIn("https://", css_text)
            urls = URL_RE.findall(css_text)
            self.assertTrue(urls, fid)
            for rel in urls:
                self.assertTrue((fdir / rel.removeprefix("./")).is_file(), (fid, rel))
            if meta["script"] == "cjk":
                self.assertGreater(css_text.count("unicode-range:"), 10, fid)

        # Ensure zero external HTTP URLs exist anywhere in design_system/
        for path in DESIGN_SYSTEM.rglob("*"):
            if path.is_file() and path.suffix.lower() in (".json", ".css"):
                txt = path.read_text("utf8")
                self.assertNotIn("http://", txt, str(path))
                self.assertNotIn("https://", txt, str(path))

    def test_modes_slot_overrides_and_user_font_discovery(self):
        for mode_id in self.vault.modes:
            spec = self.vault.resolve_mode(mode_id)
            self.assertTrue(spec.required_fonts)
            css_out = self.vault.render_font_face_css(spec.required_fonts)
            self.assertIn("file://", css_out)
            self.assertNotIn("url('./", css_out)

        # Verify Stage 4 updated mode defaults bind multi-weight Noto SC families
        self.assertIn("IC-noto-sans-sc", self.vault.resolve_mode("modern-tech").body_stack)
        self.assertIn("IC-noto-serif-sc", self.vault.resolve_mode("executive-consult").heading_stack)
        self.assertIn("IC-noto-sans-sc", self.vault.resolve_mode("gov-official").heading_stack)
        self.assertIn("IC-noto-serif-sc", self.vault.resolve_mode("magazine-vintage").heading_stack)

        # Override display slot with category or explicit ID
        custom_spec = self.vault.resolve_mode("modern-tech", display_font="weibei-monument", body_font="zhuque-fangsong")
        self.assertIn("IC-canger-bangshu", custom_spec.display_stack)
        self.assertIn("IC-zhuque-fangsong", custom_spec.body_stack)

        # Detect system fonts safely
        sys_fonts = FontVault.detect_system_fonts()
        self.assertEqual(set(sys_fonts.keys()), {"sans", "serif", "fangsong", "kai", "weibei_calligraphy", "mono"})

        # Scan user font directory
        with tempfile.TemporaryDirectory() as tmp:
            ufolder = Path(tmp)
            dummy = ufolder / "MyBrandKai.ttf"
            dummy.write_bytes(b"fake-ttf-bytes")
            found = FontVault.scan_user_fonts(ufolder)
            self.assertIn("user/mybrandkai", found)
            spec = self.vault.resolve_mode("weibei-culture", display_font="user/mybrandkai", user_folder=ufolder)
            self.assertIn("IC-user-mybrandkai", spec.display_stack)
            user_css = self.vault.render_font_face_css(["user/mybrandkai"], user_folder=ufolder)
            self.assertIn("format('truetype')", user_css)
            self.assertIn(dummy.resolve().as_uri(), user_css)

    @unittest.skipUnless(find_spec("playwright"), "playwright optional")
    def test_all_17_fonts_load_offline_in_chromium(self):
        if not os.environ.get("ICONCRAFT_BROWSER_TEST_CHILD"):
            env = dict(os.environ, ICONCRAFT_BROWSER_TEST_CHILD="1")
            subprocess.run(
                [
                    sys.executable, "-m", "unittest",
                    "tests.test_font_vault.FontVaultTests.test_all_17_fonts_load_offline_in_chromium",
                ],
                cwd=ROOT,
                env=env,
                check=True,
                capture_output=True,
            )
            return
        if detect_browser()[0] == "none":
            self.skipTest("local browser unavailable")

        from playwright.sync_api import sync_playwright

        all_ids = list(self.vault.fonts.keys())
        font_css = self.vault.render_font_face_css(all_ids)
        samples = "\n".join(
            f'<p style="font-family:\'{self.vault.fonts[fid]["css_family"]}\', sans-serif; font-size:24px;">'
            f'{self.vault.fonts[fid]["display_name_zh"]} · 华夏山河 2026 Design OS</p>'
            for fid in all_ids
        )
        # Also verify variable & bold Chinese weights explicitly load
        weight_samples = "\n".join([
            '<p style="font-family:\'IC-noto-sans-sc\', sans-serif; font-weight:300;">思源细体 300</p>',
            '<p style="font-family:\'IC-noto-sans-sc\', sans-serif; font-weight:700;">思源粗体 700</p>',
            '<p style="font-family:\'IC-noto-sans-sc\', sans-serif; font-weight:900;">思源特粗 900</p>',
            '<p style="font-family:\'IC-noto-serif-sc\', serif; font-weight:700;">思源宋粗体 700</p>',
            '<p style="font-family:\'IC-lxgw-wenkai\', serif; font-weight:700;">文楷加粗 700</p>',
        ])
        html = (
            "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
            f"<style>{font_css}</style></head><body>{samples}{weight_samples}</body></html>"
        )

        with tempfile.TemporaryDirectory() as tmp:
            page_path = Path(tmp) / "fonts.html"
            page_path.write_text(html, encoding="utf8")

            _kind, executable = detect_browser()
            blocked = []
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=executable,
                    headless=True,
                    args=["--disable-gpu", "--no-first-run", "--host-resolver-rules=MAP * ~NOTFOUND"],
                )
                page = browser.new_page(offline=True, java_script_enabled=True)
                page.route(
                    "**/*",
                    lambda r: r.continue_() if r.request.url.startswith(("file://", "data:")) else (blocked.append(r.request.url), r.abort()),
                )
                page.goto(page_path.as_uri(), wait_until="load")
                font_report = page.evaluate(
                    """async () => {
                        await document.fonts.ready;
                        const loaded = new Set();
                        const weightsByFamily = {};
                        for (const f of document.fonts) {
                            if (f.status === 'loaded') {
                                const fam = f.family.replace(/^['"]|['"]$/g, '');
                                loaded.add(fam);
                                if (!weightsByFamily[fam]) weightsByFamily[fam] = new Set();
                                weightsByFamily[fam].add(String(f.weight));
                            }
                        }
                        return {
                            loadedFamilies: Array.from(loaded),
                            wenkaiWeights: Array.from(weightsByFamily['IC-lxgw-wenkai'] || []),
                            notoSansWeights: Array.from(weightsByFamily['IC-noto-sans-sc'] || []),
                        };
                    }"""
                )
                browser.close()

            self.assertEqual(blocked, [])
            loaded_families = font_report["loadedFamilies"]
            for fid in all_ids:
                fam = self.vault.fonts[fid]["css_family"]
                self.assertIn(fam, loaded_families, f"Font failed to load offline: {fam}")
            self.assertIn("700", font_report["wenkaiWeights"])
            self.assertTrue(any("100 900" in w for w in font_report["notoSansWeights"]))
