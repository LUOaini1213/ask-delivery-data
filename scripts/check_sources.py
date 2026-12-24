"""查调研表有没有漏出处；加 --live 就重新打开每个网址，看关键词还在不在原文里。

    python scripts/check_sources.py          只查表本身，不联网
    python scripts/check_sources.py --live   逐个打开网址核对，结果写进 results/sources.json
"""
import datetime
import html
import json
import re
import sys
import time
from urllib.parse import urlparse

import _path  # noqa: F401
from askdata.paths import RESULTS, ROOT

# 只认厂商自己的网站
OFFICIAL = {"quickbi": ("help.aliyun.com", "www.alibabacloud.com"), "finechatbi": ("help.fanruan.com", "www.finebi.com"),
            "tableau": ("help.tableau.com", "www.salesforce.com"), "powerbi": ("learn.microsoft.com",)}


def problems(table):
    """每一格都要有话、有官方网址、有日期、有能回头核对的关键词。"""
    out = []
    topics, products = [t["id"] for t in table["topics"]], [p["id"] for p in table["products"]]
    seen = {(c["product"], c["topic"]) for c in table["cells"]}
    out += [f"{p}/{t}: 缺这一格" for p in products for t in topics if (p, t) not in seen]
    rows = [(f"{c['product']}/{c['topic']}", c["product"], c["text"], c, c["found"]) for c in table["cells"]]
    rows += [(f"{p['id']}/名字", p["id"], p["now"], p, True) for p in table["products"]]
    for name, product, text, row, found in rows:
        if not text.strip():
            out.append(f"{name}: 没写内容")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row.get("checked_on", "")):
            out.append(f"{name}: 没写查看日期")
        if not row["sources"]:
            out.append(f"{name}: 没有出处")
        for s in row["sources"]:
            if urlparse(s["url"]).hostname not in OFFICIAL[product]:
                out.append(f"{name}: 不是官方网址 {s['url']}")
            if found and not s["words"]:
                out.append(f"{name}: 没有可核对的关键词 {s['url']}")
        if not found and text != "没查到":
            out.append(f"{name}: 没查到的格子只能写「没查到」")
    return out


def squeeze(text):
    """去掉所有空白、统一引号，方便比对。"""
    return re.sub(r"\s+", "", text).replace("\u2019", "'").replace("\u2018", "'").replace("\u200b", "").lower()


def page_text(url):
    import httpx
    reply = httpx.get(url, timeout=60, follow_redirects=True, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36", "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
    body = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", reply.text)
    return reply.status_code, squeeze(html.unescape(re.sub(r"(?s)<[^>]+>", "", body)))


def live(table):
    pages, rows = {}, []
    everything = [(f"{c['product']}/{c['topic']}", s) for c in table["cells"] for s in c["sources"]]
    everything += [(f"{p['id']}/名字", s) for p in table["products"] for s in p["sources"]]
    for name, s in everything:
        if s["url"] not in pages:
            pages[s["url"]] = page_text(s["url"])
            time.sleep(0.5)
        status, text = pages[s["url"]]
        missing = [w for w in s["words"] if squeeze(w) not in text]
        rows.append({"cell": name, "url": s["url"], "status": status, "words": len(s["words"]), "missing": missing})
    return {"checked_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "pages": len(pages), "keywords": sum(r["words"] for r in rows),
            "bad": [r for r in rows if r["status"] != 200 or r["missing"]], "rows": rows}


def main():
    table = json.loads((ROOT / "research" / "cells.json").read_text(encoding="utf-8"))
    bad = problems(table)
    print(f"{len(table['cells'])} 格，{len(bad)} 处有问题")
    print("\n".join(bad))
    if "--live" in sys.argv:
        got = live(table)
        (RESULTS / "sources.json").write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"打开 {got['pages']} 个网页，核对 {got['keywords']} 个关键词，对不上 {len(got['bad'])} 处")
        for r in got["bad"]:
            print(r["cell"], r["status"], r["missing"], r["url"])
        bad = bad or got["bad"]
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
