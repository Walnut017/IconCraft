# IconCraft

**把中文业务概念变成一组能对照、能复核、能交付的图标。**  
Offline SVG selection, visual comparison and export for local AI agents.

[![Offline regression](https://github.com/Walnut017/IconCraft/actions/workflows/offline.yml/badge.svg)](https://github.com/Walnut017/IconCraft/actions/workflows/offline.yml) · [智能体入口](SKILL.md) · [技术设计](IconCraft-design-v1.md) · [排错手册](docs/design-notes.md) · [示例任务](examples/brief.json)

## Milestone 2 · 视觉评审版

```sh
python -m iconcraft themes
python -m iconcraft textbox --title "峰谷观察" --body "对照同一天的发电与用电曲线。" --icon lucide/chart-line --variant soft-tint-border --out build/note
python -m iconcraft combine lucide/target lucide/layers lucide/search --topology hub-spoke --out build/hub
python -m iconcraft craft examples/studio.json --out build/flow
```

输出目录须为新目录，内含 design.svg 和来源声明。安装 requirements-render.txt 后可加 --png。用已确认的图库 ID 指定图标。填充轮廓没有可调描边，等线宽校正适用于带描边的 SVG。

[示例](examples/studio.json) 可切换 scene 为 wechat 预览纵向流程。header 支持 number、icon、rules、folio。ambient_glow、dot_grid 和 card_elevation 为布尔开关。显式指定 textbox_style 会优先逐项输出文本框。字符超出可用行数时会报错，请精简文案。独立输出与组合画布共用组件。

安装渲染依赖和中文字体后执行 `python tools/gate_m2.py` 重建 build/gate_m2 四张审阅图。对照样本固定在 examples/baseline。矩阵测试校验样本文案、SVG 引用与配色，实际字体替换和视觉疏密仍需人工审阅。


![建筑废弃物资源化流程的两种视觉方案](examples/comparison.svg)

同样是“建筑废弃物资源化”，运输用货车，分选处置用处理厂，再生利用落到砖墙。上排适合白底技术图解，下排适合需要更重轮廓的版面。最终选哪一排，取决于图标在成稿中的实际大小与层次。图示使用 [Tabler](data/outline.LICENSE) 与 [Phosphor](data/duotone.LICENSE) 的图形，配色已调整。

## Milestone 1 · 中文隐喻检索

离线核心共 498 枚 SVG。原有 128 枚仍使用 outline / duotone，另有 lucide 205 枚、tabler-outline 45 枚、tabler-filled 60 枚、phosphor 60 枚。各包独立注册。后文旧版数字仅指兼容子集。

```sh
python -m iconcraft search "如何打造增长飞轮"
python -m iconcraft preview "AI智能体" --family lucide --out ai.svg
python -m iconcraft render examples/semantic.json --out build/story
python -m iconcraft import-svg local.svg --name local-mark
```

[示例简报](examples/semantic.json) · [隐喻表](data/metaphors.json) · [回归集](tests/queries.txt) · [维护说明](docs/packs.md)

## v0.3 · 图标艺术设计工作台

![两套风格六种概念](examples/art.png)

从左到右为源网荷储、虚拟电厂、车网互动、电动重卡调度、建筑垃圾资源化、数字档案治理。上排 [Tabler](data/outline.LICENSE)，下排 [Phosphor](data/duotone.LICENSE)，颜色与组合已调整。图示表达概念，不能直接当作工程接线图。

```sh
python -m iconcraft art 虚拟电厂 --shape rounded --out build/vpp
python -m iconcraft art 运输 --primary "#193C61" --accent "#B14726" --weight 1.5 --out build/truck
python -m iconcraft inspect screenshot.png --crop 10 20 120 120
python tools/cases.py build/cases
```

[艺术设计规则、图像分析与多评审操作](docs/art.md)。inspect 需要本地 Pillow。art 与 cases 可加 --png，需安装渲染扩展。多模型通过相同文件独立评审，不调用在线 API。

## v0.2 · 同一内容，两套方案

```sh
python -m iconcraft compare examples/brief.json --medium mobile --out build/pair
python -m iconcraft score build/pair
```

两条命令之间需要评审者查看 A.svg、B.svg，填写 review.json 中的 reviewer、两条 observations 和各项 1–5 分。未填返回 3。可选 --png 需要渲染扩展。详见[视觉评测与复现](docs/review.md)。新增 80 个中文行业短语，仍为 64 组图形。旧版验证报告仅对应 0.1。

## 先跑一个例子

v0.2.0。下载完整仓库，在根目录用 Python 3.11+ 执行。核心不需要 pip、Node、联网、会员、API Key 或模型。建议 Python 3.12。Windows 也可用 `py -3.12` 替换 `python`。

```sh
python -m iconcraft doctor
python -m iconcraft search "清运"
python -m iconcraft plan examples/brief.json
python -m iconcraft render examples/brief.json --out build/first
python -m iconcraft verify build/first
```

打开 `build/first/preview.svg` 查看排版。每次用新目录，避免覆盖人工修改的成品。基础输出包括单枚 SVG、带编号的预览、180 mm 宽印刷用 SVG 样稿、选图记录、SHA-256 清单与来源声明。**校验成功只说明文件通过检查，不代表视觉已审。**

|命令|用途|
|---|---|
|doctor|校验资源包并报告可选模块是否存在|
|search "词" --family duotone|展示匹配依据、排序和复核原因|
|preview "运输与收集" --out options.svg|生成带编号候选图。含多个概念时返回 3，文件仍可查看|
|plan BRIEF|检查整组概念，定位重复、歧义、缺图|
|render BRIEF --out NEW|先在临时目录构建并核验，成功后移入新目录|
|verify NEW|对照本版本的目录、哈希、来源和选图记录|

退出码 **0** 表示命令成功，**2** 表示输入、资源或依赖问题，**3** 表示需要设计判断。例：`禁止回收` 不应返回肯定含义的循环箭头。遇到 `虚拟电厂`，系统保留复核状态。不要拿一个闪电替代整个调度关系。

## 自定义一组图标

复制 [brief.json](examples/brief.json)。`schema_version` 固定为 1。填写 1 至 12 个概念，每项最多 16 字符，标题最多 32 字符。用 `domain` 说明“处置”等歧义词的行业语境。整组使用 `outline` 或 `duotone`，颜色为六位十六进制。标签用自然短语。保留原稿中无法用单个图标表达的文字。

若候选有依据但无法自动选定，先查看预览，再在 brief 中加入例如 `"choices": {"运输与收集": "outline/truck"}`。仅在货运是该节点主要含义时这样做。只接受该行候选 ID，空结果不能强制填图。对照 [64 组双风格词表](data/concepts.txt) 添加新词。

## 接入 Codex、Claude Code 和 Gemini CLI

让智能体在有本地执行权限的工作区读取本仓库的 **SKILL.md**，无需额外 MCP。也可将完整目录按宿主约定接入，不能只复制一个 Markdown 文件。可直接使用下面的任务描述。

> 读取 IconCraft 的 SKILL.md，分析我给出的参考页面。按“分类收集、运输、分选处置、再生建材利用”分别试排线性和双色两种方案。在实际版面里比较轮廓、留白和缩小后的辨识度，说明选择，保留图标文件和来源。没有视觉权限时请交付两套预览供我判断。

参考图由具备视觉能力的宿主查看。CLI 本身不上传图片、不调用生成模型，也不提供图像识别。宿主模型的网络和付费规则独立。三种客户端使用同一文件协议，尚未逐一完成真机联调。

## 可选输出 · PNG、PPTX、微信 HTML

在独立 Python 3.12 环境安装 [固定版本依赖](requirements-render.txt)。可在同系统、架构和 Python 版本的联网机器上提前准备 wheel，拷到离线机器后安装。仓库不捆绑解释器、第三方 wheel 和字体。

```sh
# 在有网络的准备机上执行一次
python -m pip download --only-binary=:all: -r requirements-render.txt -d wheels
# 以下步骤可离线执行
python -m pip install --no-index --find-links wheels -r requirements-render.txt
python -m iconcraft render examples/brief.json --rich --out build/full
python -m iconcraft verify build/full
```

- PPTX 每页最多四项，标题与标签为可编辑文本，图标为可移动、可替换的独立 PNG。另附原始尺寸的着色 SVG。
- 微信 HTML 使用两列布局和内嵌 PNG。发布前需在实际编辑器上传或替换被过滤的图片，检查真机预览。
- print.svg 使用 RGB 和可编辑文字。导出前检查中文字体和实际尺寸。尚未覆盖印厂色彩管理和 PDF 打样。
- PNG 依赖系统中文字体。缺字时检查微软雅黑、苹方或 Noto Sans CJK SC。示例只演示素材交付，不自动改写现有演示文稿。

## 如何维护

[贡献与复现规范](CONTRIBUTING.md) · [v0.1.0 验证记录](docs/validation.md)

```sh
python -S -m unittest discover -v
python tools/offline_check.py
```

第一条跳过第三方模块。第二条在当前 Python 测试进程记录并阻断常见网络事件，安装渲染依赖后也测试两套图标的像素边界和 PPT 对象。另外，[GitHub Actions](https://github.com/Walnut017/IconCraft/actions/runs/48979798659) 在准备好镜像与 wheel 后，使用 `--network none` 和只读源码目录，在空缓存容器内分别测试基础导出、离线安装和完整导出。CI 的准备阶段需要网络，产品运行不需要。

- [目录与错误定位](docs/design-notes.md) · [素材与重建](docs/assets.md) · [测试](tests) · [自动检查](.github/workflows/offline.yml)
- 技术设计书同时包含后续目标。当前不提供整套视觉模型、任意 SVG 导入、远程图标服务或万枚资源集合。
- 本仓库公开可读。第三方图标沿用各自的 MIT 许可，见 [Tabler](data/outline.LICENSE) 和 [Phosphor](data/duotone.LICENSE)。这些许可不自动覆盖仓库原创代码。
