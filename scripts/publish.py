#!/usr/bin/env python3
"""登记一个已签名的 .swpkg 为插件发布版本，并重建 registry/index.json。

用法：
  python3 scripts/publish.py --key bidding --pkg dist/bidding-1.0.0.swpkg

做三件事（不接触签名私钥，签名由 swpack 完成）：
  1. 校验安装包信封（signature.txt + payload.tar.gz），并确认包内 plugin.yaml 与 plugins/<key>/plugin.yaml 一致；
  2. 计算 sha256 / 大小，写入 releases/<key>.json；
  3. 重建 registry/index.json。
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_registry as reg  # noqa: E402

MAX_PKG_BYTES = 300 << 20  # 与内核上传上限一致


def read_envelope(pkg: Path) -> tuple[dict, str, str]:
    """返回 (包内 plugin.yaml 解析结果, 包内 plugin.yaml 原文, signature.txt 内容)。"""
    if pkg.stat().st_size > MAX_PKG_BYTES:
        raise SystemExit("安装包超过 300MB 上限: %s" % pkg)
    try:
        with tarfile.open(pkg, "r:gz") as tf:
            names = tf.getnames()
            if "signature.txt" not in names or "payload.tar.gz" not in names:
                raise SystemExit("不是有效的 .swpkg：缺少 signature.txt 或 payload.tar.gz")
            sig = tf.extractfile("signature.txt").read().decode("utf-8", "replace").strip()
            payload = tf.extractfile("payload.tar.gz").read()
    except tarfile.TarError as e:
        raise SystemExit("安装包不是有效的 tar.gz: %s" % e)
    if not re.match(r"^ed25519:[A-Za-z0-9+/=]{80,120}$", sig):
        raise SystemExit("signature.txt 格式非法（应为 ed25519:<base64>）")
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as pf:
        member = None
        for name in ("plugin.yaml", "./plugin.yaml"):
            try:
                member = pf.extractfile(name)
            except KeyError:
                member = None
            if member is not None:
                break
        if member is None:
            raise SystemExit("安装包内缺少 plugin.yaml")
        text = member.read().decode("utf-8-sig")
    return reg.parse_plugin_yaml(text), text, sig


def version_key(v: str) -> tuple:
    nums = re.findall(r"\d+", v)
    return tuple(int(x) for x in nums[:3]) + (v,)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--key", required=True)
    ap.add_argument("--pkg", required=True, help="已签名的 .swpkg 路径")
    ap.add_argument("--released-at", default="", help="覆盖发布时间（ISO8601 UTC，默认当前时间）")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    key = args.key.strip()
    pkg = Path(args.pkg)

    manifest_path = root / "plugins" / key / "plugin.yaml"
    if not manifest_path.exists():
        raise SystemExit("未知插件 %r：缺少 %s" % (key, manifest_path))
    reviewed = manifest_path.read_text("utf-8-sig")
    reviewed_manifest = reg.parse_plugin_yaml(reviewed)
    version = str(reviewed_manifest.get("version", ""))
    if not reg.VERSION_RE.match(version):
        raise SystemExit("plugins/%s/plugin.yaml 的 version 非法: %r" % (key, version))

    pkg = pkg.resolve()
    if pkg.name != "%s-%s.swpkg" % (key, version):
        raise SystemExit("安装包文件名应为 %s-%s.swpkg（当前 %s）" % (key, version, pkg.name))

    pkg_manifest, pkg_text, _sig = read_envelope(pkg)
    if pkg_manifest.get("key") != key or pkg_manifest.get("version") != version:
        raise SystemExit("包内 plugin.yaml (%s@%s) 与 plugins/%s/plugin.yaml (%s@%s) 不一致" % (
            pkg_manifest.get("key"), pkg_manifest.get("version"), key, key, version))
    if reg.norm_text(pkg_text) != reg.norm_text(reviewed):
        raise SystemExit("包内 plugin.yaml 与仓库中审核过的 plugins/%s/plugin.yaml 文本不一致，请重新打包" % key)

    data = pkg.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    size = len(data)
    published_at = args.released_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", published_at):
        raise SystemExit("--released-at 需为 2026-12-25T02:00:00Z 形式")

    rel_path = root / "releases" / ("%s.json" % key)
    rel_path.parent.mkdir(parents=True, exist_ok=True)
    existing = reg.load_releases(rel_path)
    entry = {
        "version": version,
        "file": pkg.name,
        "size": size,
        "sha256": sha256,
        "published_at": published_at,
        "release_tag": "%s-v%s" % (key, version),
    }
    kept = [r for r in existing if r.get("version") != version]
    releases = sorted(kept + [entry], key=lambda r: version_key(str(r.get("version", "0.0.0"))), reverse=True)
    rel_path.write_text(json.dumps({"key": key, "releases": releases}, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8", newline="\n")
    print("recorded releases/%s.json: v%s (%d bytes, sha256 %s)" % (key, version, size, sha256))

    index, errors, notes = reg.build_index(root)
    for n in notes:
        print("note: " + n, file=sys.stderr)
    if errors:
        for e in errors:
            print("error: " + e, file=sys.stderr)
        return 1
    out = root / "registry" / "index.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(reg.render(index), encoding="utf-8", newline="\n")
    print("wrote registry/index.json (%d plugins)" % len(index["plugins"]))
    print("package url: %s" % next(p["package"]["url"] for p in index["plugins"] if p["key"] == key))
    return 0


if __name__ == "__main__":
    sys.exit(main())
