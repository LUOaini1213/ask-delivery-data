"""用 results/ 里的数字填好所有说明文档。文档里的数字不手写，都从这里来。

    python scripts/build_docs.py          重新生成
    python scripts/build_docs.py --check  只核对，和现有文档不一样就报错

模板在 docs/templates/，{{名字}} 会换成数字；每个名字的出处写进 results/facts.json。
"""
import json
import re
import sys

import _path  # noqa: F401
from askdata import answer, config, score
from askdata.paths import RESULTS, ROOT

TARGETS = {"README.md": "README.md", "产品文档.md": "docs/产品文档.md", "product_brief_en.md": "docs/product_brief_en.md",
           "使用手册.md": "docs/使用手册.md", "竞品调研.md": "docs/竞品调研.md", "competitor_summary_en.md": "docs/competitor_summary_en.md",
           "成绩与教训.md": "docs/成绩与教训.md", "指标口径.md": "docs/指标口径.md"}
TABLES = {"orders": "订单表", "order_items": "商品明细表", "order_reviews": "评价表"}
MAIN = ["query", "define", "clarify", "show", "access", "tune", "price"]
NAMES = {"ours": "本方案", "pick": "大模型选指标，程序拼 SQL", "sql": "大模型直接写 SQL", "sql_ask": "大模型直接写 SQL，也可以追问", "words": "关键词规则"}


def load(name):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


class Facts:
    """一个名字对应一个值和它的出处。"""

    def __init__(self):
        self.rows = {}

    def add(self, name, value, source):
        self.rows[name] = {"value": str(value), "source": source}

    def fill(self, text):
        missing = set(re.findall(r"\{\{([^}]+)\}\}", text)) - set(self.rows)
        if missing:
            raise SystemExit(f"模板里有没定义的名字：{sorted(missing)}")
        return re.sub(r"\{\{([^}]+)\}\}", lambda m: self.rows[m.group(1)]["value"], text)


def pct(a, b, digits=0):
    return f"{a / b * 100:.{digits}f}%"


def data_facts(f):
    d, c = load("data_summary"), load("metric_check")
    for key, name in (("orders", "orders"), ("daily_rows", "daily_rows")):
        f.add(name, f"{d[key]:,}", f"results/data_summary.json: {key}")
    f.add("first_date", d["first_order_date"], "results/data_summary.json: first_order_date")
    f.add("last_date", d["last_order_date"], "results/data_summary.json: last_order_date")
    f.add("metric_count", len(config.load()["metrics"]), "config/metrics.json")
    f.add("metric_names", "、".join(m["zh"] for m in config.load()["metrics"]), "config/metrics.json")
    f.add("metric_checks", f"{c['checks']:,}", "results/metric_check.json: checks")
    f.add("metric_wrong", c["wrong"], "results/metric_check.json: wrong")
    f.add("metric_empty", c["both_empty"], "results/metric_check.json: both_empty")
    t = c["totals"]
    rows = [f"| **{m['zh']}** | {m['en']} | {m['def_zh']}算法：{m['formula_zh']}。 | {'、'.join(TABLES[s] for s in m['source'])} | {m['owner']} | {answer.show(t[m['id']], m, 'zh')} |"
            for m in config.load()["metrics"]]
    f.add("metric_table", "\n".join(["| 指标 | 英文 | 怎么算 | 来源表 | 负责人 | 全部数据 |", "|---|---|---|---|---|---:|", *rows]), "config/metrics.json 和 results/metric_check.json: totals")
    f.add("total_on_time", f"{t['on_time_rate'] * 100:.1f}%", "results/metric_check.json: totals.on_time_rate")
    f.add("total_days", f"{t['delivery_days']:.1f}", "results/metric_check.json: totals.delivery_days")
    f.add("clock_on_time", f"{d['on_time_if_compared_by_clock'] * 100:.1f}%", "results/data_summary.json: on_time_if_compared_by_clock")
    f.add("clock_orders", f"{d['orders_wrongly_late_by_clock']:,}", "results/data_summary.json: orders_wrongly_late_by_clock")
    w = load("web")
    f.add("page_kb", round(w["page_bytes"] / 1024), "results/web.json: page_bytes")


