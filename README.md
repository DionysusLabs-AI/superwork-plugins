# superwork-plugins — SuperWork 插件市场

SuperWork（超级工坊）的插件市场注册表：审核过的插件元数据、已签名安装包（`.swpkg`）的发布记录，以及市场索引 `registry/index.json`。

- 市场页：<https://funnyai.cloud/plugins/>
- 主项目：<https://github.com/DionysusLabs-AI/superwork>（Apache-2.0）

## 先看这里：你是哪种人？

| 你是谁 | 看哪份 | 要处理密钥吗 |
|---|---|---|
| 插件作者（贡献业务插件） | [CONTRIBUTING.md](CONTRIBUTING.md) | **不用**。只提交源码和元数据，维护者负责打包和签名 |
| 部署管理员 / 普通用户（安装插件） | 本文件「[安装市场插件](#安装市场插件部署管理员--普通用户)」 | **不用**。下载 `.swpkg` → 控制台上传即可 |
| 市场维护者（发布 / 签名 / 镜像） | [MAINTAINING.md](MAINTAINING.md) | 是，见维护者手册 |

## 名词约定

文档里 `key` 有两种完全不同的含义，统一按下面的词区分，不再写裸的「密钥」：

| 词 | 指什么 | 谁持有 |
|---|---|---|
| 插件标识 `key` | `plugins/<key>/` 的目录名，插件的唯一 ID（如 `bidding`） | 公开，不是密钥 |
| 安装包签名密钥 · 市场 | ed25519 密钥对，给社区插件 `.swpkg` 盖章。私钥只在维护者与 GitHub Actions，公钥固定在 `market.config.json` | 维护者 |
| 安装包签名密钥 · 实例 | ed25519 密钥对，每台部署实例自建，给内置包和本实例自签包盖章 | 部署端 `install.sh` 自动生成 |
| 运行时令牌 | `PLUGIN_TOKEN`（部署端 `.env` 里是 `SUPERWORK_PLUGIN_TOKEN`）：内核 ↔ plugin-daemon ↔ 插件进程之间的共享令牌，同时用于签插件上下文 JWT | 平台自动注入，作者和用户都不碰 |
| 插件配置项（业务凭证） | 插件连接外部系统时需要的客户自己的账号凭证（如 ERP appSecret、飞书 App Secret、外部模型 API Key）。**平台暂无统一托管机制**，由插件自行提供配置入口并保存 | 客户管理员 |

- 安装包签名密钥只回答「这个包是谁打的、有没有被改过」，和插件业务凭证无关。
- 模型 API Key 由平台凭证中心管理：插件通过 SDK 调 `llm.chat`，作者不需要自备模型 Key。

## 设计原则

- **策展，不开放自动上架。** 所有插件经人工审核，并由市场签名密钥（ed25519）重新签名后才发布；`plugin-daemon` 只认受信公钥，未签名或非受信公钥签发的包一律拒绝。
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
market.config.json          市场信任根：市场签名公钥、仓库、镜像地址
scripts/                    校验 / 发布登记 / 镜像同步脚本
schema/market.schema.json   market.json 的 JSON Schema
templates/plugin-starter/   最小插件模板（Go 标准库，无内部依赖）
tools/swpack/               打包与验签工具（与主仓库 cmd/swpack 同源）
```

发布流程、市场签名密钥管理与仓库配置见 [MAINTAINING.md](MAINTAINING.md)。

## 安装市场插件（部署管理员 / 普通用户）

**前提：部署端已默认信任市场签名公钥，不需要手工配置任何密钥。**

`install.sh` 首次部署时自动生成「安装包签名密钥 · 实例」，并把「安装包签名密钥 · 市场」的公钥追加进 `PLUGIN_SIGNING_PUBKEY`（逗号分隔）。市场公钥同时记录在 `market.config.json` 与 `registry/index.json` 的 `signing.pubkey`。

- 旧版部署或手工改过 `.env` 的，重跑 `bash distro/scripts/install.sh` 即可补齐；也可手动在 `distro/compose/.env` 追加后 `docker compose up -d plugin-daemon`：

  ```
  PLUGIN_SIGNING_PUBKEY=<实例公钥>,VpQPj5n/vdNQHx/xJRA1EAVeCX2Kb+Y99bHyI3HAb3c=
  ```

- 不想信任市场：在 `.env` 设 `PLUGIN_TRUST_MARKET=0`，daemon 只接受本实例自签的安装包。

安装步骤：

1. 在市场页或 GitHub Release 下载 `<key>-<version>.swpkg`（国内建议用镜像 `https://funnyai.cloud/plugins/pkgs/`）。
2. 管理员登录控制台 → 插件管理 → 安装插件 → 上传 `.swpkg`。`plugin-daemon` 验签通过后自动解包、启动、注册；同 key 更高版本即升级，失败自动回滚到旧版本。
3. 需要时核对安装包完整性：`sha256sum <key>-<version>.swpkg`，与 `registry/index.json` 的 `package.sha256` 比对。

## 本地命令

```bash
python3 scripts/build_registry.py           # 重新生成 registry/index.json
python3 scripts/build_registry.py --check   # 校验元数据 + 检查索引是否最新（CI 同款）
python3 scripts/publish.py --key <key> --pkg dist/<key>-<version>.swpkg   # 登记一个已签名安装包
```

## 已知限制（P0）

- `kernel_min` 仅作展示，`plugin-daemon` 当前不强制校验；安装前请自行确认目标部署的内核版本。
- 第三方插件目前与 `plugin-daemon` 同容器、同用户运行，环境变量里含 `DATABASE_URL` 与运行时令牌 `PLUGIN_TOKEN`。市场因此只做审核制；开放自助上传前必须先完成插件运行时隔离（独立 DB 角色与令牌、独立沙箱、禁外网）。
- 平台暂无「插件配置项（业务凭证）」统一托管：需要外部凭证的插件只能自带配置入口并把凭证存在自己的表里，审核会重点看是否硬编码、是否明文、是否写日志。
- funnyai.cloud 上的 `index.json` 与安装包是镜像副本：合并 PR 后需运行 `scripts/deploy_mirror.sh` 同步（配置了 `DEPLOY_SSH_KEY` / `DEPLOY_HOST` / `DEPLOY_DIR` 的 `release` 工作流会自动完成）。

## 许可证

本仓库的元数据、脚本与文档以 Apache-2.0 发布；每个插件的许可见其 `market.json` 的 `license` 字段。
