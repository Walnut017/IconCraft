# IconCraft 深度诊断报告与 v1.0 迭代蓝图（Codex 执行指令书）

> **目标仓库**：`https://github.com/Walnut017/IconCraft`（当前审计基线：`v0.3.0`，提交 `da5441a`）  
> **文档定位**：上半部分为基于全量源码审读的**致命缺陷与关键能力缺口诊断**；下半部分为可直接交给 **Codex** 分阶段执行的**完整架构升级与编码指令书**。  
> **核心使命**：将 IconCraft 从“64 枚图标的工程化离线查表脚本”，升级为**弥补并放大 GPT / Gemini / Claude 视觉设计能力的「多风格、反机械化、大众主流审美、支持渐变色文本框与四大媒介生产交付」的智能体视觉铸造引擎（Visual Foundry）**。

---

## 第一部分：现状深度诊断 —— 致命缺陷与关键能力不足

先说客观前提：IconCraft v0.3 在**工程底线**上做得非常克制且扎实——纯标准库可离线运行、SHA-256 锁文件与 MIT 许可溯源、原子目录写入、反义词拦截防幻觉、审校留痕机制都是极好的基因，**必须保留**。

但是，对照你的真实产品定位（**弥补和提升 GPT/Gemini 的图标设计能力、渐变色文本框、多风格化、不机械化、大众主流审美，服务 PPT / PDF / 平面图片叠字叠标 / 公众号文章排版**），当前 v0.3 代码存在 **5 大致命缺陷** 和 **6 个实锤代码级硬伤**。

> [!CAUTION]
> **核心定性**：目前的 IconCraft v0.3 本质上是一个「面向建筑固废/能源/档案三个细分领域的 64 图标查表工具 + 极简资产清单导出器」。它的视觉表现力、组件完备度与媒介可用性，**目前甚至低于直接让 Gemini / GPT 原生手写现代 SVG + HTML/CSS**。如果不做架构级跃迁，很难真正承载“提升大模型设计能力”的定位。

### 一、五大致命缺陷（Fatal Flaws）

#### 缺陷 1：素材库荒漠与领域死锁 —— 脱离建筑/能源/档案即“全线瘫痪”
- **代码实证**：
  - `data/concepts.txt` 全库仅 **64 组概念**（128 枚 SVG），高度偏向“建筑垃圾/固废/新能源/档案”。
  - `iconcraft/search.py`（L10–L53）把 `COMPOUND`、`INDUSTRY`、`TERMS` 硬编码为“建筑垃圾清运、骨料运输、冷水机组、源网荷储”。
  - `iconcraft/art.py`（L14–L21）的复合图标配方 `RECIPES` 仅硬编码了 6 个垂直行业词。
  - `iconcraft/catalog.py`（L79）强约束 `keys != pack["files"].keys()`，强迫所有图标家族 1:1 严格成对，彻底锁死了多开源图库灵活扩展的空间。
- **致命后果**：用户只要去做常规的互联网汇报 PPT、商业白皮书 PDF、营销海报或科普公众号，输入“AI 智能体、增长飞轮、转化漏斗、核心痛点、避坑指南、会员权益、对比分析、亮点总结、火箭、奖杯”等主流词汇，**90% 以上直接 `no_match` 触发退出码 3 阻断流程**。

#### 缺陷 2：伪多风格与“2010 年工程线框审美” —— 违背大众主流审美与反机械化目标
- **代码实证**：
  - 全项目只有 2 种基础样式：Tabler 2px 单色线框（`outline`）与 Phosphor 单色+20% 透明双色（`duotone`）。
  - `iconcraft/catalog.py`（L37–L44）的 SVG 白名单写死只允许 `<path>` 与 `currentColor|none`，**从底层彻底封杀了 `<defs>`、`<linearGradient>`、`<radialGradient>`、`<filter>`（柔和投影/毛玻璃）、`<clipPath>`、多色图层以及 Lucide/Heroicons 等使用 `<circle>/<rect>/<line>` 的主流图标库**。
  - 实测 `examples/art.png` 与 `iconcraft/media.py`（L24–L45）的输出：
    - 配色固定为偏陈旧的深藏青 `#193C61` + 铁锈红 `#B14726`，在纯白底上显得生硬、缺乏通透感与现代商业视觉层级；
    - `sheet()` 永远是“白底 + 灰横线 `#cad7e1` + 左上角 `01` + 中间图标 + 底部一行字”的机械 4 列平铺，更像**工地物资清点表**，而不是可直接放入现代 PPT、公众号或平面的设计成品。

#### 缺陷 3：“渐变色文本框”与视觉组件系统完全为 0 —— 漏掉了 90% 的真实排版载体
- **代码实证**：
  - 全仓库**没有任何渐变生成引擎**，没有任何文本框/卡片/胶囊标签/章节标题条/引用提示框/数据 KPI 卡/步骤流组件，没有任何图文 Lockup（图标+主标题+副标题+角标）的排版体系。
- **致命后果**：在 PPT、PDF、平面海报、公众号文章里，图标几乎从不“孤零零飘在纯白画布上”，真正决定高级感和大众审美的，是**「风格化图标 + 超椭圆/毛玻璃徽章 + 渐变色文本框/卡片 + 呼吸感排版层级」**的整体组合。这块目前完全是空白。

#### 缺陷 4：四大目标媒介交付全线“半成品”，其中公众号与 PPT 存在致命工程坑
| 目标媒介 | 当前实现代码 | 致命问题 / 不可直接商用原因 |
| :--- | :--- | :--- |
| **1. 公众号文章排版** | `media.py` L56–L65 (`wechat()`) | **致命可用性 Bug**：输出 `<img src="data:image/png;base64,...">`。微信公众号后台编辑器（mp.weixin.qq.com）**粘贴时会直接清洗/丢弃 base64 图片**，导致图全裂！真正能在公众号实现“免传图床、无损高清、渐变圆角、一键粘贴”的方案是**微信白名单内联 `<section>` + 内联 `<svg>`（含全局哈希命名空间防渐变 ID 冲突）**，且当前没有任何公众号排版组件（渐变标题栏、重点卡片、避坑框、步骤条）。 |
| **2. PPT 图标设计** | `media.py` L68–L100 (`powerpoint()`) | 纯白空白母版 + 不可变色/不可拆解的静态 PNG（`add_picture`）+ 死板 4 列横排 + 写死微软雅黑。缺少**原生 DrawingML 可编辑圆角渐变文本框（`<a:gradFill>` + 软阴影）**、缺少 **Office 原生嵌入矢量 SVG（`asvg:svgBlip` + PNG fallback）**、缺少深色/浅色主题与 Bento/流程/KPI/对比等多版式。 |
| **3. PDF 相关图标设计** | `pipeline.py` L77 (`print.svg`) | **根本不能导出 PDF**！只是生成一个 `width="180mm"` 的普通 RGB SVG 资产表。缺少真正的**矢量 PDF 导出**、缺少单组件紧凑矢量 PDF 切片（供 Typst/LaTeX/Word/InDesign 无损置入）、缺少中文嵌入字形、灰度/打印对比度预检与版面组件。 |
| **4. 平面设计（图片上的图标）** | 几乎为空（仅 `art.py` L24 `inspect_image`） | **完全无法在实景图/海报上叠加图标与渐变文本框**。更致命的是 `inspect_image` L39 直接 `Image.new("RGB", image.size, "white")` 粗暴压白底，既无法分析深色图与透明图，也没有局部杂乱度（Saliency）分析、安全区推荐、**真实毛玻璃模糊背板（Frosted Glass Backdrop）**、贴纸描边或底图主色提取合成能力。 |

#### 缺陷 5：算法与工程实现中的 6 个实锤硬伤（代码级实测）
1. **单图“智能加色”盲染 Bug**（`iconcraft/art.py` L111–L112）：
   - 代码执行 `svg.replace('<path d=', f'<path stroke="{accent}" d=', 1)`，机械地只把 XML 里碰巧排在第一条的 `<path>` 染成强调色。
   - **实测翻车**：已核对 `data/outline.json` 中的 `truck`，其第一条可见 `<path>` 是**左车轮**，第二条才是右车轮！运行 README 首页示范命令 `python -m iconcraft art 运输`，结果是**货车左轮变铁锈红、右轮和车身是深蓝**！
2. **复合图标违背“等光学线宽”铁律**（`iconcraft/art.py` L117–L118）：
   - 同一枚图标内，左边文档 `side=92`，右边盾牌 `side=46`，直接用 `scale(side/unit)` 等比放缩却不反算 `stroke-width`，导致 `examples/art.png` 最右侧“数字档案治理”的文档描边比盾牌粗整整 **2 倍**，视觉极度割裂。
3. **中文分词完全缺失**（`iconcraft/search.py` L22）：
   - `re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", value)` 把连续中文当成一整个巨型 token。只要查询词稍微变化（如“人工智能助手”、“数据可视化看板”），BM25 词袋交集直接为空集。
4. **中英文混排无换行、字号计算公式错乱**（`iconcraft/media.py` L34, L41, L92, L99）：
   - `min(21, 210/max(1, len(caption)))` 把汉字和英文窄字符按同宽估算且无自动换行，长文本被缩成蚂蚁字或溢出裁切。
