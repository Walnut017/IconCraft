# IconCraft 2.0（路线 A · Agent Design OS）完整架构与 Codex 执行指令书

> **适用起点**：基于 `Walnut017/IconCraft` 当前仓库状态（`main@8e90fa6` + `milestone-2@84e64ca`，已具备 498 枚离线 MIT/ISC 图标、`validate_svg_v2`、中文分词与 216 条隐喻图谱）平滑升级至 **`v2.0.0`**。  
> **核心路线（已确认）**：
> 1. **混合分层渲染架构**：纯 SVG 回归本位，专攻**原子图标、风格徽章、复合符号与流程图矢量连线**；整页排版、渐变色文本框、现代 HTML 页面、平面海报与高清截图采用 **现代 HTML/CSS（Flexbox / Grid / 真毛玻璃 / 多层软阴影 / 精确中英混排）+ 本地离线无头浏览器（Edge / Chrome / Playwright）** 渲染，配合 **原生可编辑 PPTX**、**真矢量 PDF**、**平面叠图** 与 **微信白名单内联 HTML** 交付。
> 2. **全面升级为开放式 Agent Design OS（路线 A）**：彻底打破封闭的 10 字段 JSON 模板笼子，先交付**开放式 Design Token（任意品牌色 OKLCH 五级表面 + 四级墨色 + 60-30-10 防泥化配色）**、**原子图标积木**、**8 套顶级 Few-Shot 黄金样板**与**专业流程图引擎**，再打通四大媒介交付与面向 **Codex / DeepSeek / 千问** 的**盲态视觉遥测雷达（`audit`）+ 艺术总监版 `SKILL.md` v3**。

---

## 一、Codex 严禁踩踏的「反偷懒 / 反敷衍」工程红线

> [!CAUTION]
> **对 Milestone 2 历史教训的硬性纠偏（Codex 必须逐条遵守）**：
> 在此前的 `milestone-2` 中出现了严重的“代码压缩式敷衍”（如 `presets.py` 仅写 10 行、`palettes.py` 为凑 4.5:1 对比度把明快桃粉/暖黄强行压成泥巴色、所有风格共用硬编码深蓝 `#20375C` 玻璃底与橘点 `#E37036`、卡片高度写死导致 60% 空洞、`<linearGradient>` 漏写 `x1/y1` 导致 PyMuPDF 渲染全黑）。本次 v2.0 开发实行以下 **8 条一票否决红线**：

1. **禁止“算术压黑变泥巴”**：OKLCH 对比度求解器严禁把高明度品牌色（如桃粉、暖黄、薄荷、浅青）强行压低 `L` 轴导致彩度保留率 `< 0.78`！规则：**当渐变平均相对亮度 `> 0.36` 或强制压暗会损失彩度 > 20% 时，必须保留鲜活渐变本色并自动切换深墨色文字/图标（`#14161F` / `#1C1917`）**。
2. **禁止跨风格硬编码颜色**：任何图标样式（`glass-pill`、`editorial-ink`、`sticker-pop`、`duotone-soft`）与任何版式（尤其是 `split-compare`）严禁写死 `#20375C`、`#E37036`、`#30244C`、`("atlantic", "terracotta")` 等固定色值，**100% 从当前 `ThemeTokens` 派生**！
3. **强制 SVG 跨渲染器兼容**：每一个 `<linearGradient>` 必须显式写出 `x1`、`y1`、`x2`、`y2`（如 `x1="0%" y1="0%" x2="100%" y2="100%"`），严禁省略 `x1`/`y1`；且单元测试必须同时校验 SVG 在严格解析器（含 PyMuPDF 可用时）中无全黑退化。
4. **禁止单墨平庸与死高度卡片**：严禁标题和正文使用同一颜色（必须严格区隔 `ink_primary` / `ink_secondary` / `ink_muted`）；严禁将整页卡片高度写死导致大面积空洞或长文案崩溃（HTML/CSS 流式布局自然撑开，PPT/PDF 由布局求解器按实测文本高度动态计算）。
5. **强制 60-30-10 配色面积纪律**：整页设计中，高饱和品牌渐变面积默认控制在 **≤ 18%**，仅用于焦点卡/主徽章/关键指标/标题点睛；大面积阅读容器使用 `surface` / `surface_tinted`（3%–8% 极柔和氛围渐层）+ 1px 细腻边框。
6. **100% 离线零外网与本地无头渲染隔离**：调用本地 Edge / Chrome / Playwright 无头渲染时，仅允许加载 `file://` 本地自足 HTML（零 CDN、零外部 Google Fonts、零外链图片），严禁联网；`python tools/offline_check.py` 必须全程保持 `Blocked network events: []`。
7. **向后兼容与单主干推进**：首先将 `milestone-2` 有价值成果（498 枚图标库、`validate_svg_v2`、分词与隐喻、OKLCH 数学基础）干净整合，保留 v0.3/M1/M2 基础命令与原有测试兼容，不再让 `main` 与新特性长期分裂。
8. **强制三处人工视觉闸门（Gate A / Gate B / Gate C）**：到达 Phase 2、Phase 3、Phase 4 终点时**必须产出高清实拍渲染图与真机件并强制暂停**，等维护者审看确认并微调通过后再进入下一阶段。

---

## 二、目标架构与目录蓝图（IconCraft 2.0）

