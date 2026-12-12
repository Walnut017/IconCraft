# 素材供应与版本复现

v0.1.0 的两个集合共用 [concepts.txt](../data/concepts.txt)。每行前两列是集合内部文件名，第三列是主标签，余下内容是空格分隔的别名。搜索时两个集合名称互为别名。文件名不能含扩展名。禁止将用户上传的 SVG 当作可信目录。

|集合|固定包|包内路径|许可|
|---|---|---|---|
|outline|[@tabler/icons 3.46.0](https://www.npmjs.com/package/@tabler/icons/v/3.46.0)|icons/outline/名称.svg|[MIT · Paweł Kuna](../data/outline.LICENSE)|
|duotone|[@phosphor-icons/core 2.1.1](https://www.npmjs.com/package/@phosphor-icons/core/v/2.1.1)|assets/duotone/名称-duotone.svg|[MIT · Phosphor Icons](../data/duotone.LICENSE)|

JSON 中保留上游 SVG 文本，统一 LF。着色与组合发生在导出阶段。示例图中的颜色、位置和排版是另外设置的。交付素材时附上对应许可声明。未收录品牌标志或需要账号的在线素材。

## 在干净分支重建

用户运行仓库无需做这一步。维护者在有网络的准备机上从原始 npm 发布页取得 [icons-3.46.0.tgz](https://registry.npmjs.org/@tabler/icons/-/icons-3.46.0.tgz) 和 [core-2.1.1.tgz](https://registry.npmjs.org/@phosphor-icons/core/-/core-2.1.1.tgz)，将两份文件放到仓库上级目录。构建脚本只读本地 tar 成员，不安装 npm 依赖或执行 npm 生命周期脚本。

```sh
python tools/build_pack.py ../icons-3.46.0.tgz ../core-2.1.1.tgz
python -m iconcraft doctor
python tools/offline_check.py
git diff -- data
```

重建前核对两个包的 SHA-512 SRI 与 [构建脚本](../tools/build_pack.py) 中的常量。若校验失败，先排查来源和版本，不要改常量绕过验证。计划升级时，在单独的 PR 记录来源、旧新摘要、许可变化、文件缺失和图形差异。不要只提交刷新后的 lock.json。打包在工作目录中写文件，请勿在用户维护中的副本原地试验。

## 数据一致性

- 两套图标的业务标签必须成对出现。名称唯一，不能跨样式复用相同资源 ID。
- 修改词条时同时检查查询、复核和否定样例。修改图形时同时检查透明边缘和缩小后的区别。
- lock.json 固定五个文件的 SHA-256。doctor 对锁文件本身求摘要作为 revision，decision.json 与 manifest.json 都带有该值。
- 校验只能判断是否偏离同一版本的可信快照。旧版本的产物请使用对应历史提交复查。