5. **对比度检查写死纯白背景**（`iconcraft/review.py` L18–L25）：
   - `return 1.05/(luminance+.05)` 假设底色永远是 `#FFFFFF`，完全不支持深色 PPT、渐变文本框、彩色徽章或摄影底图的可读性校验。
6. **把大模型降格为“JSON 填表工”**：
   - `SKILL.md` 与 CLI 仅暴露单色 hex + 二选一风格，未建立“场景意图 → 美学风格预设 → 渐变色板 → 非机械版式 → 视觉审校闭环”的协同语言，导致 GPT/Gemini 的语义想象力与审美判断力完全无处施展。

---

## 第二部分：破局思路与 IconCraft v1.0 目标架构

### 核心产品定位重塑

明确 **大模型（GPT / Gemini / Claude / Codex）** 与 **IconCraft** 的黄金分工：
- **大模型负责（Art Director）**：理解中文语境与业务隐喻、决定情绪调性与受众风格、规划主次文案层级、在看到 IconCraft 渲染的真实 PNG 预览后执行视觉审校与参数微调。
- **IconCraft 负责（Precision Visual Foundry）**：消除大模型“手画 SVG 歪斜、线宽不齐、配色土气、版式机械、不会算中文宽度、不懂微信/PPT/PDF/平面工程坑”的短板，用**确定性 Design Token、感知均匀渐变引擎、多风格矢量渲染器、非机械版式系统与四大媒介原生导出器**，把大模型的创意 100% 高保真落地。

### 目标系统架构

```mermaid
flowchart TD
    Agent["宿主智能体 (GPT / Gemini / Claude / Codex)"] -->|读取 SKILL.md v2 & 意图路由| CLI["IconCraft CLI / Optional MCP"]
    CLI --> Spec["DesignSpec v2 解析与校验 (兼容 v1 brief.json)"]

    subgraph Kernel["1. 语义与视觉内核 (Core Kernel)"]
        Semantic["中文分词 + 商业隐喻图谱 + 多图库解耦检索"]
        Tokens["Design Token 体系: 8 大主流美学风格 × 12 套大众高级色板"]
        Grad["感知均匀渐变引擎 (OKLCH插值 + 多光源极光 + WCAG全背景对比度)"]
        Typo["中英混排精准测宽与智能换行引擎"]
    end

    subgraph Foundry["2. 多风格与反机械组件铸造层 (Visual Foundry)"]
        IconStyle["8 种主流图标风格渲染器 (等线宽校正 / 超椭圆 / 毛玻璃 / 贴纸 / 渐变描边)"]
        TextBox["6 种渐变色文本框 & 富组件 (Callout / KPI / 章节条 / 胶囊 / 通用复合图标)"]
        Layout["6 种反机械化版式编排 (Bento错落 / 流程流 / 杂志堆叠 / 对比 / KPI条 / 素材贴纸)"]
        Linter["Anti-Slop 视觉自检 (溢出 / 对比度 / 留白 / ID唯一性 / 线宽一致)"]
    end

    subgraph Media["3. 四大生产级媒介交付引擎 (Production Exporters)"]
        PPT["PPTX 导出器 (原生可编辑 DrawingML 渐变卡片 + 嵌入矢量 SVG + PNG Kit)"]
        PDF["PDF 导出器 (真矢量 PDF 页面 + 单组件矢量切片 + 灰度/印刷预检)"]
        Overlay["平面叠图引擎 (底图亮度/杂乱度感知 + 真毛玻璃模糊背板 + 合成图与透明层)"]
        WeChat["公众号引擎 (微信白名单内联 HTML+SVG + 防ID冲突 + 一键复制预览壳)"]
    end

    Spec --> Semantic & Tokens & Grad & Typo
    Semantic & Tokens & Grad & Typo --> IconStyle & TextBox & Layout
    IconStyle & TextBox & Layout --> Linter
    Linter --> PPT & PDF & Overlay & WeChat
    PPT & PDF & Overlay & WeChat -->|输出预览 PNG + 审计报告| Agent
```

---

## 第三部分：给 Codex 的完整分阶段迭代指令书

> [!IMPORTANT]
> **给项目维护者的使用方法**：
> 1. 将本 MD 文件保存为仓库根目录下的 `ITERATION_PLAN_FOR_CODEX.md`。
> 2. **执行前可选离线备包**（若 Codex 运行于断网沙箱，强烈建议按下方「Pre-Flight 离线素材包准备指引」先放好上游 `.tgz`，即使不放，本规范也内置了完整的断网沙箱无阻断兜底机制）。
> 3. **按 Milestone 0 → Milestone 5 分阶段推进，并在 Milestone 2 与 Milestone 3 设置强制“风格与审美人工验收闸门（Visual Gate）”**——Codex 在这两处必须生成实拍渲染图与真机验收件并暂停，等你审看微调通过后再进入下一阶段。
> 4. 文末附有已内置上述全部规则的**直接可复制粘贴的 Codex 总控启动提示词（Kickoff Prompt）**。

---

### Pre-Flight：断网沙箱环境策略与离线素材准备指引（必读）

考虑到 Codex 常运行在**无外网权限的隔离沙箱**中，本迭代采用**「本地预置优先 + 断网沙箱零阻断兜底」**双轨协议：

1. **推荐路径（联网准备机预下载上游 MIT/ISC 图标包）**：
   - 在有网络的本机提前将三大开源图标库（全部 MIT/ISC 许可）的 `.tgz` 下载到仓库同级目录 `../vendor_packs/`（不提交进 Git）：
     ```sh
     mkdir -p ../vendor_packs
     # 在联网环境执行其一（npm pack 或直接下载 npm registry tarball）
     npm pack @tabler/icons@3.46.0 --pack-destination ../vendor_packs
     npm pack @phosphor-icons/core@2.1.1 --pack-destination ../vendor_packs
     npm pack lucide-static@0.469.0 --pack-destination ../vendor_packs
     ```
   - 同时可按需预下载 `requirements-render.txt` 对应平台 wheel 至 `../wheels/`，供离线 `pip install --no-index --find-links ../wheels`。
   - Codex 在 Milestone 1 启动时先探测 `../vendor_packs/`：若存在对应 `.tgz`，直接校验 SHA-512 并一键构建 400~500 枚全量跨领域核心图标库写入 `data/packs/` 与 `data/lock.json`。
2. **断网沙箱兜底路径（无外部 `.tgz` 且无网络时，严禁卡死或尝试联网）**：
   - Codex **不得**发起网络请求、**不得**编造/伪造虚假外部包声明、**不得**中途报错停工；
   - Codex 必须完整交付：
     1. 解耦后的多源图库注册表（`data/packs/`、`data/concepts_core.json`、`data/metaphors.json`）及支持 `--tabler / --phosphor / --lucide` 的完整离线构建脚本 `tools/build_pack.py`；
     2. 完整迁移并增强仓库现有 `64 × 2 = 128` 枚已锁定的 MIT 图标，并额外附带一套 **自研 MIT 许可的高频几何与 UI 基础内置包（`data/packs/builtin_ui.json`，约 60~80 枚极简精密矢量符号**，涵盖箭头、星芒 Sparkles、警告/勾选/叉号/信息、步骤编号、漏斗、引号、标签、趋势、闪光、火焰、皇冠、拼图、对话、书签、分割装饰等，全部通过 `validate_svg_v2` 校验），确保**哪怕在纯断网空环境里，PPT / PDF / 平面 / 公众号四大场景的常用图标与渐变文本框也能立即高质量出图**；
     3. 在阶段汇报中输出清晰状态标记 `OFFLINE_PACK_STATUS: BUILTIN_READY_AWAITING_VENDOR_TGZ`，并给出维护者在本地有网机补齐 400+ 上游图库的一行复现命令。

---

### 全局工程红线（Codex 必须严格遵守的硬约束）

1. **离线优先与零外部 API**：所有核心检索、SVG 渲染、渐变计算、版式生成、组件导出与校验**严禁**在运行时发起任何网络请求、下载模型或调用云端 API。`python tools/offline_check.py` 必须全程保持 `Blocked network events: []`。
2. **向后兼容 v0.3**：保留既有命令（`doctor`、`search`、`preview`、`plan`、`render`、`verify`、`compare`、`score`、`art`、`inspect`、`panel`）以及 `brief.json` (`schema_version: 1`) 的可用性；新增能力通过 `DesignSpec v2`（`schema_version: 2`）及新子命令（`craft`、`textbox`、`overlay`、`audit`、`themes`、`mcp`）平滑扩展。
3. **SVG 安全与命名空间隔离**：
   - 升级 SVG 安全校验器，允许安全矢量图形元素与**仅限本地引用（`url(#...)`）**的 `<defs>`，依然**严格禁止** `<script>`、`<foreignObject>`、任何 `on*` 事件属性、`javascript:`、`http://`/`https://` 外部引用、XML 实体（`<!`、`<?`）。
   - 任何输出到组合画布、PPT 或公众号 HTML 的 SVG，其 `<defs>` 内所有 `id`（渐变、滤镜、裁切路径）**必须**带基于内容摘要的确定性前缀（如 `ic-<8hex>-g1`），彻底杜绝同页面多组件 SVG ID 冲突。
