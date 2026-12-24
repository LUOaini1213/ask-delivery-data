"""从数据发布方的官方仓库下载 7 个 CSV 文件。

只下载这 7 个文件，而且永远取同一个提交。每个文件先和 GitHub 上该提交的
git 哈希核对，再把大小和 SHA-256 写进 data/raw_manifest.json。
文件放在 data/raw，不进仓。
"""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "raw_manifest.json"

REPOSITORY = "olist/work-at-olist-data"
COMMIT = "d9e49802f3e92d09ee94ab9ccc5e457f207a8959"
# 文件名 -> 固定提交里的 git blob 哈希
FILES = {
    "olist_orders_dataset.csv": "8133513ba3bcf576837c47aedd7fd81c5bb110fc",
    "olist_order_items_dataset.csv": "469094c4785f82d594796efe376fd18fdd1596b4",
    "olist_customers_dataset.csv": "247b44f6c4836b354fb90b89f0fb8927a670fa38",
    "olist_sellers_dataset.csv": "173500dec733fff76e2d4ca9eaee8995c481ea34",
    "olist_products_dataset.csv": "e5bd67eb7de63126b6b92aded29221303b124ed0",
    "olist_order_reviews_dataset.csv": "2c32975b59dfa8335963fd4e94e3bebd60bd16f6",
    "product_category_name_translation.csv": "316c88942fc31f7a22a6233a125e5dafea2af5d7",
}


def git_blob_hash(path):
    """按 git 的算法算哈希：'blob <大小>\\0' 后面接文件内容。"""
    digest = hashlib.sha1(f"blob {path.stat().st_size}\0".encode())
    with open(path, "rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def download(url, target):
    part = target.with_suffix(".part")
    with urllib.request.urlopen(url, timeout=120) as response, open(part, "wb") as out:
        while chunk := response.read(1 << 20):
            out.write(chunk)
    part.replace(target)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, blob in FILES.items():
        target = RAW / name
        if not target.exists() or git_blob_hash(target) != blob:
            url = f"https://raw.githubusercontent.com/{REPOSITORY}/{COMMIT}/datasets/{name}"
            print("downloading", name, flush=True)
            download(url, target)
        if git_blob_hash(target) != blob:
            sys.exit(f"{name}: content does not match the pinned commit")
        rows.append({
            "file": name,
            "bytes": target.stat().st_size,
            "sha256": sha256(target),
            "git_blob": blob,
            "url": f"https://github.com/{REPOSITORY}/blob/{COMMIT}/datasets/{name}",
        })
        print("ok", name, target.stat().st_size)
    manifest = {
        "repository": f"https://github.com/{REPOSITORY}",
        "commit": COMMIT,
        "licence_in_repository": "MIT (LICENSE file, Copyright (c) 2019 @olist)",
        "licence_on_kaggle": "CC BY-NC-SA 4.0 (https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)",
        "how_we_treat_it": "non-commercial use only; raw rows are never committed",
        "checked_on": "2026-12-24",
        "total_bytes": sum(r["bytes"] for r in rows),
        "files": rows,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("total bytes", manifest["total_bytes"])


if __name__ == "__main__":
    main()