```text
IconCraft/
├── iconcraft/
│   ├── __init__.py                     # VERSION = "2.0.0"
│   ├── __main__.py                     # 统一 CLI（保留旧命令 + palette/asset/kit/craft/textbox/diagram/overlay/audit/mcp）
│   ├── catalog.py                      # 498+ 离线多包图标库 + SVG v2 安全清洗 + 确定性 ID 命名空间隔离
│   ├── schema.py                       # 兼容 v1/v2 并扩展 DiagramSpec & OverlaySpec
│   ├── semantic/                       # 中文最大匹配分词 + 216+ 隐喻检索（保留并增强）
│   ├── tokens/
│   │   ├── color.py                    # sRGB <-> OKLab/OKLCH、WCAG 2.1 全背景对比度
│   │   ├── gradients.py                # OKLCH 防脏灰渐变、防泥化智能墨色求解（保留彩度>=0.78）、显式 x1/y1/x2/y2
│   │   ├── system.py                   # 【核心】完整 8 维 ThemeTokens 数据类 + 8 大精校主题 + 任意品牌色动态推导引擎
│   │   └── typography.py               # CJK/Latin 精准测宽、字体栈、字阶比例体系（Display/H1/H2/Body/Caption/Metric）
│   ├── styles/
│   │   ├── geometry.py                 # 超椭圆 Squircle、等光学线宽校正、矢量安全容器
│   │   └── icon_renderer.py            # 【核心】8 种零硬编码原子图标/徽章渲染器 + 5 种通用复合图标拓扑
│   ├── html_engine/
│   │   ├── browser.py                  # 【核心】本地离线无头浏览器桥（自动探测 Edge/Chrome/Chromium/Playwright -> 2x/3x PNG & 矢量 PDF）
│   │   ├── css_tokens.py               # 将 ThemeTokens 编译为现代 CSS 变量、多层物理阴影、真毛玻璃、Mesh 极光样式表
│   │   ├── components.py               # 6 种现代自适应渐变文本框、KPI卡、步骤卡、对比卡、章节标题条（HTML+内联原子SVG）
│   │   └── layouts.py                  # 6 种反机械 CSS Grid/Flexbox 版式（Bento/Hero-Split/Editorial/Compare/KPI/Kit）
│   ├── diagrams/
│   │   ├── schema.py                   # 声明式 DiagramSpec（nodes / edges / clusters / layout_type）
│   │   ├── solver.py                   # 拓扑分层布局（Sugiyama 减交叉）/ 泳道 / 飞轮极坐标 / 漏斗 / 时间轴 / 中心辐射
│   │   ├── router.py                   # 正交圆角折线 & 三次贝塞尔避障连线 + 箭头端点 + 连线居中语义胶囊标签
│   │   └── renderer.py                 # 流程图精装皮肤渲染器（输出 SVG / HTML / 2x PNG / 原生可编辑 PPTX 流程图）
│   ├── vision/
│   │   ├── analyzer.py                 # 底图 RGBA 感知（局部亮度、HSV 饱和度、边缘杂乱度、安全区自动推荐、底图和谐色提取）
│   │   └── compositor.py               # 平面叠图合成器（真毛玻璃模糊背板 / 贴纸白边 / 柔光压暗 -> 合成图 + 透明层 + SVG）
│   ├── exporters/
│   │   ├── pptx_exporter.py            # 原生可编辑 OOXML DrawingML（12列网格动态坐标、原生渐变、四级字阶、asvg:svgBlip 矢量嵌入）
│   │   ├── pdf_exporter.py             # 分层零 DLL 矢量 PDF（首选 Chromium 矢量 PDF / PyMuPDF / fpdf2 / print.svg + 单组件切片 + 灰度校样）
│   │   └── wechat_exporter.py          # 微信白名单内联 HTML+SVG（零base64/零style/防ID冲突 + 手机暗黑预览一键复制壳）
│   ├── audit.py                        # 【核心】盲态视觉遥测雷达（留白率/卡片填充率/高饱和面积比/彩度泥化/字阶比/兼容告警 + fix_action）
│   └── mcp_server.py                   # 纯标准库 stdio JSON-RPC 2.0 本地 MCP Server（8 个开放工具）
├── templates/
│   └── goldens/                        # 8 套顶级审美 Few-Shot 参考样板（HTML/CSS + PPT Spec + Flowchart Spec）
├── examples/
│   └── showcase_v2/                    # 全场景高清成品画廊（PPT / 流程图 / HTML / PDF / 平面叠图 / 公众号）
├── SKILL.md                            # 【核心】v3 艺术总监作战手册（专治 Codex / DeepSeek / 千问 审美短板）
└── tests/                              # 全模块单元测试 + 防偷懒美学不变量测试 + 离线零联网审计
```

---

## 三、分阶段精确执行计划（Phase 0 → Phase 5）

### Phase 0：分支整合 + 开放式 Design Token 系统与任意品牌色动态推导引擎

**核心目标**：先用真正工业级的 8 维 `ThemeTokens` 彻底替换 10 行的 `presets.py`，修复“泥巴色算法”与“渐变缺 `x1/y1` 全黑 Bug”，并向 Codex / DeepSeek / 千问开放 `iconcraft palette` 万能配色接口。

#### 必须落实的硬规格
1. **整合代码基线**：在当前 `milestone-2`（含 M0+M1+M2）基础上推进，确保 498 枚离线图标库和原有全部单元测试继续通过。
2. **完整 8 维 `ThemeTokens` 数据模型（`iconcraft/tokens/system.py`）**：
   每个主题必须是一个强类型 `dataclass`，**至少包含以下全部字段（禁止删减或硬编码替代）**：
   - **表面 5 阶（Surface Ladder）**：`canvas_bg`、`surface_bg`、`surface_elevated`、`surface_tinted`、`surface_glass`（含透明度）
   - **墨色 4 阶（Ink Hierarchy）**：`ink_primary`、`ink_secondary`（对比度比主墨低 1~2 阶，绝不等于 `ink_primary`）、`ink_muted`、`ink_on_accent`
   - **品牌与渐变（Brand & Gradients）**：`brand_primary`、`brand_secondary`、`accent_highlight`、`hero_gradient_stops`（聚焦渐变，经 OKLCH 插值且防泥化）、`subtle_surface_gradient`（3%~8% 极淡氛围渐层，供大面积卡片使用）、`ambient_glow_colors`（极淡背景光斑）
   - **对比度与色相保真**：`semantic_positive`、`semantic_warning`、`semantic_danger`（与主风格协调，不刺眼）、`compare_a_tokens` & `compare_b_tokens`（供 `split-compare` 使用，与当前主题和谐配对，严禁写死深蓝打红棕！）
   - **边界与光影物理（Borders & Shadows）**：`border_hairline`、`border_strong`、`border_highlight_top`（1px 顶部玻璃高光）、`shadow_card`（双层柔和带色相阴影 CSS）、`shadow_badge`、`shadow_svg_color`、`shadow_svg_opacity`
   - **形态与字阶（Geometry & Type Scale）**：`radius_card`、`radius_pill`、`radius_badge_mode`（`squircle` | `rounded` | `sharp`）、`font_display`、`font_body`、`font_mono_num`、`type_scale`（`display: 44, h1: 32, h2: 22, body: 14.5, caption: 12, metric: 42`，保证 `h1/body >= 2.2`！）、`tracking_display`（`-0.025em`）、`tracking_eyebrow`（`0.08em`）
   - **60-30-10 纪律配额**：`max_accent_area_ratio: 0.18`、`target_whitespace_range: (0.32, 0.48)`。
