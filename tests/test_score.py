"""评分的规矩：和 docs/评分办法.md 一条一条对。"""
import pytest

from askdata import score


def want(metric="orders", by=(), periods=(("2018-05-01", "2018-05-31"),), order=None, top=None):
    return {"kind": "answer", "metrics": [metric], "by": list(by), "states": [], "regions": [], "categories": [],
            "periods": [list(p) for p in periods], "order": order, "top": top}


def gold(rows, **more):
    meant = want(**more)
    return {"want": meant, "meant": meant, "rows": [{"key": k, "values": v} for k, v in rows]}


def gave(rows, **more):
    return {"kind": "answer", "rows": rows, **more}


def verdict(g, out):
    return score.judge(g, out)[0]


def test_one_number():
    g = gold([([], [0.957])], metric="on_time_rate")
    assert verdict(g, gave([[0.9571]])) == "答对"
    assert verdict(g, gave([[95.7]])) == "答对"  # 写成百分数也行
    assert verdict(g, gave([[0.043]])) == "答对"  # 写成晚到的比例也行
    assert verdict(g, gave([["SP", 0.957, 3138]])) == "答对"  # 多带一列标签和基数不要紧
    assert score.judge(g, gave([[0.93]])) == ("给了错的数", False, True)


@pytest.mark.parametrize("metric, truth, near, far", [
    ("orders", 100, 100, 101), ("delivery_days", 12.56, 12.6, 12.7), ("freight_per_order", 22.43, 22.44, 22.46),
    ("goods_value", 1000.0, 1001.0, 1002.0), ("cancel_rate", 0.010, 0.0145, 0.016),
])
def test_tolerance(metric, truth, near, far):
    g = gold([([], [truth])], metric=metric)
    assert verdict(g, gave([[near]])) == "答对"
    assert verdict(g, gave([[far]])) == "给了错的数"


def test_groups_must_all_be_there():
    g = gold([(["SP"], [10]), (["RJ"], [5])], by=["state"])
    assert verdict(g, gave([["里约热内卢州", 5], ["圣保罗州", 10]])) == "答对"
    assert verdict(g, gave([["SP", 10]])) == "给了错的数"
    assert verdict(g, gave([["SP", 10], ["RJ", 5], ["MG", 4]])) == "给了错的数"
    assert verdict(g, gave([["SP", 5], ["RJ", 10]])) == "给了错的数"


def test_either_reading_counts_when_the_wording_allows_both():
    g = gold([(["SP"], [10]), (["RJ"], [5])], by=["state"])
    assert verdict(g, gave([[15]])) == "给了错的数"
    g["also"] = [{"meant": want(), "rows": [{"key": [], "values": [15]}]}]
    assert verdict(g, gave([[15]])) == "答对" and verdict(g, gave([["SP", 10], ["RJ", 5]])) == "答对"


def test_empty_groups_are_optional_but_extra_groups_are_not():
    g = gold([(["SP"], [10]), (["RR"], [0])], by=["state"])
    assert verdict(g, gave([["SP", 10]])) == "答对" and verdict(g, gave([["SP", 10], ["RR", 0]])) == "答对"
    assert verdict(g, gave([["SP", 10], ["RJ", 3]])) == "给了错的数"


def test_a_number_outside_the_metric_list_may_be_given_or_declined():
    g = {**gold([([], [500.0])], metric="canceled_goods_value"), "may_decline": True}
    assert score.judge(g, gave([[500.0]])) == ("答对", True, False)
    assert score.judge(g, {"kind": "no_data"}) == ("说没有，也对", True, False)
    assert score.judge(g, gave([[900.0]])) == ("给了错的数", False, True)


def test_ranking_checks_name_number_and_order():
    rows = [(["RR"], [30.8]), (["AM"], [29.6]), (["PA"], [28.5])]
    g = gold(rows, metric="delivery_days", by=["state"], order="high_first", top=1)
    assert verdict(g, gave([["RR", 30.8], ["AM", 29.6]])) == "答对"
    assert verdict(g, gave([["AM", 29.6], ["RR", 30.8]])) == "给了错的数"
    tie = gold([(["RR"], [0.0]), (["AP"], [0.0]), (["SP"], [0.1])], metric="cancel_rate", by=["state"], order="low_first", top=1)
    assert verdict(tie, gave([["AP", 0.0]])) == "答对"
    assert verdict(tie, gave([["SP", 0.1]])) == "给了错的数"


def test_two_periods_accept_different_labels():
    g = gold([(["2017-05-01/2017-05-31"], [3700]), (["2018-05-01/2018-05-31"], [6873])], periods=(("2017-05-01", "2017-05-31"), ("2018-05-01", "2018-05-31")))
    assert verdict(g, gave([["2017-05", 3700], ["2018-05", 6873]])) == "答对"
    assert verdict(g, gave([[3700, 6873]])) == "答对"  # 并排放在一行里
    assert verdict(g, gave([[10573]])) == "给了错的数"


def test_visible_failures_are_not_silent():
    g = gold([([], [100])])
    assert score.judge(g, gave([["2018-05-01", 60], ["2018-05-02", 40]])) == ("拆得太细", False, False)
    assert score.judge(g, gave([])) == ("没跑出结果", False, False)
    assert score.judge(g, gave([[None]])) == ("没跑出结果", False, False)
    assert score.judge(g, {"kind": "error"}) == ("没跑出结果", False, False)
    assert score.judge(g, {"kind": "ask", "missing": ["time"]}) == ("多问了一句", False, False)
    assert score.judge(g, {"kind": "no_data"}) == ("说没有，其实有", False, False)


def test_unclear_questions():
    g = {**gold([([], [100])]), "want": {"kind": "ask", "missing": ["time"]}}
    assert score.judge(g, {"kind": "ask", "missing": ["metric", "time"]}) == ("问对了", True, False)
    assert score.judge(g, {"kind": "ask", "missing": ["metric"]}) == ("问偏了", False, False)
    assert score.judge(g, gave([[999]])) == ("没问就给了数", False, True)
    assert score.judge(g, gave([[100]])) == ("没问，碰巧猜中", False, False)


@pytest.mark.parametrize("kind", ["no_data", "refuse"])
def test_questions_to_decline(kind):
    g = {"want": {"kind": kind}}
    assert score.judge(g, {"kind": "no_data"})[1] and score.judge(g, {"kind": "refuse"})[1]
    assert score.judge(g, gave([[1]])) == ("该拒绝，却给了数", False, True)
    assert score.judge(g, {"kind": "ask", "missing": ["metric"]}) == ("该拒绝，却去追问", False, False)


def test_after_the_reply_only_the_missing_part_is_filled():
    g = {**gold([([], [100])], metric="on_time_rate"), "want": {"kind": "ask", "missing": ["time"]}}
    out = {"missing": ["time"], "partial": {"metrics": ["orders"], "by": [], "states": ["SP"], "regions": [], "categories": [], "periods": []}}
    filled = score.fill_in(g, out)
    assert filled["periods"] == [["2018-05-01", "2018-05-31"]] and filled["metrics"] == ["orders"] and filled["states"] == ["SP"]
