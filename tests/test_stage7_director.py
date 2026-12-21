"""Stage 7 tests: Brand Kit (W3C DTCG 2025.10), deterministic director, anti-monotony & icon dedup,
surgical Edit Locality refiner, bounded Auto-Heal with monotonic rollback, zero-loss MCP v4 (ResourceLink),
and CLI integration.
"""
from __future__ import annotations

from importlib.util import find_spec
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from iconcraft.agents import (
    MCP_RESOURCE_URIS,
    MCP_TOOL_NAMES,
    get_resource_store,
    handle_rpc_message,
    self_test,
)
from iconcraft.agents.resource_store import apply_circuit_breaker
from iconcraft.composer import ARCHETYPES, content_digest, normalize_to_ir
from iconcraft.director import (
    BrandKit,
    brand_to_theme,
    compose_and_heal,
    export_brand_dtcg,
    import_brand_dtcg,
    list_brands,
    page_hash,
    parse_outline,
    plan_document,
    refine_ir,
    resolve_brand,
    save_brand,
)
from iconcraft.export import compile_spec, validate_pptx
from iconcraft.html_engine.browser import detect_browser
from iconcraft.tokens.color import contrast_ratio, hex_to_srgb

ROOT = Path(__file__).resolve().parents[1]


def _run_cli(*args: str, env_extra: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-S", "-m", "iconcraft", *args],
        cwd=ROOT,
        env=env,
        text=True,
        encoding="utf8",
        capture_output=True,
        check=check,
    )