3. **精校 8 大主流美学主题 + 任意品牌色动态推导引擎**：
   - 精校全部 8 套内置主题，特别修正：
     - `xiaohongshu-pop`：底色 `#FFFBF7`，渐变保留清新鲜活 `#FF6B8B → #FF9E6D`（桃粉珊瑚）与 `#A78BFA → #F472B6`，**明快亮渐变的 `ink_on_accent` 自动设为 `#1F172A` 或仅在深珊瑚停靠点上配纯白，严禁压成泥巴砖红！**
     - `neo-brutal`：底色 `#FFFDF0`，活力明黄 `#FDE047 → #FB923C` 保持通透明亮，**`ink_on_accent` 明确为 `#18181B`（高对比黑墨），严禁压成橄榄屎黄！**
     - `linear-dark`：曜石底 `#090C14`，卡片 `#111625`，顶层悬浮 `#171E31`，边框 `rgba(255,255,255,0.09)`，顶部 1px 极光高光 `rgba(129,140,248,0.35)`；
     - `apple-minimal`：冷瓷底 `#F5F7FA`，卡片纯白 `#FFFFFF`，次级字 `#475569`，辅助字 `#64748B`，柔和双层冷灰蓝阴影；
     - `editorial-warm`：温润宣纸底 `#F7F3EC`，主墨 `#1C1917`，次墨 `#57534E`，极细暖灰边 `#E6DEC8`，朱砂陶土 `#C2410C` 仅作 ≤10% 精准点缀；
     - `consulting-pro`：麦肯锡/BCG 级冷静权威，白底 `#FFFFFF` + 轻灰信息区 `#F4F6F9`，深海蓝 `#0F3A66` + 精准暖金 `#B45309` 点睛，小圆角 `6px`，结论先行层次极清晰；
     - `glass-aurora`：深蓝夜底 `#0B1120` + 多光源极光柔光 `#06B6D4 / #3B82F6 / #A855F7` + 真毛玻璃透明层 `rgba(255,255,255,0.07)`；
     - `gov-classic`：宣白底 `#F9FAFB`，典雅红 `#991B1B` / 端庄蓝 `#1E3A8A`，微米金细线 `#C8B08A`，庄重克制。
   - 实现 `derive_theme(brand_hex: str, mood: str = "apple-minimal") -> ThemeTokens`：用户输入**任意十六进制品牌色**（如 `#0EA5E9`、`#10B981`、`#E11D48`），在 OKLCH 空间自动推导出和谐的邻近渐变（色相偏移 `+18°~+32°`）、互补/分裂互补点睛色、带 2%~4% 品牌色温的中性五级表面阶梯、四级墨色与安全对比度，且保证彩度保留率 `>= 0.78`！
4. **修复 `gradients.py` 的两个核心算法**：
   - `pick_accessible_ink_smart(bg_stops, min_ratio=4.5, min_chroma_retention=0.78)`：优先评估深墨 `#111827` 与纯白 `#FFFFFF` 在原始鲜活渐变上的对比度，选最优者；仅在两边均不达标时才微调明度，且**限制最大明度偏移量以保护彩度不发脏**！
   - 所有 SVG `<linearGradient>` 强制显式生成 `x1="...%" y1="...%" x2="...%" y2="...%"`（支持任意角度 `angle_deg` 精确换算）。
5. **新增开放 CLI 命令 `iconcraft palette`**：
   ```sh
   python -m iconcraft palette --theme linear-dark --format css
   python -m iconcraft palette --brand "#0EA5E9" --mood apple-minimal --format json
   python -m iconcraft palette --brand "#E11D48" --mood editorial-warm --format pptx-theme
   ```

#### Phase 0 验收标准
- `tests/test_tokens_v2.py` 断言：
  - 全部 8 套内置主题 + 10 个随机/典型品牌色（含明黄 `#FACC15`、桃粉 `#FF6B8B`、薄荷 `#34D399`、深海蓝 `#0F3A66`）经 `derive_theme` 推导后：**彩度保留率全部 `>= 0.78`**、文字与背景对比度全部 `>= 4.5:1`、`ink_primary != ink_secondary != ink_muted`；
  - 所有生成的 `<linearGradient>` 均显式包含 `x1`、`y1`、`x2`、`y2`；
  - `palette --format css|json|pptx-theme` 正常输出合法结果。

---

### Phase 1：原子视觉铸造层重构（零硬编码多风格图标 + 开放积木接口 `asset` / `kit`）

**核心目标**：彻底根治 `milestone-2` 图标矩阵里的所有廉价硬编码，把 IconCraft 的图标渲染打磨成**可自由嵌入任何 HTML / PPT / 海报 / 流程图的顶级原子设计积木**。

