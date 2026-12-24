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
    assert "95.7%（4.3% 晚到，共 136 单）" in got["sentence"] and "3,138 单" in got["sentence"] and "93.4%" in got["sentence"]
    assert "圣保罗州" in got["sentence"] and "2018 年 5 月" in got["sentence"]
    assert got["definitions"][0]["text"].startswith("已签收的订单里")
    assert "state IN ('SP')" in got["sql"] and got["reference_sql"] and got["notes"] == []


def test_english_question_gets_an_english_answer(con):
    got = ask(con, "Which region had the lowest freight per order in 2017?")
    assert got["sentence"].startswith("Freight per order, 2017: lowest is Southeast (R$19.50)")


def test_small_samples_and_incomplete_years_are_flagged(con):
    assert any("只有 1 单，样本太少" in n for n in ask(con, "2018 年 5 月罗赖马的准时率")["notes"])
    assert any("罗赖马州 17 单" in n for n in ask(con, "2018 年上半年哪个州送得最慢")["notes"])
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


@pytest.mark.parametrize("text, problem", [
    ("2018 年 5 月圣保罗州准时率 95.7%，比全国高 2.3 个百分点。", None),
    ("2018 年 5 月圣保罗州准时率 95.7%，按 3138 单算，同期全国是 93.4%。", None),
    ("圣保罗州准时率 96%，比全国高。", "数字"),
    ("圣保罗州准时率 95.7%，比全国高 2.5%。", "数字"),
    ("圣保罗州准时率 95.7%，低于全国的 93.4%。", "方向"),
    ("里约热内卢州准时率 95.7%。", "地名"),
    ("圣保罗州 95.7%，比全国高 2.3 个百分点。", "没说清是哪个指标"),
    ("圣保罗州准时率比全国高 2.3 个百分点。", "漏了答案本身"),
    ("圣保罗州准时率 95.7%，圣保罗州平时是 93.4%。", "把全国的数"),
    ("圣保罗州准时率 95.7%，由于仓库近，比全国高 2.3 个百分点。", "说了事实里没有的关系"),
    ("圣保罗州准时率 95.7%，是全国的两倍。", "说了事实里没有的关系"),
    ("圣保罗州准时率 95.7%，显著高于全国。", "说了事实里没有的关系"),
    ("圣保罗州准时率 95.7%，在全国最高。", "事实里没有这个「最」"),
    ("", "空的"),
])
def test_model_sentences_are_checked(con, text, problem):
    got = approaches.sentence_problem(text, ask(con, "2018 年 5 月圣保罗的准时率"), "zh")
    assert (got is None) if problem is None else (got is not None and got.startswith(problem)), got


@pytest.mark.parametrize("text, problem", [
    ("Transit time for Watches and gifts was longest in April 2017 (11.4 days), against 9.4 days for all of Brazil.", None),
    ("Average transit time for watches and gifts in Brazil was 9.4 days, with a high of 11.4 days in April.", "把全国的数"),
    ("The average transit time in Brazil was 9.4 days.", "漏了答案本身"),
])
def test_national_figure_is_not_pinned_on_something_else(con, text, problem):
    row = ask(con, "Average transit time for watches and gifts by month in the first half of 2017")
    got = approaches.sentence_problem(text, row, "en")
    assert (got is None) if problem is None else (got is not None and got.startswith(problem)), got


def test_shares_also_say_how_many(con):
    assert "19.0% 晚到，共 1,328 单" in ask(con, "2018 年 3 月迟到了多少单")["sentence"]
    assert "0.35%（24 单）" in ask(con, "2018 年 5 月取消了多少单")["sentence"]
    assert "11.9% (817 reviews)" in ask(con, "Bad-review rate in May 2018")["sentence"]


def test_two_periods_and_two_places_still_get_a_sentence(con):
    got = ask(con, "2017 年 12 月和 2018 年 1 月圣保罗、里约的取消率")
    assert "2017 年 12 月，取消率最高的是里约热内卢州（0.51%）" in got["sentence"] and "2018 年 1 月，取消率最高的是里约热内卢州（1.01%）" in got["sentence"]
    assert answer.sentence([], "zh") == "结果见下面的表。"


def test_says_so_when_the_earlier_period_is_incomplete(con):
    assert "2016 年的数据不全，没有拿来比。" in ask(con, "2017 年订单增长了多少")["notes"]
    assert not any("没有拿来比" in n for n in ask(con, "2018 年 5 月的订单数")["notes"])


def test_a_tie_with_the_national_figure_is_not_an_error(con):
    row = ask(con, "2017 年哪个大区备货最慢")
    assert "东南部（3.0 天）" in row["sentence"] and "全国平均是 3.0 天" in row["sentence"]
    assert approaches.sentence_problem("2017 年平均备货天数最长的是东北部（3.1 天），其次是东南部（3.0 天），同期全国为 3.0 天。", row, "zh") is None


def test_the_winner_must_be_named(con):
    row = ask(con, "2018 年上半年哪个州送得最慢")
    assert approaches.sentence_problem("2018 年上半年平均送达天数最长的是罗赖马州，30.8 天。", row, "zh") is None
    assert approaches.sentence_problem("平均送达天数最长是 30.8 天，同期全国 13.3 天。", row, "zh").startswith("漏了答案本身")


def test_a_bad_model_sentence_is_replaced(monkeypatch, con):
    row = ask(con, "2018 年 5 月圣保罗的准时率")
    monkeypatch.setattr(approaches.llm, "chat", lambda *a, **k: ({"sentence": "圣保罗州准时率 99.9%。"}, "", 5))
    got = approaches.explain(row, "zh")
    assert got["sentence_by"] == "program" and got["sentence"] == row["sentence"] and "99.9" in got["sentence_problem"]
    monkeypatch.setattr(approaches.llm, "chat", lambda *a, **k: ({"sentence": "圣保罗州准时率 95.7%。"}, "", 5))
    assert approaches.explain(row, "zh")["sentence_by"] == "model"