4. **开源许可与可追溯性**：新增图标素材仅允许 `MIT`、`ISC` 或 `Apache-2.0` 许可的开源图标库（如 `@tabler/icons`、`@phosphor-icons/core`、`lucide-static`、`remixicon`），每次导出仍须自动生成准确的 `ATTRIBUTION.md` 与 `manifest.json`。
5. **反机械化硬指标**：
   - 严禁再使用 `svg.replace('<path d=', ..., 1)` 之类的盲目染色黑科技；
   - 严禁在复合图标中直接线性缩放描边而不做等线宽校正；
   - 严禁默认使用纯黑 `#000000` 生硬投影（阴影必须带低透明色相或柔和双层弥散）；
   - 严禁在公众号默认输出中生成 `data:image/png;base64` 的 `<img>`。
6. **代码质量**：拆分模块、保持清晰类型注解（Python 3.11+）、消灭魔法数字、每个 Milestone 必须同步新增完整单元测试与真实样例输出验证。

---

### 目标目录结构（重构后的包规划）

```text
IconCraft/
├── iconcraft/
│   ├── __init__.py              # VERSION = "1.0.0"
│   ├── __main__.py              # CLI 统一入口（兼容 v0.3 + 新增 craft/textbox/overlay/audit/themes/mcp）
│   ├── schema.py                # Brief v1 与 DesignSpec v2 数据模型与严格校验
│   ├── catalog.py               # 解耦后的多源图标注册表 + SVG v2 安全清洗器 + ID 命名空间隔离
│   ├── semantic/
│   │   ├── __init__.py
│   │   ├── tokenizer.py         # 纯 Python 中文正向/双向最大匹配分词 + 2-gram + 英文词界提取
│   │   ├── metaphors.py         # 中文商业/互联网/AI/内容隐喻映射引擎
│   │   └── search.py            # 多通道融合排序（精确ID / 词典分词BM25 / 隐喻扩展 / 冲突拦截）
│   ├── tokens/
│   │   ├── __init__.py
│   │   ├── color.py             # sRGB <-> OKLCH/HSL 转换、WCAG 2.1 全背景对比度与自动墨色求解器
│   │   ├── gradients.py         # 感知均匀多停靠点渐变生成器、极光 Mesh 叠加、渐变描边 defs 生成
│   │   ├── typography.py        # CJK/Latin 精准测宽、智能多行换行、平台字体栈
│   │   └── palettes.py          # 12 套大众主流高级配色方案（浅色/深色/暖杂志/多巴胺/商务/政务）
│   ├── styles/
│   │   ├── __init__.py
│   │   ├── presets.py           # 8 套主流美学风格预设（整合色板、圆角、阴影、图标风格、文本框风格）
│   │   ├── geometry.py          # 超椭圆 Squircle 路径生成、光学线宽校正、安全容器与弥散阴影滤镜
│   │   └── icon_renderer.py     # 8 种图标风格渲染器 + 通用复合图标构图器（替代旧 art.py 硬编码）
│   ├── components/
│   │   ├── __init__.py
│   │   ├── textbox.py           # 6 种渐变色文本框（实底渐变/浅底渐边/毛玻璃/色条框/金句/极光横幅）
│   │   ├── cards.py             # 图文卡片（横排/竖排/KPI指标卡/编号步骤卡/胶囊标签）
│   │   └── headers.py           # 章节标题栏（公众号/PDF/PPT 通用渐变编号标题条）
│   ├── layouts/
│   │   ├── __init__.py
│   │   └── composer.py          # 6 种反机械化版式引擎（Bento/Flow/Editorial/Compare/KPI/Kit）
│   ├── vision/
│   │   ├── __init__.py
│   │   ├── analyzer.py          # 升级版底图分析（保留Alpha/局部亮度/杂乱度/和谐色提取/安全区推荐）
│   │   └── compositor.py        # 平面叠图合成器（真毛玻璃模糊背板/贴纸白边/柔光投影/透明层导出）
│   ├── exporters/
│   │   ├── __init__.py
│   │   ├── svg_png.py           # 矢量 SVG 与多倍率高分 PNG 导出（@1x/@2x/@3x）
│   │   ├── pptx_exporter.py     # 原生 DrawingML 可编辑渐变卡片 + 矢量 svgBlip 嵌入 + 多版式母版
│   │   ├── pdf_exporter.py      # 真矢量 PDF 页面 + 单组件矢量切片 + 灰度/印刷对比度预检
│   │   └── wechat_exporter.py   # 微信白名单内联 HTML+SVG + 防ID冲突 + 手机暗黑预览与一键复制壳
│   ├── audit.py                 # Anti-Slop 视觉自检（对比度/溢出/线宽统一/留白/ID冲突/微信合规）
│   ├── pipeline.py              # v1/v2 统一渲染与原子构建管线
│   ├── review.py                # 升级版盲评与多模型评审（支持任意底色对比度与 v2 风格对比）
│   ├── art.py                   # 保留为兼容层，转发至 styles/icon_renderer.py 与 vision/analyzer.py
│   └── mcp_server.py            # 可选轻量 stdio MCP Server（纯标准库 JSON-RPC 2.0，零新增强依赖）
├── data/
│   ├── concepts_core.json       # 360~500 组通用高频中文概念与隐喻词库
│   ├── metaphors.json           # 抽象中文概念 -> 视觉隐喻候选图谱
│   ├── packs/                   # 解耦后的图标源包（tabler_outline, tabler_filled, phosphor_duotone, lucide）
│   ├── concepts.txt             # 保留兼容 v0.3 测试与旧接口
│   └── lock.json                # 全资源 SHA-256 完整性锁文件
├── examples/
│   └── showcase/                # 覆盖 PPT / PDF / 图片叠标 / 公众号 四大场景的真实样例与渲染预览
├── SKILL.md                     # v2 面向 GPT/Gemini/Claude/Codex 的艺术总监协同手册
└── tests/                       # 全链路单测、安全测试、四媒介产出验收测试与离线零联网测试
```

---

### Milestone 0：核心基础设施重构（SVG v2、色彩渐变引擎、排版引擎与 DesignSpec v2）

**目标**：先打通底层设计系统数学底座，彻底解决 SVG 能力受限、对比度写死白底、中英文无换行溢出等底层病灶。

#### 具体实施任务
1. **升级 SVG 安全校验与 ID 命名空间隔离（`iconcraft/catalog.py`）**：
   - 保留原 `validate(svg, size)` 供兼容，新增 `validate_svg_v2(svg, *, allow_defs=True, allow_text=False)`：
     - 允许图形元素：`svg`, `g`, `path`, `circle`, `ellipse`, `rect`, `line`, `polyline`, `polygon`（以及启用时的 `text`, `tspan`）。
     - 允许本地定义元素：`defs`, `linearGradient`, `radialGradient`, `stop`, `clipPath`, `mask`, `filter`, `feGaussianBlur`, `feDropShadow`, `feOffset`, `feColorMatrix`, `feMerge`, `feMergeNode`。
     - 允许的颜色值：`none`、`currentColor`、合法 hex（`#RGB`/`#RRGGBB`/`#RRGGBBAA`）、`rgb(...)`/`rgba(...)`、以及严格本地锚点 `url(#[A-Za-z0-9_-]+)`。
     - **严禁**任何外部 URI（`http://`, `https://`, `data:`, `file:`）、`<script>`、`<style>`、`on*` 属性、`href`/`xlink:href` 指向非 `#id`。
   - 实现 `namespace_svg_ids(svg_text: str, prefix: str) -> str`：对所有 `id="X"` 及其对应的 `url(#X)` / `href="#X"` 做确定性重命名，确保同一页面（尤其是公众号文章与 Bento 拼图）放入 20 个渐变图标和文本框时零 ID 冲突。
2. **实现感知均匀色彩与渐变引擎（`iconcraft/tokens/color.py`, `iconcraft/tokens/gradients.py`）**：
   - 纯 Python 实现 `hex <-> sRGB <-> linear RGB <-> OKLab/OKLCH` 转换。
   - **反脏灰渐变插值**：当两个色标在 sRGB 直接线性插值会穿过低饱和灰区（如 `#2563EB` 到 `#F59E0B`，或 `#06B6D4` 到 `#EC4899`）时，自动在 OKLCH 空间采样插入 1~3 个中间 `<stop>`，确保渐变通透高级。
   - 实现全背景 WCAG 2.1 对比度计算 `contrast_ratio(fg_hex, bg_hex)` 以及渐变最差对比度计算 `min_gradient_contrast(fg_hex, gradient_stops)`；实现 `pick_accessible_ink(bg_stops, prefer_dark="#0F172A", prefer_light="#FFFFFF", min_ratio=4.5)` 自动为任意渐变色文本框选择高可读前景字色；若主色无法满足对比度，自动微调背景明度（OKLCH `L` 轴）直至达标。
   - 支持 4 种渐变模式：`linear`（任意角度转 SVG `x1,y1,x2,y2`）、`radial`、`aurora`（多层低透明径向柔光叠加，营造现代高级流体光晕）、`border-gradient`（渐变描边 + 浅色/半透明填充）。
