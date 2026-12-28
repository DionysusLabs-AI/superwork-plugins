# 贡献插件

**作者只需要提交源码和元数据，不需要任何安装包签名密钥或运行时令牌，也不需要自己打包签名。** 市场合入后由维护者用市场签名密钥重新打包、签名并发布；提 PR 时不用管 `.swpkg` 怎么签。

术语见 [README 的名词约定](README.md#名词约定)：`key` 在目录名里是「插件标识」，不是密钥；签名密钥由维护者持有；运行时令牌由平台自动注入。

## 最短流程

1. Fork 本仓库，新建 `plugins/<key>/`（插件标识 key：小写字母、数字、`-`、`_`，2–41 位，与目录名一致）。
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

- 插件进程由 `plugin-daemon` 启动，自动注入 `PLUGIN_PORT` / `PLUGIN_HOST=127.0.0.1`、`PLUGIN_KEY/TITLE/DESC/VERSION`、`PLUGIN_UI_DIR`、运行时令牌 `PLUGIN_TOKEN`、`DATABASE_URL`、`KERNEL_SDK_URL`。作者直接读取，不需要自己配置，也不要把它们写进代码或日志。
- 必须实现：`GET /healthz`（200）、`GET /manifest`（自描述 JSON）、`GET /ui/`（静态文件）。
- 业务接口挂在 `/api/...`（内核 `/api/v1/plugins/<key>/api/<path>` 经 daemon 转发而来）；**每个业务接口都必须校验 `X-SuperWork-Context` 头**（HS256 JWT，运行时令牌 `PLUGIN_TOKEN` 签名，`aud` 含 `plugin:<key>`，30 分钟过期）。模板 `templates/plugin-starter/src/main.go` 有完整校验实现。
- 前端页面用绝对路径调用 `/api/v1/plugins/<key>/api/...`。

### 插件配置项（业务凭证）

平台目前没有统一的配置项托管机制。如果插件要连外部系统（ERP、飞书、CRM、外部模型等），客户需要填自己的凭证：

- **不得硬编码**凭证，也不要把凭证写进日志或返回给前端。
- 在 `README.md` 与 PR 中写明：要访问的外部域名、需要的配置字段（如 ERP 地址、appKey、appSecret）、凭证存放方式。
- 模型调用优先走内核 SDK `llm.chat`，模型 Key 由平台凭证中心管理，插件不需要自备。

## 审核标准

1. **最小权限**：用不到的权限不要申请；`README.md` 里逐项说明用途。
2. **内网友好**：运行时不依赖公网。若必须外联，在 README 与 PR 中写明域名与用途，审核会重点看。
3. **安全**：不做与功能无关的文件、网络、进程操作；不读取其他插件的数据；不硬编码凭证；不在日志里输出用户数据或凭证。
4. **可构建**：提供 `src/build.sh` 的插件由 CI 构建（Go 1.25、linux/amd64，`CGO_ENABLED=0`）。安装包（含二进制与 UI）不超过 300MB（内核上传上限）。
5. **可维护**：许可证明确且与 Apache-2.0 兼容；版本号遵循语义化；维护者保持可达。

## 发布（维护者）

见 [MAINTAINING.md](MAINTAINING.md)。
