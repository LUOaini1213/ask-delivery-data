"""让一种做法把一套题答一遍，每答一道立刻存盘，断了能接着跑。

    python scripts/run_eval.py dev words
    python scripts/run_eval.py test ours 480     最多跑 480 秒就停，下次接着跑
    python scripts/run_eval.py again ours        把第一次考试的 60 道题重新答一遍，另存一份，不动第一次的记录
"""
import json
import re
import sys
import time

import _path  # noqa: F401
from askdata import approaches, llm, mart
from askdata.paths import EVAL

RECORD_ID = re.compile(r"[0-9a-f]{32}")  # 原始数据里订单、买家、卖家的编号
KEEP = ("kind", "missing", "options", "topic", "why", "asked_by", "intent", "partial", "sql", "columns", "rows", "facts",
        "sentence", "notes", "ms", "raw", "single_records", "row_count")


def hide_records(out):
    """直接写 SQL 有时会把整行订单倒出来。原始数据不进仓：记下这件事，只留第一行，文字全部隐去。"""
    rows = out.get("rows") or []
    if any(isinstance(v, str) and RECORD_ID.fullmatch(v) for row in rows for v in row):
        first = ["（已隐去）" if isinstance(v, str) else v for v in rows[0]]
        return {**out, "rows": [first], "single_records": True, "row_count": len(rows)}
    return out


def main(name, approach, seconds="100000"):
    questions = [json.loads(line) for line in (EVAL / f"{'test' if name == 'again' else name}_questions.jsonl").read_text(encoding="utf-8").splitlines()]
    folder = EVAL / "runs" / name
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{approach}.jsonl"
    done = set()
    if target.exists():
        done = {json.loads(line)["id"] for line in target.read_text(encoding="utf-8").splitlines()}
    con = approaches.open_warehouse() if approach.startswith("sql") else mart.open_daily()
    run = {"words": approaches.words, "sql": approaches.sql, "sql_ask": approaches.sql_ask, "pick": approaches.pick, "ours": approaches.ours}[approach]
    if approach != "words" and len(done) < len(questions):
        llm.chat("", "你好", {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}, 10)  # 先把模型装进显存，不计时
    begin = time.monotonic()
    for q in questions:
        if q["id"] in done:
            continue
        if time.monotonic() - begin > float(seconds):
            print("到时间了，下次接着跑")
            raise SystemExit(3)
        start = time.perf_counter()
        out = run(q["question"], con)
        out.setdefault("ms", round((time.perf_counter() - start) * 1000, 1))
        out = hide_records(out)
        row = {"id": q["id"], "question": q["question"], **{k: out[k] for k in KEEP if out.get(k) is not None}}
        with open(target, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(q["id"], q["question"][:60], "|", out["kind"], out.get("missing") or "", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
