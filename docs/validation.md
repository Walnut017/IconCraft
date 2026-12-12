# v0.1.0 · 可复核的验证记录

[被测提交 00b745f8](https://github.com/Walnut017/IconCraft/commit/00b745f8b246df502b8b9b05144f5e0900e1f28b) · [GitHub Actions 完整日志](https://github.com/Walnut017/IconCraft/actions/runs/48979798659/job/150649725664)

|检查|结果|适用范围|
|---|---|---|
|资源解析|128 枚 SVG，64 组概念|锁文件 revision 为 3e878b48d5b755beedf3a7c6cfadf2b59ba749edbab1d6dca58b3d63e512c499|
|纯标准库|18 项通过，2 项媒体测试按预期跳过|Linux、Python 3.12、禁用 site-packages|
|扩展依赖|20 项通过，测试进程未捕获联网尝试|含两套预览边界、128 枚非空渲染、4 张独立图片、5 个文本对象、4 个内嵌 PNG|
|禁网容器|基础与扩展导出均通过回读|Python 3.12 slim，network none，源码只读，禁用 pip 缓存和索引，依赖来自预先准备的本地 wheel|
|默认示例|完整导出 15 个被校验文件，另附 manifest.json|不等同于正式出版或微信发布验收|

## 复现

在仓库根目录执行 README 的快速示例。容器的全部命令见 [offline.yml](../.github/workflows/offline.yml)。无网络时请先确保对应基础镜像、字体及平台匹配的 wheel 已预置。

## 没有验证的内容

没有在 Codex、Claude Code、Gemini CLI 三个客户端分别做端到端安装和视觉审查，没有进行微信编辑器发布测试、印刷打样或跨版本 PowerPoint 放映检查。没有以图库自检推算真实设计任务准确率。CLI 校验输出固定为 UNREVIEWED，实际视觉复核应在宿主另行记录。
