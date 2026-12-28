# 维护者手册

作者与部署管理员不需要读这份文档。这里只有市场侧的发布、签名与仓库配置。

## 发布链路

1. 作者提 PR：在 `plugins/<key>/` 提交 `plugin.yaml`、`market.json`、`README.md`，需要构建的附 `src/`（`src/build.sh <out>` 产出 `<out>/bin/plugin`）与 `ui/`。
2. CI `validate`：`python3 scripts/build_registry.py --check`（元数据字段、key 一致性、版本与发布记录、索引是否最新）。
3. 维护者审核后发布：
   - **社区插件**：合并后在 Actions 手动触发 `release` 工作流（填 `key` 与 `version`）→ 构建 → `swpack pack` 用市场签名私钥签名 → `swpack verify` → GitHub Release → `scripts/publish.py` 更新 `releases/<key>.json` 与 `registry/index.json` → 同步镜像。
   - **官方插件**（源码在主仓库）：维护者从主仓库构建并用市场签名私钥签名 `.swpkg`，执行
     `python3 scripts/publish.py --key <key> --pkg <file.swpkg>`，
     `gh release create <key>-v<version> <file.swpkg>`，
     再把 `registry/index.json` 与 `dist/*.swpkg` 同步到镜像。
4. 镜像同步：`DEPLOY_HOST=ubuntu@<服务器> DEPLOY_KEY=<私钥> scripts/deploy_mirror.sh dist`，把 `registry/index.json` 与 `dist/*.swpkg` 写入 funnyai.cloud 的 `/var/www/superwork/plugins/`。
5. 退回或下架：从 `registry/index.json` 移除条目并同步镜像即可（安装包与 Release 记录保留用于追溯）。

## 市场签名密钥管理

- 市场使用独立的一对 ed25519「安装包签名密钥 · 市场」，与每台部署实例由 `distro/scripts/gen_plugin_signing_key.sh` 自建的「安装包签名密钥 · 实例」不是同一把。
  - 注意：主仓库部署端 `.env` 里的 `PLUGIN_SIGNING_KEY` 是实例私钥；本仓库 Actions secret 里的 `PLUGIN_SIGNING_KEY` 是市场私钥。同名，不同密钥，持有者也不同。
- 市场签名私钥只保存在 GitHub Actions secret `PLUGIN_SIGNING_KEY`（以及维护者离线备份），不进仓库、不进镜像、不进日志。
- 市场签名公钥记录在 `market.config.json` 与 `registry/index.json` 的 `signing.pubkey`，当前为：

  ```
  VpQPj5n/vdNQHx/xJRA1EAVeCX2Kb+Y99bHyI3HAb3c=
  ```

  主仓库 `distro/scripts/install.sh` 内置了同一串公钥，默认追加进部署端的 `PLUGIN_SIGNING_PUBKEY`（`PLUGIN_TRUST_MARKET=0` 可关闭）。**轮换市场签名密钥时，两边要同步更新**：本仓库 `market.config.json` + GitHub variable，主仓库 `install.sh` 里的 `MARKET_SIGNING_PUBKEY`。
- 部署端只需信任市场签名公钥即可安装市场插件；移除公钥（或设 `PLUGIN_TRUST_MARKET=0`）即回到只信任本实例自签包。

## 需要的仓库配置

| 类型 | 名称 | 用途 |
|---|---|---|
| Actions secret | `PLUGIN_SIGNING_KEY` | 市场签名私钥（ed25519 seed，base64），仅 `release` 工作流使用 |
| Actions variable | `PLUGIN_SIGNING_PUBKEY` | 市场签名公钥，`release` 工作流补一道 `swpack verify` |
| Actions secret | `DEPLOY_SSH_KEY` | 可选；同步 funnyai.cloud 镜像的 ssh 私钥 |
| Actions variable | `DEPLOY_HOST` / `DEPLOY_DIR` | 可选；镜像同步目标（如 `ubuntu@81.68.166.111`、`/var/www/superwork/plugins`） |
