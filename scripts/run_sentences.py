"""给本方案答出来的题配一句大模型写的解读，再由程序核对数字、方向和地名。

    python scripts/run_sentences.py test 480

和答题分开跑：答题时大模型的说明不变，中间插别的说明会拖慢它。
"""
import json
import sys
import time

import _path  # noqa: F401
from askdata import approaches, rules
from askdata.paths import EVAL

KEEP = ("facts", "sentence", "sentence_by", "model_sentence", "sentence_problem", "sentence_ms")


def main(name, seconds="100000"):
    folder = EVAL / "runs" / name
    read = lambda path: [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    target = folder / "sentences.jsonl"
    done = {r["id"] for r in read(target)}
    begin = time.monotonic()
    for row in read(folder / "ours.jsonl"):
        if row["kind"] != "answer" or row["id"] in done:
            continue
        if time.monotonic() - begin > float(seconds):
            print("到时间了，下次接着跑")
            raise SystemExit(3)
        out = approaches.explain(row, rules.language(row["question"]))
        with open(target, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps({"id": row["id"], "question": row["question"], **{k: out.get(k) for k in KEEP}}, ensure_ascii=False) + "\n")
        print(row["id"], out["sentence_problem"] or "过", "|", out["model_sentence"], flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
