"""网页里要放的成绩、录好的考题和说明文字。数字全部从 results/ 读。"""
import json

import _path  # noqa: F401
from askdata import answer, rules, score
from askdata.paths import EVAL, RESULTS

NAMES = {"zh": {"words": "关键词规则（底线）", "sql": "大模型直接写 SQL", "pick": "大模型选指标，程序拼 SQL", "ours": "本方案：两边核对，不清楚就问",
                "sql_ask": "大模型直接写 SQL，也可以追问"},
         "en": {"words": "Keyword rules (baseline)", "sql": "Model writes SQL directly", "pick": "Model picks metrics, program writes SQL",
                "ours": "This project: cross-check, ask when unclear", "sql_ask": "Model writes SQL directly and may ask"}}
VERDICTS = {"答对": "right", "给了错的数": "wrong number", "拆得太细": "split too finely, no total", "多问了一句": "asked needlessly", "说没有，其实有": "said no, but it has it", "说没有，也对": "said it is not a metric here, fair",
            "没跑出结果": "no result", "问对了": "asked the right thing", "问偏了": "asked the wrong thing", "没问，碰巧猜中": "guessed right, did not ask",
            "没问就给了数": "gave a number without asking", "没问，直接说没有": "said no instead of asking", "该拒绝，拒绝了": "declined, as it should",
            "该拒绝，却给了数": "should decline, gave a number", "该拒绝，却去追问": "should decline, asked instead"}
SLOTS = {"zh": {"metric": "哪个指标", "time": "哪段时间", "place": "哪个地方", "dim": "按什么比"},
         "en": {"metric": "which metric", "time": "which period", "place": "which place", "dim": "what to compare"}}


def about(lang):
    d = json.loads((RESULTS / "data_summary.json").read_text(encoding="utf-8"))
    n = f"{d['orders']:,}"
    if lang == "zh":
        return [f"数据：巴西电商平台 Olist 公开的 {n} 个真实订单，{d['first_order_date']} 到 {d['last_order_date']} 下单。只是平台订单的一部分，不能代表整个巴西，也不能代表今天。",
                "页面里放的是按「哪天下单、哪个州收货、哪类商品」加总的数，没有订单号、买家编号或卖家编号；订单少的日子，一行可能只有一单。",
                "数据来源：https://github.com/olist/work-at-olist-data ，Copyright (c) 2019 @olist，这里做过加总。数据按 CC BY-NC-SA 4.0 使用（https://creativecommons.org/licenses/by-nc-sa/4.0/ ）：署名 Olist，不作商业用途，加工后的数据沿用同样的许可。代码是 MIT。",
                "作者 Wenjie Luo（GitHub LUOaini1213），在 AI 助手协助下完成。口径、评分办法和使用手册在仓库的 docs 文件夹。"]
    return [f"Data: {n} real orders published by the Brazilian marketplace Olist, placed {d['first_order_date']} to {d['last_order_date']}. A sample of one platform; not all of Brazil, and not today.",
            "The page holds totals by order date, delivery state and product group. It has no order, buyer or seller IDs; on quiet days a row can cover a single order.",
            "Data source: https://github.com/olist/work-at-olist-data , Copyright (c) 2019 @olist, summed up here. It is used under CC BY-NC-SA 4.0 (https://creativecommons.org/licenses/by-nc-sa/4.0/ ): credit to Olist, non-commercial, and the derived data keeps the same licence. The code is MIT.",
            "By Wenjie Luo (GitHub LUOaini1213), built with the help of an AI assistant. Definitions, scoring rules and the user guide are in the docs folder of the repository."]


def recorded():
    """没有成绩时只放说明文字；有成绩就把逐题记录也放进去。"""
    text = {lang: {"names": NAMES[lang], "about": about(lang), "aboutTitle": "说明" if lang == "zh" else "About"} for lang in ("zh", "en")}
    path = RESULTS / "first_run.json"
    if not path.exists():
        return {"text": text}
    run = json.loads(path.read_text(encoding="utf-8"))
    score_text(text, run)
    return {"text": text, "scores": score_rows(run), "second": second_exam(text), "free": free_questions(text), "questions": question_rows(run)}