def run_facts(f):
    r = load("first_run")
    src = "results/first_run.json: approaches."
    n = r["questions"]
    f.add("test_total", n, "results/first_run.json: questions")
    f.add("relabelled", len(r["relabelled"]), "results/first_run.json: relabelled")
    for a, s in r["approaches"].items():
        f.add(f"{a}_right", s["right"], f"{src}{a}.right")
        f.add(f"{a}_right_pct", pct(s["right"], n), f"{src}{a}.right")
        f.add(f"{a}_silent", s["silent"], f"{src}{a}.silent")
        f.add(f"{a}_silent_pct", pct(s["silent"], n, 1 if s["silent"] else 0), f"{src}{a}.silent")
        f.add(f"{a}_asked_right", s["vague"]["asked_right"], f"{src}{a}.vague.asked_right")
        f.add(f"{a}_overask", s["clear"]["asked"], f"{src}{a}.clear.asked")
        f.add(f"{a}_refused", s["closed"]["refused"], f"{src}{a}.closed.refused")
        f.add(f"{a}_clear_right", s["clear"]["right"], f"{src}{a}.clear.right")
        f.add(f"{a}_clear_silent", s["clear"]["silent"], f"{src}{a}.clear.silent")
        f.add(f"{a}_vague_silent", s["vague"]["silent"], f"{src}{a}.vague.silent")
        f.add(f"{a}_after", s["clear"]["right_after_one_reply"] + s["vague"]["right_after_one_reply"], f"{src}{a}.*.right_after_one_reply")
        sec = s["median_seconds"]
        f.add(f"{a}_seconds", f"{sec:.0f} 秒" if sec >= 1 else "不到 0.1 秒", f"{src}{a}.median_seconds")
        f.add(f"{a}_seconds_en", f"{sec:.0f} s" if sec >= 1 else "under 0.1 s", f"{src}{a}.median_seconds")
    ours = r["approaches"]["ours"]
    f.add("clear_total", ours["clear"]["total"], f"{src}ours.clear.total")
    f.add("vague_total", ours["vague"]["total"], f"{src}ours.vague.total")
    f.add("closed_total", ours["closed"]["total"], f"{src}ours.closed.total")
    f.add("open_total", ours["clear"]["total"] + ours["vague"]["total"], f"{src}ours.clear.total + vague.total")
    f.add("score_table", score_table(r), "results/first_run.json: approaches")
    for a, arguable in ARGUABLE.items():
        assert set(arguable) <= set(r["approaches"][a]["silent_ids"])
        f.add(f"{a}_silent_kind", r["approaches"][a]["silent"] - len(arguable), f"{src}{a}.silent 减去可以商量的 {'、'.join(arguable)}")
    f.add("example_table", example_table(), "eval/runs/test/ 和 eval/test_gold.json")
    f.add("ours_wrong_total", n - ours["right"], f"{src}ours.right")
    f.add("ours_wrong_table", wrong_table("test", r["each"]["ours"]), "results/first_run.json: each.ours，原因见 eval/test_notes.json")
    q = load("sentences")
    for key in ("total", "blocked", "blocked_but_fine", "passed", "passed_wrong"):
        f.add(f"sentence_{key}", q[key], f"results/sentences.json: {key}")


def wrong_table(name, each):
    """本方案没答对的每一道：问题、它怎么答的、为什么。"""
    notes = json.loads((ROOT / "eval" / f"{name}_notes.json").read_text(encoding="utf-8"))
    asked = {r["id"]: r["question"] for r in map(json.loads, (ROOT / "eval" / f"{name}_questions.jsonl").read_text(encoding="utf-8").splitlines())}
    lines = ["| 编号 | 问题 | 结果 | 原因 |", "|---|---|---|---|"]
    for i, row in each.items():
        if not row["right"]:
            name = f"**{row['verdict']}**" if row["silent"] else row["verdict"]
            lines.append(f"| {i} | {asked[i]} | {name} | {notes[i]} |")
    return "\n".join(lines)


