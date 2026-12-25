#!/usr/bin/env bash
# 把 registry/index.json 与 dist/*.swpkg 同步到 funnyai.cloud 的静态镜像目录（只读 nginx）。
# 需要的环境变量：
#   DEPLOY_HOST   例如 ubuntu@81.68.166.111
#   DEPLOY_KEY    能登录的 ssh 私钥路径
# 可选：DEPLOY_PORT（默认 22）、DEPLOY_DIR（默认 /var/www/superwork/plugins）
# 用法：DEPLOY_HOST=... DEPLOY_KEY=... scripts/deploy_mirror.sh [dist 目录]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOST="${DEPLOY_HOST:?set DEPLOY_HOST, e.g. ubuntu@funnyai.cloud}"
KEY="${DEPLOY_KEY:?set DEPLOY_KEY (ssh private key path)}"
PORT="${DEPLOY_PORT:-22}"
REMOTE_DIR="${DEPLOY_DIR:-/var/www/superwork/plugins}"
DIST="${1:-$ROOT/dist}"

SSH=(ssh -i "$KEY" -p "$PORT" -o BatchMode=yes "$HOST")
SCP=(scp -i "$KEY" -P "$PORT" -o BatchMode=yes -q)
TMP="/tmp/swmarket-mirror.$$"

"${SSH[@]}" "rm -rf '$TMP' && mkdir -p '$TMP/pkgs'"
"${SCP[@]}" "$ROOT/registry/index.json" "$HOST:$TMP/index.json"
if compgen -G "$DIST/*.swpkg" >/dev/null; then
  "${SCP[@]}" "$DIST"/*.swpkg "$HOST:$TMP/pkgs/"
  echo "uploaded $(ls "$DIST"/*.swpkg | wc -l | tr -d ' ') package(s)"
fi
"${SSH[@]}" "set -e
  sudo mkdir -p '$REMOTE_DIR/pkgs'
  sudo install -m 644 '$TMP/index.json' '$REMOTE_DIR/index.json'
  for f in '$TMP'/pkgs/*.swpkg; do [ -e \"\$f\" ] && sudo install -m 644 \"\$f\" '$REMOTE_DIR/pkgs/' || true; done
  sudo chmod 755 '$REMOTE_DIR' '$REMOTE_DIR/pkgs'
  rm -rf '$TMP'
  ls -l '$REMOTE_DIR' '$REMOTE_DIR/pkgs'
"
echo "mirror synced: https://funnyai.cloud/plugins/index.json"