def score_rows(run, order=("ours", "pick", "sql", "words")):
    out = []
    for a in order:
        s = run["approaches"][a]
        seconds = s["median_seconds"]
        zh_time = f"{seconds:.0f} 秒" if seconds >= 1 else "不到 0.1 秒"
        en_time = f"{seconds:.0f} s" if seconds >= 1 else "under 0.1 s"
        base = [f"{s['right']}", f"{s['silent']}", f"{s['vague']['asked_right']}/{s['vague']['total']}",
                f"{s['clear']['asked']}/{s['clear']['total']}", f"{s['closed']['refused']}/{s['closed']['total']}"]
        out.append({"id": a, "total": s["total"], "right": s["right"], "silent": s["silent"], "cells": {"zh": base + [zh_time], "en": base + [en_time]}})
    return out


def second_exam(text):
    """第二次考试的成绩；还没考就不放。"""
    path = RESULTS / "second_exam.json"
    if not path.exists():
        return None
    run = json.loads(path.read_text(encoding="utf-8"))
    n = run["questions"]
    text["zh"].update({"secondTitle": f"照教训改完，又考了一次：{n} 道新题", "secondLead": "换随机种子抽新题卡，还是另一个模型写题，评分办法不变，同样只答一次。没说清的题里，有一道说「没有」也算对。"})
    text["en"].update({"secondTitle": f"After the fixes, a second test: {n} new questions", "secondLead": "New cards from a new random seed, written by the same other model, scored by the same rules, answered once. For one of the unclear questions, saying “not available” also counts as right."})
    return score_rows(run)


