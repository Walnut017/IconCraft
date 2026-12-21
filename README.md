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

## 接入主流 AI Agent（一键 NPX 满血容错安装）

仓库内置**零 npm 运行时依赖**的纯 Node.js 18+ 安装器（[`package.json`](package.json) · [`bin/iconcraft.mjs`](bin/iconcraft.mjs)），支持 Codex、WorkBuddy/CodeBuddy、Claude Code、Antigravity、Cursor 与通用 LLM 一键无交互满血接入：

- **全自动环境与依赖闭环**：自动探测 Python 3.11+（macOS/Linux/Windows，过滤旧版 3.9 与微软商店空桩，缺失时可自动调用 `uv`）→ 创建 `~/.iconcraft/runtime/venv --system-site-packages`（免 PEP 668 报错且复用本机已有库）→ 原子落盘全部离线资产仓（41 个 SHA-256 锁定文件、`21,393` 图标、`17` 字体、`18` 形状、`9` 纹理）→ 按需多镜像回退安装 `playwright` / `Pillow` / Chromium（国内自动回退清华/阿里/npmmirror 源）。
- **满血 MCP 入口（修复 `-S` 屏蔽依赖问题）**：自动写入的 MCP 配置指向托管 venv Python（**不加 `-S`**），并显式注入 `PYTHONPATH`、`ICONCRAFT_HOME`、`PYTHONUTF8=1`、`PYTHONNOUSERSITE=1`，确保 Agent 内可直接启用 **DOM 实测可编辑 PPTX v2、2×/3× PNG/PDF 与 `IC101–IC106` 浏览器质检**。
- **原子安全合并与 5 点自检**：写入前自动校验并保留已有 `mcpServers` 与 `AGENTS.md` 内容，遇到损坏 JSON 自动备份为 `.iconcraft.bak.*`；安装结束自动执行 `doctor`、`mcp --self-test`、渲染能力分层与配置回读验证。

```sh
# 一键全局满血安装（自动配置全部主流 Agent，默认非交互可直接交由 AI Agent 执行）
npx -y github:Walnut017/IconCraft

# 仅安装给 Codex 与 WorkBuddy（双写 ~/.workbuddy 与 ~/.codebuddy）
npx -y github:Walnut017/IconCraft --agents codex,workbuddy

# 仅写入当前项目目录（可与用户级叠加：--scope both）
npx -y github:Walnut017/IconCraft --scope project --dir /path/to/your/project

# 离线 / 弱网 / 纯标准库内核模式（零下载、零阻断）
npx -y github:Walnut017/IconCraft --offline --core-only

# 从本地离线包安装（断网内网环境，npm 12+ 推荐使用 --package=）
npx -y --package=./iconcraft-4.0.0.tgz iconcraft --offline --agents codex,workbuddy

# 诊断 / 直接启动 MCP v4 Stdio 服务 / 安全卸载（默认保留 ~/.iconcraft 用户资产）
npx -y github:Walnut017/IconCraft doctor
npx -y github:Walnut017/IconCraft mcp
npx -y github:Walnut017/IconCraft uninstall --agents all --scope user
```

仓库根目录同时内置**可移植、无硬编码路径**的项目级配置与纯标准库 MCP v4 服务（协议 `2025-06-18`，**17 个类型化工具**与 **10 个静态 `iconcraft://` 资源** + 动态 `iconcraft://store/...` `ResourceLink` 回填）：

| 智能体 | 全局配置路径（NPX 默认） | 仓库内置项目级配置 |
|---|---|---|
| **OpenAI Codex** | `~/.codex/config.toml` · `~/.agents/skills/iconcraft/` · `~/.codex/AGENTS.md` | `AGENTS.md` · `.codex/config.toml` · `.agents/skills/iconcraft/` |
| **WorkBuddy / CodeBuddy** | `~/.workbuddy/{mcp.json,skills/iconcraft/}` + `~/.codebuddy/{mcp.json,skills/iconcraft/}` | `.workbuddy/{mcp.json,skills/iconcraft/}` |
| **Claude Code** | `~/.claude.json` · `~/.claude/skills/iconcraft/` | `CLAUDE.md` · `.mcp.json` · `.claude/skills/iconcraft/` · `.claude-plugin/plugin.json` |
| **Google Antigravity** | `~/.gemini/config/{mcp_config.json,skills/iconcraft/}`（如存在则同步 `antigravity` / `antigravity-cli`） | `.agents/mcp_config.json` · `.agents/skills/iconcraft/` |
| **Cursor** | `~/.cursor/{mcp.json,skills/iconcraft/}` | `.cursor/{mcp.json,skills/iconcraft/}`（按需 `--agents cursor`） |
| **通用 / DeepSeek / Qwen** | `~/.iconcraft/mcp-config.json` · `~/.agents/skills/iconcraft/` | `AGENTS.md` · [`SKILL.md`](SKILL.md) · `python3 -m iconcraft agent manifest` |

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
