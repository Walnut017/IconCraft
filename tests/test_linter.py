"""Stage 3 tests: Agent-First 12-rule design system linter (IC001-IC012) & browser audit."""
from __future__ import annotations

from importlib.util import find_spec
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from iconcraft.components import render_card
from iconcraft.lint import LINT_RULES, lint_html, lint_path, lint_svg
from iconcraft.primitives import load_shape
from iconcraft.registry import get_registry

ROOT = Path(__file__).resolve().parents[1]


class DesignLinterTests(unittest.TestCase):
    def test_all_12_rules_positive_detection(self):
        self.assertEqual(len(LINT_RULES), 12)

        rule_cases = {
            "IC001": '<link rel="stylesheet" href="https://example.com/site.css">',
            "IC002": '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">',
            "IC003": "<svg><path d='M0 0'/><rect x='0' y='0' width='5' height='5'/><circle cx='1' cy='1' r='2'/><line x1='0' y1='0' x2='2' y2='2'/><polygon points='0,0 1,1 2,0'/></svg>",
            "IC004": "<style>.a{color:#111;}.b{color:#222;}.c{color:#333;}.d{color:#444;}</style>",
            "IC005": '<p style="color:#cbd5e1; background:#ffffff;">dirty contrast</p>',
            "IC006": '<div style="font-family: "IC-lxgw-wenkai", sans-serif;">broken quote</div>',
            "IC007": '<div style="font-family: \'IC-fake-nonexistent\', sans-serif;">bad font</div>',
            "IC008": "<style>.modal { z-index: 9999; }</style>",
            "IC009": "<style>.hero { width: 1920px; }</style>",
            "IC010": '<svg data-ic-shape="test"><defs><linearGradient id="g"></linearGradient></defs></svg>',
            "IC011": '<svg onclick="evil()"><script>alert(1)</script></svg>',
            "IC012": "<!doctype html><html><head><title>Bare</title></head><body><p>No tokens</p></body></html>",
        }
        for rule_id, snippet in rule_cases.items():
            rep = lint_html(snippet, strict=True)
            found = {i.rule for i in rep.issues}
            self.assertIn(rule_id, found, msg=f"Rule {rule_id} missed; got {found}")

    def test_clean_svg_and_bundle_html_zero_issues(self):
        # Clean shape SVG & clean xmlns URL do NOT trigger IC001 or IC003
        shape = load_shape("seal/zhuwen", primary="#B91C1C", secondary="#FFF1F2")
        s_rep = lint_svg(shape, strict=True)
        self.assertTrue(s_rep.ok, msg=s_rep.format_text())

        # Clean HTML built from ResourceBundle + iconcraft.components + safe tokens passes strict
        reg = get_registry()
        bundle = reg.resolve_bundle(
            theme="weibei-ink",
            icons=["lucide/layers"],
            components=["ui/card"],
        )
        good_html = (
            f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            f'<style data-ic-author="test">main{{width:1800px;max-width:100%;z-index:var(--layer-2,2);}}</style>'
            f'{bundle.render_head()}</head><body>'
            f'<main style="font-family:\'IC-lxgw-wenkai\',sans-serif;">'
            f'{render_card("干净文档", "高对比度与合法字体引号", icon_html=bundle.icons["lucide/layers"]["svg"])}'
            f"</main></body></html>"
        )
        rep = lint_html(good_html, strict=True)
        self.assertTrue(rep.ok, msg=rep.format_text())
        self.assertEqual(rep.error_count, 0)
        self.assertEqual(rep.warning_count, 0)

    def test_lint_path_directory_and_strict_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            p_warn = Path(tmp) / "warn.html"
            # Has IC012 warning (missing tokens) but no error
            p_warn.write_text("<!doctype html><html><body><p>ok</p></body></html>", encoding="utf8")

            non_strict = lint_path(p_warn, strict=False)
            self.assertTrue(non_strict.ok)
            self.assertEqual(non_strict.warning_count, 1)

            strict_rep = lint_path(p_warn, strict=True)
            self.assertFalse(strict_rep.ok)

        with self.assertRaises(FileNotFoundError):
            lint_path(Path("/nonexistent/path/missing.html"))

    @unittest.skipUnless(find_spec("playwright"), "playwright optional")
    def test_lint_path_browser_offline_audit(self):
        from iconcraft.html_engine.browser import detect_browser

        kind, executable = detect_browser()
        if kind == "none" or not executable:
            self.skipTest("local chromium unavailable")

        if os.environ.get("ICONCRAFT_BROWSER_TEST_CHILD") != "1":
            env = dict(os.environ, ICONCRAFT_BROWSER_TEST_CHILD="1")
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_linter.DesignLinterTests.test_lint_path_browser_offline_audit",
                ],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"{proc.stdout}\n{proc.stderr}")
            return

        reg = get_registry()
        bundle = reg.resolve_bundle(theme="apple-minimal", components=["ui/card"])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "ok.html"
            p.write_text(
                f'<!doctype html><html><head><meta charset="utf-8">{bundle.render_head()}</head>'
                f'<body style="margin:0;padding:24px;background:var(--canvas-bg);color:var(--ink-primary);">'
                f'{render_card("浏览器离线审计", "零阻塞零溢出")}</body></html>',
                encoding="utf8",
            )
            rep = lint_path(p, strict=True, browser=True)
            self.assertTrue(rep.ok, msg=rep.format_text())
            self.assertIsNotNone(rep.browser_audit)
            self.assertFalse(rep.browser_audit["skipped"])
            self.assertEqual(rep.browser_audit["pages"][0]["blocked"], [])
            self.assertFalse(rep.browser_audit["pages"][0]["overflow"])


if __name__ == "__main__":
    unittest.main()
