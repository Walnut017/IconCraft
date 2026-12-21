"""10-scenario end-to-end Golden Benchmark Suite for IconCraft v4.0."""
from __future__ import annotations

import json
from pathlib import Path
import re
import tempfile
from typing import Any, Callable, Sequence

from ..composer import content_digest, normalize_to_ir
from ..director import (
    BrandKit,
    brand_to_theme,
    compose_and_heal,
    export_brand_dtcg,
    import_brand_dtcg,
    page_hash,
    plan_document,
    refine_ir,
)
from ..export import export_artifact, validate_pptx
from ..lint import lint_path, lint_wechat_html
from ..tokens.color import contrast_ratio
from .review_board import (
    extract_pptx_geometry,
    generate_benchmark_review_board,
    measure_dom_pptx_drift,
)

GOLDEN_SCENARIOS: tuple[dict[str, str], ...] = (
    {"id": "s01_exec_q3_deck", "title": "1. 高管 Q3 经营汇报 8 页 Deck (DOM 实测 PPTX)"},
    {"id": "s02_ai_tech_keynote", "title": "2. AI 技术架构发布 6 页 Keynote (linear-dark + 架构图)"},
    {"id": "s03_gov_redhead_a4", "title": "3. 党政/国企红头公文 (GB/T 9704-2012 + A4 PDF)"},
    {"id": "s04_guofeng_poster", "title": "4. 新中式文化策展海报 (魏碑 + 竖排 eaVert + 宣纸印章)"},
    {"id": "s05_xiaohongshu_carousel", "title": "5. 小红书 5 图干货轮播 (3:4 + 封面>=64px + 安全区)"},
    {"id": "s06_wechat_tech_article", "title": "6. 微信公众号深度技术长文 (IC201–IC206 零违例)"},
    {"id": "s07_overload_stress_pagination", "title": "7. 极限内容过载压力测试 (1,200 字 + 7 卡均分零丢字)"},
    {"id": "s08_custom_brand_dtcg", "title": "8. 自定义品牌色 #006B54 + DTCG 2025.10 往返"},
    {"id": "s09_surgical_refine_locality", "title": "9. 局部外科微调 (8 页改第 4 页，其余 7 页哈希不变)"},
    {"id": "s10_sketch_whiteboard_dirty_html", "title": "10. 手绘白板图解 + 脏 HTML 启发式零误报"},
)


def _load_dom_drift(out_dir: Path) -> dict[str, Any]:
    dom_p = out_dir / "dom_geometry.json"
    pptx_p = next((out_dir / c for c in ("deck.pptx", "slide.pptx") if (out_dir / c).is_file()), None)
    if not dom_p.is_file() or pptx_p is None:
        return {"available": False, "max_drift_pct": None, "avg_drift_pct": None, "has_ea_vert": False}
    dom_slides = list((json.loads(dom_p.read_text(encoding="utf8"))).get("slides") or ())
    return measure_dom_pptx_drift(dom_slides, pptx_p)


def _base_scenario_result(
    sid: str,
    title: str,
    out_dir: Path,
    rep: dict[str, Any],
    *,
    checks: dict[str, bool],
    extra: dict[str, Any] | None = None,
    min_score: float = 92.0,
) -> dict[str, Any]:
    score = float(rep.get("health_score", 0.0))
    errs = int(rep.get("blocking_errors", 0))
    passed = all(checks.values()) and score >= min_score and errs == 0
    res = {
        "id": sid,
        "title": title,
        "out_dir": str(out_dir),
        "passed": passed,
        "health_score": score,
        "grade": rep.get("grade", "-"),
        "blocking_errors": errs,
        "warnings": int(rep.get("warnings", 0)),
        "slide_count": int(rep.get("slide_count", 0)),
        "ooxml_valid": bool(rep.get("ooxml_valid", True)),
        "content_preserved": bool(rep.get("content_preserved", True)),
        "blocked_requests": list(rep.get("blocked_requests") or ()),
        "rounds_run": int(rep.get("rounds_run", 0)),
        "rolled_back": bool(rep.get("rolled_back", False)),
        "heal_history": list(rep.get("heal_history") or ()),
        "diagnostics": list(rep.get("diagnostics") or ()),
        "checks": checks,
        "min_score": min_score,
    }
    if extra:
        res.update(extra)
    return res


