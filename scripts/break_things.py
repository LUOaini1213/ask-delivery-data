"""故意改坏关键代码，看测试抓不抓得到。

    python scripts/break_things.py

先在一份没改过的副本上跑全部测试，必须全过；再每次复制一份，只改一处，跑相关的测试，变红才算抓到。
结果写进 results/broken_on_purpose.json，跑到一半断了可以接着跑。跑完再运行一次 build_docs.py，把新的数填进说明。
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "results" / "broken_on_purpose.json"

# 文件、改坏了什么、原来的写法、改坏的写法、该由哪个测试抓到
CASES = [
    ("sql/03_fact_orders.sql", "准时率比钟点，不比日期", "CAST(CAST(o.received_at AS DATE) <= CAST(o.promised_at AS DATE) AS INTEGER)", "CAST(o.received_at <= o.promised_at AS INTEGER)", "test_orders"),
    ("sql/03_fact_orders.sql", "刚好 7 天的不算 7 天内", "<= 7 * 86400", "< 7 * 86400", "test_orders"),
    ("sql/03_fact_orders.sql", "3 星也算差评", "review_score <= 2", "review_score <= 3", "test_orders"),
    ("sql/03_fact_orders.sql", "取消了但有签收时间的也算签收", "order_status = 'delivered' AND received_at IS NOT NULL", "received_at IS NOT NULL", "test_orders"),
    ("sql/03_fact_orders.sql", "先后记反的也算备货天数", "o.delivered AND o.picked_up_at >= o.paid_at", "o.delivered", "test_orders"),
    ("sql/03_fact_orders.sql", "按最便宜的商品定类别", "first(product_id ORDER BY price DESC", "first(product_id ORDER BY price ASC", "test_mart"),
    ("sql/04_daily.sql", "没有商品明细的订单也进单均运费的分母", "count(goods_value)    ", "count(*)              ", "test_mart"),
    ("src/askdata/sqlgen.py", "丢掉大区筛选", 'if intent["regions"]:', "if False:", "test_sql"),
    ("src/askdata/sqlgen.py", "排名方向反了", '"DESC" if intent["order"] == "high_first" else "ASC"', '"ASC" if intent["order"] == "high_first" else "DESC"', "test_answer"),
    ("src/askdata/sqlgen.py", "名单以外的州也放行", "if any(v not in allowed for v in clean[key]):", "if False:", "test_sql"),
    ("src/askdata/sqlgen.py", "不存在的日期也放行", "if not real_date(start) or not real_date(end) or start > end:", "if start > end:", "test_sql"),
    ("src/askdata/timewords.py", "季度算错一个月", 'atom["q"] * 3 - 2, atom["q"] * 3', 'atom["q"] * 3 - 1, atom["q"] * 3', "test_time"),
    ("src/askdata/timewords.py", "只说月份时当成没提时间", 'result["problem"] = "no_year"', 'result["problem"] = "none"', "test_time"),
    ("src/askdata/timewords.py", "「年底、旺季」当成整年", 'if vague_season:', 'if False:', "test_time"),
    ("src/askdata/timewords.py", "同比忘了退一年", "shift_year(unique[0], -1)", "shift_year(unique[0], 0)", "test_time"),
    ("src/askdata/rules.py", "「迟到率最高」当成准时率最高", "            high_first = not high_first", "            pass", "test_rules"),
    ("src/askdata/rules.py", "个人信息不再拒绝", 'if of("refuse"):', "if False:", "test_rules"),
    ("src/askdata/rules.py", "库里没有的也硬答", "    if absent:", "    if False:", "test_rules"),
    ("src/askdata/rules.py", "「6 月中旬」当成整个 6 月", 'if periods and any(leftover(', "if False and any(leftover(", "test_time"),
    ("src/askdata/rules.py", "「我们那片」当成全国", 'if of("vague_place") and not states and not regions:', "if False:", "test_rules"),
    ("src/askdata/rules.py", "只看到「订单」就当成订单数", 'if not ids and weak and not unread(text, used, config.load()["words"]):', "if not ids and weak:", "test_rules"),
    ("src/askdata/rules.py", "「除了圣保罗」当成只看圣保罗", 'claim(m.start(), end, "no_data", "exclude")', "pass", "test_rules"),
    ("src/askdata/approaches.py", "两边指标对不上时听大模型的", '        metrics = [m for m in known if m in guess]  # 两边都认的留下', "        metrics = guess", "test_combine"),
    ("src/askdata/approaches.py", "大模型不用从问题里抄字也算数", 'return " ".join(pieces) if pieces and all(p in text for p in pieces) else ""', 'return " ".join(pieces) or "x"', "test_combine"),
    ("src/askdata/approaches.py", "词典不认识的地方不再追问", "if named and \"place\" not in missing and not place_known(named, cfg):", "if False:", "test_combine"),
    ("src/askdata/approaches.py", "数据库不再只读", 'read_only=True, config={"enable_external_access": "false", "threads": "2"}', 'read_only=False, config={"threads": "2"}', "test_sql"),
    ("src/askdata/approaches.py", "一次执行好几条 SQL", 'if ";" in text or not', "if not", "test_sql"),
    ("src/askdata/answer.py", "解读里的数字不核对", "return [n for n in numbers_in(text) if float(n) not in allowed]", "return []", "test_answer"),
    ("src/askdata/answer.py", "样本太少不提醒", "if not thin:", "if True:", "test_answer"),
    ("src/askdata/answer.py", "拿不完整的月份说最低", 'have = full_buckets(dim, have) or have', "pass", "test_answer"),
    ("src/askdata/answer.py", "四舍五入改成直接截断", "* scale + 0.5 + 1e-9)", "* scale)", "test_answer"),
    ("src/askdata/approaches.py", "解读里多说一个「最」也放行", "if boast:", "if False:", "test_answer"),
    ("src/askdata/approaches.py", "把全国的数安到别处也放行", "if whole and alone and whole in", "if False and whole in", "test_answer"),
    ("src/askdata/answer.py", "晚到的单数写成了准时的单数", "whole - part if late else part", "part", "test_answer"),
    ("src/askdata/rules.py", "大写的州代码（SP、RJ）不认", "lambda m: names[m.group(0)]", "lambda m: m.group(0)", "test_rules"),
    ("config/words.json", "「准时率低于 90% 的州」的门槛被悄悄丢掉", '"id": "threshold"', '"id": "threshold", "yields": true', "test_rules"),
    ("src/askdata/rules.py", "Feb-May 读成两个月", 'text = re.sub(MONTH_RANGE, r"\\1 to \\2", text)', "pass", "test_time"),
    ("src/askdata/rules.py", "没读懂的字不告诉人", '"unread": unread(text, used, words)', '"unread": []', "test_rules"),
    ("src/askdata/score.py", "评分放宽到差 5 个百分点也算对", '"percent": 0.0051', '"percent": 0.0501', "test_score"),
    ("src/askdata/score.py", "没问就给数也不算错", 'return ("没问，碰巧猜中", False, False) if lucky else ("没问就给了数", False, True)', 'return "没问，碰巧猜中", False, False', "test_score"),
    ("src/askdata/score.py", "多问一句也算对", 'return "多问了一句", False, False', 'return "多问了一句", True, False', "test_score"),
    ("web/src/engine.js", "网页丢掉商品类别筛选", "if (okCategory && !okCategory[cube.category[i]]) continue;", "", "test_parity"),
    ("web/src/cube.js", "网页的星期差一天", "date.getUTCDay() || 7", "date.getUTCDay() + 1", "test_parity"),
    ("config/words.json", "「备货」的词条被清空", '"平均备货天数", "备货天数", "备货时长", "备货时间", "备货", ', "", "test_rules"),
    ("src/askdata/rules.py", "「除了圣保罗 2018 年」又当成只看圣保罗", "end = next((i for i in range(m.start(), m.end()) if used[i]), m.end())", "end = m.end()", "test_rules"),
    ("src/askdata/rules.py", "「里约以外」当成只看里约", 'claim(m.start() - len(place), m.end(), "no_data", "exclude")', "pass", "test_rules"),
    ("src/askdata/rules.py", "「订单最多的州的准时率」只答一半", "    if two_steps(hits, text, words):", "    if False:", "test_rules"),
    ("src/askdata/rules.py", "「圣保罗和南部」说成没有订单", "    if mixed_places(hits, text):", "    if False:", "test_rules"),
    ("src/askdata/rules.py", "「加起来」还是拆开给", "        if len(values) > 1 and dim not in by and not together:", "        if len(values) > 1 and dim not in by:", "test_rules"),
    ("config/words.json", "「还没送到的订单」给成全部订单", '"id": "undelivered"', '"id": "undelivered", "yields": true', "test_rules"),
    ("web/src/engine.js", "网页上「除了圣保罗 2018 年」又当成只看圣保罗", "while (end < m.index + m[0].length && !used[end]) end += 1;", "end = m.index + m[0].length;", "test_parity"),
    ("scripts/run_eval.py", "倒出来的整行订单原样存盘", "if any(isinstance(v, str) and RECORD_ID.fullmatch(v) for row in rows for v in row):", "if False:", "test_sql"),
    ("src/askdata/sqlgen.py", "后台丢掉商品类别筛选", 'if intent["categories"]:', "if False:", "test_sql"),
    ("sql/03_fact_orders.sql", "把收货州换成卖家所在州", "ON s.state = c.customer_state", "ON s.state = coalesce((SELECT max(x.seller_state) FROM raw_sellers x, item_totals y WHERE x.seller_id = y.main_seller AND y.order_id = o.order_id), c.customer_state)", "test_mart"),
    ("src/askdata/answer.py", "和上一段比时多算一个月", "end = start + months - 1", "end = start + months", "test_answer"),
    ("src/askdata/answer.py", "2018 年 9 月以后数据不全也不提醒", 'if any(b > data["full_to"] for _, b in intent["periods"]):', "if False:", "test_answer"),
    ("src/askdata/answer.py", "占全国的份额算反", "share = fixed(value / old * 100, 1)", "share = fixed(old / value * 100, 1)", "test_parity"),
    ("src/askdata/timewords.py", "「2017 年 3 月到 2018 年 3 月」只算头一个月", 'periods.append((here[0], there[1]))', "periods.append(here)", "test_time"),
    ("README.md", "说明里的数字被手改", None, None, "test_docs"),
    ("research/cells.json", "调研少了一处出处", None, None, "test_docs"),
]


def break_it(folder, case):
    path, _, old, new, _ = case
    file = folder / path
    text = file.read_text(encoding="utf-8")
    if path == "README.md":
        broken = re.sub(r"\*\*(\d+)\*\*|(\d+) 道", lambda m: m.group(0).replace(m.group(1) or m.group(2), "99"), text, count=1)
    elif path.endswith("cells.json"):
        table = json.loads(text)
        table["cells"][5]["sources"] = []
        broken = json.dumps(table, indent=1, ensure_ascii=False) + "\n"
    else:
        if text.count(old) < 1:
            raise SystemExit(f"找不到要改的地方：{path} {old[:60]}")
        broken = text.replace(old, new, 1)
    assert broken != text, case[1]
    file.write_text(broken, encoding="utf-8", newline="\n")


def copy_repo(folder, results):
    """复制一份。结果文件用开跑前的样子，和说明文档对得上；不然文档测试本来就会红，不算抓到。"""
    skip = shutil.ignore_patterns(".git", "raw", "*.duckdb", "*.duckdb.wal", "__pycache__", ".pytest_cache", "tmp", "node_modules")
    shutil.copytree(ROOT, folder, ignore=skip, dirs_exist_ok=True)
    (folder / "results" / TARGET.name).write_text(results, encoding="utf-8", newline="\n")


def run_tests(folder, names):
    files = [f"tests/{n}.py" for n in names.split()]
    done = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *files], cwd=folder,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    failed = re.search(r"(?:FAILED|ERROR) (tests/\w+\.py(?:::\w+)?)", done.stdout)
    return done.returncode, failed.group(1) if failed else ""


def count_tests():
    done = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return int(re.search(r"(\d+) tests? collected", done.stdout).group(1))


def main():
    tests = count_tests()
    before = json.dumps({**json.loads(TARGET.read_text(encoding="utf-8")), "tests": tests}, indent=1, ensure_ascii=False) + "\n"
    TARGET.write_text(before, encoding="utf-8", newline="\n")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build_docs.py")], cwd=ROOT, check=True, capture_output=True)
    rows = json.loads(before)["rows"]
    done = {r["what"] for r in rows if r["caught"]}
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp) / "repo"
        copy_repo(folder, before)
        code, by = run_tests(folder, " ".join(p.stem for p in sorted((ROOT / "tests").glob("test_*.py"))))
    if code:
        raise SystemExit(f"没改过的副本就没通过测试：{by}")
    print("没改过的副本全部通过", flush=True)
    rows = [r for r in rows if r["what"] in done and any(c[1] == r["what"] for c in CASES)]
    for case in CASES:
        path, what, _, _, names = case
        if what in done:
            continue
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "repo"
            copy_repo(folder, before)
            break_it(folder, case)
            code, by = run_tests(folder, names)
        rows.append({"file": path, "what": what, "caught": code == 1, "by": by})
        print("抓到" if code == 1 else "漏了", what, by, flush=True)
        order = {c[1]: i for i, c in enumerate(CASES)}
        rows.sort(key=lambda r: order[r["what"]])
        out = {"tests": tests, "unchanged_copy_passes": True, "total": len(rows), "caught": sum(r["caught"] for r in rows), "rows": rows}
        TARGET.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    out = {"tests": tests, "unchanged_copy_passes": True, "total": len(rows), "caught": sum(r["caught"] for r in rows), "rows": rows}
    TARGET.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(out["caught"], "/", out["total"], "，测试共", out["tests"], "个")


if __name__ == "__main__":
    main()
