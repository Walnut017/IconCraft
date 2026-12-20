# IconCraft v3.0

**100% 离线、本地自包含的 AI 设计资产底座与跨模型视觉排版引擎。**  
Self-contained offline Design OS for HTML / SVG / Portable-HTML / WeChat-HTML / PNG / PDF / PPTX visual synthesis — zero external APIs, zero CDN requests, zero API keys.

---

## 核心资产架构（4 层离线资源仓）

| 层级 | 模块与目录 | 资产规模与能力 |
|---|---|---|
| **L1 设计令牌与色阶** | `design_system/tokens/` · [`iconcraft/tokens/`](iconcraft/tokens/system.py) | `open-props@1.7.23` 物理比例尺、`@radix-ui/colors@3.0.0` 31 组无障碍 12 阶色板、`open-color@1.9.1` 13 组色盘 + 10 套可推导主题（含 `weibei-ink`、`gov-redhead`、`consulting-pro`、`linear-dark` 等） |
| **L2 多风格多字重字体仓** | `design_system/fonts/` · [`iconcraft/fonts/`](iconcraft/fonts/vault.py) | **17 套完整开源字体包**（含全字重可变 `Noto Sans SC 100-900`、`Noto Serif SC 200-900` 与 `霞鹜文楷 Regular+Bold 400/700`，保留完整 `unicode-range` 分片）+ 9 种排版模式 |
| **L3 图标、形状、图表与组件库** | `data/` · `design_system/shapes/` · [`iconcraft/charts/`](iconcraft/charts/charts.py) · `design_system/components/` | 21,393 枚跨 10 包本地 SVG 图标（中英双语+隐喻检索）；18 套主题自适应 SVG 装饰母版 + 11 个参数化生成器；**7 类离线矢量图表原语**（柱状/折线/环形/仪表/雷达/热力/漏斗）；18 个商业级容器/长文/展示组件（`ui-base` / `prose` / `display`） |
| **L4 调度器、导出引擎与视觉质检** | [`iconcraft/registry/`](iconcraft/registry/registry.py) · [`iconcraft/export/`](iconcraft/export/exporter.py) · [`iconcraft/lint/`](iconcraft/lint/linter.py) | `DesignRegistry` 统一检索/描述/树摇打包；**统一多媒介导出引擎**（7 种画布预设 · 单文件自包含 `portable-html` 按字符集裁剪字体 · 微信公众号全内联 `wechat-html` · 16:9 原生多页 `pptx` · `png`/`pdf`）；**16 条 Agent-First 静态+无头浏览器质检规则（`IC001`–`IC012` + `IC101`–`IC104`）** |

---

## 快速开始

需要 **Python 3.11+**（推荐 Python 3.12）。基础命令行、矢量图表与静态 HTML/PPTX 导出结构无需联网；如需 PNG 截图、PDF 导出与 `IC101`–`IC104` 浏览器动态验收，本地需有 Chromium 与 Playwright。

```sh
# 1. 完整性与 SHA-256 锁定检查
python3 -m iconcraft doctor

# 2. 跨资产双语检索与预览（图标 / 字体 / 形状 / 组件 / 图表 / 画布预设）
python3 -m iconcraft catalog search "漏斗"
python3 -m iconcraft catalog charts --preview radar --theme linear-dark > radar.svg
python3 -m iconcraft catalog presets
python3 -m iconcraft catalog describe "component:display/magic-card"

# 3. 树摇打包与统一多端导出（HTML / 单文件便携 HTML / 公众号内联 HTML / PNG / PDF / PPTX）
python3 -m iconcraft bundle \
  --theme weibei-ink \
  --icons lucide/layers lucide/cpu \
  --shapes seal/zhuwen \
  --components display/stamp-title ui/card \
  --xarrows --format head-html

python3 -m iconcraft export spec.json --out build/out_demo \
  --formats html portable-html wechat-html png pdf pptx

# 4. Agent-First 设计规范校验（IC001-IC012 静态 + IC101-IC104 浏览器视觉审查）
python3 -m iconcraft lint build/stage4_proof/charts_light_showcase.html --strict --browser
```

