"""Tests for Stage 5 local Media & Texture Vault."""
from __future__ import annotations

import unittest

from iconcraft.media_vault import load_media, load_media_registry, media_data_uri, media_img_tag


class MediaVaultTest(unittest.TestCase):
    def test_repo_media_vault_locked_and_complete(self) -> None:
        reg = load_media_registry(include_user=False)
        self.assertGreaterEqual(reg["count"], 9)
        media = reg["media"]
        for expected in (
            "texture/linen-paper",
            "texture/dot-matrix-card",
            "texture/blueprint-grid",
            "texture/xuan-speckle",
            "backdrop/aurora-mesh-light",
            "backdrop/aurora-mesh-dark",
            "backdrop/glass-prism",
            "backdrop/editorial-vignette",
            "photo/nasa-earth",
        ):
            self.assertIn(expected, media)
            raw, meta = load_media(expected, verify=True, include_user=False)
            self.assertGreater(len(raw), 100)
            self.assertEqual(meta["id"], expected)

    def test_data_uri_and_img_tag_are_offline(self) -> None:
        uri = media_data_uri("backdrop/aurora-mesh-light")
        self.assertTrue(uri.startswith("data:image/svg+xml;base64,"))
        self.assertNotIn("http://", uri)
        self.assertNotIn("https://", uri)

        tag = media_img_tag("photo/nasa-earth", alt="Earth", cls="hero-img")
        self.assertIn("data:image/jpeg;base64,", tag)
        self.assertIn('alt="Earth"', tag)
        self.assertIn('class="hero-img"', tag)
        self.assertNotIn("https://", tag)


if __name__ == "__main__":
    unittest.main()