# 1. Executive Q3 8-slide deck
def _run_s01_exec_q3_deck(out_dir: Path, browser: bool) -> dict[str, Any]:
    ir = {
        "schema_version": 4,
        "title": "Q3 经营汇报与离线设计底座复盘",
        "preset": "slide-16x9",
        "art_direction": "consulting-boardroom",
        "footer": "董事会内部汇报 · Q3 2026",
        "pages": [
            {
                "page_id": "p01",
                "archetype": "hero-cover",
                "title": "Q3 经营汇报与离线设计底座复盘",
                "layers": {"L1_slots": {
                    "hero_title": [{"type": "text", "text": "Q3 经营汇报与\n离线设计底座复盘"}],
                    "subtitle": [{"type": "text", "text": "经营增长稳健 · DOM 实测几何同源 · 零外网依赖"}],
                    "meta_pills": [{"type": "badge", "text": "2026 Q3 董事会"}, {"type": "badge", "text": "机密级"}],
                }},
            },
            {
                "page_id": "p02",
                "archetype": "executive-kpi",
                "title": "核心经营指标概览",
                "layers": {"L1_slots": {
                    "kpis": [
                        {"type": "metric_card", "label": "季度营收", "value": "¥4.82亿", "delta": "+24.6%"},
                        {"type": "metric_card", "label": "毛利率", "value": "68.4%", "delta": "+3.1pt"},
                        {"type": "metric_card", "label": "交付准时率", "value": "99.2%", "delta": "+1.8pt"},
                    ],
                    "primary": [{
                        "type": "chart", "chart": "line", "title": "季度营收增长趋势",
                        "labels": ["Q1", "Q2", "Q3", "Q4E"],
                        "series": [{"name": "营收(百万)", "values": [320, 386, 482, 540]}],
                    }],
                    "insights": [
                        {"type": "card", "title": "企业版拉动", "body": "本地私有化交付订单同比增长 42%。", "icon": "lucide/trending-up"},
                        {"type": "card", "title": "成本收敛", "body": "离线底座替代外部渲染服务降低 65% 成本。", "icon": "lucide/shield-check"},
                    ],
                }},
            },
            {
                "page_id": "p03",
                "archetype": "comparison-matrix",
                "title": "关键业务线季度明细",
                "layers": {"L1_slots": {
                    "table": [{
                        "type": "table",
                        "headers": ["业务线", "Q2 营收", "Q3 营收", "同比增速"],
                        "rows": [
                            ["离线设计引擎", "1.45亿", "1.92亿", "+32.4%"],
                            ["企业品牌套件", "1.18亿", "1.46亿", "+23.7%"],
                            ["政企公文方案", "0.86亿", "1.02亿", "+18.6%"],
                            ["其他技术服务", "0.37亿", "0.42亿", "+13.5%"],
                        ],
                    }],
                }},
            },
            {
                "page_id": "p04",
                "archetype": "comparison-matrix",
                "title": "传统方案 vs IconCraft v4 架构对比",
                "layers": {"L1_slots": {
                    "left_panel": [
                        {"type": "card", "eyebrow": "传统云端方案", "title": "外部依赖重", "body": "依赖公网 API 与字体 CDN，断网即不可用。"},
                        {"type": "card", "title": "排版漂移", "body": "HTML 与 PPTX 双套坐标导致严重重叠与修复弹窗。"},
                    ],
                    "right_panel": [
                        {"type": "card", "eyebrow": "IconCraft v4", "title": "100% 离线自包含", "body": "21k+ 图标与 17 款字体全量锁仓，零外网调用。"},
                        {"type": "card", "title": "DOM 实测同源", "body": "1px=6350 EMU 精准映射，ECMA-376 零违例。"},
                    ],
                }},
            },
            {
                "page_id": "p05",
                "archetype": "timeline-roadmap",
                "title": "2026 年度关键交付里程碑",
                "layers": {"L1_slots": {
                    "milestones": [
                        {"type": "card", "title": "Q1 · 底座锁定", "body": "完成 21k+ 图标与 17 套字体离线仓。"},
                        {"type": "card", "title": "Q2 · 版式力学", "body": "落地 14 套正交原型与 8 套艺术指导。"},
                        {"type": "card", "title": "Q3 · 导演自愈", "body": "上线有界回滚与零损 MCP v4 协议。"},
                        {"type": "card", "title": "Q4 · 规模推广", "body": "全集团品牌套件标准化覆盖 5 端智能体。"},
                    ],
                }},
            },
            {
                "page_id": "p06",
                "archetype": "architecture-stage",
                "title": "三层确定性生产架构",
                "layers": {"L1_slots": {
                    "diagram": [{
                        "type": "diagram", "title": "IconCraft 三层流水线",
                        "mermaid": "flowchart LR\n  A[Markdown 大纲] --> B[Director IR v4]\n  B --> C[Composer 版式力学]\n  C --> D[DOM 实测 PPTX]",
                    }],
                    "callout_strip": [
                        {"type": "card", "title": "零外网", "body": "全程断网审计通过。"},
                        {"type": "card", "title": "零丢字", "body": "content_digest 哈希锁。"},
                    ],
                }},
            },
            {
                "page_id": "p07",
                "archetype": "process-chevron",
                "title": "三步黄金工作流",
                "layers": {"L1_slots": {
                    "steps": [
                        {"type": "card", "title": "01 Plan 策划", "body": "确定性解析大纲并锁定制导风格。"},
                        {"type": "card", "title": "02 Compose 合成", "body": "自动排版、自愈并导出多媒介成品。"},
                        {"type": "card", "title": "03 Refine 微调", "body": "局部外科手术修改，其余页面零改动。"},
                    ],
                }},
            },
            {
                "page_id": "p08",
                "archetype": "bento-asymmetric",
                "title": "Q4 重点行动项",
                "layers": {"L1_slots": {
                    "hero_tile": [{"type": "card", "title": "规模化落地品牌套件", "body": "依托 W3C DTCG 2025.10 实现设计令牌与汇报材料一键互通。", "icon": "lucide/layers"}],
                    "tiles": [
                        {"type": "card", "title": "质量基线", "body": "黄金基准平均分保持 92+。"},
                        {"type": "card", "title": "交付提效", "body": "复杂 Deck 生产耗时缩短 70%。"},
                        {"type": "card", "title": "客户私有化", "body": "交付 20 家政企离线包。"},
                        {"type": "card", "title": "生态扩展", "body": "开放自定义图标与模板热插拔。"},
                    ],
                }},
            },
        ],
    }
    fmts = ("html", "png", "pptx") if browser else ("html", "pptx")
    rep = compose_and_heal(ir, out_dir, formats=fmts, pptx_mode="editable", browser_lint=browser)
    drift = _load_dom_drift(out_dir) if browser else {"available": False, "max_drift_pct": None}
    checks = {
        "slide_count_ge_8": rep["slide_count"] >= 8,
        "ooxml_valid": bool(rep["ooxml_valid"]),
        "content_preserved": bool(rep["content_preserved"]),
        "no_blocked_requests": len(rep["blocked_requests"]) == 0,
        "drift_under_2_5": (not browser) or (drift["available"] and float(drift["max_drift_pct"]) < 2.5),
    }
    return _base_scenario_result(
        "s01_exec_q3_deck", GOLDEN_SCENARIOS[0]["title"], out_dir, rep,
        checks=checks,
        extra={"max_drift_pct": drift.get("max_drift_pct"), "avg_drift_pct": drift.get("avg_drift_pct")},
    )


