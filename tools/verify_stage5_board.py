"""Stage 5 Visual Verification Board: mixed-asset slide deck (KPI + Chart + Diagram + Media Texture + Editable & Image PPTX)."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from iconcraft.export import export_artifact
from iconcraft.lint import lint_path

OUT_DIR = ROOT / "build" / "stage5_proof"

STAGE5_DECK = {
    "title": "IconCraft v3.0 · Stage 5 底座升级总览",
    "preset": "slide-16x9",
    "theme": "apple-minimal",
    "font_mode": "modern-tech",
    "eyebrow": "STAGE 5 · PRODUCTION ARCHITECTURE",
    "footer": "IconCraft v3.0 Offline Design OS · WCAG AA · Editable DrawingML · MCP",
    "backdrop": "backdrop/aurora-mesh-light",
    "slides": [
        {
            "title": "混合资产协同与原生可编辑架构",
            "subtitle": "融合本地纹理背景、KPI 指标卡、离线矢量图表与嵌入式 Mermaid 时序图",
            "badge": "01 / 02",
            "notes": "第 1 页：展示 Stage 5 核心资源仓数量、收入趋势图与 MCP 调用时序图。",
            "blocks": [
                {
                    "type": "grid",
                    "columns": 4,
                    "gap": 16,
                    "items": [
                        {"type": "metric_card", "label": "离线图标总量", "value": "21,393", "delta": "10 Packs + Hot-Swap", "delta_variant": "positive"},
                        {"type": "metric_card", "label": "本地纹理/背景仓", "value": "9 项", "delta": "SHA-256 锁定", "delta_variant": "positive"},
                        {"type": "metric_card", "label": "MCP 类型化工具", "value": "14 个", "delta": "8 资源 · 纯标准库", "delta_variant": "positive"},
                        {"type": "metric_card", "label": "主流智能体适配", "value": "5 端", "delta": "Codex/Claude/AGY/WB", "delta_variant": "positive"},
                    ],
                },
                {
                    "type": "row",
                    "template": "1fr 1.25fr",
                    "gap": 20,
                    "items": [
                        {
                            "type": "card",
                            "eyebrow": "OFFLINE VECTOR CHART",
                            "title": "资产能力覆盖度（Stage 1 → 5）",
                            "blocks": [
                                {
                                    "type": "chart",
                                    "chart": "bar",
                                    "categories": ["S1", "S2", "S3", "S4", "S5"],
                                    "values": [32, 54, 72, 88, 100],
                                    "unit": "%",
                                    "title": "底座完备度演进",
                                }
                            ],
                        },
                        {
                            "type": "card",
                            "eyebrow": "MERMAID DIAGRAM BRIDGE",
                            "title": "智能体通过 MCP 调度离线资产时序",
                            "blocks": [
                                {
                                    "type": "diagram",
                                    "title": "MCP 调度流",
                                    "mermaid": (
                                        "sequenceDiagram\n"
                                        "  Agent->>MCP: iconcraft_search\n"
                                        "  MCP->>Vault: SHA-256 Verify\n"
                                        "  Vault-->>MCP: Tokens+SVG\n"
                                        "  MCP-->>Agent: Export+Lint OK"
                                    ),
                                }
                            ],
                        },
                    ],
                },
            ],
        },
        {
            "title": "本地纹理母版与主流 Agent 兼容矩阵",
            "subtitle": "零外链、零硬编码路径，原生表格导出为可编辑 PowerPoint 对象",
            "badge": "02 / 02",
            "backdrop": "texture/dot-matrix-card",
            "notes": "第 2 页：展示宣纸纹理样本与主流智能体适配矩阵。",
            "blocks": [
                {
                    "type": "row",
                    "template": "1.3fr 0.9fr",
                    "gap": 20,
                    "items": [
                        {
                            "type": "table",
                            "caption": "主流 AI Agent 接入清单",
                            "headers": ["智能体", "协议/配置文件", "技能入口", "状态"],
                            "rows": [
                                ["OpenAI Codex", ".codex/config.toml", "AGENTS.md + openai.yaml", "已就绪"],
                                ["Claude Code", ".mcp.json + plugin.json", "CLAUDE.md + SKILL.md", "已就绪"],
                                ["Antigravity", ".agents/mcp_config.json", ".agents/skills/iconcraft", "已就绪"],
                                ["WorkBuddy", ".workbuddy/mcp.json", ".workbuddy/skills/iconcraft", "已就绪"],
                                ["通用/DeepSeek/Qwen", "iconcraft agent manifest", "SKILL.md + CLI", "已就绪"],
                            ],
                        },
                        {
                            "type": "card",
                            "eyebrow": "LOCAL MEDIA VAULT",
                            "title": "洒金宣纸纹理母版预览",
                            "blocks": [
                                {
                                    "type": "media",
                                    "media": "texture/xuan-speckle",
                                    "caption": "texture/xuan-speckle（纯离线 SVG 纹理）",
                                    "height": 220,
                                }
                            ],
                        },
                    ],
                },
                {
                    "type": "callout",
                    "title": "双轨 PPTX 导出已上线",
                    "body": "支持 --pptx-mode image（高保真 2× 截图幻灯片）与 --pptx-mode editable（原生 DrawingML 文本框、卡片、KPI 与表格）。",
                    "variant": "accent",
                },
            ],
        },
    ],
}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    img_out = OUT_DIR / "image_mode"
    edit_out = OUT_DIR / "editable_mode"

    rep_img = export_artifact(STAGE5_DECK, img_out, formats=("html", "png", "pptx"), pptx_mode="image")
    rep_edit = export_artifact(STAGE5_DECK, edit_out, formats=("html", "pptx"), pptx_mode="editable")

    lint_results = {}
    for idx in (1, 2):
        sp = img_out / "slides" / f"slide-{idx:02d}.html"
        lr = lint_path(sp, strict=True, browser=True, theme="apple-minimal")
        lint_results[f"slide-{idx:02d}"] = {
            "ok": lr.ok,
            "errors": lr.error_count,
            "warnings": lr.warning_count,
            "text": lr.format_text(),
        }

    summary = {
        "image_mode_ok": rep_img["ok"],
        "editable_mode_ok": rep_edit["ok"],
        "image_pptx": rep_img["outputs"]["pptx"],
        "editable_pptx": rep_edit["outputs"]["pptx"],
        "blocked_requests": sorted(set(rep_img["blocked_requests"] + rep_edit["blocked_requests"])),
        "lint": lint_results,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not rep_img["ok"] or not rep_edit["ok"] or not all(v["ok"] for v in lint_results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