#### 必须落实的硬规格
1. **彻底重写 `iconcraft/styles/icon_renderer.py` 的 8 种图标风格（全部驱动自 `ThemeTokens`，0 处硬编码色值！）**：
   - `minimal-line`：精校准等光学线宽，使用主题 `ink_primary` 或 `brand_primary`。
   - `gradient-stroke`：流光渐变描边（显式 `gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{unit}" y2="{unit}"`），深浅底自适应高对比色标。
   - `duotone-soft`：柔彩透明填充层（取 `brand_primary` 16%~22% 透明）+ 锐利主轮廓（不强加外圆圈抢戏，保持干净通透）。
   - `gradient-badge`：超椭圆 Squircle 鲜活渐变实底 + **1px 顶部微高光渐变内描边（制造苹果 App Icon 级立体光泽）** + 柔和带色相弥散投影 + **按 `ink_on_accent` 自动切换纯白或深墨前景图标（桃粉/暖黄彻底告别泥巴色！）**。
   - `glass-pill`：深色主题用半透明微光暗玻璃 `rgba(255,255,255,0.08)` + 顶部亮白渐变细边 + 内部淡淡品牌极光光斑；浅色主题用半透明白霜玻璃 `rgba(255,255,255,0.78)` + 主题柔色微光斑 + 极细主题描边——**彻底删掉 `#20375C` 死蓝色！**
   - `tinted-squircle`：极淡主题色底（`surface_tinted`）+ 极细低透明主题边框（`14%` 透明）+ 主题主色图标，克制高级（Apple / Notion 质感）。
   - `sticker-pop`：使用 **主题适配的干净白边（浅色底配柔阴影、深色底配亮色轮廓+深色内衬，绝不用死紫 `#30244C`！）**，外廓贴纸轮廓平滑饱满，微倾斜 `-3°`。
   - `editorial-ink`：优雅墨色主轮廓 + **使用当前主题 `accent_highlight` 的克制几何偏移色点/弧光印记**（彻底删掉写死橘点 `#E37036`！）。
2. **新增开放原子积木命令 `iconcraft asset` 与批量套件命令 `iconcraft kit`**：
   - 让 Codex / DeepSeek / 千问在自由编写 HTML、PPT、海报或流程图时，像调用专业设计库一样按需拉取单个或整组风格高度统一的图标：
     ```sh
     python -m iconcraft asset lucide/sparkles --theme linear-dark --style glass-pill --size 64 --format svg-snippet
     python -m iconcraft kit --icons lucide/cpu lucide/layers lucide/rocket lucide/shield-check --theme apple-minimal --brand "#0EA5E9" --style gradient-badge --out build/my_kit --png
     ```
   - `kit` 输出目录包含：单枚 `.svg`（带确定性 ID 命名空间）、`@2x` / `@3x` 透明 `.png`、可直接复制到 HTML 的 `tokens.css` 与 `kit_manifest.json`、以及 `ATTRIBUTION.md`。

#### Phase 1 验收标准
- `tests/test_atomic_icons.py` 断言：
  - 8 套主题渲染 `glass-pill`、`editorial-ink`、`sticker-pop`、`gradient-badge` 各自产生**互不相同的主题派生色值**（显式断言不再出现全局硬编码 `#20375C` / `#E37036` / `#30244C`）；
  - 若环境安装了 `pymupdf`，用 `pymupdf` 实际渲染 `gradient-badge` 并断言中心像素非纯黑（彻底验证 `x1/y1` 兼容修复！）；
  - `xiaohongshu-pop` 与 `neo-brutal` 的 `gradient-badge` 渲染像素实测保持高彩度（非泥巴褐/橄榄暗色）。

---

### Phase 2：现代 HTML/CSS 精装排版引擎 + 离线浏览器渲染桥 + 8 套顶级 Few-Shot 黄金样板

**核心目标**：这是决定 IconCraft **视觉颜值实现质变**的最关键阶段！用现代 HTML/CSS（Flexbox / Grid / 真毛玻璃 / 多层软阴影 / 精准中英排版 / 自适应内容高度）全面取代僵硬的手拼 SVG 整页排版，并建立本地离线无头渲染桥与黄金 Few-Shot 样板库。

#### 必须落实的硬规格
1. **本地离线无头浏览器渲染桥（`iconcraft/html_engine/browser.py`）**：
   - 按顺序自动探测本地已安装的浏览器（**纯离线、零联网、不下载任何浏览器二进制**）：
     1. 环境变量 `ICONCRAFT_BROWSER`（用户显式指定路径）
     2. Windows / macOS / Linux 标准路径的 Microsoft Edge / Google Chrome / Chromium
     3. 可选本地已安装的 `playwright`（若存在）
   - 执行参数严格锁定离线安全：`--headless=new --disable-gpu --no-first-run --disable-extensions --disable-background-networking --force-device-scale-factor={scale}`，仅打开本地 `file:///` HTML 文件：
     - **高清截图**：自动测量文档根容器精确边界（或按目标画幅如 `1920×1080` / `1200×auto` / `780×auto`），输出 `@2x` / `@3x` 视网膜级超清 PNG；
     - **真矢量 PDF**：支持调用 `--print-to-pdf`（无页眉页脚 `--no-pdf-header-footer` + CSS `@page { size: ...; margin: 0; }`），输出 100% 保留文字、渐变与矢量图标的高保真 PDF！
   - 若极简纯容器环境无任何浏览器，平滑降级为 `svg-fallback` 并在 `iconcraft doctor` 中明确报告 `browser_renderer: edge | chrome | playwright | none`。