3. **实现中英混排精准测宽与换行引擎（`iconcraft/tokens/typography.py`）**：
   - 区分全角 CJK（宽度系数 `1.0`）、全角标点（`0.95`）、大写拉丁（`0.66`）、小写拉丁（`0.54`）、数字（`0.58`）、窄字符 `il1.,:`（`0.32`）、空格（`0.30`）；当本地安装了 Pillow 且检测到可用中文字体（按平台探测 `Microsoft YaHei` / `PingFang SC` / `Noto Sans CJK SC` / `Source Han Sans SC` / `SimHei`）时，支持精确 `getlength()` 校准。
   - 实现 `wrap_text(text, max_width_px, font_size, max_lines=3, ellipsis=True)`：遵循中文避头尾标点规则与英文按词断行，返回逐行文本、每行实测像素宽与总包围盒高度，**彻底消灭文字溢出和蚂蚁字缩水**。
4. **定义 `DesignSpec v2` Schema（`iconcraft/schema.py`）**：
   - 声明式描述一次视觉创作任务（向后兼容 v1 `brief.json` 自动升维为 v2）：
     ```json
     {
       "schema_version": 2,
       "scene": "ppt | pdf | graphic | wechat",
       "title": "主标题",
       "subtitle": "可选副标题或导语",
       "style": "apple-minimal | linear-dark | editorial-warm | consulting-pro | xiaohongshu-pop | glass-aurora | gov-classic | neo-brutal",
       "palette": "auto | ocean-aurora | warm-amber | emerald-mint | midnight-violet | ...",
       "surface_mode": "light | dark | transparent | image",
       "layout": "auto | bento | process-flow | editorial-stack | split-compare | kpi-strip | floating-kit",
       "icon_style": "auto | minimal-line | gradient-stroke | duotone-soft | gradient-badge | glass-pill | tinted-squircle | sticker-pop | editorial-ink",
       "textbox_style": "auto | solid-gradient | soft-tint-border | glass-frost | left-accent-bar | quote-callout | aurora-banner",
       "items": [
         {
           "label": "AI 智能体编排",
           "description": "自动拆解任务并调度多工具闭环执行",
           "tag": "核心能力",
           "metric": "3.4x",
           "emphasis": true,
           "icon": "auto | tabler-outline/cpu | ...",
           "metaphor_hint": "brain-circuit"
         }
       ]
     }
     ```

#### Milestone 0 验收标准
- `python -S -m unittest discover -v` 全部通过（含原有 v0.3 测试无破坏）；
- 新增 `tests/test_tokens.py`：验证 OKLCH 渐变防脏灰中间停靠点生成、深浅/渐变底自动对比度求解 >= 4.5:1、中英文混排多行折行无超宽、SVG v2 安全拦截全部恶意载荷且 ID 命名空间隔离无重名。

---

### Milestone 1：多图库解耦扩容与中文语义隐喻检索引擎

**目标**：打破 64 图标小众牢笼，覆盖 90% 以上通用 PPT/PDF/平面/公众号高频表达，并解决中文不切词导致的检索失效问题。

#### 具体实施任务
1. **解耦素材包结构（`iconcraft/catalog.py` & `tools/build_pack.py`）**：
   - 取消“所有风格必须 1:1 拥有完全相同键名”的死锁限制，改为按 `pack_id/icon_name` 索引，允许不同风格包各自包含不同数量图标，并记录统一元数据（`viewBox`, `native_style: outline|filled|duotone`, `license`, `package`, `version`）。
   - **扩充离线核心素材库（Core Curated Pack，遵循 Pre-Flight 断网双轨协议）**：
     - 保持 `data/concepts.txt` 与旧 `outline.json` / `duotone.json` 兼容或无缝升级；
     - **有 `../vendor_packs/*.tgz` 时**：将内置精选通用概念从 **64 组扩充至 400~500 枚高频图标**（来源为 MIT/ISC 许可的 `@tabler/icons` 线性+实心、`@phosphor-icons/core` 双色、`lucide-static`，全部清洗规范化后打包进 `data/packs/` 并写入 `data/lock.json`）；
     - **纯断网沙箱无外部 `.tgz` 时**：无缝启用兜底路径——完整迁移现有 128 枚 MIT 图标 + 编写 `60~80` 枚自研 MIT 高频精密 UI/商业几何符号包（`data/packs/builtin_ui.json`），确保四大场景样例全部可零缺图渲染，同时保证 `tools/build_pack.py` 经本地合成 tarball 单元测试验证 100% 可用，并在汇报中给出补全 400+ 图标的一行命令。
     - 必须覆盖的 **12 大主流高频域**：
       1. 商业与战略（目标、里程碑、火箭、奖杯、指南针、棋盘、盾牌、皇冠、金字塔、握手、拼图、放大镜、望远镜）
       2. AI 与前沿科技（芯片、神经网络、大脑、魔法棒/星芒 Sparkles、机器人、终端、代码、云原生、API 插口、数据库、算法节点、工作流）
       3. 数据与增长（趋势上升/下降、柱状图、折线图、饼图、漏斗、仪表盘、百分比、闪光脉冲、雷达、表格、KPI 靶心）
       4. 互联网产品与交互（搜索、过滤、通知铃铛、对话气泡、收藏星标、点赞、分享、链接、二维码、手势点击、图层、调色板、魔法笔）
       5. 办公、文档与知识（PPT 幻灯片、PDF 文档、笔记、清单 Checklist、文件夹、日历、时钟、沙漏、书签、回形针、图钉、印章）
       6. 营销与公众号运营（喇叭/扩音器、礼物、优惠券、标签、火焰/爆款、闪电、眼球曝光、转发、粉丝群、文章排版、引用引号、高亮笔）
       7. 金融与成本（货币、钱包、信用卡、收据、计算器、天平、保险箱、增长曲线、成本压缩）
       8. 教育与内容创作（书本、毕业帽、灯泡灵感、铅笔、麦克风、耳机、相机、视频、画板、排版网格）
       9. 安全、合规与状态（勾选成功、警告三角、错误叉号、信息 i、锁、指纹、盾牌认证、盾牌告警、眼睛可见）
       10. 建筑、能源、环保与工程（完整保留 v0.3 原有 64 组全部概念与行业别名！）
       11. 流程与方向符号（多样箭头、循环、分支、汇聚、双向交换、步骤连接、展开收起）
       12. 人物与组织（个人、团队、领导、客户、客服、专家、组织架构）
   - 升级 `tools/build_pack.py`：支持离线导入本地完整 npm tarball（Tabler / Phosphor / Lucide / RemixIcon），支持生成按需扩展包，校验 SHA-512 并自动刷新 `lock.json`。
   - 支持受控用户自定义 SVG 导入命令 `iconcraft import-svg <path> --name <id>`：经 `validate_svg_v2` 清洗、标准化 `viewBox` 后写入用户本地自定义空间（不污染锁定核心包）。
2. **升级中文分词与语义隐喻检索（`iconcraft/semantic/`）**：
   - `tokenizer.py`：纯 Python 实现基于内置词典的正向/逆向最大匹配中文分词 + 未登录词 2-gram 切分 + 英文驼峰/连字符词界切分（零第三方 NLP 依赖）。
   - `metaphors.py` + `data/metaphors.json`：收录至少 **200 条高频中文抽象业务/自媒体表达 → 具象视觉隐喻映射**，例如：
     - `"增长飞轮"` → `["refresh-cw", "trending-up", "rocket"]`
     - `"避坑指南"` → `["alert-triangle", "shield-alert", "compass"]`
     - `"AI智能体"` → `["sparkles", "bot", "cpu", "workflow"]`
     - `"降本增效"` → `["trending-down", "zap", "coins"]`
     - `"核心痛点"` → `["target", "flame", "alert-circle"]`
     - `"方法论"` → `["layers", "compass", "book-open"]`
     - `"私域沉淀"` → `["magnet", "users", "lock"]`
     - `"爆款拆解"` → `["flame", "sparkles", "scissors"]`
   - 分级检索状态：保留硬排除 `EXCLUDED`（如“禁止回收”、“消防车”误匹配），对抽象创意概念返回 `SUGGESTED`（附 3~6 个有视觉差异的隐喻候选及推荐理由）而不是粗暴报错阻断，让 GPT/Gemini/Codex 可以直接择优选用。

#### Milestone 1 验收标准
- 若检测到 `../vendor_packs/*.tgz`：内置核心图库 >= 360 枚且全量通过 `validate_svg_v2` 与 `lock.json` 哈希校验；若为纯断网沙箱兜底模式：内置可用图库 >= 180 枚（原有 128 枚 + 自研 MIT 高频 UI 几何包 60+ 枚）且 `tools/build_pack.py` 通过本地合成 tar 归档集成测试；
- 对 50 个跨领域中文测试词（涵盖 AI、商业战略、公众号运营、PPT 汇报、PDF 白皮书、建筑能源原题）的 Top-5 语义命中率 >= 90%（断网兜底模式下对已内置类别命中率 >= 90%，未装外部包类别返回清晰隐喻候选与 `SUGGESTED` 状态），所有反义词/误导词（如“禁止回收”、“非盈利”、“消防车”、“防火墙”）误选率为 0。

