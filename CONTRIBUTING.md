# 贡献插件

市场只收录**审核通过、并由市场密钥重新签名**的插件。提交前请确认你接受审核与重新签名的流程。

## 最短流程

1. Fork 本仓库，新建 `plugins/<key>/`（key：小写字母、数字、`-`、`_`，2–41 位，与目录名一致）。
2. 至少包含 `plugin.yaml`、`market.json`、`README.md`；需要构建的附上 `src/` 与 `ui/`（可直接从 `templates/plugin-starter/` 复制改名）。
3. 本地执行 `python3 scripts/build_registry.py --check` 并通过。
4. 提 PR，填好 PR 模板。CI 自动校验，维护者会审核权限、数据访问与代码。

## 目录约定

```
plugins/<key>/
  plugin.yaml      必需。运行时清单，plugin-daemon 打包时直接读取：
                   key / version / title / description / entrypoint / ui / permissions
  market.json      必需。市场元数据，字段见 schema/market.schema.json
  README.md        必需（新插件）。写清：功能、每个权限的用途、访问哪些数据、是否外联
  src/             源码。推荐提供 src/build.sh：`build.sh <out>` 在 linux/amd64 上产出 <out>/bin/plugin
  ui/              可选。前端静态文件，会打进包的 ui/，由内核同源托管在 iframe 中
```

### plugin.yaml 规则

- `key`：与目录名、`market.json` 的 `key` 一致；`version`：`x.y.z`。
- `entrypoint` 默认 `bin/plugin`；`ui` 默认 `ui`。
- `permissions`：按需最小化。目前内核 SDK 覆盖、官方插件使用的权限点：
  - `llm.chat` — 调用模型对话（经内核 modelgw，计费/配额/审计）
  - `doc.parse` — 解析 PDF / DOCX / XLSX / PPTX 等文档
  - `doc.render` — 渲染 Word / Excel / PPT 报告
  - `storage` — 对象存储读写（多租户前缀隔离）
  - `audit` — 写审计日志
  需要其他能力先在 issue 里讨论。

### market.json 规则

- 必填：`key`、`author`、`category`（`business` / `tool` / `data` / `integration` / `other`）、`license`。
- 可选：`author_url`、`tags`（≤6）、`features`（≤5）、`screenshots`（≤3，公网 https 图片地址）、`kernel_min`、`homepage`、`source`、`official`（由维护者设置）。
- 不认识的字段会被 CI 拒绝，别加。

### 运行时约定

- 插件进程由 `plugin-daemon` 启动，注入 `PLUGIN_PORT` / `PLUGIN_HOST=127.0.0.1`、`PLUGIN_KEY/TITLE/DESC/VERSION/TOKEN/UI_DIR`、`DATABASE_URL`、`KERNEL_SDK_URL`。
- 必须实现：`GET /healthz`（200）、`GET /manifest`（自描述 JSON）、`GET /ui/`（静态文件）。
- 业务接口挂在 `/api/...`（内核 `/api/v1/plugins/<key>/api/<path>` 经 daemon 转发而来）；**每个业务接口都必须校验 `X-SuperWork-Context` 头**（HS256 JWT，`PLUGIN_TOKEN` 签名，`aud` 含 `plugin:<key>`，30 分钟过期）。模板 `templates/plugin-starter/src/main.go` 有完整校验实现。
- 前端页面用绝对路径调用 `/api/v1/plugins/<key>/api/...`。

## 审核标准

1. **最小权限**：用不到的权限不要申请；`README.md` 里逐项说明用途。
2. **内网友好**：运行时不依赖公网。若必须外联，在 README 与 PR 中写明域名与用途，审核会重点看。
3. **安全**：不做与功能无关的文件、网络、进程操作；不读取其他插件的数据；不硬编码密钥；不在日志里输出用户数据。
4. **可构建**：提供 `src/build.sh` 的插件由 CI 构建（Go 1.25、linux/amd64，`CGO_ENABLED=0`）。安装包（含二进制与 UI）不超过 300MB（内核上传上限）。
5. **可维护**：许可证明确且与 Apache-2.0 兼容；版本号遵循语义化；维护者保持可达。

## 发布（维护者）

- 社区插件（源码在本仓库、有 `src/build.sh`）：合并后在 Actions 手动触发 `release`，填 `key` 与 `version`。工作流会构建、`swpack pack`（市场密钥）、`swpack verify`、建 GitHub Release、跑 `scripts/publish.py` 更新 `releases/<key>.json` 与 `registry/index.json`、并同步 funnyai.cloud 镜像（配置了部署变量与密钥时）。
- 官方插件（源码在主仓库 `DionysusLabs-AI/superwork`）：主仓库构建并以市场密钥签名后，本地执行：

  ```bash
  python3 scripts/publish.py --key <key> --pkg dist/<key>-<version>.swpkg
  gh release create <key>-v<version> dist/<key>-<version>.swpkg --title "<key> v<version>" --notes "…"
  DEPLOY_HOST=... DEPLOY_KEY=... scripts/deploy_mirror.sh dist
  ```

- 退回或下架：从 `registry/index.json` 移除条目并同步镜像即可（安装包与 Release 记录保留用于追溯）。

## 需要的仓库配置

| 类型 | 名称 | 用途 |
|---|---|---|
| Actions secret | `PLUGIN_SIGNING_KEY` | 市场签名私钥（ed25519 seed，base64），仅 `release` 工作流使用 |
| Actions variable | `PLUGIN_SIGNING_PUBKEY` | 市场公钥，`release` 工作流补一道 `swpack verify` |
| Actions secret | `DEPLOY_SSH_KEY` | 可选；同步 funnyai.cloud 镜像的 ssh 私钥 |
| Actions variable | `DEPLOY_HOST` / `DEPLOY_DIR` | 可选；镜像同步目标（如 `ubuntu@81.68.166.111`、`/var/www/superwork/plugins`） |
