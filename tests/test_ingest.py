"""Tests for Stage 5 unified user asset ingest, SVG sanitizer, hot-swap discovery, and offline Iconify import."""
from __future__ import annotations

import gzip
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from iconcraft.catalog import Catalog, Problem, validate_svg_v2
from iconcraft.fonts import get_vault
from iconcraft.ingest import (
    import_iconify_json,
    infer_font_weight,
    ingest_directory,
    ingest_font,
    ingest_icon,
    ingest_media,
    ingest_shape,
    list_user_assets,
    remove_user_asset,
    sanitize_svg_for_vault,
)
from iconcraft.media_vault import load_media, load_media_registry
from iconcraft.primitives import load_shape, load_shape_registry
from iconcraft.registry import DesignRegistry
from iconcraft import search as icon_search


_FIGMA_ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
  <style>.st0 { fill: none; stroke: #112233; stroke-width: 2; }</style>
  <defs><linearGradient id="g1"><stop offset="0%" stop-color="#112233"/><stop offset="100%" stop-color="#445566"/></linearGradient></defs>
  <circle class="st0" cx="12" cy="12" r="9"/>
  <path d="M8 12h8" stroke="url(#g1)" stroke-width="2"/>
</svg>
"""

_MINIMAL_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c\x4d\x00\x00\x00\x0bIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
)


class IngestPipelineTest(unittest.TestCase):
    def test_sanitizer_inlines_styles_and_adds_gradient_coords(self) -> None:
        cleaned, meta = sanitize_svg_for_vault(
            _FIGMA_ICON_SVG,
            mode="icon",
            preserve_colors=False,
            provenance_attr=("data-ic-asset", "user/figma-test"),
        )
        self.assertNotIn("<style", cleaned)
        self.assertIn('x1="0%"', cleaned)
        self.assertIn('x2="100%"', cleaned)
        self.assertIn("currentColor", cleaned)
        self.assertEqual(meta["viewBox"], "0 0 24 24")
        validate_svg_v2(cleaned, allow_defs=True)

    def test_sanitizer_rejects_xxe_and_scripts(self) -> None:
        xxe = '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg">&xxe;</svg>'
        with self.assertRaises(Problem):
            sanitize_svg_for_vault(xxe, mode="icon")
        script_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><script>alert(1)</script><circle cx="12" cy="12" r="5"/></svg>'
        cleaned, _ = sanitize_svg_for_vault(script_svg, mode="icon")
        self.assertNotIn("<script", cleaned)

    def test_infer_font_weight(self) -> None:
        self.assertEqual(infer_font_weight("MyFont-Variable"), ("100 900", True))
        self.assertEqual(infer_font_weight("BrandSans-Bold"), (700, False))
        self.assertEqual(infer_font_weight("Editorial-Light"), (300, False))
        self.assertEqual(infer_font_weight("CustomDisplay-600"), (600, False))
        self.assertEqual(infer_font_weight("PlainFont"), (400, False))

    def test_hotswap_user_space_isolation_and_batch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            ic_home = tdir / "ic_home"
            drop = tdir / "drop"
            drop.mkdir()

            good_icon = drop / "spark-mark.svg"
            good_icon.write_text(_FIGMA_ICON_SVG, "utf8")
            bad_icon = drop / "broken.svg"
            bad_icon.write_text("not svg at all <<<", "utf8")

            shape_src = tdir / "badge-ribbon.svg"
            shape_src.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40" viewBox="0 0 120 40">'
                '<rect width="120" height="40" rx="8" fill="#2563EB"/></svg>',
                "utf8",
            )
            font_reg = tdir / "DemoBrand-Regular.woff2"
            font_reg.write_bytes(b"wOF2" + b"\x00" * 64)
            font_bold = tdir / "DemoBrand-Bold.woff2"
            font_bold.write_bytes(b"wOF2" + b"\x01" * 64)

            media_ok = tdir / "swatch.png"
            media_ok.write_bytes(_MINIMAL_PNG)
            media_bad = tdir / "fake.png"
            media_bad.write_bytes(b"NOTAPNG")

            with patch.dict(os.environ, {"ICONCRAFT_HOME": str(ic_home)}):
                batch_rep = ingest_directory(drop, "icon")
                self.assertEqual(batch_rep["imported_count"], 1)
                self.assertEqual(batch_rep["failed_count"], 1)

                rec_s = ingest_shape(shape_src, "ribbon", category="accent", title="Brand Ribbon")
                self.assertEqual(rec_s["id"], "user/ribbon")

                ingest_font(font_reg, "demo-brand", display_name_zh="示例品牌体")
                rec_f = ingest_font(font_bold, "demo-brand", display_name_zh="示例品牌体")
                self.assertEqual(rec_f["weights"], [400, 700])

                rec_m = ingest_media(media_ok, "swatch-png", category="texture", title="Swatch")
                self.assertEqual(rec_m["id"], "user/swatch-png")
                with self.assertRaises(Problem):
                    ingest_media(media_bad, "fake-png")

                # Hot-swap visible across Catalog, search, FontVault, Shapes, Media, Registry
                cat = Catalog()
                self.assertIn("user/spark-mark", cat.icons)
                ranked = icon_search.rank(cat, "spark-mark", family="all", top=5)
                self.assertTrue(any(c["id"] == "user/spark-mark" for c in ranked["candidates"]))

                vault = get_vault()
                uf = vault.scan_user_fonts()
                self.assertIn("user/demo-brand", uf)
                self.assertEqual(uf["user/demo-brand"]["weights"], [400, 700])
                css = vault.render_font_face_css(["user/demo-brand"])
                self.assertIn("font-weight: 400", css)
                self.assertIn("font-weight: 700", css)
                self.assertNotIn("http://", css)

                self.assertIn("user/ribbon", load_shape_registry()["shapes"])
                self.assertIn("data-ic-shape=", load_shape("user/ribbon", primary="#10B981"))

                self.assertIn("user/swatch-png", load_media_registry()["media"])
                raw_m, _ = load_media("user/swatch-png")
                self.assertEqual(raw_m, _MINIMAL_PNG)

                reg = DesignRegistry()
                self.assertTrue(reg.verify_all()["ok"])
                self.assertIn("user/ribbon", reg.list_resources("shapes")["shapes"][-1]["id"])

                listed = list_user_assets()
                self.assertEqual(len(listed["icons"]), 1)
                self.assertEqual(len(listed["shapes"]), 1)
                self.assertEqual(len(listed["fonts"]), 1)
                self.assertEqual(len(listed["media"]), 1)

                remove_user_asset("icon", "user/spark-mark")
                self.assertEqual(len(list_user_assets("icon")["icons"]), 0)

    def test_offline_iconify_pack_importer_in_temp_data_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            data_dir = tdir / "data"
            (data_dir / "packs").mkdir(parents=True)
            (data_dir / "search_index.json.gz").write_bytes(gzip.compress(b"{}"))
            (data_dir / "lock.json").write_text(json.dumps({}), "utf8")

            iconify_json = tdir / "tiny.json"
            iconify_json.write_text(
                json.dumps({
                    "prefix": "tiny",
                    "width": 24,
                    "height": 24,
                    "info": {"name": "Tiny Test", "version": "0.1.0", "license": {"spdx": "MIT"}},
                    "icons": {
                        "rocket": {"body": '<path fill="currentColor" d="M12 2L19 21H5z"/>'},
                        "star": {"body": '<circle cx="12" cy="12" r="8" fill="currentColor"/>'},
                    },
                }),
                "utf8",
            )
            rep = import_iconify_json(iconify_json, data_dir=data_dir)
            self.assertEqual(rep["count"], 2)
            pack_gz = data_dir / "packs" / "tiny.json.gz"
            self.assertTrue(pack_gz.is_file())
            lock = json.loads((data_dir / "lock.json").read_text("utf8"))
            self.assertIn("packs/tiny.json.gz", lock)
            self.assertIn("search_index.json.gz", lock)


if __name__ == "__main__":
    unittest.main()
