"""让另一个模型照题卡写问题。它只看得到题卡上的文字，看不到代码、词典和标准答案。

    python scripts/write_questions.py dev qwen2.5:3b
    python scripts/write_questions.py test gemma3:4b
    python scripts/write_questions.py test gemma3:4b T09,T14   写成空白的几道，换随机种子按同一张题卡重写
    python scripts/write_questions.py test2 gemma3:4b          第二次考试：每道都放开一点随机，写成空白就换种子
    python scripts/write_questions.py test2 gemma3:4b - 400    最多写 400 秒；没写完的下次接着写
"""
import json
import re
import sys
import time

import httpx
import _path  # noqa: F401
from askdata import llm
from askdata.paths import EVAL

SCHEMA = {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]}


def written(text):
    """取出写好的那句。这个模型有时用全角引号收尾，后面还接着说别的，只要引号以前的。"""
    found = re.match(r'\s*\{\s*"question"\s*:\s*"((?:[^"\\]|\\.)*?)(?:”\s*\}|")', text)
    return found.group(1).strip() if found else ""


def again(card, model):
    """重写：同一张题卡、同一个模型，换随机种子，放开一点随机。写成空白就再换一个，最多换 8 个。"""
    for seed in range(8, 16):
        body = {"model": model, "stream": False, "format": SCHEMA, "options": {"temperature": 0.7, "seed": seed, "num_ctx": 4096, "num_predict": 160},
                "messages": [{"role": "user", "content": card["prompt"]}]}
        text = httpx.post(f"{llm.URL}/api/chat", json=body, timeout=300).json().get("message", {}).get("content", "")
        question = written(text)
        if question:
            return question, seed
        print("空白", card["id"], seed, repr(text[:80]), flush=True)
    return "", None


def main(name, model, only="-", seconds="inf"):
    end = time.time() + float(seconds)
    cards = json.loads((EVAL / f"{name}_cards.json").read_text(encoding="utf-8"))
    target = EVAL / f"{name}_questions.jsonl"
    if only != "-":
        rows = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
        for card in (c for c in cards if c["id"] in only.split(",")):
            row = next(r for r in rows if r["id"] == card["id"])
            question, seed = again(card, model)
            row.update(question=question, rewritten_with_seed=seed)
            print(card["id"], card["type"], row["question"], flush=True)
            target.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8", newline="\n")
        return
    done = {}
    if target.exists():
        done = {json.loads(line)["id"] for line in target.read_text(encoding="utf-8").splitlines()}
    for card in cards:
        if card["id"] in done:
            continue
        if time.time() > end:
            raise SystemExit("时间到，剩下的下次接着写")
        if name == "test2":
            question, seed = again(card, model)
            row = {"id": card["id"], "writer": model, "question": question, "seed": seed}
        else:
            reply, raw, ms = llm.chat("", card["prompt"], SCHEMA, 120, model)
            row = {"id": card["id"], "writer": model, "question": (reply or {}).get("question", "").strip(), "ms": ms}
        with open(target, "a", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(card["id"], card["type"], row["question"], flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