### Python 调用示例

```python
from iconcraft.charts import bar_chart, radar_chart
from iconcraft.export import export_artifact
from iconcraft.registry import get_registry

reg = get_registry()
chart_svg = bar_chart(["Q1", "Q2", "Q3", "Q4"], [42, 68, 85, 96], title="营收增长", theme="apple-minimal")

export_artifact(
    {
        "title": "季度经营汇报",
        "preset": "slide-16x9",
        "theme": "consulting-pro",
        "slides": [{"title": "核心指标概览", "blocks": [{"type": "chart", "chart": "bar", "categories": ["Q1", "Q2"], "values": [42, 68]}]}],
    },
    "build/deck_out",
    formats=("html", "portable-html", "wechat-html", "png", "pdf", "pptx"),
)
```

---

## 接入主流 AI Agent（Codex / Claude Code / Antigravity / WorkBuddy / 通用 LLM）

仓库根目录已内置**可移植、无硬编码路径**的主流智能体配置与纯标准库 JSON-RPC 2.0 Stdio MCP 服务（`python3 -S -m iconcraft mcp`，共 **14 个类型化工具**与 **8 个 `iconcraft://` 资源**）：

| 智能体 | 仓库内置配置文件 | 接入能力 |
|---|---|---|
| **OpenAI Codex** | `AGENTS.md` · `.codex/config.toml` · `.agents/skills/iconcraft/SKILL.md` · `openai.yaml` | Skill + MCP + 项目规范 |
| **Claude Code** | `CLAUDE.md` · `.mcp.json` · `.claude/skills/iconcraft/SKILL.md` · `.claude-plugin/plugin.json` | Plugin + Skill + MCP + 规范 |
| **Google Antigravity** | `.agents/mcp_config.json` · `.agents/skills/iconcraft/SKILL.md` | Skill + MCP |
| **WorkBuddy (CodeBuddy)** | `.workbuddy/mcp.json` · `.workbuddy/skills/iconcraft/SKILL.md` | Skill + MCP |
| **通用 / DeepSeek / Qwen** | `AGENTS.md` · [`SKILL.md`](SKILL.md) · `python3 -m iconcraft agent manifest` | CLI + JSON 清单 + MCP |

```sh
# 校验全部智能体配置状态与 MCP 离线回环
python3 -m iconcraft agent status
python3 -m iconcraft mcp --self-test

# 一键安装或幂等合并到外部项目/用户全局配置
python3 -m iconcraft agent init --target all --dir /path/to/your/project --non-portable

# 热插拔扩展素材至 ~/.iconcraft（支持 ICONCRAFT_HOME 隔离）
python3 -m iconcraft ingest icon ./logo.svg --name brand-mark
python3 -m iconcraft ingest media ./paper.png --id custom-paper --category texture
python3 -m iconcraft ingest iconify --file ./my_pack.json --pack-id mypack

# 导出原生可编辑 DrawingML PPTX（文本框 / 卡片 / KPI / 原生表格 + 高清图表截图）
python3 -m iconcraft export deck.json --out build/deck_edit --formats html png pptx --pptx-mode editable
```

---

## 离线测试与视觉验证

```sh
# 运行全部单元测试（含多字重字体、7类离线图表、素材热插拔、插件化流程图、可编辑PPTX、MCP与Agent适配器）
python3 -m unittest discover -s tests -v

# 严格网络隔离审计（通过 sys.addaudithook 拦截任意 Python 外网 socket/urllib 调用）
python3 tools/offline_check.py

# 重建各阶段视觉展示板（输出于 build/stage{1..5}_proof/）
python3 tools/verify_stage3_board.py
python3 tools/verify_stage4_board.py
python3 tools/verify_stage5_board.py
```

许可证与上游致谢详见 [`design_system/tokens/`](design_system/tokens) 与 [`iconcraft/vendor/manifest.json`](iconcraft/vendor/manifest.json)。
