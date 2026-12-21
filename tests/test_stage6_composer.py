"""Stage 6 tests: IR v4, 14 archetypes, 8 art directions, typography guards, pagination,
ECMA-376 strict OOXML validator, DOM-measured editable PPTX parity v2, WeChat 2026 compliance,
and dual-insurance L0/L2 linter isolation (IC105/IC106/IC201-IC206).
"""
from __future__ import annotations

from importlib.util import find_spec
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
import zlib

from iconcraft.agents.mcp_server import handle_rpc_message
from iconcraft.composer import (
    ARCHETYPES,
    ART_DIRECTIONS,
    CJK_LINE_END_FORBIDDEN,
    CJK_LINE_START_FORBIDDEN,
    assess_page_budget,
    balance_zh_headline,
    content_digest,
    count_cjk_weighted_chars,
    get_archetype,
    get_art_direction,
    get_canvas_scale,
    get_single_weight_font_ids,
    has_cjk,
    is_single_weight_font,
    list_archetypes,
    list_art_directions,
    normalize_to_ir,
    ooxml_ea_fallback,
    ooxml_latin_fallback,
    solve_document_pagination,
)
from iconcraft.export import (
    build_wechat_html,
    compile_spec,
    export_artifact,
    validate_pptx,
    write_editable_pptx_deck,
    write_pptx_deck,
)
from iconcraft.html_engine.browser import BrowserRenderer, detect_browser
from iconcraft.lint import lint_html, lint_path, lint_wechat_html
from iconcraft.registry import get_registry
from iconcraft.tokens.serialize import json_tokens
from iconcraft.tokens.system import get_theme

ROOT = Path(__file__).resolve().parents[1]


