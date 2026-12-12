# IconCraft | 智能体图标设计系统技术设计书

**v1.0 · 2026-12-12 · 立项与开发基线 · 实现状态为待开发**

## 01 研发决策

先交付一条能检查成败的完整路径。让同一组“收、运、处、用”概念在 PPT、公众号与印刷彩报上各有合适的图标和布局。三种成品共享语义和来源，允许尺寸、线宽和留白随媒介变化。无需图标平台账号、会员、外部 API、在线模型下载或首次运行联网。项目只使用宿主已经提供的模型能力，宿主自身的联网和费用另计。

采用通用 SKILL.md、可独立运行的本地 CLI、经审核的素材包及可选的宿主视觉复核。图标检索与预览不要求 MCP、GPU、浏览器或新的模型密钥。MCP 只在命令接口稳定后再加。所有资源更新由用户显式导入。拒绝整仓拼接，首版不引入完整前端、在线生成器、自动装包器和品牌库。

### 证据与范围

通过 Git 固定四棵目录树，通过 GitHub 按提交读取以下关键文件。局部检出有对象读取失败，正文以固定提交的文件内容为准。完成文件名统计和检索负例检查，未执行上游应用。以下“源码”指静态核对，“建议”及验收数值均指本项目拟采用的方案。

|仓库及源码快照|审读重点|根许可证|
|---|---|---|
|[hugohe3/ppt-master · f266a32917](https://github.com/hugohe3/ppt-master/tree/f266a32917550b9adbeff692883c3068f8732c4a)|素材路径、嵌入、第三方声明|MIT · [LICENSE](https://github.com/hugohe3/ppt-master/blob/f266a32917550b9adbeff692883c3068f8732c4a/LICENSE)|
|[nextlevelbuilder/ui-ux-pro-max-skill · 24355cfcc5](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/24355cfcc5296872bd9ebda9fe523f8b92230075)|检索、设计决策、在线生成边界|MIT · [LICENSE](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/24355cfcc5296872bd9ebda9fe523f8b92230075/LICENSE)|
|[iconify/iconify · b523adf811](https://github.com/iconify/iconify/tree/b523adf8118c5ff460b12903475da9c9007c2a48)|数据解析、别名、SVG 输出|MIT · [license.txt](https://github.com/iconify/iconify/blob/b523adf8118c5ff460b12903475da9c9007c2a48/license.txt)|
|[antfu-collective/icones · e8b08eb54c](https://github.com/antfu-collective/icones/tree/e8b08eb54c08e1e9b13e886144ace3a3b6962608)|搜索、排序、草图和缓存|MIT · [LICENSE](https://github.com/antfu-collective/icones/blob/e8b08eb54c08e1e9b13e886144ace3a3b6962608/LICENSE)|

## 02 PPT Master | 从图标名到页面对象

**源码。** 根目录 requirements.txt 转引 skills/ppt-master/requirements.txt。该技能下 templates/icons 存素材，references 存设计规则，scripts/svg_finalize 负责收尾，scripts/tests 有嵌入、内容保留和实例 ID 回归用例。[README.md](https://github.com/hugohe3/ppt-master/blob/f266a32917550b9adbeff692883c3068f8732c4a/skills/ppt-master/templates/icons/README.md) 先根据整套稿件的视觉要求限定至多一个主风格库，实有品牌可另用标志。线性图标适合屏显，细线在投影或印刷中需另验。

**解析链。** [embed_icons.py L214](https://github.com/hugohe3/ppt-master/blob/f266a32917550b9adbeff692883c3068f8732c4a/skills/ppt-master/scripts/svg_finalize/embed_icons.py#L214) 拆分库名和文件名，[embed_icons.py L262](https://github.com/hugohe3/ppt-master/blob/f266a32917550b9adbeff692883c3068f8732c4a/skills/ppt-master/scripts/svg_finalize/embed_icons.py#L262) 只在指定命名空间建议大小写，解析后检查路径仍位于根目录。此段没有中文业务语义排序。[embed_icons.py L360](https://github.com/hugohe3/ppt-master/blob/f266a32917550b9adbeff692883c3068f8732c4a/skills/ppt-master/scripts/svg_finalize/embed_icons.py#L360) 解析 use 占位，421 行确定颜色，455 行处理实例 ID，485 行构造分组，585 行进行文件级替换。几何要考虑 viewBox 原点和长宽，原色资产与可染色资产分开。简单替换 currentColor 不能覆盖多层填充、引用和重名 ID。

**依赖。** [requirements.txt L21](https://github.com/hugohe3/ppt-master/blob/f266a32917550b9adbeff692883c3068f8732c4a/skills/ppt-master/requirements.txt#L21) 含 python-pptx、skia-pathops、uharfbuzz 以及语音、联网和生成相关包。嵌入脚本还依赖工程内资源路径和 DrawingML 工具。建议独立实现受限 SVG 合成，不把上游完整 requirements 引入发行包。

**目录实测。** 固定提交下枚举 templates/icons 的 .svg 文件，计得 Tabler 线性 5,138、实心 1,055，Phosphor 双色 1,518，CHUNK 实心 641，Simple Icons 3,675，合计 12,027。对 5,138 个线性图标的文件名去扩展名做字面子串检索，收集、运输、处置、利用各 0 条。truck 命中 7 条，含 firetruck。factory 命中 2 条，recycle 命中 2 条，含 recycle-off。wall 命中 9 条，含 firewall-check 与 paywall。此试验只测文件名，不代表上游智能体的理解能力。

**实现决定。** 先做概念归一、边界匹配与反义排除，再交给严格路径解析器。首版从上游原库单独构建资源包。[THIRD_PARTY_NOTICES.md L12](https://github.com/hugohe3/ppt-master/blob/f266a32917550b9adbeff692883c3068f8732c4a/skills/ppt-master/templates/icons/THIRD_PARTY_NOTICES.md#L12) 记录了兼容快照，不能把所有文件都视作未经修改的原版。

## 03 UI UX Pro Max | 知道什么时候不选

**源码。** src/ui-ux-pro-max/data 与 scripts 是知识及检索入口，cli/assets 和 .claude/skills 也有脚本副本。新项目只维护一个源目录，宿主包由构建脚本生成并校验哈希。[core.py L31](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/24355cfcc5296872bd9ebda9fe523f8b92230075/src/ui-ux-pro-max/scripts/core.py#L31) 按设计领域区分检索列和输出列。[core.py L308](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/24355cfcc5296872bd9ebda9fe523f8b92230075/src/ui-ux-pro-max/scripts/core.py#L308) 配置中日文别名，408 行附近的 CJK 范围并不等于行业中文分词。

**检索。** [core.py L447](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/24355cfcc5296872bd9ebda9fe523f8b92230075/src/ui-ux-pro-max/scripts/core.py#L447) 的 BM25 默认 k1=1.5、b=0.75。使用正值 IDF，按词频与文档长度校正，551 行缓存索引。[core.py L621](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/24355cfcc5296872bd9ebda9fe523f8b92230075/src/ui-ux-pro-max/scripts/core.py#L621) 先按领域改写查询，再排名、过滤，用最低分、证据覆盖率和前两名差距判断能否推荐。颜色精确查找有独立分支。[design_system.py L270](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/24355cfcc5296872bd9ebda9fe523f8b92230075/src/ui-ux-pro-max/scripts/design_system.py#L270) 另设密度冲突、亮度及暗色判断。关键词排名与版面适配分开执行。

**依赖边界。** 核心检索用 Python 标准库 csv、re、math 等。[package.json](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/24355cfcc5296872bd9ebda9fe523f8b92230075/cli/package.json) 的安装 CLI 有 commander、prompts 等依赖。另一路 [generate.py L47](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/24355cfcc5296872bd9ebda9fe523f8b92230075/.claude/skills/design/scripts/icon/generate.py#L47) 导入 Google GenAI 并读取 GEMINI_API_KEY。后者排除，不能据此推断整个检索模块也依赖云端。

**实现决定。** 将“证据不足”作为合法结果。术语表中记录同义词、场景、必需概念、冲突概念和例外。以“处置”为例，缺少上下文时不能确定是垃圾处理、资产处置还是行政办理。低置信时给出带解释的备选或仅用文字。

## 04 Iconify | 把图标编译成自足资源

**源码。** packages 放共享逻辑，components、components-css、iconify-icon 为不同交付端，*demo 是示例。框架代码与图标集合应分别锁版本。[get-icon.ts L17](https://github.com/iconify/iconify/blob/b523adf8118c5ff460b12903475da9c9007c2a48/packages/utils/src/icon-set/get-icon.ts#L17) 对直接命中读取图标，对别名沿父链合并图形属性和集合默认值。[modern.ts L15](https://github.com/iconify/iconify/blob/b523adf8118c5ff460b12903475da9c9007c2a48/packages/utils/src/loader/modern.ts#L15) 按可能名称依次解析，允许定制，再由 [build.ts](https://github.com/iconify/iconify/blob/b523adf8118c5ff460b12903475da9c9007c2a48/packages/utils/src/svg/build.ts) 产生 SVG 属性和主体。它解决已知名称的解析问题，不能代替中文全文检索。

**依赖边界。** [package.json](https://github.com/iconify/iconify/blob/b523adf8118c5ff460b12903475da9c9007c2a48/packages/utils/package.json) 的 @iconify/utils 3.1.8 包含 @antfu/install-pkg、@iconify/types 与 import-meta-resolve。[node-loader.ts L18](https://github.com/iconify/iconify/blob/b523adf8118c5ff460b12903475da9c9007c2a48/packages/utils/src/loader/node-loader.ts#L18) 遍历工作目录，最后一处可传入 autoInstall。自动安装是可选路径。发行时不带此加载器，避免因错误配置发起包下载。

**实现决定。** 构建机读取用户明确指定的本地集合快照。对别名做循环检测、深度限制和缺失父项检查，展开默认尺寸、翻转、旋转与 viewBox，保留原始名称映射。规范 SVG 与原始数据分别算 SHA-256。运行时按已审核 ID 读文件，未命中返回 ASSET_MISSING。外部 JSON 只能通过导入流程，不允许直接注入页面。

## 05 Icônes | 候选图标为什么会排在前面

**源码。** src/hooks/search.ts 调度查询，src/utils 负责排名、分组和草图，src/store 负责持久化，test 包含搜索分组测试。[search.ts L66](https://github.com/antfu-collective/icones/blob/e8b08eb54c08e1e9b13e886144ace3a3b6962608/src/hooks/search.ts#L66) 区分常规与扩展查询，接入 AsyncFzf。[rank.ts L40](https://github.com/antfu-collective/icones/blob/e8b08eb54c08e1e9b13e886144ace3a3b6962608/src/utils/rank.ts#L40) 跳过集合前缀，按连字符分词。局部质量值为整词 1、词首 0.7、词中 0.3，后续还计算词覆盖与冗余。[rank.ts L103](https://github.com/antfu-collective/icones/blob/e8b08eb54c08e1e9b13e886144ace3a3b6962608/src/utils/rank.ts#L103) 合并原词和加权扩展词，按分数分组排序。这些局部值不等于最终概率。

**多模态。** [predict.ts L8](https://github.com/antfu-collective/icones/blob/e8b08eb54c08e1e9b13e886144ace3a3b6962608/src/utils/predict.ts#L8) 在支持时尝试 WebGPU 预测，失败回退到别名表。[sketch-search.ts L77](https://github.com/antfu-collective/icones/blob/e8b08eb54c08e1e9b13e886144ace3a3b6962608/src/utils/sketch-search.ts#L77) 通过静态资源路径取集合和预建索引，结合 IndexedDB、Worker 与 sketch-svg-match。[search-groups.ts L132](https://github.com/antfu-collective/icones/blob/e8b08eb54c08e1e9b13e886144ace3a3b6962608/src/utils/search-groups.ts#L132) 将文本与草图分数取均值并限制在 0 至 1。草图轮廓相似只说明形态接近，不能证明符号符合业务含义。静态路径可能由本地提供，也可能由网站提供，不能仅凭 fetch 判定使用付费 API。

**依赖与设计。** [package.json](https://github.com/antfu-collective/icones/blob/e8b08eb54c08e1e9b13e886144ace3a3b6962608/package.json) 包括 Vue、Dexie、fzf、gpu-icons-search 和 sketch-svg-match。许可过滤、收藏与最近使用可帮助组织候选。首版只吸收词边界、候选分组、视觉对照与别名回退。预览使用本地 PNG，不引入浏览器前端。第二阶段再独立评估草图索引的包体积、模型许可和断网加载。

## 06 授权与资源供应

四个仓库根许可证均为 MIT。保留到具体文件、版本和作者的来源链。若复制或实质改写上游代码，随发行包保留相应版权及许可文本。框架、图形、字体、数据、模型权重各自登记，未知授权默认不进入发布包。

|资源|基线证据|首版决定|
|---|---|---|
|Tabler、Phosphor|[THIRD_PARTY_NOTICES.md L58](https://github.com/hugohe3/ppt-master/blob/f266a32917550b9adbeff692883c3068f8732c4a/skills/ppt-master/templates/icons/THIRD_PARTY_NOTICES.md#L58) 记录 MIT 声明|优先评估原始版本，随包附许可，逐批比对来源|
|CHUNK|[THIRD_PARTY_NOTICES.md L36](https://github.com/hugohe3/ppt-master/blob/f266a32917550b9adbeff692883c3068f8732c4a/skills/ppt-master/templates/icons/THIRD_PARTY_NOTICES.md#L36) 记载 Noah Jacobus、CC BY 4.0 及修改|后续可选，生成作者、来源、许可链接与修改说明|
|Simple Icons|[THIRD_PARTY_NOTICES.md L47](https://github.com/hugohe3/ppt-master/blob/f266a32917550b9adbeff692883c3068f8732c4a/skills/ppt-master/templates/icons/THIRD_PARTY_NOTICES.md#L47) 明确提示单个品牌限制|默认排除，按品牌逐项核验|
|Iconify 其他集合|集合和框架不同源|缺少可核查许可、版本、原包哈希任一项则隔离|

素材台账至少含 upstream、revision、source_url、author、license_id、license_file、changes、source_hash、asset_hash、brand、review_status。导出时只收集实际用到的记录，同时生成可随作品转交的 ATTRIBUTION.md。此处为发布控制方案，尚未对所有图标逐个清权。

## 07 目标架构与接口约定

**单一数据源。** 根 SKILL.md 定义工作顺序和降级行为。src/iconcraft 放 Python 3.11+ 核心，data 放领域词表和规则，packs 放只读资源，adapters 放三端薄封装，tests/fixtures 放公开合成样例，licenses 放声明。预编译本地 SVG 渲染器建议评估 resvg，各平台固定二进制版本、签名和许可证。检索只需标准库，完整离线包还须携带可用的解释器、渲染器和已获授权的中文字体。未验证平台不能宣传免安装。

**构建与运行分开。** 本地快照 → 许可审查 → 清洗 → 展开别名 → 生成 SVG 和索引 → 校验预览 → 打包。使用 SQLite 普通表及倒排索引，避免要求系统开启 FTS5。按资源 ID、版本和样式建立唯一键。更新时先在临时目录验证清单和内容，再原子切换版本。旧版本保留至新包通过自检。

**接口草案，尚未实现。** CLI 以 UTF-8 JSON 输出数据，诊断走 stderr，路径相对项目目录。每次运行记录 schema_version、词表版本、素材版本和评分规则版本。

```shell
iconcraft doctor --offline
iconcraft search --brief brief.json --top 12 --out candidates.json
iconcraft preview candidates.json --out contact.png
iconcraft render selection.json --media ppt,wechat,print --out build
iconcraft verify build --offline
```

```json
{
  "schema_version": 1,
  "domain": "建筑废弃物资源化",
  "concepts": ["分类收集", "运输", "分选处置", "再生建材利用"],
  "media": ["ppt", "wechat", "print"],
  "style": {"family": "outline", "primary": "#184977"},
  "allow_no_icon": true,
  "reference": null
}
```

**检索方案。** NFKC 归一、行业短语最长匹配、保留否定词，先查 ID 和别名，再对中文标签及英文名分别运行 BM25。先过滤未审核、禁用品牌、语义冲突和无法渲染项。首轮候选各取 40 个，按规范 ID 去重，用加权倒数排名融合，初值为中文 0.50、英文词界 0.30、领域标签 0.20，每路贡献为权重除以 60 加名次的和，即 w/(60+r)，缺席贡献为零。精确 ID 由用户指定时跳过排序，仍执行过滤。

**组内选择。** 对每套风格计算已覆盖的必需概念数，优先整组覆盖。候选不得跨概念重复占位。对同分项按规范 ID 排序。缺失必需概念则标记 REVIEW，不用统一的风格掩盖语义错误。若两个概念都只能用同一个循环箭头表达，允许一项保留文字。装饰图标不得挤压标题或图表。分数和选择理由记录在 candidates.json 的 id、matched_terms、excluded_terms、rank_by_channel、reason、license_ref 字段内。上述权重是待校准初值。

**示例。** 建筑废弃物运输优先 truck，排除 firetruck。处置结合材料优先考虑分选设备或处理厂，不能确定工艺时保留文字。利用若强调再生砖，优先产品图形而非回收箭头。深色投影、白底手机和印刷稿分别试排。语义准确优先于装饰完整。

**视觉闭环。** 宿主接收参考截图、带稳定编号的候选拼图和真实尺寸页面。第一轮选语义，第二轮在版面上比较线重、光学居中和留白。最多两次自动调整，未通过就交付备选并标记 REVIEW。宿主仅能返回候选 ID、理由、位置、颜色和尺寸，工具校验后执行。无视觉能力时输出 UNREVIEWED 与预览图，禁止填报已审校。宿主在云端处理图片仍受自身隐私策略约束，敏感素材可只在本地预览。

**安全及失败处理。** 拒绝路径越界、符号链接逃逸、外链、脚本、事件属性、外部实体和不受控的嵌套引用。仅接受允许的 SVG 子集，保留同文件渐变及裁切引用并逐实例重写 ID。双色透明度不得被单色替换抹平。缺包、缺渲染器、许可未知、非法图形分别返回 ASSET_MISSING、RENDERER_MISSING、LICENSE_BLOCKED、INVALID_SVG。不得自动联网修复。

## 08 可交付范围与验证

|媒介|首版产物|验收方式|
|---|---|---|
|PPT|独立 SVG、透明 PNG、示例页、坐标表|检查 16:9 实际放映、选中、移动、替换。原生路径编辑另列，不能把 PNG 当作可拆图形|
|公众号|透明 PNG、独立文字、HTML 片段|检查 320、390、430 px 宽度，再做公众号编辑器粘贴与手机预览。未实际验证则注明|
|彩报|矢量 SVG、毫米尺寸表及 PDF 校样|检查实际印刷尺寸、线条、字体及矢量保留。印厂 ICC、出血及打样另验，不能把 RGB 屏幕稿称为印刷终稿|

**最小测试矩阵。** 每个宿主分别测试纯文字、参考图和不可读图三种情形，固定 CLI、素材和输入。额外在不启动云端宿主的隔离环境中断网、清空缓存、移除 API 密钥、监控网络尝试，从 search 到 verify 完整运行。除固定环境内的产物哈希，跨平台另做像素差异和几何检查。检查缺包、别名环、重复 ID、非零 viewBox、颜色继承、许可缺失、禁止回收与回收混淆。网络请求尝试、未授权资产、越界访问、伪报审校任一非零即停止发布。

**建议评测。** 准备 60 道中文题，覆盖建筑固废、能源、档案、公共建筑、气候与通用商务。40 题调参、20 题封存，包含应当弃选的题。每题由两位评审先写可接受符号及禁止符号。分别统计可答题 Top-5 命中率、误选率、应弃选题正确率。整页对比原生 Agent、只检索、完整系统三组，隐藏方案名随机换序，固定文案与尺寸。封存集命中率目标 85% 以上，禁用符号进入成品为零。样本量小需同时报告分子分母，未实测前不声称提升。

### 开发顺序

1. **M0 资源与授权。** 两种风格各选 60 枚，验证清单、别名解析、SVG 清洗及离线安装。包含“收运处用”正反例。
2. **M1 检索内核。** 实现 doctor、search、preview，交付测试集、候选拼图和排序诊断。先证明反义与歧义处理有效。
3. **M2 媒介输出。** 实现 render、verify，交付同一主题的三种页面与许可清单。验证移动端、投影和印刷缩样。
4. **M3 跨宿主验证。** 先完成 Codex、Claude Code、Gemini CLI 的 3×3 测试，再决定是否引入草图模型、MCP 和更多资源。只有在授权、包体及排序质量过关后再扩至万枚。

## 附录 | 复核目录统计

在对应提交的 PPT Master 仓库根目录运行下列只读检查。无需安装该项目依赖。

```python
import subprocess
from collections import Counter
rev = "f266a32917550b9adbeff692883c3068f8732c4a"
paths = subprocess.check_output([
    "git", "ls-tree", "-r", "--name-only", rev,
    "skills/ppt-master/templates/icons"
], text=True).splitlines()
rows = [p.split("/") for p in paths if p.endswith(".svg")]
print(len(rows), Counter(p[4] for p in rows))
names = {p[-1][:-4] for p in rows if p[4] == "tabler-outline"}
for q in ("收集", "运输", "处置", "利用", "truck", "factory", "recycle", "wall"):
    print(q, sorted(n for n in names if q in n))
```

