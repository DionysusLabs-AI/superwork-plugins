# 插件模板（plugin-starter）

最小可运行的 SuperWork 插件：单文件 Go（只用标准库）+ 一个静态页面。复制整个目录到 `plugins/<你的key>/` 后改名即可开始。

**你不需要任何安装包签名密钥或运行时令牌**：提交 PR 即可，维护者会用市场签名密钥打包签名。`PLUGIN_TOKEN`、`DATABASE_URL`、`KERNEL_SDK_URL` 都由 `plugin-daemon` 启动时自动注入。若插件要连外部系统、需要客户填自己的凭证（插件配置项），见 `CONTRIBUTING.md` 的「插件配置项（业务凭证）」。

```
plugin-starter/
  plugin.yaml      运行时清单（key / version / title / description / entrypoint / ui / permissions）
  market.json      市场元数据（作者、分类、标签、协议、功能点、截图）
  src/main.go      插件后端：/healthz、/manifest、/ui/、示例 /api/ping
  src/build.sh     构建脚本：产出 <out>/bin/plugin（linux/amd64 静态二进制）
  ui/index.html    前端页面，由内核同源托管
```

## 本地跑通（不依赖内核）

```bash
cd src && go run . &        # 默认监听 127.0.0.1:8100，/healthz 与 /manifest 可直接 curl
curl -s localhost:8100/healthz
curl -s localhost:8100/manifest
```

## 提交到市场前

1. 把目录改名为你的插件 key（小写字母、数字、`-`、`_`），同步修改 `plugin.yaml` 与 `market.json` 的 `key`。
2. 写 `README.md`：功能、每个权限的用途、访问哪些数据、是否外联。
3. 本地校验：`python3 scripts/build_registry.py --check`（在仓库根执行）。
4. 提 PR，见仓库根目录 `CONTRIBUTING.md`。