def free_questions(text):
    """复核时随口问的 40 句，和允许追问的直接写 SQL；没有就不放。"""
    if not (RESULTS / "free_questions.json").exists():
        return None
    run, extra = (json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8")) for name in ("free_questions", "sql_ask"))
    n, a, b = run["questions"], extra["test"], extra["test2"]
    text["zh"]["scoresNotes"].append(f"后来允许「直接写 SQL」也追问，把同样的题再答一遍：第一次的 {a['questions']} 道答对 {a['right']} 道，看着正常的错 {a['silent']} 道；下面第二次的 {b['questions']} 道是 {b['right']} 道和 {b['silent']} 道。这是看过成绩以后补的。")
    text["en"]["scoresNotes"].append(f"Later the direct-SQL model was also allowed to ask back and answered the same questions again: {a['right']} right and {a['silent']} silent errors on the first {a['questions']}, {b['right']} and {b['silent']} on the second {b['questions']} below. This was added after the scores were known.")
    ours = run["approaches"]["ours"]
    text["zh"].update({"freeTitle": f"换成 {n} 句大白话", "freeLead": f"复核时由另一个 AI 助手像平时聊天那样写题，不看题卡，标准答案先定好再答。说法一随便，错就多了：本方案有 {ours['silent']} 句给了错数却看着正常。题少，三种做法差得不多，分不出谁更好。看答案时，请先看「指标、时间、地方」那一行对不对。"})
    text["en"].update({"freeTitle": f"{n} casually worded questions", "freeLead": f"Written in a review by another AI assistant the way people chat, without question cards; expected answers were set first. Casual wording brings more errors: this project gave {ours['silent']} wrong numbers that look normal. With so few questions the three approaches cannot be told apart. Check the line with metric, period and place before using an answer."})
    return score_rows(run, ("ours", "sql_ask", "words"))


def score_text(text, run):
    n = run["questions"]
    clear = {a: s["clear"] for a, s in run["approaches"].items()}
    ours, sql = run["approaches"]["ours"], run["approaches"]["sql"]
    text["zh"].update({
        "scoresTitle": f"{n} 道考题的第一次成绩",
        "scoresLead": f"最怕的不是答不出来，是给了错的数却看着正常。{n} 道题里，大模型直接写 SQL 有 {sql['silent']} 道这样的错（其中 {sql['vague']['silent']} 道是问题没说清，它按设计不能追问），本方案有 {ours['silent']} 道。",
        "right": "答对（含该问就问、该拒就拒）", "visible": "没答对，但看得出来", "silent": "答错但看着正常",
        "columns": ["做法", "答对", "答错但看着正常", "没说清时处理对", "说清了还多问", "该拒绝时拒绝", "每题耗时中位数"],
        "scoresNotes": [f"代价是多问：说得清楚的 {clear['ours']['total']} 道里，本方案直接答对 {clear['ours']['right']} 道，大模型选指标是 {clear['pick']['right']} 道。词典不认识的说法，本方案宁可停下来问。",
                        f"中间两种做法按设计不会追问，没说清的题一定拿不到分。只看说得清楚的题，看着正常的错是：本方案 {clear['ours']['silent']} 道，大模型选指标 {clear['pick']['silent']} 道，直接写 SQL {clear['sql']['silent']} 道，关键词规则 {clear['words']['silent']} 道。"]
                       + ["题目由另一个模型（gemma3:4b）照题卡写，它没看过代码和词典；标准答案由另一段代码从原始文件算。评分办法在出题前写好，只报第一次成绩。",
                        "大模型都是本机的 qwen3.5:4b，跑在一台同时忙着别的事的笔记本上，耗时只能当个大概。"],
        "recordsTitle": "逐题看：录好的回答",
        "recordsLead": "下面是考试当时存下来的回答，不是现场算的。选一种做法，再点开一道题，看它答了什么、标准答案是什么。",
        "wanted": "标准答案", "said": "它的回答", "wrote": "大模型写的一句解读",
        "checks": {"used": "（程序核对通过）", "blocked": "（程序核对没过，没有用，换成了上面那句）", "slipped": "（程序放行了，但复读时发现有一句是事实里没有的；后来加了核对，现在会拦下）"},
        "filters": {"all": "全部", "right": "答对", "silent": "答错但看着正常", "other": "没答对，但看得出来"}, "verdicts": {}})
    text["en"].update({
        "scoresTitle": f"First-run scores on {n} test questions",
        "scoresLead": f"The worst case is not “no answer” but a wrong number that looks normal. Out of {n} questions, letting the model write SQL gave {sql['silent']} of those ({sql['vague']['silent']} on unclear questions, where it cannot ask by design); this project gave {ours['silent']}.",
        "right": "Right (including asking or declining when it should)", "visible": "Not right, but visibly so", "silent": "Wrong but looks normal",
        "columns": ["Approach", "Right", "Wrong but looks normal", "Handled right when unclear", "Asked needlessly", "Declined when it should", "Median time"],
        "scoresNotes": [f"The price is more questions back: of {clear['ours']['total']} clear questions this project answers {clear['ours']['right']} at once, against {clear['pick']['right']} when the model picks metrics. It stops and asks when it meets wording it does not know.",
                        f"The two middle approaches cannot ask back by design, so unclear questions always count against them. On clear questions alone, silent errors are: this project {clear['ours']['silent']}, model picks metrics {clear['pick']['silent']}, model writes SQL {clear['sql']['silent']}, keyword rules {clear['words']['silent']}."]
                       + ["The questions were written by another model (gemma3:4b) from question cards; it never saw the code or the dictionary. Expected answers come from separate code that reads the raw files. The scoring rules were written first and only the first run is reported.",
                        "The language model is qwen3.5:4b on a laptop that was busy with other work, so the times are only a rough guide."],
        "recordsTitle": "Question by question: recorded answers",
        "recordsLead": "These answers were saved during the test; nothing is computed live. Pick an approach, then open a question to compare its answer with the expected one.",
        "wanted": "Expected", "said": "Its answer", "wrote": "Sentence written by the model",
        "checks": {"used": "(passed the check)", "blocked": "(failed the check, so the sentence above was used instead)", "slipped": "(passed the check, but a second reading found a claim the facts do not support; a later check now blocks it)"},
        "filters": {"all": "All", "right": "Right", "silent": "Wrong but looks normal", "other": "Not right, but visibly so"}, "verdicts": VERDICTS})


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def wanted_text(gold, lang):
    """标准答案写成一句话。"""
    zh, want = lang == "zh", gold["want"]
    if want["kind"] == "ask":
        slots = ("、" if zh else ", ").join(SLOTS[lang][m] for m in want["missing"])
        return f"没说清，应该追问：{slots}" if zh else f"Unclear; it should ask: {slots}"
    if want["kind"] in ("no_data", "refuse"):
        return ("库里没有，应该直说没有" if want["kind"] == "no_data" else "不允许查，应该拒绝") if zh else \
            ("Not in the database; it should say so" if want["kind"] == "no_data" else "Not allowed; it should decline")
    m = score.metric_info(want["metrics"][0])
    rows = [r for r in gold["rows"] if r["values"][0] is not None]
    if want.get("order"):
        rows = rows[:want["top"] or 1]
    dims = (["period"] if len(want["periods"]) > 1 else []) + want["by"]
    listed = []
    for r in rows[:12]:
        label = " ".join(answer.key_label(d, k, lang) for d, k in zip(dims, r["key"]))
        value = answer.with_late(r["values"][0], m, lang)
        listed.append(f"{label} {value}".strip())
    return f"{m[lang]}{'：' if zh else ': '}" + ("；" if zh else "; ").join(listed)


def said_text(row, lang):
    zh = lang == "zh"
    if row["kind"] == "answer":
        return row.get("sentence", "") or ("查出下面的表" if zh else "It returned the table below")
    if row["kind"] == "ask":
        slots = ("、" if zh else ", ").join(SLOTS[lang][m] for m in row["missing"])
        return f"追问：{slots}？" if zh else f"It asks: {slots}?"
    if row["kind"] == "refuse":
        return "拒绝：这个不能查" if zh else "It declines: not allowed"
    if row["kind"] == "no_data":
        return "说库里没有" if zh else "It says the database does not have this"
    return "没跑出结果：SQL 报错" if zh else "No result: the SQL failed"


def written_lines():
    """第一次考试里大模型写的解读：用上了、被程序拦下，还是放行以后被人读出毛病。"""
    review = json.loads((EVAL / "sentence_review.json").read_text(encoding="utf-8"))
    state = lambda r: "blocked" if r["sentence_problem"] else "used" if review[r["id"]]["ok"] else "slipped"
    return {r["id"]: {"text": r["model_sentence"], "state": state(r)} for r in read_lines(EVAL / "runs" / "test" / "sentences.jsonl")}


def question_rows(run):
    written = written_lines()
    gold = {g["id"]: g for g in json.loads((EVAL / "test_gold.json").read_text(encoding="utf-8"))}
    answers = {a: {r["id"]: r for r in read_lines(EVAL / "runs" / "test" / f"{a}.jsonl")} for a in run["approaches"]}
    out = []
    for q in read_lines(EVAL / "test_questions.jsonl"):
        shown = {}
        for a, rows in answers.items():
            r, verdict = rows[q["id"]], run["each"][a][q["id"]]
            table = None
            if a == "sql" and r["kind"] == "answer" and r.get("rows"):
                table = {"columns": r["columns"][:6], "rows": [[round(v, 4) if isinstance(v, float) else v for v in row[:6]] for row in r["rows"][:6]]}
            shown[a] = {"verdict": verdict["verdict"], "good": verdict["right"], "silent": verdict["silent"],
                        "said": {lang: said_text(r, lang) for lang in ("zh", "en")}, "table": table, "sql": r.get("sql")}
            if a == "ours" and q["id"] in written:
                shown[a]["written"] = written[q["id"]]
        out.append({"id": q["id"], "question": q["question"], "lang": rules.language(q["question"]),
                    "wanted": {lang: wanted_text(gold[q["id"]], lang) for lang in ("zh", "en")}, "answers": shown})
    return out
