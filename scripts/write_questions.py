"""让另一个模型照题卡写问题。它只看得到题卡上的文字，看不到代码、词典和标准答案。

    python scripts/write_questions.py dev qwen2.5:3b
    python scripts/write_questions.py test gemma3:4b
"""
import json
import sys

import _path  # noqa: F401
from askdata import llm
from askdata.paths import EVAL

SCHEMA = {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]}


def main(name, model):
    cards = json.loads((EVAL / f"{name}_cards.json").read_text(encoding="utf-8"))
    target = EVAL / f"{name}_questions.jsonl"
    done = {}
    if target.exists():
        done = {json.loads(line)["id"] for line in target.read_text(encoding="utf-8").splitlines()}
    for card in cards:
        if card["id"] in done:
            continue
        reply, raw, ms = llm.chat("", card["prompt"], SCHEMA, 120, model)
        row = {"id": card["id"], "writer": model, "question": (reply or {}).get("question", "").strip(), "ms": ms}
        with open(target, "a", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(card["id"], card["type"], row["question"], flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
