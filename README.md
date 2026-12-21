# IconCraft v4.0

**100% 离线、本地自包含的 AI 视觉设计操作系统（三层架构：离线资产仓 × 版式力学与几何同源 × 确定性导演与自愈闭环）。**  
Self-contained offline Design OS for HTML / SVG / Portable-HTML / WeChat-HTML / PNG / PDF / Editable DrawingML PPTX — zero external APIs, zero CDN requests, zero API keys.

---

## 三层架构总览

| 架构层 | 核心模块 | 资产规模与能力 |
|---|---|---|
| **顶层 · 导演编排与自愈闭环 (Stage 7)** | [`iconcraft/director/`](iconcraft/director/__init__.py) · [`iconcraft/agents/`](iconcraft/agents/mcp_server.py) | 确定性大纲解析（Markdown/JSON）、意图路由、反单调原语轮换、跨页图标去重、提示词元数据物理隔离；**有界 Auto-Heal（≤2 轮 + 单调评分回滚 + `content_digest` 零丢字锁）**；**W3C DTCG 2025.10 Brand Kit**；**零损双层 MCP v4**（`2025-06-18` `ResourceLink`、`17` 工具 / `10` 资源、`bundle` 默认摘要降至 **~702 字符**） |
| **中层 · 版式力学与几何同源 (Stage 6)** | [`iconcraft/composer/`](iconcraft/composer/__init__.py) · [`iconcraft/export/`](iconcraft/export/exporter.py) | Canonical Document IR v4、**14 套正交参数化版式原型 × 8 套艺术指导配方**、画幅字阶定标与零丢字自动分页；**DOM 实测可编辑 PPTX v2**（`1px = 6350 EMU`、`eaVert` 中文竖排、纯标准库 ECMA-376 `ooxml_validator.py` 零违例）；**微信公众号 2026 三阶防御净化与安全高清隔离** |
| **底层 · 离线资产仓与分层质检 (Stage 1–5)** | `design_system/` · `data/` · [`iconcraft/registry/`](iconcraft/registry/registry.py) · [`iconcraft/lint/`](iconcraft/lint/linter.py) | 41 个 SHA-256 锁定文件；**21,393 枚离线 SVG 图标**、**17 套多字重开源字体 + 9 种排版模式**、**10 套 WCAG AA ≥4.5:1 主题**（基于 Open Props / Radix Colors / Open Color）、**18 套装饰形状 + 11 参数生成器**、**9 套纹理底图**、**7 类矢量图表**、**8 类架构图 + Mermaid**、**18 个商业级组件**；**24 条全栈质检规则**（静态 `IC001–IC012` + 浏览器分层 `IC101–IC106` + 微信 `IC201–IC206`） |
| **质量护城河 (Stage 8)** | [`iconcraft/eval/`](iconcraft/eval/__init__.py) | **10 场景端到端黄金基准评测**（`eval --suite golden`）与**单文件纯离线交互评审台**（`review.html`，内嵌缩略图、问题抽屉、Auto-Heal 轨迹与 **DOM ↔ PPTX 几何边界框 SVG 透视叠加**） |

---

## 三步黄金工作流（CLI & MCP v4）

需要 **Python 3.11+**（推荐 Python 3.12）。纯标准库内核支持 `python3 -S` 零依赖直跑；Playwright + Chromium 严格可选（用于 PNG/PDF 截图、`IC101–IC106` 浏览器质检与 DOM 实测 PPTX v2，缺失时自动平滑降级）。

```sh
# 1. 完整性与 SHA-256 锁定检查
python3 -m iconcraft doctor

# 2. 三步黄金工作流：策划 -> 合成自愈 -> 局部外科微调
python3 -m iconcraft plan outline.md --brand '#006B54' --out build/ir.json
python3 -m iconcraft compose build/ir.json --out build/out --formats html png pptx --pptx-mode editable
python3 -m iconcraft refine build/ir.json --page p02 --patch '{"density":"compact"}'

# 3. 品牌套件（W3C DTCG 2025.10 双向互通）
python3 -m iconcraft brand init --id my-brand --name '示例品牌' --primary '#006B54'
python3 -m iconcraft brand export-dtcg my-brand --out brand.tokens.json
python3 -m iconcraft brand import-dtcg brand.tokens.json --id my-brand

# 4. 资源检索与全栈质检
python3 -m iconcraft search "漏斗"
python3 -m iconcraft catalog archetypes
python3 -m iconcraft catalog art-directions
python3 -m iconcraft lint build/out/index.html --browser --strict --wechat --ooxml

# 5. Stage 8：10 场景黄金基准评测与离线交互评审台
python3 -m iconcraft eval --suite golden --out build/stage8_golden
python3 -m iconcraft review build/out --out build/out/review.html
```

---

## 接入主流 AI Agent（Codex / Claude Code / Antigravity / WorkBuddy / 通用 LLM）

仓库根目录已内置**可移植、无硬编码路径**的主流智能体配置与纯标准库 JSON-RPC 2.0 Stdio MCP v4 服务（`python3 -S -m iconcraft mcp`，协议 `2025-06-18`，**17 个类型化工具**与 **10 个静态 `iconcraft://` 资源** + 动态 `iconcraft://store/...` `ResourceLink` 回填）：

| 智能体 | 仓库内置配置文件 | 接入能力 |
|---|---|---|
| **OpenAI Codex** | `AGENTS.md` · `.codex/config.toml` · `.agents/skills/iconcraft/SKILL.md` · `openai.yaml` | Skill + MCP v4 + 项目规范 |
| **Claude Code** | `CLAUDE.md` · `.mcp.json` · `.claude/skills/iconcraft/SKILL.md` · `.claude-plugin/plugin.json` | Plugin + Skill + MCP v4 + 规范 |
| **Google Antigravity** | `.agents/mcp_config.json` · `.agents/skills/iconcraft/SKILL.md` | Skill + MCP v4 |
| **WorkBuddy (CodeBuddy)** | `.workbuddy/mcp.json` · `.workbuddy/skills/iconcraft/SKILL.md` | Skill + MCP v4 |
| **通用 / DeepSeek / Qwen** | `AGENTS.md` · [`SKILL.md`](SKILL.md) · `python3 -m iconcraft agent manifest` | CLI + JSON 清单 + MCP v4 |

```sh
python3 -m iconcraft agent status
python3 -m iconcraft mcp --self-test
```

> **兼容提示**：旧版 `iconcraft.html_engine.layouts` 与 `iconcraft.html_engine.craft` 已保留轻量兼容包装并标注 `DeprecationWarning`，推荐迁移至 Stage 6 `iconcraft.composer` 原型（可通过 `spec_v2_to_ir()` 一键转换）与 Stage 7 `iconcraft.director`。

---

## 离线测试与网络隔离审计

```sh
# 运行全部单元测试（含 Stage 6 中层力学、Stage 7 导演/自愈/MCP v4、Stage 8 黄金基准与评审台）
python3 -m unittest discover -s tests -v

# 严格网络隔离审计（通过 sys.addaudithook 拦截任意 Python 外网 socket/urllib 调用）
python3 tools/offline_check.py
```

许可证与上游致谢详见 [`design_system/tokens/`](design_system/tokens) 与 [`iconcraft/vendor/manifest.json`](iconcraft/vendor/manifest.json)。