# 挑几道「看着正常的错」给人看：题号、哪种做法、看哪一行、问的是什么、错在哪
EXAMPLES = [
    ("T13", "pick", ["southeast"], "2018 年第 2 季度，东南部取消的汽车用品订单值多少钱", "把没取消的也算进去了"),
    ("T11", "pick", ["SP"], "2017 年圣保罗州有多少单在 168 小时内送到", "给的是全部签收的订单"),
    ("T04", "sql", [], "2017 年 3 月从付款到卖家发货平均几天，时间记反的不算", "条件写反了：该去掉时间记反的订单，它偏偏只留下这种"),
    ("T51", "sql", ["southeast"], "2018 年 7 月东南部的卖家几天把货交出去", "拿成了路上的天数；大模型选指标也错成一样"),
    ("T08", "sql", [], "单均运费（没说哪段时间）", "自己当成了全部时间；大模型选指标也没问"),
]


# 标准答案可以商量的几道：换一种说得通的读法，这种做法就不算错
ARGUABLE = {"pick": ["T14", "T27", "T32"], "sql": ["T16", "T46", "T27", "T32", "T56"]}


def example_table():
    runs = {a: {r["id"]: r for r in map(json.loads, (ROOT / "eval" / "runs" / "test" / f"{a}.jsonl").read_text(encoding="utf-8").splitlines())}
            for a in ("pick", "sql")}
    gold = {g["id"]: g for g in json.loads((ROOT / "eval" / "test_gold.json").read_text(encoding="utf-8"))}
    lines = ["| 问的是 | 做法 | 它给的 | 应该是 | 错在哪 |", "|---|---|---:|---:|---|"]
    for i, a, key, question, why in EXAMPLES:
        meant = gold[i]["meant"]
        metric = score.metric_info(meant["metrics"][0])
        got = next(r for r in runs[a][i]["rows"] if r[:len(key)] == key)[len(key)]
        if gold[i]["want"]["kind"] == "ask":
            right = "先问时间"
        else:
            right = answer.show(next(r for r in gold[i]["rows"] if r["key"] in (key, []))["values"][0], metric, "zh")
        lines.append(f"| {question} | {NAMES[a].split('，')[0]} | {answer.show(got, metric, 'zh')} | {right} | {why} |")
    return "\n".join(lines)


def second_facts(f):
    r, after = load("second_exam"), load("after_fixes")
    src = "results/second_exam.json: approaches."
    n = r["questions"]
    f.add("s2_total", n, "results/second_exam.json: questions")
    f.add("all_questions", n + load("first_run")["questions"], "results/first_run.json + second_exam.json: questions")
    f.add("s2_relabelled", len(r["relabelled"]), "results/second_exam.json: relabelled")
    for a, s in r["approaches"].items():
        f.add(f"s2_{a}_right", s["right"], f"{src}{a}.right")
        f.add(f"s2_{a}_right_pct", pct(s["right"], n), f"{src}{a}.right")
        f.add(f"s2_{a}_silent", s["silent"], f"{src}{a}.silent")
        f.add(f"s2_{a}_clear_right", s["clear"]["right"], f"{src}{a}.clear.right")
        f.add(f"s2_{a}_clear_silent", s["clear"]["silent"], f"{src}{a}.clear.silent")
        f.add(f"s2_{a}_overask", s["clear"]["asked"], f"{src}{a}.clear.asked")
        f.add(f"s2_{a}_silent_pct", pct(s["silent"], n, 1 if s["silent"] else 0), f"{src}{a}.silent")
        f.add(f"s2_{a}_asked_right", s["vague"]["asked_right"], f"{src}{a}.vague.asked_right")
        f.add(f"s2_{a}_refused", s["closed"]["refused"], f"{src}{a}.closed.refused")
        f.add(f"s2_{a}_after", s["clear"]["right_after_one_reply"] + s["vague"]["right_after_one_reply"], f"{src}{a}.*.right_after_one_reply")
    ours = r["approaches"]["ours"]
    for key in ("clear", "vague", "closed"):
        f.add(f"s2_{key}_total", ours[key]["total"], f"{src}ours.{key}.total")
    f.add("s2_open_total", ours["clear"]["total"] + ours["vague"]["total"], f"{src}ours.clear.total + vague.total")
    f.add("s2_table", score_table(r), "results/second_exam.json: approaches")
    f.add("s2_wrong_total", n - ours["right"], f"{src}ours.right")
    f.add("s2_wrong_table", wrong_table("test2", r["each"]["ours"]), "results/second_exam.json: each.ours，原因见 eval/test2_notes.json")
    q = load("sentences_2")
    for key in ("total", "blocked", "blocked_but_fine", "passed", "passed_wrong"):
        f.add(f"s2_sentence_{key}", q[key], f"results/sentences_2.json: {key}")
    f.add("sentence_all", q["total"] + load("sentences")["total"], "results/sentences.json 和 sentences_2.json: total")
    f.add("after_ours_right", after["test"]["ours"]["right"], "results/after_fixes.json: test.ours.right")
    f.add("after2_ours_right", after["test2"]["ours"]["right"], "results/after_fixes.json: test2.ours.right")
    f.add("after_ours_silent", after["test"]["ours"]["silent"], "results/after_fixes.json: test.ours.silent")
    f.add("after_all_silent", after["test"]["ours"]["silent"] + after["test2"]["ours"]["silent"], "results/after_fixes.json: test 和 test2 的 ours.silent")