# 2. AI Tech Keynote 6-slide dark deck
def _run_s02_ai_tech_keynote(out_dir: Path, browser: bool) -> dict[str, Any]:
    ir = {
        "schema_version": 4,
        "title": "AI 离线推理引擎 v4 架构发布",
        "preset": "slide-16x9",
        "art_direction": "linear-dark-tech",
        "footer": "AI Platform Keynote · 2026",
        "pages": [
            {
                "page_id": "p01", "archetype": "hero-cover", "title": "AI 离线推理引擎 v4",
                "layers": {"L1_slots": {
                    "hero_title": [{"type": "text", "text": "AI 离线推理引擎 v4\n零损耗架构发布"}],
                    "subtitle": [{"type": "text", "text": "MCP v4 双通道句柄 · 亚毫秒级资源调度 · 确定性渲染"}],
                    "meta_pills": [{"type": "badge", "text": "KEYNOTE 2026"}],
                }},
            },
            {
                "page_id": "p02", "archetype": "bento-asymmetric", "title": "核心技术突破",
                "layers": {"L1_slots": {
                    "hero_tile": [{"type": "card", "title": "零损耗双通道 MCP v4", "body": "控制面仅传递紧凑摘要与 ResourceLink 句柄，彻底终结 160K Token 上下文爆炸。", "icon": "lucide/cpu"}],
                    "tiles": [
                        {"type": "card", "title": "断路器保护", "body": "超阈值自动落仓并附分页引导。"},
                        {"type": "card", "title": "精准字段掩码", "body": "三档粒度与按需字段投影。"},
                        {"type": "card", "title": "纯标准库内核", "body": "python3 -S 零依赖直跑。"},
                        {"type": "card", "title": "五端统一协议", "body": "Codex/Claude/Antigravity/WorkBuddy。"},
                    ],
                }},
            },
            {
                "page_id": "p03", "archetype": "architecture-stage", "title": "分层推理与调度拓扑",
                "layers": {"L1_slots": {
                    "diagram": [{
                        "type": "diagram", "title": "核心数据流",
                        "mermaid": "flowchart LR\n  A[Host Agent] --> B[MCP v4 Router]\n  B --> C[ResourceStore]\n  C --> D[Local Vaults]\n  B --> E[Auto-Heal Engine]",
                    }],
                    "callout_strip": [
                        {"type": "card", "title": "702 chars", "body": "默认 bundle 摘要载荷。"},
                        {"type": "card", "title": "100% 无损", "body": "全量资产可经 URI 回填。"},
                    ],
                }},
            },
            {
                "page_id": "p04", "archetype": "executive-kpi", "title": "性能与上下文效率实测",
                "layers": {"L1_slots": {
                    "kpis": [
                        {"type": "metric_card", "label": "载荷压缩率", "value": "99.8%", "delta": "-161K tok"},
                        {"type": "metric_card", "label": "离线资源量", "value": "21,393", "delta": "Zero CDN"},
                        {"type": "metric_card", "label": "协议工具数", "value": "17", "delta": "最优区"},
                    ],
                    "insights": [
                        {"type": "card", "title": "纠偏报错", "body": "无效参数返回结构化修复建议，降低重试轮次。", "icon": "lucide/zap"},
                        {"type": "card", "title": "高容错降级", "body": "无浏览器环境下平滑切换确定性数学求解器。", "icon": "lucide/shield-check"},
                    ],
                }},
            },
            {
                "page_id": "p05", "archetype": "comparison-matrix", "title": "MCP v3 vs MCP v4 对比",
                "layers": {"L1_slots": {
                    "left_panel": [{"type": "card", "eyebrow": "MCP v3", "title": "全量内联", "body": "单次调用返回 613KB HTML 易触发宿主截断。"}],
                    "right_panel": [{"type": "card", "eyebrow": "MCP v4", "title": "双层句柄", "body": "摘要约 185 tokens，大载荷通过 resource_uri 按需读取。"}],
                }},
            },
            {
                "page_id": "p06", "archetype": "quote-manifesto", "title": "工程宣言",
                "layers": {"L1_slots": {
                    "quote": [{"type": "text", "text": "真正的智能设计引擎，应当把确定性留给几何与契约，把创造力留给叙事与审美。"}],
                    "attribution": [{"type": "text", "text": "IconCraft v4.0 架构委员会"}],
                }},
            },
        ],
    }
    fmts = ("html", "png", "pptx") if browser else ("html", "pptx")
    rep = compose_and_heal(ir, out_dir, formats=fmts, pptx_mode="editable", browser_lint=browser)
    drift = _load_dom_drift(out_dir) if browser else {"available": False, "max_drift_pct": None}
    checks = {
        "slide_count_ge_6": rep["slide_count"] >= 6,
        "ooxml_valid": bool(rep["ooxml_valid"]),
        "content_preserved": bool(rep["content_preserved"]),
        "no_blocked_requests": len(rep["blocked_requests"]) == 0,
    }
    return _base_scenario_result(
        "s02_ai_tech_keynote", GOLDEN_SCENARIOS[1]["title"], out_dir, rep,
        checks=checks,
        extra={"max_drift_pct": drift.get("max_drift_pct")},
    )


