#!/usr/bin/env bash
# 构建插件可执行文件：产出 <out>/bin/plugin（linux/amd64 静态二进制，供 swpack 打包进 .swpkg）。
# 约定：release 工作流执行 `build.sh <out>`，随后复制 plugin.yaml 与 ui/。
set -euo pipefail
OUT="${1:?usage: build.sh <out-dir>}"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT/bin"
cd "$HERE"
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -ldflags="-s -w" -o "$OUT/bin/plugin" .
echo "built $OUT/bin/plugin"
