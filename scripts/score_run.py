"""照 docs/评分办法.md 给一套题打分，写进 results/。

    python scripts/score_run.py test          重新打分，写 results/first_run.json
    python scripts/score_run.py test --check  重新打分，和已有的结果逐项比，不一样就报错
    python scripts/score_run.py test2         第二次考试，写 results/second_exam.json
    python scripts/score_run.py free          复核时随口问的 40 句，写 results/free_questions.json
    python scripts/score_run.py sql_ask       直接写 SQL、但允许追问的那种做法，两次考试的题一起，写 results/sql_ask.json
    python scripts/score_run.py again         重新答的那一遍，写 results/again.json（不进仓）

打分只用存下来的回答，不调用大模型，也不需要原始数据。
"""
import json
import statistics
import sys

import _path  # noqa: F401
from askdata import answer, config, mart, rules, score
from askdata.paths import EVAL, RESULTS

ORDER = ["words", "sql", "pick", "ours"]
MORE = {"free": ["words", "sql_ask", "ours"]}  # 每套题考了哪几种做法，没写的就是上面四种
TARGET = {"test": "first_run", "test2": "second_exam", "again": "again", "dev": "practice_1", "dev2": "practice_2", "free": "free_questions"}


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def paper(name, part):
    """题卡、标准答案这些。重新答的那一遍，用的还是第一次考试的卷子。"""
    return json.loads((EVAL / f"{'test' if name == 'again' else name}_{part}.json").read_text(encoding="utf-8"))


def grade(name, order=None):
    """返回 (逐题结论, 汇总)。"""
    cards, gold = {c["id"]: c for c in paper(name, "cards")}, {g["id"]: g for g in paper(name, "gold")}
    con = mart.open_daily()
    details, summary = {}, {}
    for approach in order or MORE.get(name, ORDER):
        path = EVAL / "runs" / name / f"{approach}.jsonl"
        if not path.exists():
            continue
        rows = read_lines(path)
        if {r["id"] for r in rows} != set(gold):
            raise SystemExit(f"{approach} 没答完：{len(rows)}/{len(gold)}")
        details[approach] = {r["id"]: one(gold[r["id"]], cards[r["id"]], r, con) for r in rows}
        summary[approach] = total(details[approach], gold, cards)
        if approach == "sql_ask":  # 它追问时没有留下读到一半的结构，「答一句以后对不对」没法算
            for part in ("clear", "vague"):
                del summary[approach][part]["right_after_one_reply"]
    return details, summary


def one(gold, card, row, con):
    verdict, right, silent = score.judge(gold, row)
    out = {"verdict": verdict, "right": right, "silent": silent, "ms": row["ms"], "after_reply": None}
    if row["kind"] == "ask" and row.get("partial") and gold["want"]["kind"] in ("answer", "ask"):
        # 假设提问的人把缺的那几样照实补上，再查一次。他要的数不在 13 个指标里，补了也答不出来
        filled = score.fill_in(gold, row)
        can = filled["metrics"] and filled["periods"] and set(filled["metrics"]) <= {m["id"] for m in config.load()["metrics"]}
        out["after_reply"] = bool(can) and score.matches(gold, answer.respond(con, filled, rules.language(row["question"])))
    return out


def total(rows, gold, cards):
    kind = lambda i: gold[i]["want"]["kind"]
    clear = [i for i in rows if kind(i) == "answer"]
    vague = [i for i in rows if kind(i) == "ask"]
    closed = [i for i in rows if kind(i) in ("no_data", "refuse")]
    count = lambda ids, test: sum(1 for i in ids if test(rows[i]))
    right = lambda r: r["right"]
    silent = lambda r: r["silent"]
    asked = lambda r: r["verdict"] in ("多问了一句", "问对了", "问偏了")
    gave = lambda r: r["verdict"] in ("答对", "拆得太细", "给了错的数", "没问，碰巧猜中", "没问就给了数", "该拒绝，却给了数")
    verdicts = {}
    for r in rows.values():
        verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
    group = lambda key: {value: {"total": len(ids), "right": count(ids, right), "silent": count(ids, silent)}
                         for value in dict.fromkeys(cards[i][key] for i in rows)
                         for ids in [[i for i in rows if cards[i][key] == value]]}
    return {
        "total": len(rows), "right": count(rows, right), "silent": count(rows, silent),
        "gave_a_number": count(rows, gave), "silent_ids": sorted(i for i in rows if rows[i]["silent"]),
        "clear": {"total": len(clear), "right": count(clear, right), "silent": count(clear, silent), "asked": count(clear, asked),
                  "right_after_one_reply": count(clear, lambda r: r["right"] or r["after_reply"] is True)},
        "vague": {"total": len(vague), "asked_right": count(vague, right), "silent": count(vague, silent),
                  "right_after_one_reply": count(vague, lambda r: r["right"] and r["after_reply"] is True)},
        "closed": {"total": len(closed), "refused": count(closed, right), "silent": count(closed, silent)},
        "median_seconds": round(statistics.median(r["ms"] for r in rows.values()) / 1000, 1 if max(r["ms"] for r in rows.values()) > 1000 else 3),
        "by_type": group("type"), "by_language": group("lang"), "verdicts": verdicts,
    }


def report(name):
    if name == "sql_ask":  # 两次考试以后补的对照，单独放一个文件，不进当时的成绩
        sets = {part: grade(part, ["sql_ask"]) for part in ("test", "test2")}
        out = {part: {"questions": len(paper(part, "labels")), **summary["sql_ask"], "each": details["sql_ask"]} for part, (details, summary) in sets.items()}
        return {"note": "看过两次考试的成绩以后才补的，不算第一次成绩", **out}, {f"sql_ask {part}": summary["sql_ask"] for part, (_, summary) in sets.items()}
    details, summary = grade(name)
    labels = paper(name, "labels")
    return {"set": name, "questions": len(labels), "relabelled": sorted(x["id"] for x in labels if x.get("changed")),
            "approaches": summary, "each": details}, summary


def main(name, check=False):
    out, summary = report(name)
    text = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    target = RESULTS / f"{TARGET.get(name, name)}.json"
    if check:
        if target.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{target.name} 和重新打的分不一样")
        print(target.name, "一致")
        return
    target.write_text(text, encoding="utf-8", newline="\n")
    for approach, s in summary.items():
        print(f"{approach:6} 对 {s['right']}/{s['total']}  看着正常的错 {s['silent']}  多问 {s['clear']['asked']}  "
              f"问对 {s['vague']['asked_right']}/{s['vague']['total']}  拒对 {s['closed']['refused']}/{s['closed']['total']}  中位 {s['median_seconds']} 秒")


if __name__ == "__main__":
    main(sys.argv[1], "--check" in sys.argv)