2. **现代 HTML/CSS 组件与反机械化版式引擎（`iconcraft/html_engine/`）**：
   - **`css_tokens.py`**：把任意 `ThemeTokens` 编译为优雅的现代 CSS 样式系统，内置：
     - 柔和多层物理投影（例如：`0 1px 2px rgba(...,.04), 0 8px 24px -4px rgba(...,.08), 0 20px 40px -12px rgba(...,.06)`）；
     - 真实玻璃拟态（`backdrop-filter: blur(20px) saturate(150%)` + 1px 顶部亮光内边 `inset 0 1px 0 rgba(255,255,255,0.22)`）；
     - 极淡流体极光 Mesh 背景层（多重低透明 `radial-gradient` 叠加，克制且通透）；
     - 中英分离字体栈（英文与数字优先几何无衬线 + `font-variant-numeric: tabular-nums`，中文平滑衔接 `PingFang SC / Microsoft YaHei / Noto Sans CJK SC`）。
   - **6 种现代高颜值渐变文本框（`components.py`）**——全部内容自适应撑开，告别死高度与空洞：
     1. `solid-gradient`：鲜活防泥化渐变底 + 顶部 1px 玻璃高光 + 彩色弥散阴影 + 角落柔和径向微光斑 + 自动深/浅高对比主副文本层级；
     2. `soft-tint-border`：3%–7% 极柔和氛围渐变底 + **真正的 CSS 1.5px 渐变圆角边框**（双 `background-clip: padding-box, border-box` 实现，**彻底删掉顶部难看的短条装饰！**）+ 清晰四级墨色层级；
     3. `glass-frost`：真毛玻璃质感卡片 + 顶部极细高光渐变边 + 左上角微光斑（**彻底删掉 5 条廉价斜线！**）；
     4. `left-accent-bar`：纯净 `surface` 底 + 柔和细边 + 左侧圆角渐变竖条 + 顶部眉标（Eyebrow）+ 清晰主副文案与图标徽章；
     5. `quote-callout`：杂志编辑部级金句框（优雅大号低透明引号 + 左侧渐变细线 + 正文 + 底部署名/出处栏，紧凑均衡无断层）；
     6. `aurora-banner`：16:9 演示文稿与文章头部结论横幅（Mesh 极光底 + 左侧图标徽章 + 中间主副标题 + 右侧大号 `tabular-nums` 渐变/高对比核心指标与趋势胶囊）。
   - **6 种反机械化整页版式（`layouts.py`）**——全部由 CSS Grid / Flexbox 驱动，严格遵守 60-30-10 与视觉主次原则：
     1. `bento`（真正丰富的非均匀 Bento 网格：主焦点卡采用精致氛围渐层或强聚焦高亮，次级卡用克制 `surface` 退后衬托，内容饱满自然撑开，支持指标/标签/副文本/图标灵活组合）；
     2. `hero-split`（左文右图/左核心结论卡 + 右侧 3~4 项紧凑清单，顶级商业 PPT 与 HTML 落地页最常用黄金结构！）；
     3. `process-flow`（流畅圆角步骤流：渐变步骤胶囊编号 + 平滑 SVG 曲线连接箭头，绝非火柴棍 `→` 与 `"↓"`！）；
     4. `editorial-stack`（高端杂志韵律排版：大号半透明序号 + 极细水平分割线 + 呼吸留白，极适合深度公众号与 PDF）；
     5. `split-compare`（双栏对比卡：**使用当前主题的 `compare_a_tokens` / `compare_b_tokens`**，采用“左克制中性旧方案 vs 右高亮主题新方案”的现代视觉对比，彻底告别 2015 年蓝块打红块！）；
     6. `kpi-dashboard`（高级数据指标卡：大号等宽数字 + 单位 + 趋势徽章胶囊如 `+34.2%` + 底部极简微进度条/趋势 Sparkline + 右上精致轻图标，彻底告别空旷白盒！）。
3. **内置 8 套顶级审美 Few-Shot 黄金样板（`templates/goldens/`）**：
   - 以可读、干净、可直接预览和被大模型学习的独立文件形式落盘，覆盖：
     1. `01_apple_ppt_slide.html`（Apple 极简发布会 16:9 PPT 页）
     2. `02_linear_dark_bento.html`（Linear 暗夜极光 AI 架构 Bento 页）
     3. `03_consulting_executive.html`（麦肯锡/BCG 结论先行商业汇报页）
     4. `04_editorial_magazine_card.html`（暖杂志深度分析卡片）
     5. `05_xiaohongshu_pop_poster.html`（大众爆款明快柔彩社媒信息卡）
     6. `06_glass_photo_overlay_poster.html`（实景底图真毛玻璃叠标海报）
     7. `07_wechat_article_suite.html`（公众号克制高级文章排版组件套系）
     8. `08_saas_landing_section.html`（现代高级 HTML 落地页功能区）
   - Codex / DeepSeek / 千问通过 `iconcraft templates list / show <name>` 即可读取样板作为 Few-Shot 审美锚点！

#### Phase 2 验收标准与强制审美闸门（Visual Gate A · 必须停顿等用户审图！）
- **自动化验证**：全量单测通过（含 HTML 渲染器、8 主题 × 8 图标零硬编码校验、防泥化校验、零联网审计 `Blocked network events: []`）。
- **必须落盘 `build/gate_v2_a/` 实拍高清图（2x Retina PNG）**：
  1. `01_style_matrix_v2.png`（新 8 主题 × 8 图标风格，对比验证桃粉/暖黄鲜活不发脏、玻璃/墨印/贴纸全主题适配）；
  2. `02_gradient_textboxes_v2.png`（新 6 种现代自适应渐变文本框实拍）；
  3. `03_layouts_v2.png`（Bento / Hero-Split / Split-Compare / KPI-Dashboard 四组真实高级排版实拍）；
  4. `04_brand_derivation.png`（同一套内容输入 3 个任意品牌色 `#0EA5E9` / `#10B981` / `#E11D48` 自动生成的三套截然不同却同样高级的配色成品图）；
  5. `05_goldens_gallery.png`（8 套黄金样板缩略拼图）。
- **Gate A 强制停顿**：Codex 必须在生成 `build/gate_v2_a/` 后**暂停推进 Phase 3**，展示文件路径并请维护者视觉审看确认（重点审查：高级感是否真正达标、色彩是否高级克制不发脏、字阶与留白是否舒展），微调通过后再进入 Phase 3。

---

### Phase 3：专业流程图与架构图引擎（`iconcraft diagram`）

**核心目标**：彻底补齐“流程图 / 架构图”核心短板，让 Codex / DeepSeek / 千问只用输出清晰的逻辑节点与连线 JSON，就能一键生成媲美顶级设计师手绘的架构图、泳道流程图、闭环飞轮与转化漏斗。

