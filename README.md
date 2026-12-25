# superwork-plugins — SuperWork 插件市场

SuperWork（超级工坊）的插件市场注册表：审核过的插件元数据、已签名安装包（`.swpkg`）的发布记录，以及市场索引 `registry/index.json`。

- 市场页：<https://funnyai.cloud/plugins/>
- 主项目：<https://github.com/DionysusLabs-AI/superwork>（Apache-2.0）

## 设计原则

- **策展，不开放自动上架。** 所有插件经人工审核，并由市场密钥（ed25519）重新签名后才发布；`plugin-daemon` 只认受信公钥，未签名或非受信密钥签发的包一律拒绝。
- **没有在线上传与直连安装。** 市场页只用于展示和下载。企业管理员把 `.swpkg` 下载到本地，在控制台「插件管理 → 安装插件」上传安装，适配内网与离线部署。
- **索引与产物分离。** `registry/index.json` 在 git 里，可审计；安装包作为 GitHub Release 资产发布，funnyai.cloud 提供国内镜像。

## 目录结构

```
plugins/<key>/plugin.yaml   运行时清单（key / version / title / description / entrypoint / ui / permissions）
plugins/<key>/market.json   市场元数据（作者、分类、标签、许可证、功能点、截图、最低内核版本）
plugins/<key>/README.md     功能、权限用途、数据访问说明（新插件必需）
plugins/<key>/src/          源码（社区插件由 CI 构建；需提供 src/build.sh）
plugins/<key>/ui/           前端静态文件（可选，打进包的 ui/）
releases/<key>.json         已发布产物（版本、文件名、大小、sha256、发布时间）
registry/index.json         市场索引（由脚本生成，勿手改；市场页读取）
market.config.json          市场信任根：签名公钥、仓库、镜像地址
scripts/                    校验 / 发布登记 / 镜像同步脚本
schema/market.schema.json   market.json 的 JSON Schema
templates/plugin-starter/   最小插件模板（Go 标准库，无内部依赖）
tools/swpack/               打包与验签工具（与主仓库 cmd/swpack 同源）
```

## 发布链路

1. 作者提 PR：在 `plugins/<key>/` 提交 `plugin.yaml`、`market.json`、`README.md`，需要构建的附 `src/`（`src/build.sh <out>` 产出 `<out>/bin/plugin`）与 `ui/`。
2. CI `validate`：`python3 scripts/build_registry.py --check`（元数据字段、key 一致性、版本与发布记录、索引是否最新）。
3. 维护者审核后发布：
   - **社区插件**：合并后在 Actions 手动触发 `release` 工作流（填 `key` 与 `version`）→ 构建 → `swpack pack` 市场密钥签名 → `swpack verify` → GitHub Release → `scripts/publish.py` 更新 `releases/<key>.json` 与 `registry/index.json` → 同步镜像。
   - **官方插件**（源码在主仓库）：维护者从主仓库构建并签名 `.swpkg`，执行
     `python3 scripts/publish.py --key <key> --pkg <file.swpkg>`，
     `gh release create <key>-v<version> <file.swpkg>`，
     再把 `registry/index.json` 与 `dist/*.swpkg` 同步到镜像。
4. 镜像同步：`DEPLOY_HOST=ubuntu@<服务器> DEPLOY_KEY=<私钥> scripts/deploy_mirror.sh dist`，把 `registry/index.json` 与 `dist/*.swpkg` 写入 funnyai.cloud 的 `/var/www/superwork/plugins/`。

## 安装市场插件（企业部署端）

1. 在市场页或 GitHub Release 下载 `<key>-<version>.swpkg`（国内建议用镜像 `https://funnyai.cloud/plugins/pkgs/`）。
2. 让部署端的 `plugin-daemon` 信任市场密钥：在 `distro/compose/.env` 里，把市场公钥追加到 `PLUGIN_SIGNING_PUBKEY`（逗号分隔多公钥，原有内置包用的密钥保持不变）：

   ```
   PLUGIN_SIGNING_PUBKEY=<原有公钥>,VpQPj5n/vdNQHx/xJRA1EAVeCX2Kb+Y99bHyI3HAb3c=
   ```

   然后 `docker compose up -d plugin-daemon` 让 daemon 重新加载公钥。市场公钥同时记录在 `market.config.json` 与 `registry/index.json` 的 `signing.pubkey`。
3. 管理员登录控制台 → 插件管理 → 安装插件 → 上传 `.swpkg`。`plugin-daemon` 验签通过后自动解包、启动、注册；同 key 更高版本即升级，失败自动回滚到旧版本。
4. 需要时核对安装包完整性：`sha256sum <key>-<version>.swpkg`，与 `registry/index.json` 的 `package.sha256` 比对。

## 本地命令

```bash
python3 scripts/build_registry.py           # 重新生成 registry/index.json
python3 scripts/build_registry.py --check   # 校验元数据 + 检查索引是否最新（CI 同款）
python3 scripts/publish.py --key <key> --pkg dist/<key>-<version>.swpkg   # 登记一个已签名安装包
```

## 密钥管理

- 市场签名密钥独立于各部署实例用 `distro/scripts/gen_plugin_signing_key.sh` 自建的签名密钥：部署端只需在 `PLUGIN_SIGNING_PUBKEY` 追加市场公钥即可安装市场插件，移除后即回到只信任自带插件。
- 私钥只保存在 GitHub Actions secret `PLUGIN_SIGNING_KEY`（以及维护者离线备份），不进仓库、不进镜像、不进日志。

## 已知限制（P0）

- `kernel_min` 仅作展示，`plugin-daemon` 当前不强制校验；安装前请自行确认目标部署的内核版本。
- 第三方插件目前与 `plugin-daemon` 同容器、同用户运行，环境变量里含 `DATABASE_URL` 与 `PLUGIN_TOKEN`。市场因此只做审核制；开放自助上传前必须先完成插件运行时隔离（独立 DB 角色与令牌、独立沙箱、禁外网）。
- funnyai.cloud 上的 `index.json` 与安装包是镜像副本：合并 PR 后需运行 `scripts/deploy_mirror.sh` 同步（配置了 `DEPLOY_SSH_KEY` / `DEPLOY_HOST` / `DEPLOY_DIR` 的 `release` 工作流会自动完成）。

## 许可证

本仓库的元数据、脚本与文档以 Apache-2.0 发布；每个插件的许可见其 `market.json` 的 `license` 字段。
