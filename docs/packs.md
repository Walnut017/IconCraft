# 离线素材注册 · M1

准备机将原始 npm 包 @tabler/icons 3.46.0、@phosphor-icons/core 2.1.1、lucide-static 0.469.0 分别存放为 icons.tgz、core.tgz、lucide.tgz。仓库已含构建结果，使用者无需下载。旧版双位置参数构建说明由本页替代。

```sh
python tools/build_pack.py --lucide ../vendor_packs/lucide.tgz --tabler ../vendor_packs/icons.tgz --phosphor ../vendor_packs/core.tgz
python -m iconcraft doctor
python -m unittest tests.test_semantic
```

各包 JSON 包含原始 notice。Lucide 为 ISC，部分继承 Feather MIT，保留完整声明。构建仅去掉 SVG 注释及首尾空白。可选 --only name1 name2 生成独立 extra 包。Remix 输入需另传 --remix 路径、--remix-version、--remix-sha512（纯 base64）、--remix-category 和 --only；仅接受 MIT、ISC、Apache-2.0，不承诺所有 Remix 版本可用。先在干净副本重建，审查 git diff 后提交。请勿仅刷新锁文件掩盖异常变更。

Catalog.icons 保留历史集合，assets 为全量，metadata 记录 viewBox、风格、许可和版本。用户 import-svg 只写 ~/.iconcraft/custom，不上传、不自动进入核心检索或再分发。多个候选可以跨包，导出需显式使用同一包，许可声明随文件导出。艺术复合配方继续使用原有两套素材。

216 条映射按短语归类；受控词典、双向匹配和二元切分不等价于通用语言理解。50 题固定回归集由开发者设计，与词库有重合，不可据此宣称真实用户覆盖率。