def review_facts(f):
    """复核时补的两样：允许追问的直接写 SQL；40 句不照题卡写的问题。"""
    extra, free = load("sql_ask"), load("free_questions")
    for part, tag in (("test", "sa"), ("test2", "sa2")):
        s, src = extra[part], f"results/sql_ask.json: {part}."
        f.add(f"{tag}_right", s["right"], src + "right")
        f.add(f"{tag}_silent", s["silent"], src + "silent")
        f.add(f"{tag}_asked_right", s["vague"]["asked_right"], src + "vague.asked_right")
        f.add(f"{tag}_vague_silent", s["vague"]["silent"], src + "vague.silent")
        f.add(f"{tag}_clear_right", s["clear"]["right"], src + "clear.right")
        f.add(f"{tag}_clear_silent", s["clear"]["silent"], src + "clear.silent")
        f.add(f"{tag}_overask", s["clear"]["asked"], src + "clear.asked")
    first, second = load("first_run")["approaches"], load("second_exam")["approaches"]
    rows = ["| 做法 | 第一次 60 道：答对 | 看着正常的错 | 第二次 40 道：答对 | 看着正常的错 |", "|---|---:|---:|---:|---:|"]
    for name, a, b in ((NAMES["ours"], first["ours"], second["ours"]), (NAMES["sql_ask"], extra["test"], extra["test2"]), (NAMES["sql"], first["sql"], second["sql"])):
        rows.append(f"| {name} | {a['right']} | {a['silent']} | {b['right']} | {b['silent']} |")
    f.add("sql_ask_table", "\n".join(rows), "results/first_run.json、second_exam.json 和 sql_ask.json")
    src = "results/free_questions.json: approaches."
    f.add("free_total", free["questions"], "results/free_questions.json: questions")
    for a, s in free["approaches"].items():
        f.add(f"free_{a}_right", s["right"], f"{src}{a}.right")
        f.add(f"free_{a}_right_pct", pct(s["right"], free["questions"]), f"{src}{a}.right")
        f.add(f"free_{a}_asked_right", s["vague"]["asked_right"], f"{src}{a}.vague.asked_right")
        f.add(f"free_{a}_refused", s["closed"]["refused"], f"{src}{a}.closed.refused")
        f.add(f"free_{a}_silent", s["silent"], f"{src}{a}.silent")
        f.add(f"free_{a}_silent_pct", pct(s["silent"], free["questions"]), f"{src}{a}.silent")
    for key in ("clear", "vague", "closed"):
        f.add(f"free_{key}_total", free["approaches"]["ours"][key]["total"], f"{src}ours.{key}.total")
    f.add("free_table", score_table(free, ("ours", "sql_ask", "words")), "results/free_questions.json: approaches")
    tried = json.loads((ROOT / "eval" / "tryout.json").read_text(encoding="utf-8"))["rows"]
    f.add("tryout_total", len(tried), "eval/tryout.json: rows")
    f.add("tryout_wrong", sum("problem" in r for r in tried), "eval/tryout.json: problem")
    f.add("free_wrong_table", wrong_table("free", {i: r for i, r in free["each"]["ours"].items() if r["silent"]}), "results/free_questions.json: each.ours，原因见 eval/free_notes.json")


