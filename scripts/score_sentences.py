"""统计大模型写的解读：写了几句，程序拦下几句，拦错几句，放行的里面人工读出几句说错。

人工读的结论在 eval/sentence_review.json：每一句都读过，写明对不对和理由。
"""
import json
import re

import _path  # noqa: F401
from askdata.paths import EVAL, RESULTS


def main():
    rows = [json.loads(line) for line in (EVAL / "runs" / "test" / "sentences.jsonl").read_text(encoding="utf-8").splitlines()]
    review = json.loads((EVAL / "sentence_review.json").read_text(encoding="utf-8"))
    passed = [r for r in rows if r["sentence_by"] == "model"]
    unread = [r["id"] for r in rows if r["id"] not in review]
    if unread:
        raise SystemExit(f"这些解读还没人读过：{unread}")
    wrong = [r["id"] for r in passed if not review[r["id"]]["ok"]]
    reasons = {}
    for r in rows:
        if r["sentence_problem"]:
            kind = re.split(r"：| \d", r["sentence_problem"])[0]
            reasons[kind] = reasons.get(kind, 0) + 1
    out = {"total": len(rows), "blocked": len(rows) - len(passed), "blocked_reasons": reasons,
           "blocked_but_fine": sum(bool(r["sentence_problem"]) and review[r["id"]]["ok"] for r in rows), "passed": len(passed),
           "passed_wrong": len(wrong), "passed_wrong_ids": wrong}
    (RESULTS / "sentences.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(out)


if __name__ == "__main__":
    main()