---

### Milestone 2：多风格化图标引擎、渐变色文本框与反机械化版式系统（核心美学跃迁）

**目标**：彻底告别“2010 年工程线框 + 机械 4 列平铺”，赋予 IconCraft 真正达到现代主流审美的视觉生产能力。

#### 具体实施任务
1. **建立 12 套大众主流高级配色方案（`iconcraft/tokens/palettes.py`）与 8 套美学风格预设（`iconcraft/styles/presets.py`）**：
   请 Codex 精确编码以下预设（严禁随意改成高饱和荧光脏色）：

   | 风格预设 ID | 适用主力场景 | 视觉气质 | 画布底色 | 主渐变 / 强调渐变 | 容器特征 |
   | :--- | :--- | :--- | :--- | :--- | :--- |
   | `apple-minimal` | 高端 PPT / 产品发布 / 科技文档 | 苹果极简、通透留白、克制高级 | `#F8FAFC` | `#2563EB → #6366F1`（OKLCH） | 超椭圆 Squircle + 轻弥散彩影 + 细白高光边 |
   | `linear-dark` | 深色科技 PPT / AI 发布会 / 封面 | Linear/Raycast 暗夜极光玻璃 | `#0B0F19` | `#38BDF8 → #818CF8 → #C084FC` | 深色半透明毛玻璃 + 1px 渐变微光边 |
   | `editorial-warm` | 深度公众号 / 咨询 PDF / 文化刊物 | 温暖人文杂志、纸张墨韵 | `#FAF7F2` | `#C2410C → #EA580C` + `#1E3A5F` | 极细暖灰边框 + 暖陶土点缀 + 低饱和米白底 |
   | `consulting-pro` | 麦肯锡/商业汇报 PPT / 行业白皮书 PDF | 专业权威、信息密度清晰、商务克制 | `#FFFFFF` | `#0F3D6E → #1D6FA5` + 暖金 `#D97706` | 左侧色条/精细圆角卡片 + 清晰的标题数值层级 |
   | `xiaohongshu-pop` | 公众号爆款图文 / 社媒封面 / 营销海报 | 大众流行、柔和多巴胺糖果渐变、亲和力强 | `#FFFDF9` | `#FF6B8B → #FF9E6D` / `#7C5CFF → #38BDF8` | 饱满渐变徽章 / 白色贴纸描边 / 柔圆卡片 |
   | `glass-aurora` | 图片叠加图标 / 渐变海报 / 现代科技 PPT | 弥散流体光晕 + 高质感毛玻璃 | `#0F172A` 或透明 | `#06B6D4 → #3B82F6 → #A855F7` | 玻璃拟态背板 + 内部光晕 + 纯白高反差图标 |
   | `gov-classic` | 政务汇报 / 国企年度报告 / 正式 PDF | 稳重大气、规范有序、高可读 | `#F9FAFB` | `#991B1B → #DC2626` 或 `#1E3A8A → #2563EB` | 规整双线边框 / 徽章编号 / 经典对齐 |
   | `neo-brutal` | 年轻化公众号 / 创意海报 / 品牌活动 | 潮流撞色、视觉冲击力强、极度反机械 | `#FFFBEB` | `#FDE047 → #FB923C` + `#18181B` 轮廓 | 2px 清晰黑轮廓 + 偏移实心硬阴影 + 活力色块 |

2. **修复 `art.py` 遗留硬伤并构建 8 种图标风格渲染器（`iconcraft/styles/geometry.py`, `iconcraft/styles/icon_renderer.py`）**：
   - **彻底修复盲染 Bug**：删除 `replace('<path d=', ..., 1)`。改为真正科学的着色模式：
     - 单色图标支持施加全局 `linearGradient` 描边或填充（`gradient-stroke`）；
     - 双色/多色模式基于上游语义层（如 Phosphor `opacity="0.2"` 辅助层）或受控容器+反白前景组合实现；
   - **彻底修复等光学线宽 Bug**：新增 `normalize_stroke_width(svg, source_unit, target_render_size, desired_visual_px=2.0)`，按 `adjusted_sw = desired_visual_px * (source_unit / target_render_size)` 精确归一化，确保同一张画布或复合图标内大图标与小图标描边视觉粗细完全一致。
   - **实现超椭圆（Squircle）容器**：使用连续曲率三次贝塞尔超椭圆路径（`n≈4~5` 的 Apple iOS 风格平滑圆角），替代机械的普通 `<rect rx>`！
   - **实现 8 种图标风格**：
     1. `minimal-line`：精校准等线宽极简线性图标
     2. `gradient-stroke`：流光多色渐变描边图标（配微妙渐变方向）
     3. `duotone-soft`：柔彩透明填充层 + 清晰主色轮廓
     4. `gradient-badge`：超椭圆渐变实底 + 纯白高反差图标 + 1px 顶部微高光边 + 同色系柔和弥散投影（大众最喜爱的高级感图标形态）
     5. `glass-pill`：半透明玻璃容器 + 内部柔光斑 + 1px 渐变高光描边 + 亮色图标
     6. `tinted-squircle`：极淡同色系浅底（8%~12% 饱和度）+ 极细柔色边框 + 高对比主体图标
     7. `sticker-pop`：外扩粗白描边（Die-cut 贴纸轮廓）+ 柔和投影 + 可选微倾斜角度（`-4°~+4°`）
     8. `editorial-ink`：印刷墨色主轮廓 + 局部暖色圆形印记/偏移色块点缀（纸媒杂志质感）
   - **升级通用复合图标构图器**：不再写死 6 个行业配方，改为 5 种**通用构图拓扑**（`hub-spoke` 中心辐射、`flow-horizontal` 横向三段流、`bidirectional` 双向互动、`orbit-4` 四端协同、`badge-corner` 主图标+右下角状态小徽章），任意 2~4 个概念均可自然组合，且主辅图标统一光学线宽、自动圆角连线与负空间保护！

3. **打造渐变色文本框与富组件引擎（`iconcraft/components/textbox.py`, `cards.py`, `headers.py`）**：
   - **`gradient-textbox`（独立命令 `iconcraft textbox` + 组合复用）**，提供 **6 种主流高颜值变体**：
     1. `solid-gradient`：饱满感知均匀渐变实底 + 1px 内高光边框 + 彩色柔投影 + 自动计算的高对比纯白/深墨文字 + 可选左侧图标徽章与角落柔和装饰光晕。
     2. `soft-tint-border`：极淡柔和渐变底（高通透度，适合大段正文阅读！）+ **渐变描边（Gradient Border）** + 清晰深色正文字体 + 顶部/左侧渐变胶囊标签。
     3. `glass-frost`：半透明磨砂渐变玻璃卡片 + 1px 顶部亮白渐变边框 + 微妙噪点/光泽斜纹，极适合深色 PPT 与海报图片叠加。
     4. `left-accent-bar`：干净卡片底 + 左侧 4~6px 圆角渐变竖条 + 图标 + 标题与正文（公众号重点提示框 / PDF Callout 爆款形态）。
     5. `quote-callout`：大号低透明渐变引号装饰 + 渐变细线装饰 + 呼吸感大留白金句/观点强调框。
     6. `aurora-banner`：宽幅渐变横幅（主标题 + 副标题 + 左侧风格化图标徽章 + 右侧 KPI 数值或胶囊徽章，PPT 顶部结论栏 & 公众号封面引言栏神器）。
   - **`section-header`（章节标题栏）**：支持编号渐变胶囊（`01`）、图标+渐变下划线、左右装饰渐变细线、杂志大号半透明背景编号等 4 种变体。
   - **`callout-card` & `kpi-card`**：完整支持 `eyebrow/tag`（顶部小标签）、`icon`（任意 8 种风格）、`title`（主标题）、`description`（自动换行正文）、`metric`（大号高亮数据，可选渐变色文字填充！）。

4. **构建反机械化版式引擎（`iconcraft/layouts/composer.py`）**：
   - 彻底取代单一 4 列平铺，支持 6 种随语义与条目数自动适配的版式：
     1. `bento`（**非均匀 Bento 错落网格**）：自动识别 `emphasis: true` 的核心项放大占 2 列或跨行，配次级卡片错落排布，形成强烈视觉主次与节奏感；
     2. `process-flow`（**流畅步骤流**）：带渐进编号徽章、柔和曲线/箭头连接符，支持横向流程（3~5 步）与蛇形/纵向流程（适配手机公众号）；
     3. `editorial-stack`（**杂志韵律堆叠**）：宽幅重点卡 + 双列/三列细节卡组合，留白充足，最适合 PDF 报告与公众号长文；
     4. `split-compare`（**双栏对比版式**）：左/右冷暖对比渐变色卡（如痛点 vs 方案、传统 vs AI），自带中心 `VS` 徽章；
     5. `kpi-strip`（**指标高亮条**）：大号渐变数字 + 精炼标签 + 右上角轻图标，专攻商业 PPT；
     6. `floating-kit`（**干净单品素材板**）：用于“我只要一组可直接拖进设计稿的独立图标/徽章”，带浅灰棋盘或清爽呼吸感网格展示。
   - **微质感细节注入（Micro-Craft）**：支持可选 `ambient_glow`（极淡 <= 8% 透明的柔和背景光晕）、`dot_grid`（极淡装饰点阵）、`card_elevation`（分层色相投影），绝不过度堆砌，保持高级克制。