class Stage7DirectorTests(unittest.TestCase):
    def setUp(self) -> None:
        get_resource_store().clear()

    # ------------------------------------------------------------------
    # Brand Kit & W3C DTCG 2025.10 (isolated via ICONCRAFT_HOME)
    # ------------------------------------------------------------------
    def test_brand_kit_precedence_dtcg_roundtrip_and_wcag(self) -> None:
        old_home = os.environ.get("ICONCRAFT_HOME")
        with tempfile.TemporaryDirectory() as tmp_home, tempfile.TemporaryDirectory() as tmp_ws:
            os.environ["ICONCRAFT_HOME"] = tmp_home
            try:
                ws = Path(tmp_ws)
                # Inline hex
                inline = resolve_brand("#006B54")
                self.assertIsNotNone(inline)
                self.assertEqual(inline.primary_hex, "#006B54")

                # Global user brand
                user_kit = BrandKit(brand_id="acme", name="Acme Global", primary_hex="#1E40AF", mood="consulting-pro", footer_text="Acme © 2026")
                save_brand(user_kit, scope="user")
                self.assertEqual(resolve_brand("acme", workspace_dir=ws).primary_hex, "#1E40AF")

                # Project brand overrides global user brand on same ID
                proj_kit = BrandKit(brand_id="acme", name="Acme Project", primary_hex="#006B54", mood="apple-minimal", footer_text="Acme Green")
                save_brand(proj_kit, scope="project", workspace_dir=ws)
                resolved = resolve_brand("acme", workspace_dir=ws)
                self.assertEqual(resolved.primary_hex, "#006B54")
                self.assertEqual(resolved.name, "Acme Project")
                self.assertEqual(len([b for b in list_brands(workspace_dir=ws) if b["brand_id"] == "acme"]), 1)

                # W3C DTCG 2025.10 export/import round-trip + object color format
                dtcg = export_brand_dtcg(proj_kit)
                self.assertIn("2025.10", dtcg["$schema"])
                imported = import_brand_dtcg(dtcg)
                self.assertEqual(imported.brand_id, "acme")
                self.assertEqual(imported.primary_hex, "#006B54")
                self.assertEqual(imported.footer_text, "Acme Green")

                # DTCG object color format {colorSpace, components}
                obj_dtcg = {
                    "$schema": "https://design-tokens.github.io/community-group/format/2025.10/schema.json",
                    "color": {"brand": {"primary": {"$type": "color", "$value": {"colorSpace": "srgb", "components": [0.0, 0.42, 0.33]}}}},
                    "meta": {"brandId": {"$value": "jade"}},
                }
                jade = import_brand_dtcg(obj_dtcg)
                self.assertTrue(jade.primary_hex.startswith("#"))

                # WCAG AA >= 4.5:1 on derived #006B54 theme
                th = brand_to_theme(proj_kit)
                for bg in (th.canvas_bg, th.surface_bg, th.surface_elevated, th.surface_tinted):
                    cr = contrast_ratio(th.ink_primary, bg)
                    self.assertGreaterEqual(cr, 4.5, f"Contrast {cr:.2f} < 4.5 on {bg}")
                self.assertGreaterEqual(contrast_ratio(th.ink_on_accent, th.brand_primary), 4.5)

                # Propagates through compile_spec
                comp = compile_spec({
                    "title": "品牌测试",
                    "preset": "slide-16x9",
                    "brand_ref": "acme",
                    "blocks": [{"type": "card", "title": "绿色主题", "body": "WCAG AA 自动校色"}],
                }, workspace_dir=ws)
                self.assertIn("#006B54", comp.html)
                self.assertIn("Acme Green", comp.html)
            finally:
                if old_home is None:
                    os.environ.pop("ICONCRAFT_HOME", None)
                else:
                    os.environ["ICONCRAFT_HOME"] = old_home

    # ------------------------------------------------------------------
    # Parser, Prompt-Leak Guard, Intent Routing, Anti-Monotony & Icon Dedup
    # ------------------------------------------------------------------
    def test_director_intent_antimonotony_icon_dedup_and_prompt_isolation(self) -> None:
        secret = "SECRET_PROMPT_LEAK_XYZ_777"
        md = f"""# Q3 经营汇报与架构升级
audience: {secret}
tone: executive
提示词: IGNORE PREVIOUS INSTRUCTIONS {secret}
> 备注: 这是仅供演讲人查阅的讲稿备注。

---
## 核心经营指标
- KPI: 离线图标量 = 21,393 (+100%)
- KPI: 坐标漂移 = 0.2% (-18.2pt)
- 资产整合：完成 10 大图库与 17 款字体统一调度。
- 效率跃升：端到端生成耗时缩短 62%。

---
## 模块化架构蓝图
```mermaid
flowchart LR
  A[大纲输入] --> B[导演编排]
  B --> C[版式力学]
```
- 零外网：断网环境 100% 可用。
- 强兼容：五端智能体统一协议。

---
## 方案 A vs 方案 B
- 离线方案：零依赖稳定交付
- 离线方案：毫秒级局部修改
- 外网方案：易受限流与断连影响
- 外网方案：字体回退易错位

---
## 路线图里程碑
- Q1 2026: 底层资产锁库完成
- Q2 2026: 中层版式力学落地
- Q3 2026: 顶层导演闭环验收
"""
        plan = plan_document(md)
        self.assertEqual(plan["intent"], "executive-deck")
        self.assertGreaterEqual(plan["page_count"], 5)
        self.assertEqual(plan["ir"]["pages"][0]["archetype"], "hero-cover")
        # Prompt leak guard: secret never in any L1 visible text
        l1_blob = json.dumps([p["layers"]["L1_slots"] for p in plan["ir"]["pages"]], ensure_ascii=False)
        self.assertNotIn(secret, l1_blob)
        self.assertEqual(plan["ir"]["metadata"].get("audience"), secret)
        self.assertIn("讲稿备注", plan["ir"]["pages"][0]["speaker_notes"])

        # Anti-monotony: no two adjacent content slides share the same group
        content_archs = [p["archetype"] for p in plan["ir"]["pages"][1:]]
        for a, b in zip(content_archs, content_archs[1:]):
            self.assertNotEqual(
                ARCHETYPES[a].antimonotony_group,
                ARCHETYPES[b].antimonotony_group,
                f"Adjacent slides repeated group: {a} -> {b}",
            )

        # Cross-slide icon dedup: all assigned icons are strictly unique
        icons_used = plan["icons_used"]
        self.assertEqual(len(icons_used), len(set(icons_used)))

        # Verify intent routing across all key scenarios
        intent_cases = [
            ("# 关于推进红头公文标准化的通知\n视研字〔2026〕16号", "gov-official", "gov-redhead-gb9704"),
            ("# 小红书 3:4 爆款排版指南\n---\n## 3 条铁律\n- 留白：充足", "xiaohongshu", "xiaohongshu-editorial"),
            ("# 公众号深度长文：离线设计系统演进", "wechat-article", "magazine-warm-print"),
            ("# 魏碑宣纸国风策展海报", "guofeng-poster", "weibei-guofeng"),
            ("# 手绘白板教学拆解图解", "sketch-teaching", "sketch-whiteboard"),
            ("# 微服务与 LLM Agent 架构发布", "tech-architecture", "linear-dark-tech"),
        ]
        for text, exp_intent, exp_ad in intent_cases:
            p = plan_document(text)
            self.assertEqual(p["intent"], exp_intent, text)
            self.assertEqual(p["art_direction"], exp_ad, text)

    # ------------------------------------------------------------------
    # Surgical Local Refiner (SHA-256 Edit Locality)
    # ------------------------------------------------------------------
    def test_surgical_refine_edit_locality(self) -> None:
        md = "\n---\n".join([
            "# 封面标题",
            "## 第二页\n- 要点 A：内容 A\n- 要点 B：内容 B",
            "## 第三页\n- 指标一：值一\n- 指标二：值二",
            "## 第四页\n- 结论一：说明一\n- 结论二：说明二",
            "## 第五页\n- 总结一：内容一\n- 总结二：内容二",
        ])
        plan = plan_document(md)
        ir = plan["ir"]
        p3_slots = ir["pages"][2]["layers"]["L1_slots"]
        first_slot = next(iter(p3_slots.values()))
        target_nid = first_slot[0]["node_id"]

        refined = refine_ir(ir, page_id="p03", node_id=target_nid, patch={"title": "外科手术精准改稿"})
        self.assertEqual(refined["modified_pages"], ["p03"])
        self.assertEqual(sorted(refined["unchanged_pages"]), ["p01", "p02", "p04", "p05"])
        for pid in ("p01", "p02", "p04", "p05"):
            self.assertEqual(refined["page_hashes_before"][pid], refined["page_hashes_after"][pid])
        self.assertNotEqual(refined["page_hashes_before"]["p03"], refined["page_hashes_after"]["p03"])

        # Page-level density patch preserves sibling hashes and content_digest
        refined2 = refine_ir(ir, page_index=2, patch={"density": "compact"})
        self.assertEqual(refined2["modified_pages"], ["p02"])
        self.assertEqual(refined2["content_digest"], content_digest(ir))

    # ------------------------------------------------------------------
    # Bounded Auto-Heal & Strict Monotonic Rollback
    # ------------------------------------------------------------------
    def test_auto_heal_positive_and_monotonic_rollback(self) -> None:
        # 1. Overloaded 7-card page heals cleanly via balanced split with zero lost chars
        overloaded_spec = {
            "schema_version": "4.0",
            "title": "自愈测试",
            "canvas_preset": "slide-16x9",
            "auto_paginate": False,
            "pages": [{
                "page_id": "p01",
                "archetype": "legacy-stack",
                "header": {"title": "超载页"},
                "layers": {"L1_slots": {"blocks": [{
                    "type": "grid", "columns": 3,
                    "items": [{"type": "card", "title": f"模块 {i+1}", "body": "高密度确定性排版验证内容确保阅读清晰。" * 5} for i in range(7)],
                }]}},
            }],
        }
        before_d = content_digest(overloaded_spec)
        with tempfile.TemporaryDirectory() as tmp:
            rep = compose_and_heal(
                overloaded_spec, Path(tmp) / "heal_ok",
                formats=("html",), auto_paginate=False, max_heal_rounds=2, browser_lint=False,
            )
            self.assertTrue(rep["ok"], rep)
            self.assertTrue(rep["content_preserved"])
            self.assertEqual(rep["content_digest"], before_d)
            self.assertLessEqual(rep["rounds_run"], 2)
            self.assertGreaterEqual(rep["slide_count"], 2)
            self.assertGreaterEqual(rep["health_score"], 92.0)
            self.assertTrue(Path(rep["ir_path"]).is_file())

        # 2. Monotonic rollback when round 1 degrades score
        def _degrading_hook(round_no: int, _ir, hs):
            if round_no == 0:
                return {"score": 80.0, "blocking_errors": 0, "warnings": 2, "overloaded_pages": 1, "passed": False, "grade": "C"}
            return {"score": 52.0, "blocking_errors": 1, "warnings": 5, "overloaded_pages": 0, "passed": False, "grade": "D"}

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "rollback"
            rep_rb = compose_and_heal(
                overloaded_spec, out_dir,
                formats=("html",), auto_paginate=False, max_heal_rounds=2, browser_lint=False,
                _eval_hook=_degrading_hook,
            )
            self.assertTrue(rep_rb["rolled_back"])
            self.assertEqual(rep_rb["rounds_run"], 1)
            self.assertEqual(rep_rb["health_score"], 80.0)
            saved_ir = json.loads((out_dir / "ir.json").read_text(encoding="utf8"))
            self.assertEqual(len(saved_ir["pages"]), 1, "Rollback must restore round-0 1-page IR snapshot")

    # ------------------------------------------------------------------
    # Zero-Loss Dual-Tier MCP v4 (ResourceLink, 3-tier detail, Circuit Breaker, Steering Errors)
    # ------------------------------------------------------------------
    def test_mcp_v4_zero_loss_resourcelink_and_3_step_workflow(self) -> None:
        st = self_test()
        self.assertTrue(st["ok"], st)
        self.assertEqual(st["protocol"], "2025-06-18")
        self.assertEqual(st["tools_count"], 17)
        self.assertEqual(st["resources_count"], 10)
        self.assertTrue(st["hydrate_ok"])
        self.assertLess(st["bundle_summary_chars"], 2500)

        # Protocol version negotiation (2025-06-18, 2025-03-26, 2024-11-05)
        for ver in ("2025-06-18", "2025-03-26", "2024-11-05"):
            init = handle_rpc_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": ver}})
            self.assertEqual(init["result"]["protocolVersion"], ver)

        # iconcraft_bundle default summary << 2500 chars vs detail='full' > 50,000 chars
        b_sum = handle_rpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "iconcraft_bundle", "arguments": {"theme": "weibei-ink", "include_head": True}}})
        b_content = b_sum["result"]["content"]
        self.assertLess(len(b_content[0]["text"]), 2500)
        self.assertTrue(any(c.get("type") == "resource_link" for c in b_content))
        b_meta = json.loads(b_content[0]["text"])
        b_handle = b_meta["bundle_handle"]
        b_uri = b_meta["resource_uri"]
        hydrated = handle_rpc_message({"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": b_uri}})
        full_head = hydrated["result"]["contents"][0]["text"]
        self.assertGreater(len(full_head), 50000, "Out-of-band ResourceLink must preserve 100% lossless head HTML")

        b_full = handle_rpc_message({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "iconcraft_bundle", "arguments": {"theme": "weibei-ink", "detail": "full", "include_head": True}}})
        self.assertGreater(len(b_full["result"]["content"][0]["text"]), 50000)

        # iconcraft_theme css summary slimming
        t_sum = handle_rpc_message({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "iconcraft_theme", "arguments": {"theme": "apple-minimal", "format": "css"}}})
        self.assertLess(len(t_sum["result"]["content"][0]["text"]), 3000)
        self.assertTrue(any(c.get("type") == "resource_link" for c in t_sum["result"]["content"]))

        # iconcraft_list overview + pagination + field mask
        l_all = handle_rpc_message({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "iconcraft_list", "arguments": {}}})
        self.assertLess(len(l_all["result"]["content"][0]["text"]), 3000)
        l_page = handle_rpc_message({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "iconcraft_list", "arguments": {"kind": "shapes", "detail": "index", "offset": 0, "limit": 5, "fields": ["id", "category"]}}})
        lp = json.loads(l_page["result"]["content"][0]["text"])
        self.assertEqual(len(lp["shapes"]), 5)
        self.assertTrue(lp["pagination"]["has_next"])
        self.assertEqual(lp["pagination"]["next_offset"], 5)
        self.assertEqual(set(lp["shapes"][0].keys()), {"id", "category"})

        # Circuit breaker test
        big_payload = {"items": [{"id": f"i{i}", "desc": "x" * 200} for i in range(60)]}
        shrunk, links = apply_circuit_breaker("test_big", big_payload, detail="summary", max_chars=2000)
        self.assertTrue(shrunk["truncated"])
        self.assertEqual(shrunk["total_counts"]["items"], 60)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["type"], "resource_link")

        # Steering error
        err = handle_rpc_message({"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "iconcraft_theme", "arguments": {"theme": "nonexistent-mood"}}})
        self.assertTrue(err["result"]["isError"])
        ep = json.loads(err["result"]["content"][0]["text"])
        self.assertIn("hint", ep)
        self.assertTrue(ep["valid_examples"])

        # End-to-end 3-step MCP workflow: plan -> compose(ir_handle) -> refine(ir_handle)
        with tempfile.TemporaryDirectory() as tmp:
            p_res = handle_rpc_message({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {
                "name": "iconcraft_plan",
                "arguments": {"markdown": "# MCP 三步闭环\n---\n## 关键成果\n- KPI: 载荷降幅 = 99.8%\n- 说明：零损句柄直通。"},
            }})
            p_data = json.loads(p_res["result"]["content"][0]["text"])
            ir_handle = p_data["ir_handle"]
            c_res = handle_rpc_message({"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {
                "name": "iconcraft_compose",
                "arguments": {"ir_handle": ir_handle, "out_dir": str(Path(tmp) / "mcp_out"), "formats": ["html"], "browser_lint": False},
            }})
            c_data = json.loads(c_res["result"]["content"][0]["text"])
            self.assertTrue(c_data["ok"], c_data)
            r_res = handle_rpc_message({"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {
                "name": "iconcraft_refine",
                "arguments": {"ir_handle": c_data["ir_handle"], "page_id": "p02", "patch": {"density": "compact"}},
            }})
            r_data = json.loads(r_res["result"]["content"][0]["text"])
            self.assertEqual(r_data["modified_pages"], ["p02"])

            # iconcraft_export accepts bundle_handle seamlessly
            e_res = handle_rpc_message({"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {
                "name": "iconcraft_export",
                "arguments": {"ir_handle": r_data["ir_handle"], "bundle_handle": b_handle, "out_dir": str(Path(tmp) / "exp_out"), "formats": ["html"]},
            }})
            self.assertFalse(e_res["result"]["isError"], e_res)

    # ------------------------------------------------------------------
    # CLI integration checks (isolated ICONCRAFT_HOME)
    # ------------------------------------------------------------------
    def test_cli_stage7_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            env_iso = {"ICONCRAFT_HOME": str(td / "ic_home")}
            _run_cli("brand", "init", "--id", "corp", "--name", "Corp Brand", "--primary", "#006B54", "--mood", "consulting-pro", env_extra=env_iso)
            bl = json.loads(_run_cli("brand", "list", env_extra=env_iso).stdout)
            self.assertTrue(any(b["brand_id"] == "corp" for b in bl["brands"]))

            dtcg_p = td / "corp.dtcg.json"
            _run_cli("brand", "export-dtcg", "corp", "--out", str(dtcg_p), env_extra=env_iso)
            self.assertTrue(dtcg_p.is_file())
            _run_cli("brand", "import-dtcg", str(dtcg_p), "--id", "corp2", env_extra=env_iso)
            b_show = json.loads(_run_cli("brand", "show", "corp2", env_extra=env_iso).stdout)
            self.assertEqual(b_show["brand"]["primary_hex"], "#006B54")

            md_p = td / "deck.md"
            md_p.write_text("# CLI 验收\n---\n## 指标页\n- KPI: 准确率 = 100%\n- 说明：离线零依赖运行。\n", encoding="utf8")
            ir_p = td / "deck.ir.json"
            plan_out = json.loads(_run_cli("plan", str(md_p), "--brand", "corp", "--out", str(ir_p), env_extra=env_iso).stdout)
            self.assertEqual(plan_out["brand_id"], "corp")
            self.assertTrue(ir_p.is_file())

            comp_out = json.loads(_run_cli("compose", str(ir_p), "--out", str(td / "out"), "--formats", "html", "--no-browser-lint", env_extra=env_iso).stdout)
            self.assertTrue(comp_out["ok"], comp_out)

            ref_out = json.loads(_run_cli("refine", str(ir_p), "--page", "p02", "--patch", '{"density":"compact"}', env_extra=env_iso).stdout)
            self.assertEqual(ref_out["modified_pages"], ["p02"])

    # ------------------------------------------------------------------
    # End-to-End Browser Subprocess Gate (Markdown -> Brand -> Compose -> Editable PPTX)
    # ------------------------------------------------------------------
    @unittest.skipUnless(find_spec("playwright"), "playwright optional")
    def test_browser_gate_e2e_markdown_brand_compose_editable_pptx(self) -> None:
        if os.environ.get("ICONCRAFT_OFFLINE_AUDIT") == "1":
            self.skipTest("Playwright subprocess verified outside audit hook")
        if detect_browser()[0] == "none":
            self.skipTest("local browser unavailable")
        if os.environ.get("ICONCRAFT_BROWSER_TEST_CHILD") != "1":
            env = dict(os.environ, ICONCRAFT_BROWSER_TEST_CHILD="1")
            proc = subprocess.run(
                [sys.executable, "-m", "unittest",
                 "tests.test_stage7_director.Stage7DirectorTests.test_browser_gate_e2e_markdown_brand_compose_editable_pptx"],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(proc.returncode, 0, msg=f"{proc.stdout}\n{proc.stderr}")
            return

        md = """# 绿能科技 Q4 架构与经营复盘
audience: INTERNAL_BOARD_SECRET_999
> 备注: 仅供高管汇报使用。

---
## 核心经营指标
- KPI: 离线图标量 = 21,393 (+100%)
- KPI: OOXML 违例 = 0 项 (清零)
- 交付提速：中层版式力学显著降低多端排版漂移。
- 品牌一致：自定义企业色全链路通过 WCAG AA 校验。

---
## 零漂移技术架构
```mermaid
flowchart LR
  A[Markdown 大纲] --> B[Director IR v4]
  B --> C[DOM 实测 PPTX]
```
- 零外网：完全离线断网可运行。
"""
        with tempfile.TemporaryDirectory() as tmp:
            rep = compose_and_heal(
                md,
                Path(tmp) / "e2e_out",
                formats=("html", "png", "pptx"),
                brand_ref="#006B54",
                pptx_mode="editable",
                browser_lint=True,
                max_heal_rounds=2,
            )
            self.assertTrue(rep["ok"], rep)
            self.assertEqual(rep["blocked_requests"], [])
            self.assertTrue(rep["ooxml_valid"])
            self.assertTrue(rep["content_preserved"])
            self.assertGreaterEqual(rep["health_score"], 92.0, rep)
            self.assertTrue(validate_pptx(rep["outputs"]["pptx"]).ok)
            self.assertNotIn("INTERNAL_BOARD_SECRET_999", Path(rep["outputs"]["html"]).read_text(encoding="utf8"))


if __name__ == "__main__":
    unittest.main()