#### 必须落实的硬规格
1. **声明式流程图协议 `DiagramSpec`（`iconcraft/diagrams/schema.py`）**：
   ```json
   {
     "schema_version": 2,
     "title": "AI 智能体多工具协同架构",
     "subtitle": "从意图解析到离线视觉校验的端到端闭环",
     "style": "linear-dark",
     "palette": "auto",
     "diagram_type": "layered-arch | swimlane | dag-flow | flywheel | funnel | timeline | hub-spoke",
     "direction": "LR | TB",
     "clusters": [
       {"id": "c1", "label": "意图与编排层", "nodes": ["n1", "n2"]},
       {"id": "c2", "label": "视觉铸造与渲染层", "nodes": ["n3", "n4", "n5"]}
     ],
     "nodes": [
       {"id": "n1", "label": "自然语言需求", "sublabel": "PPT / 海报 / 公众号", "icon": "lucide/sparkles", "role": "start"},
       {"id": "n2", "label": "审美与路由决策", "sublabel": "60-30-10 Token", "icon": "lucide/compass", "role": "primary", "metric": "8 主题"},
       {"id": "n3", "label": "原子图标铸造", "icon": "lucide/layers", "role": "normal"},
       {"id": "n4", "label": "布局与渲染引擎", "icon": "lucide/cpu", "role": "normal"},
       {"id": "n5", "label": "盲态视觉遥测", "sublabel": "对比度/留白/泥化检测", "icon": "lucide/shield-check", "role": "decision"}
     ],
     "edges": [
       {"from": "n1", "to": "n2", "label": "语义解析", "kind": "primary"},
       {"from": "n2", "to": "n3", "kind": "normal"},
       {"from": "n2", "to": "n4", "kind": "normal"},
       {"from": "n3", "to": "n4", "kind": "normal"},
       {"from": "n4", "to": "n5", "label": "自动体检", "kind": "primary"},
       {"from": "n5", "to": "n2", "label": "未达标则自修", "kind": "feedback"}
     ]
   }
   ```
2. **纯 Python 拓扑布局与智能避障连线引擎（`solver.py` + `router.py`）**：
   - **`layered-arch` / `dag-flow`**：实现拓扑分层（Longest-Path Rank Assignment）+ 同层重心法减交叉排序（Barycenter Heuristic）+ 动态节点宽高中英测算；
   - **`swimlane`**：水平/垂直泳道分区，左侧/顶部带主题色泳道标题带，自动计算跨泳道流畅折线；
   - **`flywheel`（闭环飞轮）**：极坐标等角圆环节点 + 优雅渐变圆弧切线箭头 + 中心核心价值徽章；
   - **`funnel`（转化漏斗）**：等高渐窄梯形/圆角渐变漏斗层 + 右侧转化率/指标标注栏；
   - **`timeline`（演进路线图）**：渐变主轴线 + 上下错落里程碑卡片（绝不挤成一团）；
   - **`hub-spoke`（中心辐射架构）**：中心主视觉节点 + 周围卫星节点平滑三次贝塞尔连线。
   - **连线美学工艺（`router.py`）**：
     - 正交圆角折线（圆角半径 `r=12px`）与三次贝塞尔曲线，自动起止于节点边缘锚点（上下左右四口），避免连线直接穿过无关节点；
     - 反馈回环边（`kind: "feedback"`）自动沿外侧包络弧线绕行，使用柔和虚线 `stroke-dasharray="6 4"`；
     - 主路径边（`kind: "primary"`）使用主题渐变描边与柔和箭头标记；
     - 连线标签使用**带背景色与细边框的圆角小胶囊（Edge Pill）**，精确居中于线段中点，彻底杜绝文字压线看不清！
3. **CLI 命令**：
   ```sh
   python -m iconcraft diagram examples/diagram_arch.json --out build/arch --png --pptx
   ```

#### Phase 3 验收标准与强制视觉闸门（Visual Gate B · 必须停顿等用户审图！）
- `tests/test_diagrams.py` 验证 6 种核心拓扑无重叠边界框、所有连线起止点在节点边界外、SVG 合法且无 ID 冲突；
- **必须落盘 `build/gate_v2_b/` 4 张高难度流程图实拍 PNG**：
  1. `01_layered_ai_arch.png`（`linear-dark` 分层架构图 + 分组域 + 反馈虚线环）
  2. `02_swimlane_approval.png`（`consulting-pro` 跨部门泳道分支审批流程图 + 条件标签胶囊）
  3. `03_growth_flywheel.png`（`apple-minimal` 增长闭环飞轮图）
  4. `04_conversion_funnel.png`（`xiaohongshu-pop` 营销转化漏斗图）
- **Gate B 强制停顿**：生成后暂停，向用户展示流程图实拍效果，确认连线美观、无穿模、有顶级咨询/科技公司图表质感后再进 Phase 4。

---

### Phase 4：四大核心媒介生产级交付引擎（PPTX / PDF / 平面叠图 / 公众号）

**核心目标**：将升级后的 `ThemeTokens`、原子图标、现代版式与流程图，无缝落地为四大场景**开箱即用、可二次编辑、零兼容坑**的真实商业成品。

#### 4A. PowerPoint 原生生产级交付（`exporters/pptx_exporter.py`）
- 支持 `--slide-mode editable | hybrid | visual`（默认 `editable`）：
  - **`editable`（原生全可编辑）**：使用 12 列网格布局求解器计算精准英寸坐标（杜绝死板 4 列与 60% 空洞），通过 `python-pptx` + OOXML DrawingML 生成带真实 `<a:gradFill>`（准确角度与多停靠点）、柔和彩色 `<a:outerShdw>`、1px 细边框、四级墨色与清晰字阶的可双击编辑圆角卡片与渐变文本框，同时以 **Office 标准 `asvg:svgBlip` + 3x PNG fallback** 嵌入 IconCraft 矢量图标（PowerPoint / WPS 支持无损缩放且右键“转换为形状”！）。同时支持把 Phase 3 的流程图导出为**原生可移动形状 + 连接线**的 PPT 流程图页！
  - **`hybrid`（背景与复杂毛玻璃高定底层 + 前景全部文字原生可编辑）**：兼顾 Apple/Linear 极光毛玻璃美学上限与演讲者双击改字自由度！
  - 同步输出独立透明素材目录 `pptx_assets/`（单枚 SVG + `@2x/@3x` PNG）和 `slide-*.png` 预览图。