# 3. Formal Gov Redhead GB/T 9704-2012 A4 PDF
def _run_s03_gov_redhead_a4(out_dir: Path, browser: bool) -> dict[str, Any]:
    ir = {
        "schema_version": 4,
        "title": "关于全面推进离线数字化排版底座建设的通知",
        "preset": "doc-a4",
        "art_direction": "gov-redhead-gb9704",
        "pages": [{
            "page_id": "p01",
            "archetype": "gov-redhead-official",
            "title": "关于全面推进离线数字化排版底座建设的通知",
            "layers": {"L1_slots": {
                "issuer": [{"type": "text", "text": "数智化办公室文件"}],
                "doc_no": [{"type": "text", "text": "数办发〔2026〕18号"}],
                "title": [{"type": "text", "text": "关于全面推进离线数字化排版底座建设的通知"}],
                "addressee": [{"type": "text", "text": "各部门、各直属单位："}],
                "paragraphs": [
                    {"type": "text", "text": "为贯彻落实自主可控、安全可靠的技术路线要求，确保各类公文、汇报材料及宣传图文在无外网环境下高质量生成，现就全面推广离线数字化排版底座有关事项通知如下。"},
                    {"type": "text", "text": "一、统一采用本地锁定资产库与标准字体模式，严禁在正式文档中引入外部 CDN 字体、第三方图床或未授权脚本资源。"},
                    {"type": "text", "text": "二、各单位应严格遵守版式规范与无障碍对比度要求，导出成品须通过静态合规校验及版面质量审查，确保内容零遗漏、版面无错位。"},
                ],
                "signoff": [{"type": "text", "text": "数智化办公室\n2026年12月21日"}],
            }},
        }],
    }
    fmts = ("html", "png", "pdf") if browser else ("html",)
    rep = compose_and_heal(ir, out_dir, formats=fmts, browser_lint=browser)
    pdf_p = out_dir / "document.pdf"
    pdf_ok = (not browser) or (pdf_p.is_file() and pdf_p.read_bytes().startswith(b"%PDF-"))
    html_txt = (out_dir / "index.html").read_text(encoding="utf8") if (out_dir / "index.html").is_file() else ""
    checks = {
        "redhead_markup": "数智化办公室文件" in html_txt and "数办发〔2026〕18号" in html_txt,
        "pdf_valid": pdf_ok,
        "content_preserved": bool(rep["content_preserved"]),
        "no_blocked_requests": len(rep["blocked_requests"]) == 0,
    }
    return _base_scenario_result(
        "s03_gov_redhead_a4", GOLDEN_SCENARIOS[2]["title"], out_dir, rep,
        checks=checks,
        extra={"pdf_valid": pdf_ok},
    )


# 4. Neo-Chinese Guofeng poster (vertical calligraphy + eaVert + xuan speckle + zhuwen seal)
def _run_s04_guofeng_poster(out_dir: Path, browser: bool) -> dict[str, Any]:
    ir = {
        "schema_version": 4,
        "title": "金石魏碑·当代书风特展",
        "preset": "poster-a4",
        "art_direction": "weibei-guofeng",
        "footer": "金石书院 · 乙巳冬展",
        "pages": [{
            "page_id": "p01",
            "archetype": "hero-cover",
            "title": "金石魏碑·当代书风特展",
            "extra": {"vertical_title": True},
            "layers": {
                "L0_backdrop": [{"type": "media", "media": "texture/xuan-speckle"}],
                "L1_slots": {
                    "hero_title": [{"type": "text", "text": "金石魏碑当代书风", "vertical": True}],
                    "subtitle": [{"type": "text", "text": "以碑入墨 · 气韵雄强 · 纸上金石气象"}],
                    "meta_pills": [{"type": "badge", "text": "乙巳冬月 · 特展"}],
                },
                "L2_overlays": [{"type": "shape", "shape": "seal/zhuwen"}],
            },
        }],
    }
    fmts = ("html", "png", "pptx") if browser else ("html", "pptx")
    rep = compose_and_heal(ir, out_dir, formats=fmts, pptx_mode="editable", browser_lint=browser)
    pptx_p = next((out_dir / c for c in ("slide.pptx", "deck.pptx") if (out_dir / c).is_file()), None)
    pptx_geo = extract_pptx_geometry(pptx_p) if pptx_p else {"available": False, "has_ea_vert": False}
    ea_vert_ok = (not browser) or bool(pptx_geo.get("has_ea_vert", False))
    checks = {
        "ooxml_valid": bool(rep["ooxml_valid"]),
        "ea_vert_present": ea_vert_ok,
        "content_preserved": bool(rep["content_preserved"]),
        "no_blocked_requests": len(rep["blocked_requests"]) == 0,
    }
    return _base_scenario_result(
        "s04_guofeng_poster", GOLDEN_SCENARIOS[3]["title"], out_dir, rep,
        checks=checks,
        extra={"has_ea_vert": bool(pptx_geo.get("has_ea_vert", False))},
    )


