"""统计大模型写的解读：写了几句，程序拦下几句，放行的里面人工读出几句说错。

人工读的结论在 eval/sentence_review.json：每一句放行的解读，读的人写「对」或「错」和理由。
"""
import json

import _path  # noqa: F401
from askdata.paths import EVAL, RESULTS


def main():
    rows = [json.loads(line) for line in (EVAL / "runs" / "test" / "sentences.jsonl").read_text(encoding="utf-8").splitlines()]
    review = json.loads((EVAL / "sentence_review.json").read_text(encoding="utf-8"))
    passed = [r for r in rows if r["sentence_by"] == "model"]
    unread = [r["id"] for r in passed if r["id"] not in review]
    if unread:
        raise SystemExit(f"这些放行的解读还没人读过：{unread}")
    wrong = [r["id"] for r in passed if not review[r["id"]]["ok"]]
    reasons = {}
    for r in rows:
        if r["sentence_problem"]:
            kind = r["sentence_problem"].split("：")[0]
            reasons[kind] = reasons.get(kind, 0) + 1
    out = {"total": len(rows), "blocked": len(rows) - len(passed), "blocked_reasons": reasons, "passed": len(passed),
           "passed_wrong": len(wrong), "passed_wrong_ids": wrong}
    (RESULTS / "sentences.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(out)


if __name__ == "__main__":
    main()
