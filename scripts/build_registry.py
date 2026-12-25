#!/usr/bin/env python3
"""从 plugins/*/ 与 releases/*.json 生成（或校验）registry/index.json。

只依赖 Python 标准库。
  python3 scripts/build_registry.py            # 重新生成 registry/index.json
  python3 scripts/build_registry.py --check    # 校验元数据，并检查 registry/index.json 是否最新
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,40}$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+([-+][0-9A-Za-z.-]+)?$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
CATEGORIES = {"business", "tool", "data", "integration", "other"}
MARKET_FIELDS = {
    "key", "author", "author_url", "category", "tags", "license", "official",
    "kernel_min", "homepage", "source", "features", "screenshots",
}


def strip_scalar(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v


def parse_plugin_yaml(text: str) -> dict:
    """解析 plugin.yaml 用到的 YAML 子集：标量键值 + 字符串列表键。"""
    out: dict = {}
    cur_list = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t" and line.lstrip().startswith("- "):
            if cur_list is None:
                raise ValueError("第 %d 行：列表项没有所属的键" % lineno)
            out[cur_list].append(strip_scalar(line.lstrip()[2:]))
            continue
        cur_list = None
        if ":" not in line:
            raise ValueError("第 %d 行：无法解析 %r" % (lineno, raw))
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v == "":
            out[k] = []
            cur_list = k
        else:
            out[k] = strip_scalar(v)
    return out


def norm_text(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").splitlines()).strip()


def validate_market(key: str, market: dict) -> list[str]:
    errs = []
    unknown = set(market) - MARKET_FIELDS
    if unknown:
        errs.append("未知字段: %s" % ", ".join(sorted(unknown)))
    for field in ("key", "author", "category", "license"):
        if not isinstance(market.get(field), str) or not market.get(field):
            errs.append("缺少必填字段或类型错误: %s" % field)
    if market.get("key") != key:
        errs.append("market.json 的 key (%r) 与目录名 (%r) 不一致" % (market.get("key"), key))
    if market.get("category") not in CATEGORIES:
        errs.append("category 必须是 %s 之一" % "/".join(sorted(CATEGORIES)))
    if "official" in market and not isinstance(market["official"], bool):
        errs.append("official 必须是布尔值")
    if "kernel_min" in market and not SEMVER_RE.match(str(market["kernel_min"])):
        errs.append("kernel_min 必须是 x.y.z")
    for field in ("author_url", "homepage", "source"):
        if field in market and not str(market[field]).startswith(("http://", "https://")):
            errs.append("%s 必须是 http(s) 链接" % field)
    for field, limit in (("tags", 6), ("features", 5), ("screenshots", 3)):
        if field in market:
            val = market[field]
            if not isinstance(val, list) or not all(isinstance(x, str) and x for x in val):
                errs.append("%s 必须是字符串数组" % field)
            elif len(val) > limit:
                errs.append("%s 最多 %d 项" % (field, limit))
    for url in market.get("screenshots", []) or []:
        if not str(url).startswith(("http://", "https://")):
            errs.append("screenshots 必须是 http(s) 绝对地址")
    return errs


def load_releases(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text("utf-8"))
    rels = data.get("releases", [])
    return rels if isinstance(rels, list) else []


def build_index(root: Path) -> tuple[dict, list[str], list[str]]:
    cfg = json.loads((root / "market.config.json").read_text("utf-8"))
    repo = cfg["repo"]
    mirror_base = cfg["mirror_base"].rstrip("/")
    errors: list[str] = []
    notes: list[str] = []
    plugins: list[dict] = []
    pubkey = cfg["signing"]["pubkey"]
    if not pubkey:
        errors.append("market.config.json 缺少 signing.pubkey")

    plugins_dir = root / "plugins"
    for d in sorted(p for p in plugins_dir.iterdir() if p.is_dir()):
        key = d.name
        where = "plugins/%s" % key
        if not KEY_RE.match(key):
            errors.append("%s: 目录名不是合法 key（小写字母、数字、-、_）" % where)
            continue
        yaml_path, market_path = d / "plugin.yaml", d / "market.json"
        if not yaml_path.exists():
            errors.append("%s: 缺少 plugin.yaml" % where)
            continue
        if not market_path.exists():
            errors.append("%s: 缺少 market.json" % where)
            continue
        try:
            manifest = parse_plugin_yaml(yaml_path.read_text("utf-8-sig"))
        except ValueError as e:
            errors.append("%s/plugin.yaml: %s" % (where, e))
            continue
        try:
            market = json.loads(market_path.read_text("utf-8"))
        except json.JSONDecodeError as e:
            errors.append("%s/market.json: JSON 解析失败: %s" % (where, e))
            continue
        if not isinstance(market, dict):
            errors.append("%s/market.json: 顶层必须是对象" % where)
            continue
        errs = validate_market(key, market)
        errors += ["%s: %s" % (where, e) for e in errs]

        if manifest.get("key") != key:
            errors.append("%s/plugin.yaml: key (%r) 与目录名不一致" % (where, manifest.get("key")))
        version = str(manifest.get("version", ""))
        if not VERSION_RE.match(version):
            errors.append("%s/plugin.yaml: version 缺失或非法 (%r)" % (where, version))
        for field in ("title", "description"):
            if not manifest.get(field):
                errors.append("%s/plugin.yaml: 缺少 %s" % (where, field))
        permissions = manifest.get("permissions") or []
        if not isinstance(permissions, list) or not all(isinstance(x, str) for x in permissions):
            errors.append("%s/plugin.yaml: permissions 必须是字符串列表" % where)
            permissions = []

        if errs:
            continue

        rels = load_releases(root / "releases" / ("%s.json" % key))
        bad_rel = False
        for r in rels:
            if not VERSION_RE.match(str(r.get("version", ""))):
                errors.append("releases/%s.json: 版本号非法 %r" % (key, r.get("version")))
                bad_rel = True
            if not SHA256_RE.match(str(r.get("sha256", ""))):
                errors.append("releases/%s.json: sha256 非法（版本 %s）" % (key, r.get("version")))
                bad_rel = True
            if not isinstance(r.get("size"), int) or r.get("size", 0) <= 0:
                errors.append("releases/%s.json: size 非法（版本 %s）" % (key, r.get("version")))
                bad_rel = True
            if r.get("file") != "%s-%s.swpkg" % (key, r.get("version")):
                errors.append("releases/%s.json: file 应为 %s-%s.swpkg" % (key, key, r.get("version")))
                bad_rel = True
        if bad_rel:
            continue

        rel = next((r for r in rels if r.get("version") == version), None)
        if rel is None:
            notes.append("%s: 元数据合法，但 v%s 尚未发布（无 releases/%s.json 记录），暂不进入索引" % (key, version, key))
            continue

        tag = rel.get("release_tag") or "%s-v%s" % (key, version)
        plugins.append({
            "key": key,
            "title": manifest["title"],
            "description": manifest["description"],
            "version": version,
            "author": market["author"],
            "author_url": market.get("author_url", ""),
            "official": bool(market.get("official", False)),
            "category": market["category"],
            "tags": market.get("tags", []),
            "license": market["license"],
            "kernel_min": market.get("kernel_min", ""),
            "features": market.get("features", []),
            "screenshots": market.get("screenshots", []),
            "homepage": market.get("homepage", ""),
            "source": market.get("source", ""),
            "permissions": permissions,
            "package": {
                "filename": rel["file"],
                "size": rel["size"],
                "sha256": rel["sha256"],
                "released_at": rel.get("published_at", ""),
                "url": "https://github.com/%s/releases/download/%s/%s" % (repo, tag, rel["file"]),
                "mirror_url": "%s/%s" % (mirror_base, rel["file"]),
            },
        })

    plugins.sort(key=lambda p: p["key"])
    updated_at = max((p["package"]["released_at"] for p in plugins), default="")
    index = {
        "schema": 1,
        "updated_at": updated_at,
        "repo": "https://github.com/%s" % repo,
        "homepage": cfg["homepage"],
        "signing": {"algorithm": cfg["signing"]["algorithm"], "pubkey": pubkey},
        "plugins": plugins,
    }
    return index, errors, notes


def render(index: dict) -> str:
    return json.dumps(index, ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--check", action="store_true", help="只校验，不写文件；registry/index.json 过期则失败")
    args = ap.parse_args()

    root = Path(args.root)
    index, errors, notes = build_index(root)
    for n in notes:
        print("note: " + n, file=sys.stderr)
    if errors:
        for e in errors:
            print("error: " + e, file=sys.stderr)
        print("校验失败：%d 个问题" % len(errors), file=sys.stderr)
        return 1

    out = root / "registry" / "index.json"
    text = render(index)
    if args.check:
        current = out.read_text("utf-8") if out.exists() else ""
        if current != text:
            print("registry/index.json 不是最新，请运行: python3 scripts/build_registry.py", file=sys.stderr)
            return 1
        print("ok: %d 个插件，registry/index.json 已是最新" % len(index["plugins"]))
        return 0

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    print("wrote %s (%d plugins)" % (out.relative_to(root), len(index["plugins"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
