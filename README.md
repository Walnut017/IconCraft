# IconCraft v3.0

**100% 离线、本地自包含的 AI 设计资产底座与跨模型视觉排版引擎。**  
Self-contained offline Design OS for HTML/SVG/PNG/PPTX visual synthesis — zero external APIs, zero CDN requests, zero API keys.

---

## 核心资产架构（4 层离线资源仓）

| 层级 | 模块与目录 | 资产规模与能力 |
|---|---|---|
| **L1 设计令牌与色阶** | `design_system/tokens/` · [`iconcraft/tokens/`](iconcraft/tokens/system.py) | `open-props@1.7.23` 物理比例尺、`@radix-ui/colors@3.0.0` 31 组无障碍 12 阶色板、`open-color@1.9.1` 13 组色盘 + 10 套可推导主题（含 `weibei-ink`、`gov-redhead`、`consulting-pro`、`linear-dark` 等） |
| **L2 多风格中英字体仓** | `design_system/fonts/` · [`iconcraft/fonts/`](iconcraft/fonts/vault.py) | 15 套完整开源字体包（50.59 MB WOFF2，保留完整 `unicode-range` 分片）+ 9 种排版模式（现代科技、国标公文仿宋、魏碑榜书竖排、水墨行书、潮流海报、杂志铅印、手写草图、等宽工程） |
| **L3 图标、形状与组件库** | `data/` · `design_system/shapes/` · `design_system/components/` | 21,393 枚跨 10 包本地 SVG 图标（中英双语+隐喻检索）；18 套主题自适应 SVG 装饰母版（波浪、山峰、低多边形、等高线、宣纸纹理、回纹角框、朱/白文印章）+ 11 个参数化生成器；18 个商业级容器/长文/展示组件（`ui-base` / `prose` / `display`） |
| **L4 调度器与检查器** | [`iconcraft/registry/`](iconcraft/registry/registry.py) · [`iconcraft/primitives/`](iconcraft/primitives/__init__.py) · [`iconcraft/lint/`](iconcraft/lint/linter.py) | `DesignRegistry` 统一检索/描述/树摇打包；DOM 动态连接线 `ic-xarrows` + `perfect-arrows` + `perfect-freehand` + 全局 `rough.js` 桥接；12 条 Agent-First 静态+浏览器规则校验（`IC001`–`IC012`）；ELK 架构图与 Mermaid 离线管线 |

---

## 快速开始

需要 **Python 3.11+**（推荐 Python 3.12）。基础命令行与静态 SVG/HTML 导出无需联网；如需 PNG 截图与浏览器动态验收，本地需有 Chromium 与 Playwright。

```sh
# 1. 完整性与 SHA-256 锁定检查
python3 -m iconcraft doctor

# 2. 跨资产双语检索与详情查看
python3 -m iconcraft catalog search "wave"
python3 -m iconcraft catalog search "魏碑"
python3 -m iconcraft catalog describe "component:display/magic-card"
python3 -m iconcraft catalog shapes --preview seal/zhuwen --primary "#B91C1C"

# 3. 树摇打包（仅为所选主题与组件注入最小 CSS、字体与离线脚本）
python3 -m iconcraft bundle \
  --theme weibei-ink \
  --icons lucide/layers lucide/cpu \
  --shapes seal/zhuwen \
  --components display/stamp-title ui/card \
  --xarrows --format head-html

# 4. Agent-First 设计规范校验（IC001-IC012 + 可选无头 Chromium 审计）
python3 -m iconcraft lint build/stage3_proof --strict --browser
```

### Python 调用示例

```python
from iconcraft.registry import get_registry
from iconcraft.components import render_card, render_display_title, render_prose
from iconcraft.primitives import load_shape

reg = get_registry()
bundle = reg.resolve_bundle(
    theme="weibei-ink",
    icons=["lucide/layers"],
    shapes=["seal/zhuwen"],
    components=["display/stamp-title", "ui/card", "prose/article"],
)

seal = load_shape("seal/zhuwen", primary="#B91C1C", secondary="#FFF1F2")
body = (
    render_display_title("底层设计资源体系", variant="stamp", eyebrow="ICONCRAFT V3", seal_svg=seal, seal_text="甲辰\n印造")
    + render_card("完全离线确定性", "所有字体、令牌、图标与组件均自包含并经过 SHA-256 校验。", variant="elevated")
    + render_prose("<h2>规范说明</h2><p>组件样式全部绑定 CSS 设计令牌，自动适配明暗主题。</p>")
)
html = f"<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">{bundle.render_head()}</head><body>{body}</body></html>"
```

---

## 接入多模型 AI Agent（Codex / DeepSeek / Qwen / Gemini / Claude）

将仓库根目录作为工作区并在系统或用户指令中加载 [`SKILL.md`](SKILL.md)，即可让任何具备命令行能力的大模型直接执行 `doctor` → `catalog` → `bundle` → `lint --strict` 闭环，无需配置外部 MCP、外网图床或付费 API。

---

## 离线测试与视觉验证

```sh
# 运行全部单元测试（含离线无头 Chromium 字体、ic-xarrows、rough.js 与 linter 测试）
python3 -m unittest discover -s tests -v

# 严格网络隔离审计（通过 sys.addaudithook 拦截任意 Python 外网 socket/urllib 调用）
python3 tools/offline_check.py

# 重建各阶段视觉展示板（输出于 build/stage{1,2,3}_proof/）
python3 tools/verify_stage1_board.py
python3 tools/verify_stage2_board.py
python3 tools/verify_stage3_board.py
```

许可证与上游致谢详见 [`design_system/tokens/`](design_system/tokens) 与 [`iconcraft/vendor/manifest.json`](iconcraft/vendor/manifest.json)。