#### Milestone 2 验收标准与强制审美闸门（Visual Gate A · 必须暂停等用户审看）
- **自动化验证**：
  - 新增 `iconcraft textbox` 与 `iconcraft themes` CLI 命令；
  - 编写 `tests/test_styles_and_components.py`：对 8 套风格预设 × 8 种图标风格 × 6 种渐变文本框 × 6 种版式执行全矩阵渲染校验，全部产出合法 SVG、零 ID 冲突、零文字截断、对比度 >= 4.5:1（大字 >= 3:1）、光学线宽误差 < 5%；
  - `python tools/offline_check.py` 全绿且 `Blocked network events: []`。
- **强制审美验收输出（落盘至 `build/gate_m2/`）**：
  1. `01_style_matrix.png`：8 套美学风格预设 × 8 种图标风格横向对照实拍大图；
  2. `02_gradient_textboxes.png`：6 种渐变色文本框（深/浅/暖/玻璃/色条/金句）中文排版实拍大图；
  3. `03_layouts_bento_vs_flow.png`：Bento 错落网格、流程步骤流、对比双栏、KPI 指标条四种非机械版式实拍图；
  4. `04_before_after_truck_and_archive.png`：修复盲染 Bug 与等光学线宽后的新旧对比图（对比 v0.3 的“货车”和“数字档案治理”）。
- **Gate A 停顿指令**：Codex 生成完 `build/gate_m2/` 后**必须暂停，不得直接进入 Milestone 3**！向用户汇总图片路径与视觉自检结论，重点请用户审看：**圆角/超椭圆弧度、渐变通透度（是否发灰/过艳）、投影轻重、中文行距与留白呼吸感、是否彻底去机械化**。根据用户反馈完成微调并二次渲染确认后，再进入 Milestone 3。

---

### Milestone 3：四大核心媒介生产级交付引擎（PPT / PDF / 平面叠图 / 公众号）

**目标**：让四大场景的输出物全部达到**“打开即可直接商用/粘贴/二次编辑”**的生产标准。

#### 3A. PPT 生产级导出器（`iconcraft/exporters/pptx_exporter.py`）
- **核心升级 —— 告别“白纸贴死 PNG”**：
  1. **原生可编辑 DrawingML 卡片与渐变色文本框**：
     - 直接通过 `python-pptx` + `lxml` 构造合法 OOXML `<a:gradFill>`（支持多 stop 与角度 `ang = int(deg * 60000)`）、圆角矩形（`MSO_SHAPE.ROUNDED_RECTANGLE` 精确调整 `adjustments[0]`）、`<a:effectLst><a:outerShdw>` 柔和彩色投影、以及完整可双击编辑的中文标题/正文/标签文本框！
     - 幻灯片背景支持根据 `style` 自动应用浅色高级灰、暖米白、深色暗夜或微妙背景渐变。
  2. **原生矢量 SVG 嵌入（带高分 PNG 回退）**：
     - 遵循 Office 2019/365/WPS 标准的 `a:blip` + `<a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}"><asvg:svgBlip r:embed="rId..."/></a:ext>` 结构，将每枚风格化图标同时以**矢量 SVG + 3x 透明 PNG fallback** 嵌入幻灯片（既保证老版本 PPT 正常显示，又让现代 PPT/WPS 无损缩放且可右键“转换为形状”拆解编辑！）。
  3. **同步输出“可直接拖拽”的独立素材目录 `pptx_assets/`**：包含单枚透明 PNG（@2x/@3x）与单枚 SVG，以及每页对应的高清预览图 `slide-01.png`。
  4. **多版式幻灯片支持**：根据 `layout`（`bento` / `process-flow` / `kpi-strip` / `split-compare` / `floating-kit`）精准排版 16:9（13.333 × 7.5 in）宽屏页面，支持深色与浅色母版，自动处理多页分页。

#### 3B. PDF 生产级导出器（`iconcraft/exporters/pdf_exporter.py`）
- **核心升级 —— 真矢量 PDF + 分层零 DLL 离线后端矩阵，不再拿 SVG 冒充**：
  1. **三级离线友好后端策略（彻底杜绝 Windows/macOS/Linux 安装 Cairo/Pango/GObject 系统 DLL 的噩梦）**：
     - **Tier 1（默认首选真矢量后端：`pymupdf` / `fitz`）**：全平台单一预编译 binary wheel，无需任何系统 C 动态库；支持直接把 IconCraft 生成的高精度 SVG/HTML（含渐变、圆角、矢量路径与本机中文字体）无损转为真矢量 PDF，并内置高倍率栅格化用于灰度/印刷校样 PNG。
     - **Tier 2（超轻量纯 Python 备选后端：`fpdf2` 或 `reportlab`）**：专为对离线 wheel 体积敏感的轻量环境准备（纯 Python 几 MB 级，零原生库），通过 `--pdf-backend auto|pymupdf|fpdf2|svg-only` 手动或自动路由，同样支持矢量路径绘制、渐变填充与本地 TrueType 中文字体嵌入。
     - **Tier 3（零扩展核心降级：`svg-only`）**：当用户环境仅用纯标准库、未安装任何 PDF 依赖时，`iconcraft doctor` 清晰报告 `pdf_backend: none`（以及推荐安装的 wheel 列表），导出器平滑降级输出毫米级印刷 `print.svg` + `print_spec.json` 并明确标注 `PDF_BACKEND_MISSING`，绝不崩溃。
     - 同步维护 `requirements-render.txt`（含 `pymupdf` 固定版本，兼容 `pip download --only-binary=:all:`）及可选轻量清单 `requirements-pdf-lite.txt`（含 `fpdf2`），全部支持完全离线 wheel 拷贝安装。
     - **硬性保真原则**：严禁把低清位图贴进 PDF 敷衍交差！图标轮廓、渐变卡片与排版元素必须保留矢量保真度与清晰嵌入字形，保证在 PDF 阅读器中放大 **400%** 边缘依然锐利。
  2. **双形态 PDF 输出**：
     - **整页报告/样稿 PDF（`document.pdf`）**：支持 `A4-portrait`、`A4-landscape`、`16:9-screen`、`180mm-editorial` 四种画幅，含规范安全边距与页眉/页脚留白；
     - **单组件紧凑矢量 PDF 切片（`pdf_snippets/*.pdf`）**：把每个独立图标徽章、渐变色文本框、章节标题条单独输出为紧密裁切（Tight Bounding Box）的独立矢量 `.pdf`，让用户可以直接插入 **LaTeX / Typst / InDesign / Illustrator / Word / Keynote** 无损使用！
  3. **PDF 印刷与灰度校样辅助**：支持 `--grayscale-proof` 输出灰度视觉预览图（提前暴露彩色渐变在黑白打印时明度撞车的问题）以及 `print_spec.json`（毫米级尺寸表与色域/过细线条警告，小于 0.25mm 描边自动预警）。

#### 3C. 平面设计 —— 图片上的图标与渐变文本框叠加引擎（`iconcraft/vision/analyzer.py`, `compositor.py`）
- **核心升级 —— 像专业平面设计师一样把图标和文字“融入”底图**：
  1. **升级底图感知引擎（`inspect` / `analyzer.py`）**：
     - **修复 Alpha 压白底 Bug**：完整保留 RGBA 通道分析，区分透明底、深色底、浅色底与实景照片。
     - 支持指定目标区域 `--region x y w h` 或 `--auto-place`（将图像按规则网格划分为候选区，计算每格的**边缘梯度杂乱度 / Saliency Energy** 与亮度方差，自动推荐最干净、最不遮挡主体的 Safe Zone！）。
     - 从底图提取 5~8 个主色调，自动推导出**和谐同色系渐变**与**高对比撞色渐变**两套推荐配色。
     - 根据目标区域局部平均亮度与纹理复杂度，自动决策叠加模式：
       - 干净深色区 → `glass-pill` / `gradient-stroke` / 亮白渐变文字；
       - 干净浅色区 → `gradient-badge` / `tinted-squircle` / 深色柔彩文本框；
       - 复杂实景照片区 → 自动启用 **真·毛玻璃模糊背板（`frosted-glass`）** 或 **贴纸白边（`sticker-pop`）** + 局部微压暗光晕保护！
  2. **真·毛玻璃与平面合成器（`iconcraft overlay`）**：
     - 在 Pillow 中真实实现与 CSS `backdrop-filter: blur(18px) saturate(140%)` 等效的局部合成：裁取底图对应区域 → 高斯模糊 → 微提饱和度 → 叠加渐变半透明玻璃层与极淡微颗粒质感 → 按超椭圆/圆角裁切 → 叠加 1px 渐变高光内描边与弥散外投影 → 高倍超采样合成矢量图标与渐变文本框！
     - **一次输出 4 份平面设计师最爱的交付件**：
       - `composite.png`（最终高清合成海报/成品图）
       - `overlay_only.png`（纯透明背景叠层 PNG，方便拖入 Photoshop / Figma / Canva 微调位置）
       - `overlay.svg`（矢量图标与文本框叠层，含底图尺寸 `viewBox`）
       - `placement.json`（坐标、尺寸、自动提取色板、局部对比度报告与建议说明）