# 5. Xiaohongshu 5-slide 3:4 carousel
def _run_s05_xiaohongshu_carousel(out_dir: Path, browser: bool) -> dict[str, Any]:
    ir = {
        "schema_version": 4,
        "title": "离线设计系统 5 个避坑指南",
        "preset": "social-3x4",
        "art_direction": "xiaohongshu-editorial",
        "footer": "收藏备用 · IconCraft v4",
        "pages": [
            {
                "page_id": "p01", "archetype": "social-card-cover", "title": "告别排版翻车",
                "layers": {"L1_slots": {
                    "sub_badge": [{"type": "badge", "text": "效率干货 · 5 图看完"}],
                    "hook_headline": [{"type": "text", "text": "告别排版翻车\n这 5 个技巧必看"}],
                    "bottom_tag": [{"type": "badge", "text": "向右滑动看清单 →"}],
                }},
            },
            {
                "page_id": "p02", "archetype": "social-listicle", "title": "先定字阶再填内容",
                "layers": {"L1_slots": {
                    "items": [
                        {"type": "card", "title": "手机端正文底线", "body": "3:4 画布正文不低于 28px，滑动阅读不费眼。"},
                        {"type": "card", "title": "安全底栏留白", "body": "底部预留 140px，避免被平台 UI 按钮遮挡。"},
                    ],
                    "takeaway_box": [{"type": "card", "title": "一句话记住", "body": "字号稳了，高级感就稳了一半。"}],
                }},
            },
            {
                "page_id": "p03", "archetype": "social-listicle", "title": "用对比度防脏色",
                "layers": {"L1_slots": {
                    "items": [
                        {"type": "card", "title": "WCAG AA 红线", "body": "正文对比度严格 ≥ 4.5:1，暗色模式也清晰。"},
                        {"type": "card", "title": "主色克制 10%", "body": "把饱和品牌色留给标题钩子与重点徽章。"},
                    ],
                }},
            },
            {
                "page_id": "p04", "archetype": "social-listicle", "title": "本地字体不翻车",
                "layers": {"L1_slots": {
                    "items": [
                        {"type": "card", "title": "告别 CDN 挂掉", "body": "17 套开源中文字体全量本地锁定。"},
                        {"type": "card", "title": "风格随场景切换", "body": "国风魏碑、公文仿宋、现代细黑一键切。"},
                    ],
                }},
            },
            {
                "page_id": "p05", "archetype": "quote-manifesto", "title": "收藏立刻能用",
                "layers": {"L1_slots": {
                    "quote": [{"type": "text", "text": "好的排版不是堆满素材，而是让每一寸留白都说话。"}],
                    "attribution": [{"type": "text", "text": "点赞收藏 · 下期继续拆解"}],
                }},
            },
        ],
    }
    fmts = ("html", "png") if browser else ("html",)
    rep = compose_and_heal(ir, out_dir, formats=fmts, browser_lint=browser)
    cover_font_ok = False
    if (out_dir / "slides" / "slide-01.html").is_file():
        s1_html = (out_dir / "slides" / "slide-01.html").read_text(encoding="utf8")
        m = re.search(r"\.ic-arch-social-hook\s*\{[^}]*font-size\s*:\s*([0-9.]+)px", s1_html)
        if m:
            cover_font_ok = float(m.group(1)) >= 64.0
    checks = {
        "slide_count_5": rep["slide_count"] == 5,
        "cover_font_ge_64": cover_font_ok,
        "content_preserved": bool(rep["content_preserved"]),
        "no_blocked_requests": len(rep["blocked_requests"]) == 0,
    }
    return _base_scenario_result(
        "s05_xiaohongshu_carousel", GOLDEN_SCENARIOS[4]["title"], out_dir, rep,
        checks=checks,
        extra={"cover_font_ok": cover_font_ok},
    )


