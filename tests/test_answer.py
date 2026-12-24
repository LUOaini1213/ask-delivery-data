"""答案的写法、提醒，和对大模型那句解读的核对。"""
import pytest

from askdata import answer, approaches, mart, rules


@pytest.fixture(scope="module")
def con():
    return mart.open_daily()


def ask(con, question):
    return answer.respond(con, rules.parse(question), rules.language(question))


def test_a_plain_answer_carries_everything(con):
    got = ask(con, "2018 年 5 月圣保罗的准时率")
    assert "95.7%（4.3% 晚到）" in got["sentence"] and "3,138 单" in got["sentence"] and "93.4%" in got["sentence"]
    assert "圣保罗州" in got["sentence"] and "2018 年 5 月" in got["sentence"]
    assert got["definitions"][0]["text"].startswith("已签收的订单里")
    assert "state IN ('SP')" in got["sql"] and got["reference_sql"] and got["notes"] == []


def test_english_question_gets_an_english_answer(con):
    got = ask(con, "Which region had the lowest freight per order in 2017?")
    assert got["sentence"].startswith("Freight per order, 2017: lowest is Southeast (R$19.50)")


def test_small_samples_and_incomplete_years_are_flagged(con):
    assert any("不到 30 个" in n for n in ask(con, "2018 年 5 月罗赖马的准时率")["notes"])
    assert any("只完整到 8 月" in n for n in ask(con, "2018 年的订单数")["notes"])
    assert any("2016 年的数据不全" in n for n in ask(con, "一共有多少订单")["notes"])


def test_incomplete_months_are_not_called_the_lowest(con):
    """2018 年 9 月只有 16 单，不能拿它当「最少的月份」。"""
    got = ask(con, "2018 年每个月的订单数")
    assert "2018 年 6 月（6,167 单）" in got["sentence"] and "9 月（" not in got["sentence"]


def test_empty_range_says_no_data(con):
    assert ask(con, "2016 年 11 月的订单数")["kind"] == "no_data"


@pytest.mark.parametrize("value, digits, want", [(0.05, 1, "0.1"), (2.25, 1, "2.3"), (1234.5, 0, "1,235"), (-0.04, 1, "0.0"), (-1.25, 1, "-1.3"), (999.995, 2, "1,000.00")])
def test_rounding_is_half_up(value, digits, want):
    assert answer.fixed(value, digits) == want


FACTS = ["2018 年 5 月，圣保罗州的准时率是 95.7%（4.3% 晚到），按 3,138 单算", "同期全国是 93.4%，这里高 2.3 个百分点"]


@pytest.mark.parametrize("text, problem", [
    ("2018 年 5 月圣保罗州准时率 95.7%，比全国高 2.3 个百分点。", None),
    ("2018 年 5 月圣保罗州准时率 95.7%，按 3138 单算。", None),
    ("圣保罗州准时率 96%，比全国高。", "数字"),
    ("圣保罗州准时率 95.7%，比全国高 2.5%。", "数字"),
    ("圣保罗州准时率 95.7%，低于全国的 93.4%。", "方向"),
    ("里约热内卢州准时率 95.7%。", "地名"),
    ("", "空的"),
])
def test_model_sentences_are_checked(text, problem):
    got = approaches.sentence_problem(text, FACTS, "zh")
    assert (got is None) if problem is None else (got is not None and got.startswith(problem)), got


def test_a_bad_model_sentence_is_replaced(monkeypatch, con):
    row = ask(con, "2018 年 5 月圣保罗的准时率")
    monkeypatch.setattr(approaches.llm, "chat", lambda *a, **k: ({"sentence": "圣保罗州准时率 99.9%。"}, "", 5))
    got = approaches.explain(row, "zh")
    assert got["sentence_by"] == "program" and got["sentence"] == row["sentence"] and "99.9" in got["sentence_problem"]
    monkeypatch.setattr(approaches.llm, "chat", lambda *a, **k: ({"sentence": "圣保罗州准时率 95.7%。"}, "", 5))
    assert approaches.explain(row, "zh")["sentence_by"] == "model"