#### 3D. 公众号文章排版生产级导出器（`iconcraft/exporters/wechat_exporter.py`）
- **核心升级 —— 彻底解决微信粘贴丢图痛点，达到“复制即爆款排版”体验**：
  1. **微信白名单内联 HTML + 内联 SVG（`wechat_snippet.html`）**：
     - **严格白名单规范**：
       - 全部外层容器使用 `<section style="...">`、内联 `<p>` / `<span>`，**零 `<style>` 标签、零 `class` 属性、零 CSS `var()`、零外链 URL、零 `position: fixed/absolute`、零 `data:image/png;base64`（默认模式）**；
       - 图标、渐变装饰条、章节角标使用**微信编辑器原生支持的纯净内联 `<svg viewBox="..." style="display:block;width:...;height:...;">`**，全部 `<defs>` ID 经全局唯一哈希前缀命名空间化，避免同文章粘贴多个模块时渐变互相覆盖！
       - 渐变色文本框卡片直接使用微信原生支持的内联 `background: linear-gradient(135deg, ...)` + `border-radius` + `box-shadow` + `border` + `padding`，让文章文字**在微信里保持原生可选中、可复制、可随微信字号清晰渲染**，且支持微信公众号深色模式（合理明度区间，避免纯黑底或纯白字在暗黑反转时消失）。
     - 内置 6 类公众号最高频组件模板：
       1. `wechat-header`（渐变章节标题条，带序号徽章/图标）
       2. `wechat-callout`（重点提示/避坑指南渐变文本框）
       3. `wechat-cards`（移动端单列/双列呼吸感图标信息卡）
       4. `wechat-steps`（纵向流程步骤条，配圆形/超椭圆渐变图标）
       5. `wechat-quote`（金句观点渐变装饰引文框）
       6. `wechat-summary`（文末核心要点总结卡片）
  2. **真机模拟 + 一键复制预览壳（`wechat_preview.html`）**：
     - 本地打开即可在浏览器里切换 **375px / 390px / 430px 手机宽度** + **浅色 / 模拟微信深色模式**；
     - 顶部内置 **「一键复制到公众号后台」按钮**（纯离线内联 JS，选中纯净的 `#wechat-copy-root` `<section>` DOM 节点并写入剪贴板 `text/html`），用户点一下即可直接去微信公众号后台 `Ctrl+V` 无损粘贴！
  3. **图片兜底资产包（`wechat_png_fallback/`）**：同时按需输出 @2x 透明 PNG 图标与整卡长图（并附说明），满足部分用户习惯用图片插入或需用于小红书/长图分享的需求。

#### Milestone 3 验收标准与强制实机交付闸门（Visual Gate B · 必须暂停等用户真机实测）
- **自动化验证**：
  - **PPTX 验收**：`tests/test_pptx_exporter.py` 解析生成的 `.pptx` ZIP 包 XML，断言存在合法 `<a:gradFill>` 渐变定义、可编辑文本节点、以及 `<asvg:svgBlip>` 矢量引用，且可在 `python-pptx` 无错回读；
  - **PDF 验收**：`tests/test_pdf_exporter.py` 验证分层后端探测（`pymupdf` / `fpdf2` / `svg-only` 降级）正常，输出文件具备合法 `%PDF-` 头部、页数正确、单组件切片文件非空、不含崩溃或全空页，并验证灰度预检 PNG 正常生成；
  - **平面叠图验收**：`tests/test_overlay.py` 使用合成的深色图、浅色图、高频纹理噪点图三类底图测试 `overlay`，断言自动安全区选择有效、毛玻璃合成图与透明叠层 PNG 尺寸匹配且叠层与底图对比度达标；
  - **公众号验收**：`tests/test_wechat_exporter.py` 编写严格的 **WeChat HTML 白名单 Linter**，断言 `wechat_snippet.html` 中：0 个 `<style>`、0 个 `<script>`、0 个 `class=`、0 个 `https://`、0 个 `data:image/png;base64`、所有内联 `<svg>` 内所有 `id` 全局唯一无重复，且 `wechat_preview.html` 包含有效复制脚本。
- **强制四大媒介真机验收交付包（落盘至 `build/gate_m3/`）**：
  1. `ppt/`：真实 `.pptx`（深色 Bento + 浅色商务流各 1 份）+ `slide-*.png` 高清预览图 → 供用户在 PowerPoint / WPS 打开实测**双击改字、修改渐变色、矢量图标放大不糊**；
  2. `pdf/`：真实 `document.pdf` + `pdf_snippets/*.pdf` + 灰度校样 `grayscale-proof.png` → 供用户在 PDF 阅读器放大 **400%** 实测矢量边缘与中文字形；
  3. `graphic/`：深色底/浅色底/复杂实景纹理底三组 `composite.png` + `overlay_only.png` + `overlay.svg` → 供用户实测毛玻璃融合质感、贴纸清晰度与安全区选点；
  4. `wechat/`：`wechat_preview.html` + `wechat_snippet.html` + 390px 预览图 → 供用户在浏览器点击「一键复制」并真实粘贴进微信公众号后台草稿箱 + 手机端（含深色模式）实测零裂图、零错位！
- **Gate B 停顿指令**：Codex 生成完 `build/gate_m3/` 并跑通全量测试后**必须暂停，不得直接进入 Milestone 4**！向用户提供上述 4 个交付目录路径与验机 Checklist，待用户完成真机实测并反馈视觉/排版微调意见、修正达标后，再推进 Milestone 4 与 Milestone 5。

---

### Milestone 4：智能体深度协同（统一 CLI、视觉自检、SKILL.md v2 与可选 MCP）

**目标**：让 GPT、Gemini、Claude、Codex 接入 IconCraft 后，真正具备“资深视觉设计师 + 严格品控工程师”的双重能力。

#### 具体实施任务
1. **完善统一命令行体验（`iconcraft/__main__.py`）**：
   - `iconcraft themes`：列出所有 8 套美学风格预设、12 套色板、8 种图标风格、6 种渐变文本框与 6 种版式（JSON 输出，供 LLM 快速查阅决策）。
   - `iconcraft textbox --title "..." --body "..." --icon "sparkles" --style glass-aurora --variant solid-gradient --medium wechat,ppt,pdf --out build/box`：一键生成单枚渐变色文本框（支持独立导出 SVG / PNG / PPTX / PDF / 微信 HTML）。
   - `iconcraft craft <spec.json> --out <dir> [--media ppt,pdf,wechat,png]`：按 `DesignSpec v2` 一次性生成整套多风格反机械化视觉组件及全部目标媒介产物。
   - `iconcraft overlay <bg_image> --spec <spec.json> --out <dir> [--region x y w h | --auto-place] [--backdrop auto|frosted-glass|sticker|halo]`：面向平面设计的智能叠图命令。
   - `iconcraft audit <dir>`：**Anti-Slop 与工程合规审计器**，自动输出结构化质检报告：
     - WCAG/渐变对比度检查（任何文本 < 4.5:1 或大字 < 3:1 标黄/标红）；
     - 文本截断/溢出行检查；
     - 同画布图标光学线宽一致性方差检查；
     - 视觉拥挤度检查（元素面积占比 > 72% 预警“缺乏呼吸留白”）；
     - 机械化预警（如 4 张以上等大纯白卡片且无任何 `emphasis` 主次区分时给出优化建议）；
     - 媒介合规检查（微信白名单、SVG 安全与 ID 唯一性、SHA-256 清单一致性）。
2. **重写 `SKILL.md`（v2 艺术总监作战手册）**：
   - 为 GPT / Gemini / Claude / Codex 建立清晰、紧凑的 5 步设计闭环：
     1. **场景与受众诊断**：识别是 PPT / PDF / 平面海报 / 公众号，以及受众情绪（科技前沿、商务咨询、人文阅读、爆款社媒、政企汇报），查 `iconcraft themes` 锁定最优 Style + Palette，**禁止模型臆造脏配色**。
     2. **概念与隐喻选图**：调用 `search` 获取带视觉差异的隐喻候选；若为组合关系使用通用复合拓扑而非硬塞单图；保留否定词与文字优先原则。
     3. **反机械化编排**：要求 LLM 主动为 `DesignSpec v2` 指定 `emphasis` 主次项、选择合适的非均匀版式（如 Bento / Process / Split-Compare）与渐变色文本框形态，避免所有项目长成一样。
     4. **生成与自动质检**：运行 `craft` / `textbox` / `overlay` + `audit`，确保 0 工程错误与 0 对比度失败。
     5. **多模态视觉闭环审校**：读取输出的 `preview.png` / `composite.png` / `slide-01.png`，在宿主视觉模式下按 5 项标准复核（清晰度、高级感与配色协调、文字呼吸感、非机械层次、目标尺寸可读性），最多自动调优 2 轮后再交付最终产物与 `ATTRIBUTION.md`。