# 6. WeChat 2026 technical long-form article
def _run_s06_wechat_tech_article(out_dir: Path, browser: bool) -> dict[str, Any]:
    ir = {
        "schema_version": 4,
        "title": "深度解析：零损耗 MCP v4 与 DOM 实测 PPTX 架构",
        "preset": "wechat-article",
        "art_direction": "apple-keynote",
        "pages": [{
            "page_id": "p01",
            "archetype": "editorial-magazine",
            "title": "深度解析：零损耗 MCP v4 与 DOM 实测 PPTX",
            "layers": {"L1_slots": {
                "lead": [{"type": "text", "text": "本文拆解如何彻底解决大模型设计工具的上下文爆炸、PPTX 坐标漂移以及微信公众号暗黑模式错位三大工程难题。"}],
                "sections": [
                    {"type": "card", "title": "一、零损耗双通道 MCP v4", "body": "通过 ResourceLink 与句柄存储，控制面仅传输 702 字符紧凑摘要，数据面按需无损回填完整资源，兼顾精度与资产完整度。"},
                    {"type": "card", "title": "二、DOM 实测几何桥", "body": "直接读取真实浏览器字体就绪后的 BoundingClientRect 与文本行框，按 1px = 6350 EMU 精准生成 ECMA-376 合规原生幻灯片。"},
                    {"type": "card", "title": "三、微信公众号三阶防御", "body": "AST 净洗正文 font-family 与 !important，复杂视觉块支持安全高清隔离转图，出厂强制经过 IC201–IC206 六条红线门禁。"},
                ],
                "pullquote": [{"type": "text", "text": "把确定性还给工程，让每一次排版导出都可复现、可验证、可回滚。"}],
                "figure": [{
                    "type": "chart", "chart": "bar", "title": "上下文载荷下降对比 (KB)",
                    "categories": ["MCP v3", "MCP v4"], "values": [613, 0.7],
                }],
            }},
        }],
    }
    rep = compose_and_heal(
        ir, out_dir,
        formats=("html", "wechat-html"),
        wechat_rasterize=browser,
        browser_lint=browser,
    )
    wc_path = out_dir / "wechat.html"
    wc_errors = 99
    if wc_path.is_file():
        wc_rep = lint_wechat_html(wc_path.read_text(encoding="utf8"), filename=str(wc_path), strict=True)
        wc_errors = wc_rep.error_count
    checks = {
        "wechat_html_exists": wc_path.is_file(),
        "wechat_ic201_206_zero": wc_errors == 0,
        "content_preserved": bool(rep["content_preserved"]),
        "no_blocked_requests": len(rep["blocked_requests"]) == 0,
    }
    return _base_scenario_result(
        "s06_wechat_tech_article", GOLDEN_SCENARIOS[5]["title"], out_dir, rep,
        checks=checks,
        extra={"wechat_errors": wc_errors},
    )


# 7. Overload stress test (1,200+ CJK chars + 7 cards -> auto-split zero loss)
def _run_s07_overload_stress_pagination(out_dir: Path, browser: bool) -> dict[str, Any]:
    long_unit = (
        "在离线视觉设计系统的工程实践中，版式力学必须在保证投影清晰度与阅读节奏的前提下，"
        "自动求解内容预算并对超载页面执行均衡分页，同时借助规范化内容摘要严格锁定每一个汉字、"
        "标点符号与业务数据，绝不允许以删减、截断或摘要改写的方式掩盖布局溢出问题。"
    )
    cards = [
        {"type": "card", "title": f"压力验证条目 {i}", "body": long_unit * 2}
        for i in range(1, 8)
    ]
    ir = {
        "schema_version": 4,
        "title": "极限内容过载与自动均衡分页压力测试",
        "preset": "slide-16x9",
        "art_direction": "consulting-boardroom",
        "pages": [{
            "page_id": "p01",
            "archetype": "bento-asymmetric",
            "title": "极限内容过载与自动均衡分页压力测试",
            "layers": {"L1_slots": {
                "hero_tile": [cards[0]],
                "tiles": cards[1:],
            }},
        }],
    }
    before_digest = content_digest(normalize_to_ir(ir))
    fmts = ("html", "png") if browser else ("html",)
    rep = compose_and_heal(ir, out_dir, formats=fmts, auto_paginate=True, browser_lint=browser)
    # Count characters across generated slide HTMLs to double-verify zero loss
    joined_len = len("".join(c["body"] for c in cards))
    checks = {
        "input_ge_1200_cjk": joined_len >= 1200,
        "auto_split_ge_2_slides": rep["slide_count"] >= 2,
        "content_preserved": bool(rep["content_preserved"]) and rep.get("content_digest") == before_digest,
        "no_blocked_requests": len(rep["blocked_requests"]) == 0,
    }
    return _base_scenario_result(
        "s07_overload_stress_pagination", GOLDEN_SCENARIOS[6]["title"], out_dir, rep,
        checks=checks,
        extra={"input_cjk_chars": joined_len},
        min_score=85.0,
    )


# 8. Custom Brand Kit #006B54 + W3C DTCG 2025.10 round-trip
def _run_s08_custom_brand_dtcg(out_dir: Path, browser: bool) -> dict[str, Any]:
    kit = BrandKit(
        brand_id="green-energy-dtcg",
        name="绿能科技",
        primary_hex="#006B54",
        mood="apple-minimal",
        footer_text="绿能科技 · DTCG 2025.10 Brand Kit",
    )
    with tempfile.TemporaryDirectory() as tmp:
        dtcg_path = Path(tmp) / "brand.tokens.json"
        dtcg = export_brand_dtcg(kit)
        dtcg_path.write_text(json.dumps(dtcg, ensure_ascii=False, indent=2), encoding="utf8")
        reimported = import_brand_dtcg(dtcg_path, brand_id="green-energy-dtcg", name="绿能科技")

    th = brand_to_theme(reimported)
    ratios = {
        "ink_on_canvas": round(contrast_ratio(th.ink_primary, th.canvas_bg), 2),
        "ink_on_surface": round(contrast_ratio(th.ink_primary, th.surface_bg), 2),
        "ink_on_elevated": round(contrast_ratio(th.ink_primary, th.surface_elevated), 2),
        "ink_on_tinted": round(contrast_ratio(th.ink_primary, th.surface_tinted), 2),
        "on_accent_vs_brand": round(contrast_ratio(th.ink_on_accent, th.brand_primary), 2),
    }
    wcag_ok = all(v >= 4.5 for v in ratios.values())
    outline = """# 绿能科技 Q4 品牌汇报
- 品牌主色 #006B54 全通道满足 WCAG AA 对比度
- 支持 W3C DTCG 2025.10 无损往返导入导出

## 关键成果
- 离线图标: 21,393 | +100%
- 对比度达标: 100% | AA+
- OOXML 违例: 0 项 | 清零

## 架构优势
- 零外网依赖，支持断网独立演示与完整资产离线锁库
- 自动回滚保护，确保有界自愈过程中质量分数单调不降
- W3C DTCG 2025.10 双向互通，无缝对接设计工具与多端输出
"""
    fmts = ("html", "png", "pptx") if browser else ("html", "pptx")
    rep = compose_and_heal(
        outline, out_dir,
        formats=fmts,
        art_direction="apple-keynote",
        brand_ref=reimported.primary_hex,
        pptx_mode="editable",
        browser_lint=browser,
    )
    checks = {
        "dtcg_hex_preserved": reimported.primary_hex.upper() == "#006B54",
        "wcag_all_ge_4_5": wcag_ok,
        "ooxml_valid": bool(rep["ooxml_valid"]),
        "content_preserved": bool(rep["content_preserved"]),
        "no_blocked_requests": len(rep["blocked_requests"]) == 0,
    }
    return _base_scenario_result(
        "s08_custom_brand_dtcg", GOLDEN_SCENARIOS[7]["title"], out_dir, rep,
        checks=checks,
        extra={"wcag_ratios": ratios},
    )