def score_table(r, order=("ours", "pick", "sql", "words")):
    table = ["| 做法 | 答对 | 答错但看着正常 | 没说清时处理对 | 说清了还多问 | 不该答时没答 | 每题耗时 |", "|---|---:|---:|---:|---:|---:|---:|"]
    for a in order:
        s = r["approaches"][a]
        bold = "**" if a == "ours" else ""
        seconds = f"{s['median_seconds']:.0f} 秒" if s["median_seconds"] >= 1 else "不到 0.1 秒"
        table.append(f"| {bold}{NAMES[a]}{bold} | {s['right']} | {s['silent']} | {s['vague']['asked_right']}/{s['vague']['total']} | "
                     f"{s['clear']['asked']}/{s['clear']['total']} | {s['closed']['refused']}/{s['closed']['total']} | {seconds} |")
    return "\n".join(table)


def source_facts(f):
    s, cells = load("sources"), json.loads((ROOT / "research" / "cells.json").read_text(encoding="utf-8"))
    f.add("research_day", cells["checked_on"], "research/cells.json: checked_on")
    f.add("research_pages", s["pages"], "results/sources.json: pages")
    f.add("research_keywords", s["keywords"], "results/sources.json: keywords")
    f.add("research_bad", len(s["bad"]), "results/sources.json: bad")
    f.add("research_cells", len(cells["cells"]), "research/cells.json: cells")
    f.add("research_missing", sum(not c["found"] for c in cells["cells"]), "research/cells.json: found")
    link = lambda row: " ".join(f"[{'出处' if i == 0 else i + 1} {row['checked_on']}]({x['url']})" if i == 0 else f"[{i + 1}]({x['url']})"
                                for i, x in enumerate(row["sources"]))
    f.add("research_names", "\n".join(f"- **{p['name']}**：{p['now']}{link(p)}" for p in cells["products"]), "research/cells.json: products")
    by = {(c["product"], c["topic"]): c for c in cells["cells"]}

    def table(topics):
        lines = ["| | " + " | ".join(p["name"] for p in cells["products"]) + " |", "|---|" + "---|" * len(cells["products"])]
        for t in cells["topics"]:
            if t["id"] in topics:
                lines.append(f"| **{t['zh']}** | " + " | ".join(f"{by[p['id'], t['id']]['text']}{link(by[p['id'], t['id']])}" for p in cells["products"]) + " |")
        return "\n".join(lines)

    f.add("research_main", table(MAIN), "research/cells.json: cells")
    f.add("research_overseas", table([t["id"] for t in cells["topics"] if t["id"] not in MAIN]), "research/cells.json: cells")


def code_facts(f):
    sys.path.insert(0, str(ROOT / "tests"))
    import test_parity
    f.add("parity_questions", len(test_parity.all_questions()), "tests/test_parity.py: all_questions()")
    f.add("parity_random", test_parity.RANDOM, "tests/test_parity.py: RANDOM")
    m = load("broken_on_purpose")
    f.add("tests", m["tests"], "results/broken_on_purpose.json: tests")
    f.add("broken_total", m["total"], "results/broken_on_purpose.json: total")
    f.add("broken_caught", m["caught"], "results/broken_on_purpose.json: caught")


def main():
    f = Facts()
    for step in (data_facts, run_facts, second_facts, review_facts, source_facts, code_facts):
        step(f)
    check, different = "--check" in sys.argv, []
    outputs = {ROOT / target: f.fill((ROOT / "docs" / "templates" / name).read_text(encoding="utf-8")) for name, target in TARGETS.items()}
    outputs[RESULTS / "facts.json"] = json.dumps(f.rows, indent=1, ensure_ascii=False) + "\n"
    for path, text in outputs.items():
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                different.append(str(path.relative_to(ROOT)))
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
    if different:
        raise SystemExit(f"这些文件和结果对不上，请重新运行 build_docs.py：{different}")
    print("文档和结果一致" if check else f"写好 {len(outputs)} 个文件，用了 {len(f.rows)} 个数")


if __name__ == "__main__":
    main()
