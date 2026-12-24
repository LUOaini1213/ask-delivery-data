"""把数据、词典、引擎和录好的考题拼成一个网页 web/index.html。双击就能打开，不联网也能用。"""
import base64
import json

import _path  # noqa: F401
import web_text
from askdata import config, cube, mart
from askdata.paths import RESULTS, ROOT


def safe(text):
    """放进 <script> 里的文字不能提前把标签关掉。"""
    return text.replace("</", "<\\/")


def main():
    read = lambda name: (ROOT / "web" / "src" / name).read_text(encoding="utf-8")
    packed = cube.pack(mart.open_daily())
    recorded = web_text.recorded()
    page = read("page.html")
    parts = {
        "/*STYLE*/": read("style.css"),
        "/*CUBE*/": base64.b64encode(packed).decode(),
        "/*CONFIG*/": safe(json.dumps(config.load(), ensure_ascii=False, separators=(",", ":"))),
        "/*RECORDED*/": safe(json.dumps(recorded, ensure_ascii=False, separators=(",", ":"))),
        "/*ENGINE*/": safe(read("engine.js")),
        "/*CUBE_JS*/": safe(read("cube.js")),
        "/*APP*/": safe(read("app.js")),
    }
    for mark, text in parts.items():
        assert page.count(mark) == 1, mark
        page = page.replace(mark, text)
    target = ROOT / "web" / "index.html"
    target.write_text(page, encoding="utf-8", newline="\n")
    size = {"page_bytes": target.stat().st_size, "data_bytes": len(packed)}
    (RESULTS / "web.json").write_text(json.dumps(size, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(target, size)


if __name__ == "__main__":
    main()