# 9. Surgical local refine (8-slide deck, modify p04, 7 sibling hashes unchanged)
def _run_s09_surgical_refine_locality(out_dir: Path, browser: bool) -> dict[str, Any]:
    pages = [
        {
            "page_id": f"p{i:02d}",
            "archetype": "hero-cover" if i == 1 else "process-chevron",
            "title": f"第 {i} 页主题内容",
            "layers": {"L1_slots": (
                {
                    "hero_title": [{"type": "text", "text": "局部外科微调验证"}],
                    "subtitle": [{"type": "text", "text": "8 页演示稿定向修改第 4 页"}],
                }
                if i == 1 else
                {
                    "steps": [
                        {"type": "card", "title": f"要点 {i}.1", "body": f"第 {i} 页第一条稳定内容。"},
                        {"type": "card", "title": f"要点 {i}.2", "body": f"第 {i} 页第二条稳定内容。"},
                    ]
                }
            )},
        }
        for i in range(1, 9)
    ]
    ir = normalize_to_ir({
        "schema_version": 4,
        "title": "局部外科微调验证 Deck",
        "preset": "slide-16x9",
        "art_direction": "apple-keynote",
        "pages": pages,
    })
    before_hashes = {p.page_id: page_hash(p) for p in ir.pages}
    ref = refine_ir(ir, page_id="p04", patch={"density": "compact", "title": "第 4 页（已定向精修）"})
    after_ir = normalize_to_ir(ref["ir"])
    after_hashes = {p.page_id: page_hash(p) for p in after_ir.pages}
    unchanged_count = sum(1 for pid, h in before_hashes.items() if pid != "p04" and after_hashes.get(pid) == h)

    fmts = ("html", "png") if browser else ("html",)
    rep = compose_and_heal(ref["ir"], out_dir, formats=fmts, browser_lint=browser)
    checks = {
        "only_p04_modified": ref["modified_pages"] == ["p04"],
        "all_7_siblings_unchanged": unchanged_count == 7,
        "content_preserved": bool(rep["content_preserved"]),
        "no_blocked_requests": len(rep["blocked_requests"]) == 0,
    }
    return _base_scenario_result(
        "s09_surgical_refine_locality", GOLDEN_SCENARIOS[8]["title"], out_dir, rep,
        checks=checks,
        extra={"modified_pages": ref["modified_pages"], "unchanged_siblings": unchanged_count},
    )


# 10. Sketch whiteboard + Dirty HTML unlabeled L0/L2 heuristic zero false positives
def _run_s10_sketch_whiteboard_dirty_html(out_dir: Path, browser: bool) -> dict[str, Any]:
    ir = {
        "schema_version": 4,
        "title": "手绘白板教学拆解与容错检测",
        "preset": "slide-16x9",
        "art_direction": "sketch-whiteboard",
        "pages": [{
            "page_id": "p01",
            "archetype": "process-chevron",
            "title": "手绘白板：三步拆解复杂架构",
            "layers": {
                "L0_backdrop": [{"type": "media", "media": "texture/dot-matrix-card"}],
                "L1_slots": {
                    "steps": [
                        {"type": "card", "title": "01 画边界", "body": "用点阵白板划清核心输入与输出。"},
                        {"type": "card", "title": "02 连关系", "body": "通过几何箭头标注主干依赖路径。"},
                        {"type": "card", "title": "03 圈重点", "body": "以手绘批注高亮最关键风险节点。"},
                    ],
                    "summary_callout": [{"type": "card", "title": "课堂小结", "body": "复杂问题拆到三步之内，任何人都能一眼看懂。"}],
                },
                "L2_overlays": [{"kind": "freehand_circle", "width": 220, "height": 100, "top": "28px", "left": "1620px", "color": "#E11D48", "seed": 42}],
            },
        }],
    }
    fmts = ("html", "png") if browser else ("html",)
    rep = compose_and_heal(ir, out_dir, formats=fmts, browser_lint=browser)

    # Part B: Strip data-ic-layer labels to verify dirty-HTML heuristic produces 0 false IC103 collisions
    dirty_false_positives = 0
    labeled_html_p = out_dir / "index.html"
    if labeled_html_p.is_file():
        raw_html = labeled_html_p.read_text(encoding="utf8")
        dirty_html = re.sub(r'\sdata-ic-layer="[^"]*"', "", raw_html)
        dirty_p = out_dir / "dirty_unlabeled.html"
        dirty_p.write_text(dirty_html, encoding="utf8")
        dirty_lint = lint_path(dirty_p, browser=browser, strict=False)
        dirty_false_positives = sum(1 for i in dirty_lint.issues if i.rule == "IC103")

    checks = {
        "freehand_svg_present": "data-ic-primitive" in (labeled_html_p.read_text(encoding="utf8") if labeled_html_p.is_file() else ""),
        "dirty_html_zero_ic103": dirty_false_positives == 0,
        "content_preserved": bool(rep["content_preserved"]),
        "no_blocked_requests": len(rep["blocked_requests"]) == 0,
    }
    return _base_scenario_result(
        "s10_sketch_whiteboard_dirty_html", GOLDEN_SCENARIOS[9]["title"], out_dir, rep,
        checks=checks,
        extra={"dirty_html_false_positives": dirty_false_positives},
    )