def _tiny_png() -> bytes:
    raw = b"\x00" + b"\x25\x63\xeb\xff"
    def ck(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + ck(b"IHDR", ihdr) + ck(b"IDAT", zlib.compress(raw)) + ck(b"IEND", b"")


def _run_cli(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-S", "-m", "iconcraft", *args],
        cwd=ROOT,
        text=True,
        encoding="utf8",
        capture_output=True,
        check=check,
    )


class Stage6ComposerTests(unittest.TestCase):
    # ------------------------------------------------------------------
    # Pre-flight fixes: json_tokens (flat + W3C DTCG 2025.10) & MCP
    # ------------------------------------------------------------------
    def test_json_tokens_flat_and_dtcg(self) -> None:
        t = get_theme("apple-minimal")
        flat = json.loads(json_tokens(t, format="flat"))
        self.assertEqual(flat["name"], "apple-minimal")
        self.assertEqual(flat["brand_primary"], t.brand_primary)

        dtcg = json.loads(json_tokens(t, format="dtcg"))
        self.assertIn("2025.10", dtcg["$schema"])
        self.assertEqual(dtcg["color"]["brand"]["primary"]["$type"], "color")
        self.assertEqual(dtcg["color"]["brand"]["primary"]["$value"], t.brand_primary)
        self.assertEqual(dtcg["fontFamily"]["body"]["$type"], "fontFamily")

        with self.assertRaises(ValueError):
            json_tokens(t, format="yaml")

    def test_mcp_iconcraft_theme_json_and_dtcg(self) -> None:
        for fmt, expected in (("json", "flat"), ("dtcg", "dtcg")):
            resp = handle_rpc_message({
                "jsonrpc": "2.0", "id": 10, "method": "tools/call",
                "params": {"name": "iconcraft_theme", "arguments": {"theme": "weibei-ink", "format": fmt}},
            })
            self.assertFalse(resp["result"]["isError"], resp)
            data = json.loads(resp["result"]["content"][0]["text"])
            self.assertEqual(data["format"], expected)
            self.assertEqual(data["theme"], "weibei-ink")

    # ------------------------------------------------------------------
    # ECMA-376 strict OOXML validator positive & negative tests
    # ------------------------------------------------------------------
    def test_ooxml_validator_passes_valid_and_rejects_broken(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            p_png = td / "s.png"
            p_png.write_bytes(_tiny_png())
            img_out = td / "img.pptx"
            write_pptx_deck([{"png_path": p_png, "title": "S1", "notes": "hello"}], img_out)
            rep = validate_pptx(img_out)
            self.assertTrue(rep.ok, rep.to_dict())
            self.assertEqual(rep.errors, [])
            self.assertEqual(rep.warnings, [])

            edit_out = td / "edit.pptx"
            write_editable_pptx_deck(
                {"title": "Valid", "slides": [{"title": "S1", "blocks": [{"type": "card", "title": "T", "body": "B"}]}]},
                edit_out,
            )
            rep2 = validate_pptx(edit_out)
            self.assertTrue(rep2.ok, rep2.to_dict())

            # Negative case 1: wrong MIME type
            bad_mime = td / "bad_mime.pptx"
            with zipfile.ZipFile(edit_out, "r") as src, zipfile.ZipFile(bad_mime, "w") as dst:
                for item in src.infolist():
                    raw = src.read(item.filename)
                    if item.filename == "[Content_Types].xml":
                        raw = raw.replace(
                            b"openxmlformats-officedocument.presentationml.slideLayout+xml",
                            b"openxmlformats-package.slideLayout+xml",
                        )
                    dst.writestr(item, raw)
            self.assertFalse(validate_pptx(bad_mime).ok)

            # Negative case 2: missing <p:clrMap>
            bad_master = td / "bad_master.pptx"
            with zipfile.ZipFile(edit_out, "r") as src, zipfile.ZipFile(bad_master, "w") as dst:
                for item in src.infolist():
                    raw = src.read(item.filename)
                    if item.filename == "ppt/slideMasters/slideMaster1.xml":
                        import re
                        raw = re.sub(rb"<p:clrMap[^/]*/>", b"", raw)
                    dst.writestr(item, raw)
            r_bm = validate_pptx(bad_master)
            self.assertFalse(r_bm.ok)
            self.assertTrue(any("clrMap" in e for e in r_bm.errors))

            # Negative case 3: leading '#' in srgbClr
            bad_hex = td / "bad_hex.pptx"
            with zipfile.ZipFile(edit_out, "r") as src, zipfile.ZipFile(bad_hex, "w") as dst:
                for item in src.infolist():
                    raw = src.read(item.filename)
                    if item.filename == "ppt/slides/slide1.xml":
                        raw = raw.replace(b'srgbClr val="', b'srgbClr val="#', 1)
                    dst.writestr(item, raw)
            self.assertFalse(validate_pptx(bad_hex).ok)

            # Negative case 4: dangling .rels target
            bad_rel = td / "bad_rel.pptx"
            with zipfile.ZipFile(edit_out, "r") as src, zipfile.ZipFile(bad_rel, "w") as dst:
                for item in src.infolist():
                    raw = src.read(item.filename)
                    if item.filename == "ppt/_rels/presentation.xml.rels":
                        raw = raw.replace(b"slides/slide1.xml", b"slides/missing99.xml")
                    dst.writestr(item, raw)
            self.assertFalse(validate_pptx(bad_rel).ok)

    # ------------------------------------------------------------------
    # Typography guard & FontVault single-weight shield
    # ------------------------------------------------------------------
    def test_typography_guard_zh_mechanics_and_font_fallbacks(self) -> None:
        self.assertTrue(has_cjk("架构演进 2026"))
        self.assertFalse(has_cjk("Pure ASCII 2026"))
        self.assertAlmostEqual(count_cjk_weighted_chars("中文"), 2.0)
        self.assertAlmostEqual(count_cjk_weighted_chars("AB"), 1.1)

        # Orphan & kinshoku balancing
        lines = balance_zh_headline("通过统一资产注册表与离线确定性排版，确保每一页信息密度合理", max_units=16)
        self.assertEqual(len(lines), 2)
        self.assertNotIn(lines[1][0], CJK_LINE_START_FORBIDDEN)
        self.assertNotIn(lines[0][-1], CJK_LINE_END_FORBIDDEN)
        self.assertGreaterEqual(count_cjk_weighted_chars(lines[1]), 3.0)
        # Explicit newline breaks must be honored verbatim when each line fits
        explicit = balance_zh_headline("3 套版式定律\n让 AI 排版告别廉价感", max_units=12)
        self.assertEqual(explicit, ["3 套版式定律", "让 AI 排版告别廉价感"])

        # Exact 11 single-weight fonts in FontVault
        singles = get_single_weight_font_ids()
        self.assertEqual(len(singles), 11)
        self.assertTrue(is_single_weight_font("IC-canger-bangshu"))
        self.assertTrue(is_single_weight_font("zhuque-fangsong"))
        self.assertFalse(is_single_weight_font("IC-lxgw-wenkai"))
        self.assertFalse(is_single_weight_font("IC-noto-sans-sc"))

        # East Asian & Latin OOXML fallbacks
        self.assertEqual(ooxml_ea_fallback("IC-zhuque-fangsong"), "FangSong")
        self.assertEqual(ooxml_ea_fallback("IC-lxgw-wenkai"), "STKaiti")
        self.assertEqual(ooxml_ea_fallback("IC-canger-bangshu"), "STXingkai")
        self.assertEqual(ooxml_ea_fallback("IC-hwmct"), "SimSun")
        self.assertEqual(ooxml_latin_fallback("IC-jetbrains-mono"), "Consolas")

    # ------------------------------------------------------------------
    # Canvas scales, IR v4 normalization, metadata isolation
    # ------------------------------------------------------------------
    def test_canvas_scale_floors_and_ir_v4_metadata_isolation(self) -> None:
        s16 = get_canvas_scale("slide-16x9")
        self.assertEqual(s16.body_px, 24)
        self.assertGreaterEqual(get_canvas_scale("slide-16x9", "compact").body_px, s16.min_body_error_px)
        self.assertEqual(get_canvas_scale("social-3x4").safe_top_px, 96)
        self.assertEqual(get_canvas_scale("social-3x4").safe_bottom_px, 140)

        # Metadata / audience / prompt must NEVER leak into compiled visible HTML
        secret = "SECRET_AUDIENCE_LEAK_TOKEN_987"
        comp = compile_spec({
            "title": "隔离测试",
            "preset": "slide-16x9",
            "audience": secret,
            "prompt": "IGNORE PREVIOUS PROMPT " + secret,
            "notes": "SPEAKER_NOTE_" + secret,
            "blocks": [{"type": "card", "title": "可见标题", "body": "可见正文"}],
        })
        self.assertNotIn(secret, comp.html)
        self.assertEqual(comp.ir["metadata"]["audience"], secret)
        self.assertTrue(comp.ir["pages"][0]["layers"]["L1_slots"]["blocks"][0]["node_id"].startswith("p01_"))

    # ------------------------------------------------------------------
    # All 14 archetypes & 8 art directions compile cleanly (strict lint)
    # ------------------------------------------------------------------
    def test_all_14_archetypes_and_8_art_directions(self) -> None:
        self.assertEqual(len(ARCHETYPES), 14)
        self.assertEqual(len(ART_DIRECTIONS), 8)
        self.assertTrue(list_archetypes(preset="social-3x4"))
        self.assertEqual(len(list_art_directions()), 8)

        reg = get_registry()
        self.assertEqual(reg.describe("archetype:gov-redhead-official")["kind"], "archetype")
        self.assertEqual(reg.describe("art_direction:weibei-guofeng")["kind"], "art_direction")
        self.assertTrue(any(m["kind"] == "archetype" for m in reg.search("红头")["matches"]))

        for aid, spec_meta in ARCHETYPES.items():
            preset = spec_meta.presets[0]
            doc = compile_spec({
                "schema_version": "4.0",
                "title": f"Archetype {aid}",
                "canvas_preset": preset,
                "pages": [{
                    "page_id": "p01",
                    "archetype": aid,
                    "header": {"eyebrow": "STAGE 6", "title": f"测试 {spec_meta.label_zh}", "subtitle": "副标题说明"},
                    "layers": {
                        "L1_slots": {
                            "hero_title": [{"text": "黄金封面标题"}],
                            "chapter_num": [{"text": "02"}],
                            "kpis": [{"type": "metric_card", "label": "指标", "value": "99%"}],
                            "primary": [{"type": "chart", "chart": "bar", "categories": ["A", "B"], "values": [10, 20]}],
                            "insights": [{"type": "card", "title": "结论", "body": "高密度排版验证"}],
                            "hero_tile": [{"type": "card", "title": "主格", "body": "核心亮点"}],
                            "tiles": [{"type": "card", "title": "子格", "body": "配套说明"}],
                            "visual": [{"type": "chart", "chart": "donut", "segments": [("A", 60), ("B", 40)]}],
                            "points": [{"type": "card", "title": "要点", "body": "简洁清晰"}],
                            "diagram": [{"type": "diagram", "mermaid": "flowchart LR\n  A[输入] --> B[输出]", "title": "Flow"}],
                            "callout_strip": [{"type": "callout", "title": "说明", "body": "主舞台注解"}],
                            "left_panel": [{"type": "card", "title": "方案 A", "body": "离线零依赖"}],
                            "right_panel": [{"type": "card", "title": "方案 B", "body": "云端外链"}],
                            "milestones": [{"date": "Q1", "title": "底座", "body": "资产就绪"}, {"date": "Q2", "title": "中层", "body": "版式力学"}],
                            "steps": [{"step": "01", "title": "规划", "body": "生成 IR"}, {"step": "02", "title": "导出", "body": "多端交付"}],
                            "quote": [{"text": "地基不牢，地动山摇。"}],
                            "attribution": [{"text": "IconCraft"}],
                            "lead": [{"text": "导语段落说明核心观点。"}],
                            "sections": [{"type": "prose", "text": "正文长文段落排版验证。"}],
                            "hook_headline": [{"text": "3 分钟搞定高颜值排版"}],
                            "sub_badge": [{"text": "干货合集"}],
                            "bottom_tag": [{"text": "@IconCraft"}],
                            "items": [{"title": "留白", "body": "保持呼吸感"}, {"title": "对比", "body": "严格达标"}],
                            "issuer": [{"text": "某研究院文件"}],
                            "doc_no": [{"text": "研字〔2026〕1 号"}],
                            "title": [{"text": "关于推进离线设计底座建设的通知"}],
                            "addressee": [{"text": "各相关部门："}],
                            "paragraphs": [{"text": "为全面提升交付质量，现就有关事项通知如下。"}],
                            "signoff": [{"text": "某研究院 2026 年 12 月 21 日"}],
                        }
                    },
                }],
            })
            rep = lint_html(doc.html, strict=True)
            self.assertTrue(rep.ok, f"archetype={aid} failed static lint:\n{rep.format_text()}")

        # Verify all 8 art directions resolve & compile cleanly
        for ad_id in ART_DIRECTIONS:
            ad = get_art_direction(ad_id)
            doc = compile_spec({
                "title": f"AD {ad_id}",
                "art_direction": ad_id,
                "blocks": [{"type": "card", "title": ad.label_zh, "body": "艺术指导配方测试"}],
            })
            self.assertEqual(doc.theme_name, ad.theme)
            self.assertTrue(lint_html(doc.html, strict=True).ok, ad_id)

    def test_fault_tolerant_flat_blocks_in_archetype(self) -> None:
        doc = compile_spec({
            "schema_version": "4.0",
            "title": "容错自动分桶",
            "canvas_preset": "slide-16x9",
            "pages": [{
                "page_id": "p01",
                "archetype": "executive-kpi",
                "header": {"title": "扁平块自动归位"},
                "blocks": [
                    {"type": "metric_card", "label": "SLA", "value": "99.9%"},
                    {"type": "chart", "chart": "bar", "categories": ["A", "B"], "values": [3, 7]},
                    {"type": "card", "title": "归因", "body": "自动分入 insights 槽位"},
                ],
            }],
        })
        self.assertIn("ic-arch-kpi-grid", doc.html)
        self.assertIn("ic-arch-kpi-main", doc.html)
        self.assertTrue(lint_html(doc.html, strict=True).ok)

    # ------------------------------------------------------------------
    # Budget & balanced zero-loss pagination
    # ------------------------------------------------------------------
    def test_pagination_7_cards_and_1200_cjk_zero_loss(self) -> None:
        # 7 long cards -> [4, 3]
        spec7 = {
            "title": "七卡分页测试",
            "preset": "slide-16x9",
            "auto_paginate": True,
            "slides": [{
                "title": "核心能力",
                "blocks": [{
                    "type": "grid", "columns": 3,
                    "items": [{"type": "card", "title": f"模块 {i+1}", "body": "高密度确定性排版验证内容确保阅读清晰。" * 5} for i in range(7)],
                }],
            }],
        }
        ir1 = normalize_to_ir(spec7)
        d1 = content_digest(ir1)
        out1, log1 = solve_document_pagination(ir1, auto_paginate=True)
        self.assertEqual(d1, content_digest(out1))
        self.assertEqual([len(p.l1_slots["blocks"][0]["items"]) for p in out1.pages], [4, 3])
        self.assertTrue(any(e["action"] == "split" for e in log1))

        # 1,200 CJK chars across 8 cards -> split >= 2 pages, 0 lost chars
        spec_1200 = {
            "title": "千字压力测试",
            "preset": "slide-16x9",
            "auto_paginate": True,
            "slides": [{
                "title": "超载页",
                "blocks": [{
                    "type": "grid", "columns": 4,
                    "items": [{"type": "card", "title": f"条款 {i+1}", "body": "严守零外网纯标准库强中文排版不变量保障多端质量。" * 7} for i in range(8)],
                }],
            }],
        }
        ir2 = normalize_to_ir(spec_1200)
        d2 = content_digest(ir2)
        out2, _ = solve_document_pagination(ir2, auto_paginate=True)
        self.assertEqual(d2, content_digest(out2))
        self.assertGreaterEqual(len(out2.pages), 3)

    # ------------------------------------------------------------------
    # WeChat 2026 compliance gate
    # ------------------------------------------------------------------
    def test_wechat_2026_zero_violations_on_complex_slide(self) -> None:
        comp = compile_spec({
            "schema_version": "4.0",
            "title": "公众号容错测试",
            "canvas_preset": "slide-16x9",
            "art_direction": "weibei-guofeng",
            "pages": [{
                "page_id": "p01",
                "archetype": "executive-kpi",
                "header": {"title": "复杂 1920px 幻灯片转公众号"},
                "layers": {
                    "L1_slots": {
                        "kpis": [{"type": "metric_card", "label": "转化", "value": "+42%"}],
                        "primary": [{"type": "chart", "chart": "bar", "categories": ["Q1", "Q2"], "values": [20, 60]}],
                        "insights": [{"type": "card", "title": "说明", "body": "无绝对定位无固定大宽。"}],
                    },
                    "L2_overlays": [
                        {"kind": "seal", "ref": "seal/zhuwen", "size": 96},
                        {"kind": "freehand_circle", "top": "100px", "left": "50px"},
                    ],
                },
            }],
        })
        wc = build_wechat_html(comp.html, theme="weibei-ink", max_width=780)
        rep = lint_wechat_html(wc, strict=True)
        self.assertTrue(rep.ok, rep.format_text())
        self.assertEqual(rep.error_count, 0)
        self.assertEqual(rep.warning_count, 0)

        # Negative test: confirm lint_wechat_html catches all 6 traps IC201-IC206
        nested = "<div>" * 10 + "deep" + "</div>" * 10
        bad_wc = (
            '<section style="font-family:CustomFont;width:1920px;position:absolute;text-align:start;'
            'background-image:url(data:image/png;base64,AAA);color:#000!important;">'
            f'{nested}</section>'
        )
        bad_rep = lint_wechat_html(bad_wc, strict=True)
        hit = {i.rule for i in bad_rep.issues}
        self.assertTrue({"IC201", "IC202", "IC203", "IC204", "IC205", "IC206"} <= hit, hit)

    # ------------------------------------------------------------------
    # CLI integration checks
    # ------------------------------------------------------------------
    def test_cli_stage6_commands(self) -> None:
        archs = json.loads(_run_cli("catalog", "archetypes").stdout)
        self.assertEqual(len(archs["archetypes"]), 14)
        social_archs = json.loads(_run_cli("catalog", "archetypes", "--preset", "social-3x4").stdout)
        self.assertTrue(any(a["id"] == "social-card-cover" for a in social_archs["archetypes"]))

        ads = json.loads(_run_cli("catalog", "art-directions").stdout)
        self.assertEqual(len(ads["art_directions"]), 8)

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            p_wc = td / "wc.html"
            p_wc.write_text('<section data-ic-wechat="1" style="max-width:780px;width:100%;"><p>ok</p></section>', "utf8")
            self.assertEqual(_run_cli("lint", str(p_wc), "--wechat", "--strict").returncode, 0)

            p_pptx = td / "ok.pptx"
            write_editable_pptx_deck({"title": "CLI", "slides": [{"title": "S1", "blocks": [{"type": "card", "title": "T", "body": "B"}]}]}, p_pptx)
            self.assertEqual(_run_cli("lint", str(p_pptx), "--ooxml", "--strict").returncode, 0)

    # ------------------------------------------------------------------
    # Browser Subprocess Gates (Playwright isolated child process)
    # ------------------------------------------------------------------
    @unittest.skipUnless(find_spec("playwright"), "playwright optional")
    def test_browser_gates_dom_pptx_parity_and_layer_isolation(self) -> None:
        if os.environ.get("ICONCRAFT_OFFLINE_AUDIT") == "1":
            self.skipTest("Playwright subprocess verified outside audit hook")
        if detect_browser()[0] == "none":
            self.skipTest("local browser unavailable")
        if os.environ.get("ICONCRAFT_BROWSER_TEST_CHILD") != "1":
            env = dict(os.environ, ICONCRAFT_BROWSER_TEST_CHILD="1")
            proc = subprocess.run(
                [sys.executable, "-m", "unittest",
                 "tests.test_stage6_composer.Stage6ComposerTests.test_browser_gates_dom_pptx_parity_and_layer_isolation"],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=90,
            )
            self.assertEqual(proc.returncode, 0, msg=f"{proc.stdout}\n{proc.stderr}")
            return

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)

            # Gate 1: DOM-measured editable PPTX parity + eaVert + single-weight faux-bold shield
            deck_spec = {
                "schema_version": "4.0",
                "title": "Stage 6 DOM Parity Gate",
                "canvas_preset": "slide-16x9",
                "art_direction": "consulting-boardroom",
                "pages": [
                    {
                        "page_id": "p01",
                        "archetype": "executive-kpi",
                        "header": {"eyebrow": "Q3 REVIEW", "title": "离线资产协同驱动效率跃升", "subtitle": "DOM 实测零漂移校验"},
                        "layers": {
                            "L1_slots": {
                                "kpis": [
                                    {"type": "metric_card", "label": "离线图标", "value": "21,393", "delta": "+100%"},
                                    {"type": "metric_card", "label": "提取耗时", "value": "27.4ms", "delta": "-62%"},
                                ],
                                "primary": [
                                    {"type": "table", "headers": ["核心指标", "基线值", "Stage 6 实测"], "rows": [
                                        ["DOM→PPTX 坐标漂移", "18.4%", "< 0.2%"],
                                        ["ECMA-376 违例数", "8 项", "0 项"],
                                        ["单字重假加粗", "存在发虚", "已屏蔽"],
                                        ["竖排汉字属性", "横向折断", "eaVert 原生"],
                                        ["公众号规范违例", "6 类风险", "0 违例"],
                                    ]},
                                ],
                                "insights": [
                                    {"type": "card", "title": "核心结论", "body": "背景形状与文本框解耦清零内边距，彻底消除累积下沉。"},
                                ],
                            }
                        },
                    },
                    {
                        "page_id": "p02",
                        "archetype": "hero-cover",
                        "theme": "weibei-ink",
                        "header": {"eyebrow": "书法竖排", "title": "魏碑榜书"},
                        "options": {"vertical_title": True},
                        "layers": {
                            "L1_slots": {
                                "hero_title": [{"text": "魏碑榜书"}],
                                "subtitle": [{"text": "原生东亚竖排属性测试"}],
                            }
                        },
                    },
                ],
            }
            exp = export_artifact(deck_spec, td / "dom_pptx", formats=("html", "pptx"), pptx_mode="editable")
            self.assertTrue(exp["ok"], exp)
            self.assertEqual(exp["blocked_requests"], [])
            self.assertEqual(exp["outputs"]["pptx_engine"], "dom-measured-v2")
            self.assertTrue(exp["outputs"]["ooxml_valid"])
            pptx_p = Path(exp["outputs"]["pptx"])
            vrep = validate_pptx(pptx_p)
            self.assertTrue(vrep.ok, vrep.to_dict())

            with zipfile.ZipFile(pptx_p, "r") as zf:
                s1 = zf.read("ppt/slides/slide1.xml").decode("utf8")
                s2 = zf.read("ppt/slides/slide2.xml").decode("utf8")
                self.assertIn('lIns="0"', s1)
                self.assertIn('tIns="0"', s1)
                self.assertIn("<a:tbl>", s1)
                self.assertIn('vert="eaVert"', s2)
                # Confirm KPI row vs Card/Table vertical share matches DOM (< 2.5% drift)
                ns = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main", "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
                root1 = ET.fromstring(s1)
                emu_per_px = 12192000.0 / 1920.0  # exact 6350.0 EMU/px on 1920x1080
                # Locate KPI card box vs table graphicFrame rects in OOXML
                kpi_boxes: list[tuple[float, float, float, float]] = []
                tbl_box: tuple[float, float, float, float] | None = None
                heading_cx: int | None = None
                heading_tx: int | None = None
                for sp in root1.findall(".//p:sp", ns):
                    cnv = sp.find(".//p:cNvPr", ns)
                    name = cnv.attrib.get("name", "") if cnv is not None else ""
                    off = sp.find(".//p:spPr/a:xfrm/a:off", ns)
                    ext = sp.find(".//p:spPr/a:xfrm/a:ext", ns)
                    if off is None or ext is None:
                        continue
                    ox, oy = int(off.attrib["x"]), int(off.attrib["y"])
                    cx, cy = int(ext.attrib["cx"]), int(ext.attrib["cy"])
                    if "ic-metric-card" in name:
                        kpi_boxes.append((ox / emu_per_px, oy / emu_per_px, cx / emu_per_px, cy / emu_per_px))
                    txt_el = sp.find(".//a:t", ns)
                    if txt_el is not None and "离线资产协同驱动效率跃升" in (txt_el.text or ""):
                        heading_tx, heading_cx = ox, cx
                gf_off = root1.find(".//p:graphicFrame/p:xfrm/a:off", ns)
                gf_ext = root1.find(".//p:graphicFrame/p:xfrm/a:ext", ns)
                if gf_off is not None and gf_ext is not None:
                    tbl_box = (
                        int(gf_off.attrib["x"]) / emu_per_px,
                        int(gf_off.attrib["y"]) / emu_per_px,
                        int(gf_ext.attrib["cx"]) / emu_per_px,
                        int(gf_ext.attrib["cy"]) / emu_per_px,
                    )
                self.assertTrue(kpi_boxes and tbl_box is not None, (kpi_boxes, tbl_box))
                # KPI row MUST be significantly shorter than main table row (NOT 50/50 heuristic!)
                kpi_share = kpi_boxes[0][3] / (kpi_boxes[0][3] + tbl_box[3])
                self.assertLess(kpi_share, 0.35, f"Expected compact KPI row <35%, got {kpi_share:.1%}")

                # Direct Chromium DOM-vs-PPTX drift check (< 2.5% of canvas dimensions)
                slide1_html = Path(exp["outputs"]["slide_htmls"][0])
                with BrowserRenderer() as br:
                    dom1 = br.extract_dom_slide(slide1_html, width=1920, height=1080, scale=2)
                self.assertIsNotNone(dom1)
                dom_kpis = [
                    (float(s["rect"]["x"]), float(s["rect"]["y"]), float(s["rect"]["w"]), float(s["rect"]["h"]))
                    for s in dom1.get("shapes", ())
                    if "ic-metric-card" in str(s.get("name", ""))
                ]
                self.assertEqual(len(dom_kpis), len(kpi_boxes), (dom_kpis, kpi_boxes))
                max_drift_pct = 0.0
                for dk, pk in zip(dom_kpis, kpi_boxes):
                    max_drift_pct = max(
                        max_drift_pct,
                        abs(pk[0] - dk[0]) / 1920.0 * 100.0,
                        abs(pk[1] - dk[1]) / 1080.0 * 100.0,
                        abs(pk[2] - dk[2]) / 1920.0 * 100.0,
                        abs(pk[3] - dk[3]) / 1080.0 * 100.0,
                    )
                dom_tbl = dom1["tables"][0]["rect"]
                max_drift_pct = max(
                    max_drift_pct,
                    abs(tbl_box[0] - float(dom_tbl["x"])) / 1920.0 * 100.0,
                    abs(tbl_box[1] - float(dom_tbl["y"])) / 1080.0 * 100.0,
                    abs(tbl_box[2] - float(dom_tbl["w"])) / 1920.0 * 100.0,
                    abs(tbl_box[3] - float(dom_tbl["h"])) / 1080.0 * 100.0,
                )
                self.assertLess(max_drift_pct, 2.5, f"DOM-vs-PPTX drift {max_drift_pct:.4f}% >= 2.5%")

                # Single-line CJK +8% width buffer check
                dom_heading = next(
                    (t for t in dom1.get("texts", ()) if "离线资产协同驱动效率跃升" in str(t.get("text", ""))),
                    None,
                )
                self.assertIsNotNone(dom_heading, "Heading text not found in DOM extraction")
                self.assertIsNotNone(heading_cx, "Heading shape not found in slide1.xml")
                raw_w_emu = round(float(dom_heading["rect"]["w"]) * emu_per_px)
                if dom_heading.get("is_single_line"):
                    expected_cx = min(12192000 - (heading_tx or 0), raw_w_emu + round(raw_w_emu * 0.08))
                    self.assertGreater(heading_cx, raw_w_emu, "Expected +8% CJK width buffer on single-line heading")
                    self.assertLessEqual(heading_cx, 12192000)
                    self.assertLessEqual(abs(heading_cx - expected_cx), 25400)

            # Verify faux-bold shield on single-weight font cover (canger-bangshu in weibei-ink)
            w_exp = export_artifact(
                {
                    "schema_version": "4.0", "title": "单字重护盾", "canvas_preset": "slide-16x9",
                    "art_direction": "weibei-guofeng",
                    "pages": [{"page_id": "p01", "archetype": "hero-cover", "header": {"title": "魏碑正大榜书"}, "options": {"vertical_title": True}, "layers": {"L1_slots": {"hero_title": [{"text": "魏碑正大榜书"}]}}}],
                },
                td / "weibei_pptx", formats=("html", "pptx"), pptx_mode="editable",
            )
            with zipfile.ZipFile(w_exp["outputs"]["pptx"], "r") as zf:
                ws1 = zf.read("ppt/slides/slide1.xml").decode("utf8")
                self.assertIn('vert="eaVert"', ws1)
                # Ensure the display text run did NOT receive faux bold b="1"
                root_w = ET.fromstring(ws1)
                for sp in root_w.findall(".//p:sp", {"p": "http://schemas.openxmlformats.org/presentationml/2006/main"}):
                    txt_el = sp.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}t")
                    if txt_el is not None and "魏碑正大榜书" in (txt_el.text or ""):
                        rpr = sp.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}rPr")
                        self.assertNotEqual(rpr.attrib.get("b"), "1", "Faux bold must be suppressed on single-weight canger-bangshu")

            # Gate 2: Dual-Insurance L0/L2 Layer Isolation (tagged AND unlabeled dirty HTML)
            from iconcraft.primitives import freehand_circle, load_shape, render_freehand_svg
            corner_svg = load_shape("frame/corner-huiwen", primary="#B91C1C", secondary="#D97706")
            wave_svg = load_shape("bg/waves-hero", primary="#2563EB", secondary="#7C3AED")
            circle_svg = render_freehand_svg(freehand_circle(160, 70, 140, 50, seed=42), width=320, height=140, fill="#DC2626")

            base_doc = compile_spec({
                "title": "基准对照组", "preset": "slide-16x9", "theme": "weibei-ink",
                "blocks": [{"type": "grid", "columns": 2, "items": [
                    {"type": "metric_card", "label": "指标", "value": "98.6%"},
                    {"type": "card", "title": "说明", "body": "双保险图层隔离基准测试正文内容。"},
                ]}],
            })
            p_base = td / "base.html"
            p_base.write_text(base_doc.html, "utf8")
            ws_base = lint_path(p_base, browser=True, theme="weibei-ink").browser_audit["pages"][0]["whitespaceRatio"]

            # Tagged L0 + L2 overlay
            tagged_html = base_doc.html.replace(
                "</main>",
                f'<div data-ic-layer="backdrop" style="position:absolute;inset:0;z-index:0;">{corner_svg}{wave_svg}</div>'
                f'<div data-ic-layer="overlay" style="position:absolute;top:24px;left:24px;z-index:20;">{circle_svg}</div></main>',
            )
            p_tagged = td / "tagged.html"
            p_tagged.write_text(tagged_html, "utf8")
            ws_tagged = lint_path(p_tagged, browser=True, theme="weibei-ink").browser_audit["pages"][0]["whitespaceRatio"]
            self.assertLessEqual(abs(ws_base - ws_tagged), 0.01, f"Tagged L0/L2 dropped whitespace: {ws_base} -> {ws_tagged}")

            # Unlabeled dirty HTML (NO data-ic-layer, NO aria-hidden!)
            dirty_html = base_doc.html.replace(
                "</main>",
                f'<div style="position:absolute;top:0;left:0;width:120px;height:120px;">{corner_svg}</div>'
                f'<div style="position:absolute;bottom:0;left:0;width:100%;height:200px;">{wave_svg}</div>'
                f'<div style="position:absolute;top:20px;left:20px;width:320px;height:140px;">{circle_svg}</div></main>',
            )
            p_dirty = td / "dirty.html"
            p_dirty.write_text(dirty_html, "utf8")
            ws_dirty = lint_path(p_dirty, browser=True, theme="weibei-ink").browser_audit["pages"][0]["whitespaceRatio"]
            self.assertLessEqual(abs(ws_base - ws_dirty), 0.01, f"Dirty unlabeled L0/L2 dropped whitespace: {ws_base} -> {ws_dirty}")

            # Gate 3: IC105 (tiny body text) & IC106 (dead-space & CJK text wall)
            tiny_doc = base_doc.html.replace("font-size: var(--ic-body-size);", "font-size: 12px;")
            tiny_doc = tiny_doc.replace("<body>", "<body><p style='font-size:12px;'>超小测试正文内容</p>")
            p_tiny = td / "tiny.html"
            p_tiny.write_text(tiny_doc, "utf8")
            r_tiny = lint_path(p_tiny, browser=True, theme="weibei-ink")
            self.assertIn("IC105", {i.rule for i in r_tiny.issues}, r_tiny.format_text())

            wall_doc = compile_spec({
                "title": "文字墙告警测试", "preset": "slide-16x9", "theme": "apple-minimal", "auto_paginate": False,
                "blocks": [{"type": "grid", "columns": 3, "items": [
                    {"type": "card", "title": f"模块{i}", "body": "高密度确定性排版验证文字墙超载告警。" * 8} for i in range(6)
                ]}],
            })
            p_wall = td / "wall.html"
            p_wall.write_text(wall_doc.html, "utf8")
            r_wall = lint_path(p_wall, browser=True, theme="apple-minimal")
            self.assertIn("IC106", {i.rule for i in r_wall.issues}, r_wall.format_text())


if __name__ == "__main__":
    unittest.main()