#### 4B. 矢量 PDF 生产级交付（`exporters/pdf_exporter.py`）
- **四级零系统 DLL 离线后端矩阵**（`--pdf-backend auto|chromium|pymupdf|fpdf2|svg-only`）：
  1. **Tier 1：`chromium`**（首选！通过本地离线无头 Edge/Chrome `--print-to-pdf`，输出 100% 保留 CSS 渐变、真毛玻璃、矢量图标与嵌入中文字形子集的出版级真矢量 PDF，放大 400% 边缘锐如刀锋）；
  2. **Tier 2：`pymupdf`（`fitz`）**（单一预编译 wheel，零 Cairo/Pango DLL；因 Phase 0 已修复所有 `<linearGradient>` 显式 `x1/y1`，矢量渲染安全可靠）；
  3. **Tier 3：`fpdf2`**（纯 Python 超轻量离线备选）；
  4. **Tier 4：`svg-only`**（无扩展时平滑降级高质量毫米级印刷 `print.svg` + `print_spec.json`）。
- 同步产出**整页 PDF（`document.pdf`，支持 A4 / 16:9 / 180mm）** + **单组件紧凑矢量切片（`pdf_snippets/*.pdf`，直接拖入 Typst / LaTeX / Word / InDesign / Illustrator 无损使用）** + **黑白印刷灰度校样（`grayscale-proof.png`）**。

#### 4C. 平面设计 —— 图片上的图标与渐变文本框智能叠图（`vision/analyzer.py` + `vision/compositor.py` + `iconcraft overlay`）
- 升级 `inspect` / `analyzer.py`：完整保留 RGBA 通道（彻底删除压白底 Bug）；支持 `--region x y w h` 或 `--auto-place`（通过局部边缘梯度杂乱度 Saliency + 亮度方差自动寻优最干净、不挡主体的安全区）；从底图提取主色并调用 `derive_theme()` 自动推导和谐/撞色配色方案！
- 真实局部毛玻璃背板合成器（`compositor.py`）：
  - 在目标区域对底图做真实高斯模糊（`blur(18)`）+ 饱和度微提 + 柔和半透明玻璃层 + 极微细噪点防色带 + 超椭圆/圆角裁切 + 1px 顶部渐变亮光内边 + 柔和弥散投影，再超采样叠加清晰矢量图标与渐变文本框；
  - 同步支持 `sticker`（潮流白边贴纸风）与 `halo`（柔光局部压暗护字，保留照片呼吸感）；
  - 一次输出 4 份交付件：`composite.png`、`overlay_only.png`（纯透明叠层供 PS/Figma 微调）、`overlay.svg`、`placement.json`。

#### 4D. 公众号文章排版生产级交付（`exporters/wechat_exporter.py`）
- **微信白名单内联 HTML + 内联 SVG（`wechat_snippet.html`）**：
  - 零 `<style>`、零 `class`、零 CSS `var()`、零外链、零 `position: fixed/absolute`、默认零 `data:image/png;base64`；
  - 全部外层使用 `<section style="...">` + 内联 `background: linear-gradient(...)` + 60-30-10 温暖/清新克制渐变文本框，所有内联 `<svg>` 具备显式 `x1/y1` 与全局唯一哈希命名空间 ID；
  - 内置 6 类公众号高频爆款模块：渐变章节标题栏、重点/避坑渐变文本框、呼吸感双列/单列图标卡片、纵向步骤流、杂志引文金句框、文末总结卡。
- **本地真机预览 + 一键复制壳（`wechat_preview.html`）**：支持 375px / 390px / 430px 宽度切换、**模拟微信深色模式开关**、以及 **「一键复制到公众号后台」按钮**（复制纯净 DOM 节点写入剪贴板 `text/html`，去 mp.weixin.qq.com 直接 `Ctrl+V` 无损粘贴！）+ 可选 PNG 兜底包 `wechat_png_fallback/`。

#### Phase 4 验收标准与强制真机闸门（Visual Gate C · 必须停顿等用户实机测试！）
- 覆盖 PPTX OOXML（`<a:gradFill>` + `asvg:svgBlip` + 可编辑回读）、PDF（`%PDF-` + 非空矢量页 + 单切片 + 灰度图）、平面叠图（深/浅/复杂照片三底图）、公众号 HTML 白名单 Linter（0 非法标签/0 base64/ID 全局唯一）全套自动化测试；
- 落盘 **`build/gate_v2_c/`** 四大媒介真机验收包（`ppt/`、`pdf/`、`graphic/`、`wechat/`），**强制停顿等待维护者用 PowerPoint/WPS、PDF 阅读器、看图软件、微信公众号草稿箱逐项真机实测并反馈微调**，通过后进入 Phase 5。

---

### Phase 5：面向 Codex / DeepSeek / 千问 的「盲态视觉遥测雷达 + `SKILL.md` v3 + 本地 MCP」

**核心目标**：把前面全部高颜值设计能力，封装成连**没有视觉能力（纯文本）的 DeepSeek / 千问 / CLI Codex** 都能闭环稳定发挥出顶级水平的协同大脑！

#### 必须落实的硬规格
1. **盲态视觉遥测雷达（`iconcraft audit <dir_or_file>`）**：
   - 自动分析生成的 HTML / SVG / PNG / PPTX / 微信 HTML，输出结构化 JSON 体检报告（含明确的 `pass | warn | fail` 与精确到参数级的 **`fix_action`**）：
     - `whitespace_ratio`（基于实际渲染 PNG 前景占比核算，目标 `0.30 ~ 0.50`，过密报 `CROWDED`，过空报 `SPARSE`）；
     - `card_content_fill_ratio`（检测单张卡片内部是否底部空洞超过 50%，报 `EMPTY_CARD_DESERT`）；
     - `high_chroma_area_ratio`（基于像素 HSV/OKLCH 彩度统计，核查 60-30-10 纪律，高饱和面积 > 22% 报 `ACCENT_OVERLOAD`）；
     - `muddy_color_alerts`（检查是否有色标彩度保留率 < 0.78）；
     - `type_scale_ratio`（检查标题/正文字号比是否 `< 1.8`）；
     - `contrast_failures`（检查全部文本与背景对比度）；
     - `svg_compat_issues`（检查 `<linearGradient>` 缺 `x1/y1`、重复 ID、危险属性）；
     - `wechat_whitelist_violations`（微信合规检查）。
   - 当存在 `fail` 项时返回非零状态并在 `fix_action` 给出一步式修复建议，**让 DeepSeek / 千问 / Codex 即使看不见图，也能自动迭代 1~2 轮收敛到商业设计水准！**