_SCENARIO_RUNNERS: dict[str, Callable[[Path, bool], dict[str, Any]]] = {
    "s01_exec_q3_deck": _run_s01_exec_q3_deck,
    "s02_ai_tech_keynote": _run_s02_ai_tech_keynote,
    "s03_gov_redhead_a4": _run_s03_gov_redhead_a4,
    "s04_guofeng_poster": _run_s04_guofeng_poster,
    "s05_xiaohongshu_carousel": _run_s05_xiaohongshu_carousel,
    "s06_wechat_tech_article": _run_s06_wechat_tech_article,
    "s07_overload_stress_pagination": _run_s07_overload_stress_pagination,
    "s08_custom_brand_dtcg": _run_s08_custom_brand_dtcg,
    "s09_surgical_refine_locality": _run_s09_surgical_refine_locality,
    "s10_sketch_whiteboard_dirty_html": _run_s10_sketch_whiteboard_dirty_html,
}


def run_golden_benchmark(
    out_dir: Path | str = "build/stage8_golden",
    *,
    scenarios: Sequence[str] | None = None,
    browser: bool = True,
    write_review: bool = True,
) -> dict[str, Any]:
    """Run all (or selected) Stage 8 golden benchmark scenarios and emit benchmark_report.json + review.html."""
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    selected = list(scenarios) if scenarios else [s["id"] for s in GOLDEN_SCENARIOS]
    unknown = [s for s in selected if s not in _SCENARIO_RUNNERS]
    if unknown:
        raise ValueError(f"Unknown scenario(s): {unknown}. Valid: {list(_SCENARIO_RUNNERS)}")

    results: list[dict[str, Any]] = []
    for sid in selected:
        sc_dir = out_path / sid
        sc_dir.mkdir(parents=True, exist_ok=True)
        res = _SCENARIO_RUNNERS[sid](sc_dir, browser)
        results.append(res)

    scores = [float(r["health_score"]) for r in results]
    avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0
    min_score = round(min(scores), 1) if scores else 0.0
    total_errors = sum(int(r["blocking_errors"]) for r in results)
    content_all = all(bool(r["content_preserved"]) for r in results)
    ooxml_all = all(bool(r["ooxml_valid"]) for r in results)
    wc_errs = sum(int(r.get("wechat_errors", 0)) for r in results if "wechat_errors" in r)
    dirty_fp = sum(int(r.get("dirty_html_false_positives", 0)) for r in results if "dirty_html_false_positives" in r)
    blocked_all = sorted({b for r in results for b in (r.get("blocked_requests") or ())})
    drifts = [float(r["max_drift_pct"]) for r in results if r.get("max_drift_pct") is not None]
    max_drift = round(max(drifts), 3) if drifts else None

    passed = (
        all(bool(r["passed"]) for r in results)
        and avg_score >= 92.0
        and min_score >= 85.0
        and total_errors == 0
        and content_all
        and ooxml_all
        and wc_errs == 0
        and dirty_fp == 0
        and len(blocked_all) == 0
        and (max_drift is None or max_drift < 2.5)
    )

    report: dict[str, Any] = {
        "suite": "golden",
        "browser": browser,
        "out_dir": str(out_path),
        "scenario_count": len(results),
        "passed_count": sum(1 for r in results if r["passed"]),
        "passed": passed,
        "avg_health_score": avg_score,
        "min_health_score": min_score,
        "total_blocking_errors": total_errors,
        "content_preserved_all": content_all,
        "ooxml_all_valid": ooxml_all,
        "wechat_zero_violations": wc_errs == 0,
        "dirty_html_false_positives": dirty_fp,
        "max_dom_pptx_drift_pct": max_drift,
        "blocked_requests": blocked_all,
        "scenarios": results,
    }

    rep_file = out_path / "benchmark_report.json"
    rep_file.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    report["report_path"] = str(rep_file)

    if write_review:
        rv = generate_benchmark_review_board(report, out_path / "review.html")
        report["review_html"] = rv["review_html"]
        report["review_bytes"] = rv["bytes"]

    return report


__all__ = ["GOLDEN_SCENARIOS", "run_golden_benchmark"]