3. **可选轻量本地 MCP Server（`iconcraft/mcp_server.py`）**：
   - 使用 Python 标准库实现轻量 stdio JSON-RPC 2.0 MCP Server（入口 `python -m iconcraft mcp`），不引入任何额外联网或重型框架依赖，暴露 7 个核心工具：
     - `iconcraft_list_themes`
     - `iconcraft_search_icons`
     - `iconcraft_create_textbox`
     - `iconcraft_craft_design`
     - `iconcraft_overlay_image`
     - `iconcraft_inspect_image`
     - `iconcraft_audit_output`

#### Milestone 4 验收标准
- `tests/test_cli_v2.py` 与 `tests/test_audit.py` 完整覆盖新命令与所有质检报警场景；
- `tests/test_mcp.py` 通过管道发送标准 `initialize`、`tools/list`、`tools/call` JSON-RPC 消息，验证纯离线 MCP 响应正确；
- `SKILL.md` 结构清晰、无过时 v0.3 指令残留，与实际 CLI 参数 100% 一致。

---

### Milestone 5：视觉样例画廊（Showcase）、全量回归验证与 README 升级

**目标**：用肉眼可见、令人惊艳的真实出品证明 IconCraft 1.0 的跃迁，并确保所有离线与自动化 CI 绿灯。

#### 具体实施任务
1. **构建 5 组覆盖四大场景的黄金样例（`examples/showcase/`）**：
   - `01_ppt_ai_bento`：`linear-dark` + `glass-aurora` 深色科技 AI 产品发布 Bento 卡片页（输出原生可编辑 `.pptx` + 高清预览 `.png` + 单枚矢量图标）；
   - `02_ppt_consulting_flow`：`consulting-pro` + `apple-minimal` 商务咨询流程与渐变结论框 PPT（输出 `.pptx` + `.png`）；
   - `03_pdf_whitepaper_kit`：`editorial-warm` 深度行业白皮书 PDF 章节标题条 + 渐变 Callout 盒 + 数据 KPI 卡（输出真矢量 `document.pdf` + 单组件切片 `pdf_snippets/*.pdf` + 灰度校样 `.png`）；
   - `04_graphic_photo_overlay`：使用脚本本地生成的渐变摄影模拟底图（含明暗区与复杂纹理），演示 `overlay --auto-place --backdrop frosted-glass` 与 `sticker-pop` 在图片上叠加高质感图标徽章与渐变文本框（输出 `composite.png` + `overlay_only.png` + `overlay.svg`）；
   - `05_wechat_article_kit`：`xiaohongshu-pop` + `editorial-warm` 两套公众号排版组件（渐变标题栏、重点提示渐变文本框、步骤卡片、文末总结卡，输出可直接复制进微信的 `wechat_snippet.html` + `wechat_preview.html` + 390px 渲染预览 `.png`）。
2. **全量验证与离线 CI 回归**：
   - 运行 `python -S -m unittest discover -v`（确保纯标准库核心零第三方依赖也能跑通全部核心测试）；
   - 运行完整依赖下的 `python tools/offline_check.py`（确保全量测试通过且 `Blocked network events: []`）；
   - 更新 `.github/workflows/offline.yml`，将 `requirements-render.txt` 新增的 PDF 离线 wheel 纳入禁网容器验证；
   - 更新 `README.md`：展示 v1.0 四大场景实拍图（PPT / PDF / 图片叠标 / 公众号）、渐变文本框与多风格矩阵、5 分钟上手命令以及面向 GPT / Gemini / Claude / Codex 的接入方式。

---

## 第四部分：直接交给 Codex 的启动提示词（Kickoff Prompt）

你可以把本文件放入 `IconCraft` 仓库根目录并命名为 `ITERATION_PLAN_FOR_CODEX.md`，然后直接把下面这段指令发给 **Codex** 开始分阶段开发：

```markdown
请先完整阅读仓库根目录的 `ITERATION_PLAN_FOR_CODEX.md` 以及现有 `iconcraft/`、`data/`、`tests/`、`tools/` 全部源码。

你的任务是严格按照 `ITERATION_PLAN_FOR_CODEX.md` 中的诊断结论、全局工程红线与分阶段设计，将 IconCraft 从 v0.3.0 迭代升级至 v1.0.0。

执行规范：
1. 必须严格按 **Milestone 0 → Milestone 1 → Milestone 2 → [Visual Gate A 停顿] → Milestone 3 → [Visual Gate B 停顿] → Milestone 4 → Milestone 5** 的顺序逐阶段推进，严禁跳步或一次性堆砌未经验证的大改动。
2. 每个 Milestone 开始前，简要列出本阶段计划修改/新增的文件清单；完成后，必须立刻执行本阶段对应的单元测试、向后兼容测试及 `python tools/offline_check.py`，确认全部通过且 `Blocked network events: []`。
3. 严格落实三项关键工程约束：
   - **断网沙箱双轨协议（Milestone 1）**：启动时先检测 `../vendor_packs/` 是否预置了 `@tabler/icons`、`@phosphor-icons/core`、`lucide-static` 的 `.tgz` 离线包。若存在，校验 SHA-512 后通过 `tools/build_pack.py` 离线构建 400~500 枚全量核心库；若处于纯断网沙箱且未预置 `.tgz`，**严禁联网或报错卡死**，必须完整交付解耦图库架构 + `tools/build_pack.py`（通过本地合成 tar 单测）+ 迁移原有 128 枚 MIT 图标 + 60~80 枚自研 MIT 高频精密 UI/商业几何符号包（`data/packs/builtin_ui.json`），并汇报 `OFFLINE_PACK_STATUS` 与本地补包的一行命令。
   - **PDF 分层零 DLL 离线矢量后端（Milestone 3B）**：支持 `--pdf-backend auto|pymupdf|fpdf2|svg-only`，首选单 wheel 免系统 Cairo/Pango DLL 的 `pymupdf`，提供超轻量纯 Python `fpdf2`（或 `reportlab`）备选，无扩展时平滑降级为高质量印刷 `print.svg` + `print_spec.json`；同步在 `doctor` 探测报告并维护离线 wheel 清单；严禁用低清位图贴进 PDF 敷衍。
   - **强制人工审美与实机验收闸门（Milestone 2 & Milestone 3）**：
     - **Gate A（Milestone 2 完成后必须暂停）**：必须产出 `build/gate_m2/` 全部 4 组高清实拍 PNG（风格×图标矩阵、6 种渐变文本框、非机械版式组图、修复前后对比图），先自我检查无截断/无低对比/无机械感，再向我展示文件路径与自检结论并**停止等待我审图与反馈微调**，获得明确确认前不得启动 Milestone 3。
     - **Gate B（Milestone 3 完成后必须暂停）**：必须产出 `build/gate_m3/` 四大媒介真机验收件（可编辑 `.pptx` + 预览 PNG、真矢量 `.pdf` + 单组件切片 + 灰度校样、三类底图毛玻璃叠图 `composite.png`/`overlay_only.png`、可一键复制到微信公众号后台的 `wechat_preview.html`/`wechat_snippet.html`），并**停止等待我完成 PPT/PDF/图片/微信后台真实粘贴验收及微调反馈**，确认通过后再启动 Milestone 4 & 5。
4. 重点修复审计中指出的全部代码级缺陷：
   - 严禁再使用 `svg.replace('<path d=', ..., 1)` 盲染单条路径；
   - 所有复合图标与多尺寸排版必须做等光学线宽校正；
   - 渐变引擎必须实现 OKLCH 感知均匀插值防脏灰，并做全背景 WCAG 对比度求解；
   - 所有多组件与公众号内联 SVG 必须做确定性 `<defs>` ID 命名空间隔离；
   - 公众号默认输出严禁使用会被微信清洗的 `data:image/png;base64` 图片，必须采用微信白名单内联 HTML+SVG 并附带真机一键复制预览壳；
   - PPT 必须输出原生可编辑 DrawingML 渐变卡片/文本框 + `asvg:svgBlip` 矢量嵌入；
   - 平面叠图必须保留 Alpha、支持局部亮度与杂乱度分析、自动推荐安全区，并实现真毛玻璃模糊背板合成。

现在请先开始执行 **Milestone 0**，完成后向我汇报改动摘要与测试结果，等待我确认进入下一阶段。
```

---

> [!TIP]
> **给你的两条实战建议（配合 Codex 迭代时效果最好）**：
> 1. **联网准备图标包**：由于 Codex 沙箱有时会禁网，建议你在本地有网环境预先下载 `@tabler/icons`、`@phosphor-icons/core`、`lucide-static` 的 npm `.tgz` 离线包放进临时目录，这样 Codex 在 Milestone 1 就能直接跑 `tools/build_pack.py` 一步生成 400~500 枚真·高频开源图标核心库并锁死 SHA-256，省去来回折腾。
> 2. **视觉审美把关节奏**：在 Codex 完成 **Milestone 2**（多风格图标 + 渐变色文本框 + Bento/流程版式）和 **Milestone 3**（PPT/PDF/图片叠标/公众号）后，把生成的 PNG/PPTX/PDF/微信 HTML 截图拿出来看一眼（也可以直接发给我帮你做一轮视觉苛刻审查），微调一遍留白、字重和圆角弧度，成品的“大厂级高级感”会直接拉满！
