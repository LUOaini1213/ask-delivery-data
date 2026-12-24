"""看过考题以后改了系统，拿同一套题再算一遍。这不是成绩，只用来看改得对不对。

    python scripts/replay.py           写 results/after_fixes.json
    python scripts/replay.py --check   和已有的结果比，不一样就报错

不重新问大模型：用考试时存下来的原话，按现在的词典和规矩重新合一遍。
"""
import json
import sys

import _path  # noqa: F401
from askdata import approaches, mart, rules, score
from askdata.paths import EVAL, RESULTS


def again(name, con):
    """一套题按现在的系统重算：关键词规则和本方案各对几道。"""
    gold = {g["id"]: g for g in json.loads((EVAL / f"{name}_gold.json").read_text(encoding="utf-8"))}
    saved = [json.loads(line) for line in (EVAL / "runs" / name / "ours.jsonl").read_text(encoding="utf-8").splitlines()]
    out = {"questions": len(saved)}
    for approach in ("words", "ours"):
        rows = {}
        for r in saved:
            q = r["question"]
            read = rules.parse(q)
            if approach == "ours":
                read = approaches.combine(q, json.loads(r["raw"]), read)
            rows[r["id"]] = score.judge(gold[r["id"]], approaches.finish(read, con, rules.language(q)))
        out[approach] = {"right": sum(v[1] for v in rows.values()), "silent": sum(v[2] for v in rows.values()),
                         "asked_needlessly": sum(v[0] == "多问了一句" for v in rows.values()),
                         "not_right": {i: v[0] for i, v in rows.items() if not v[1]}}
    return out


def main(check=False):
    con = mart.open_daily()
    out = {"note": "看过考题以后改过系统，不算成绩", "test": again("test", con), "test2": again("test2", con)}
    text = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    target = RESULTS / "after_fixes.json"
    if check:
        if target.read_text(encoding="utf-8") != text:
            raise SystemExit("results/after_fixes.json 和重新算的不一样")
        print("一致")
        return
    target.write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main("--check" in sys.argv)
