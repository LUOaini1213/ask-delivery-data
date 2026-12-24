"""读时间：该读出来的读对，读不准的说清楚为什么，不许猜。"""
import pytest

from askdata import config, rules, timewords

CFG = config.load()


def read(question):
    return timewords.read(rules.normalise(question), CFG["words"], CFG["data"])


@pytest.mark.parametrize("question, want", [
    ("2018 年 5 月的订单数", [("2018-05-01", "2018-05-31")]),
    ("2018-05 的订单数", [("2018-05-01", "2018-05-31")]),
    ("一八年五月的订单数", [("2018-05-01", "2018-05-31")]),
    ("2017年2月", [("2017-02-01", "2017-02-28")]),
    ("2018 年 5 月 3 日", [("2018-05-03", "2018-05-03")]),
    ("2018年第二季度", [("2018-04-01", "2018-06-30")]),
    ("2017 年下半年", [("2017-07-01", "2017-12-31")]),
    ("2018 年前三个月", [("2018-01-01", "2018-03-31")]),
    ("2017年最后两个月", [("2017-11-01", "2017-12-31")]),
    ("2018 年 3 月到 6 月", [("2018-03-01", "2018-06-30")]),
    ("2018年3-6月", [("2018-03-01", "2018-06-30")]),
    ("2017 年 11 月到 2018 年 2 月", [("2017-11-01", "2018-02-28")]),
    ("2018 年 5 月和 6 月", [("2018-05-01", "2018-05-31"), ("2018-06-01", "2018-06-30")]),
    ("2017 年和 2018 年 5 月", [("2017-05-01", "2017-05-31"), ("2018-05-01", "2018-05-31")]),
    ("2018 年圣保罗 5 月的准时率", [("2018-05-01", "2018-05-31")]),
    ("2018 年 5 月同比", [("2017-05-01", "2017-05-31"), ("2018-05-01", "2018-05-31")]),
    ("2018 年 1 月环比", [("2017-12-01", "2017-12-31"), ("2018-01-01", "2018-01-31")]),
    ("2018 年 3 月以来", [("2018-03-01", "2018-10-17")]),
    ("2018 年以前", [("2016-09-04", "2017-12-31")]),
    ("一共有多少订单", [("2016-09-04", "2018-10-17")]),
    ("in May 2018", [("2018-05-01", "2018-05-31")]),
    ("May 5th, 2018", [("2018-05-05", "2018-05-05")]),
    ("in Q1 2018", [("2018-01-01", "2018-03-31")]),
    ("the second quarter of 2017", [("2017-04-01", "2017-06-30")]),
    ("the 2nd half of 2017", [("2017-07-01", "2017-12-31")]),
    ("the first three months of 2018", [("2018-01-01", "2018-03-31")]),
    ("from March to June 2018", [("2018-03-01", "2018-06-30")]),
    ("between March and June 2018", [("2018-03-01", "2018-06-30")]),
    ("Feb-May 2018", [("2018-02-01", "2018-05-31")]),
    ("Q1-Q2 2018", [("2018-01-01", "2018-06-30")]),
    ("May and June 2018", [("2018-05-01", "2018-05-31"), ("2018-06-01", "2018-06-30")]),
    ("since March 2018", [("2018-03-01", "2018-10-17")]),
])
def test_clear_periods(question, want):
    found = read(question)
    assert found["problem"] is None
    assert [tuple(p) for p in found["periods"]] == want


@pytest.mark.parametrize("question, problem", [
    ("圣保罗的准时率", "none"), ("on-time rate in Bahia", "none"),
    ("5 月的准时率", "no_year"), ("the on-time rate in May?", "no_year"),
    ("最近的准时率", "relative"), ("上个月的订单数", "relative"), ("orders last month", "relative"),
    ("2017 年年底的订单数", "season"), ("Black Friday 2017 orders", "season"), ("early 2018 orders", "season"),
    ("2019 年 5 月的订单数", "outside"), ("orders in 2025", "outside"),
])
def test_unclear_periods_are_not_guessed(question, problem):
    found = read(question)
    assert found["periods"] == []
    assert found["problem"] == problem


def test_the_word_may_is_not_always_a_month():
    assert read("What may be the on-time rate?")["problem"] == "none"
    assert read("What was the rate in May 2018?")["periods"] == [("2018-05-01", "2018-05-31")]


def test_half_understood_period_asks_instead_of_using_the_whole_year():
    for question in ("2018 年 6 月中旬的订单数", "orders at the end of March 2018", "2017 年第 32 周的订单数"):
        got = rules.parse(question)
        assert got["kind"] == "ask" and "time" in got["missing"], question


def test_impossible_date_is_not_accepted():
    assert read("2018-02-30 的订单数")["periods"] == []
