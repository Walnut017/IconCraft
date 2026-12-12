# 从同类项目到实现决策

四个首轮项目的提交、源码定位、依赖和授权边界见[设计书](../IconCraft-design-v1.md)。下表为补充阅读，核对的是 GitHub README，标识为本次读取的文档 blob 前缀。没有复制外部运行代码，也不把项目介绍视作性能评测。

|项目|阅读线索|IconCraft 的取舍|
|---|---|---|
|[iconify-cli](https://github.com/oliver-mee/iconify-cli) · 5f277892|集合覆盖率、迁移与审计|先用同一份词表对齐两套素材。构建与启动时校验键集合，每次输出带资源版本|
|[icon-search-mcp](https://github.com/willlaiwk/icon-search-mcp) · 66f56124|按许可策略选择结果|默认仅允许两份固定 MIT 快照，未知许可禁止进入目录|
|[brain-mcp-icon-visual](https://github.com/n0isy/brain-mcp-icon-visual) · 93645e4a|把视觉结果提供给 Agent|输出可由宿主读取的独立预览，避免强制启动 MCP|
|[research-figure-icon-pipeline](https://github.com/LiuNingtao/research-figure-icon-pipeline) · 4ce8b89d|批量输出与 manifest|导出图标、组合预览和机器可读清单，素材与产物分别校验|

## 实现边界

v0.1 保持 Python 标准库可以完整跑通 SVG。64 条数据每次按需计算词频比维护第二份数据库容易排错。对文件名、中文词条、英文别名归一化，按精确证据、中文短语覆盖与 BM25 评分。常用反义词和历史误选优先拦截。分数只用于排序，不能解释成概率。英文词界能减少 truck 与 firetruck 的混淆。短语规则并不等于通用中文分词。

计划中的 SQLite、分路融合、任意 Iconify 别名导入、草图模型、印刷 PDF、原生 PPT 矢量路径及跨宿主自动化都未随 v0.1 交付。扩大素材前先建立独立封存题库。现有标签自检仅验证数据映射，不能代替盲评。

## 故障定位

|症状|先查哪里|缩小范围|
|---|---|---|
|语义误选|decision.json 的 reason、evidence 和候选分数|用 search 重放原词和 domain。词条问题改 data/concepts.txt，排序问题改 iconcraft/search.py|
|无图或重复|plan 的 REVIEW、duplicate|缩小概念或保留文字，不要把两个节点都改成循环箭头|
|某个素材损坏|doctor 与 data/lock.json|用同一版本原包重建并对比差异，切勿直接取消哈希检查|
|图标被裁切|单图、preview.svg、preview.png|先看单图 viewBox，再查 media.frame 缩放。单图正常且预览异常多为组合问题|
|导出失败|标准错误、可用字体、可选依赖|在新目录重试基础导出，分开验证渲染器和 PPT 适配器|
|交付后文件不一致|verify 与 manifest.json|检查文件列表、版本和散列。不要在导出目录内添加说明或改图，另存修改稿|

校验清单只能发现意外修改。清单和内容一起被替换时，需另行核对可信 Git 提交。禁止把个人资料、内部项目截图、客户标识或 API 密钥放入公开回归样本。
