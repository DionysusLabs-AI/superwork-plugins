## 改了什么

<!-- 新增插件 / 更新元数据 / 修复问题，一句话说清 -->

## 自查（新增或更新插件时）

- [ ] 目录名、`plugin.yaml` 的 `key`、`market.json` 的 `key` 三者一致
- [ ] 已写 `README.md`：功能、每个 `permissions` 的用途、访问哪些数据、是否外联
- [ ] 申请了最小权限，没有多余项
- [ ] 本地跑过 `python3 scripts/build_registry.py --check` 并通过
- [ ] 源码可用 `src/build.sh <out>` 构建出 `bin/plugin`（或已说明为何不能）
- [ ] 许可证明确，且与 Apache-2.0 兼容
- [ ] 没有硬编码凭证；若插件需要客户的外部凭证（插件配置项），已在 README 列明字段、外部域名与存放方式