2. **彻底重写 `SKILL.md` v3（艺术总监作战手册）**：
   - 彻底淘汰停留在 v0.3 的 25 行旧文档！新版 `SKILL.md` 面向 **Codex / DeepSeek / 千问 / Claude / Gemini**，结构清晰、高度可执行，涵盖：
     1. **工作流总路由（自由创作 vs 引擎直出）**：
        - 做**自由定制 HTML 网页 / 创意海报 / 复杂多页 PPT** → 先调 `iconcraft palette` 拿完整 CSS/JSON 高级色阶 + `iconcraft kit` 拿风格统一原子图标 + 查 `iconcraft templates show` 参照黄金样板 → 自由编排 → 跑 `iconcraft audit` 体检修复；
        - 做**专业流程图 / 架构图** → 直接写 `DiagramSpec` 调 `iconcraft diagram`（自动拓扑避障 + 精装皮肤 + 可导出原生 PPTX）；
        - 做**标准卡片/渐变文本框/PPT/PDF/公众号/图片叠标** → 调 `craft` / `textbox` / `overlay` 一步直出多媒介成品 + 跑 `audit`。
     2. **6 条不可违背的高级审美铁律**（60-30-10 纪律、一页一焦点、强字阶 `>=2.2x`、四级墨色层级、明快色配深墨不压脏、单页呼吸留白 35%~45%）；
     3. **场景 × 主题速查决策表**（不同行业与受众一秒精准匹配最对味的 Theme & Palette）；
     4. **盲态模型自修闭环指南**（无看图能力时如何依据 `audit` JSON 的 `fix_action` 精准调参；有看图能力时如何结合 `preview.png` 做双闭环终审）。
3. **纯标准库本地 MCP Server（`iconcraft mcp`）**：
   - 零新增联网或框架依赖，通过标准 stdio JSON-RPC 2.0 暴露 8 个核心工具：`iconcraft_generate_palette`、`iconcraft_search_icons`、`iconcraft_render_asset`、`iconcraft_list_templates`、`iconcraft_render_diagram`、`iconcraft_craft_page`、`iconcraft_overlay_image`、`iconcraft_audit_design`。
4. **最终黄金画廊（`examples/showcase_v2/`）、全量离线 CI 与 README 焕新**：
   - 更新 `README.md` 展示 v2.0 四大场景 + 专业流程图 + 任意品牌色动态配色实拍成果；
   - 运行 `python -S -m unittest discover -v` 与 `python tools/offline_check.py`，确保 100% 绿灯且 `Blocked network events: []`。

---

## 四、直接交给 Codex 的 v2.0 总控启动提示词（Kickoff Prompt）

将本文件保存到 `IconCraft` 根目录命名为 `ITERATION_PLAN_V2_FOR_CODEX.md`，然后把下方整段提示词直接发送给 **Codex** 即可启动执行：

```markdown
请先完整阅读仓库根目录的 `ITERATION_PLAN_V2_FOR_CODEX.md`，并核对当前 `main` 与 `milestone-2` 分支代码现状。

我们将按「路线 A（Agent Design OS）」将 IconCraft 从当前状态全面升级至 v2.0.0：采用「原子精密 SVG + 现代 HTML/CSS 离线无头渲染桥 + 专业流程图引擎 + 原生可编辑 PPTX / 矢量 PDF / 平面毛玻璃叠图 / 微信白名单内联 + 面向 Codex/DeepSeek/千问的盲态视觉遥测与 SKILL.md v3」架构。

你必须严格遵守以下执行纪律（违反任一条视为未通过）：
1. **分阶段严格推进**：按 **Phase 0 → Phase 1 → Phase 2 → [Gate A 强制停顿] → Phase 3 → [Gate B 强制停顿] → Phase 4 → [Gate C 强制停顿] → Phase 5** 的顺序逐步实施，禁止跳步，禁止把整页设计压缩成 10 行敷衍代码。
2. **一票否决的质量与审美红线**：
   - 严禁“算术压黑把明快桃粉/暖黄压成泥巴色”：OKLCH 智能墨色求解必须保护彩度保留率 >= 0.78，亮渐变自动切换深墨文字/图标；
   - 严禁任何跨主题硬编码颜色（彻底清除 `#20375C`、`#E37036`、`#30244C` 以及 `split-compare` 硬编码 `atlantic/terracotta`）；
   - 所有 SVG `<linearGradient>` 必须显式写出 `x1`、`y1`、`x2`、`y2`，严禁在 PyMuPDF 等渲染器中出现全黑退化；
   - 严禁标题和正文同色同重、严禁死高度卡片留出大片空洞、严禁全页高饱和渐变泛滥违背 60-30-10 纪律；
   - 本地离线无头浏览器桥（Edge/Chrome/Playwright）严禁访问任何外部网络资源或 CDN，所有测试全程满足 `python tools/offline_check.py` 零网络事件（`Blocked network events: []`）；
   - 公众号默认输出严禁使用 `data:image/png;base64` 图片，必须采用微信白名单内联 HTML+SVG 与防 ID 冲突命名空间。
3. **强制三处人工视觉验收闸门**：
   - 完成 **Phase 2** 后，必须生成 `build/gate_v2_a/` 全部 5 组 2x 高清实拍图并**强制暂停**，等我审图确认颜值与配色高级感达标后再进 Phase 3；
   - 完成 **Phase 3** 后，必须生成 `build/gate_v2_b/` 全部 4 张专业流程图实拍图并**强制暂停**，等我确认拓扑与连线美观后再进 Phase 4；
   - 完成 **Phase 4** 后，必须生成 `build/gate_v2_c/` 四大媒介真机件（`.pptx`、`.pdf`+切片、照片叠图、微信一键复制 HTML）并**强制暂停**，等我真机实测通过后再进 Phase 5 收尾。
4. 每个 Phase 完成后，必须输出本阶段改动文件摘要、自动化测试与离线审计结果，等待我确认再推进。

现在请先检查当前 Git 分支（确保在包含 milestone-2 成果的统一开发分支上），然后开始执行 **Phase 0（完整 8 维 ThemeTokens + 防泥化任意品牌色动态配色引擎 + `iconcraft palette`）**。
```
