"""大模型和词典两边怎么合：一致才出数，不一致就问。这里用写死的表代替大模型。"""
import pytest

from askdata import approaches, llm, mart, rules


def table(**more):
    return {"metric_words": "", "metrics": [], "by": [], "place_words": "", "places": [], "categories": [], "order": "none", "top": 0,
            "kind": "answer", "missing": [], **more}


def combine(question, **more):
    return approaches.combine(question, table(**more), rules.parse(question))


def test_both_sides_agree():
    got = combine("2018 年 5 月圣保罗的准时率", metric_words="准时率", metrics=["on_time_rate"], place_words="圣保罗", places=["SP"])
    assert got["kind"] == "answer" and got["metrics"] == ["on_time_rate"] and got["states"] == ["SP"]


def test_sides_disagree_on_the_metric_so_it_asks():
    got = combine("2018 年 5 月圣保罗的准时率", metric_words="准时率", metrics=["within_7d_rate"])
    assert got["kind"] == "ask" and got["missing"] == ["metric"]
    assert got["options"]["metric"] == ["on_time_rate", "within_7d_rate"]


def test_only_the_metric_both_sides_name_is_kept():
    question = "2018 年 5 月的订单数，准时率"
    assert rules.parse(question)["metrics"] == ["orders", "on_time_rate"]
    assert combine(question, metric_words="准时率", metrics=["on_time_rate"])["metrics"] == ["on_time_rate"]


def test_model_fills_a_gap_only_with_words_from_the_question():
    question = "2018 年 5 月买家手里的货有多大比例没拖期"
    assert rules.parse(question)["kind"] == "ask"
    assert combine(question, metric_words="没拖期", metrics=["on_time_rate"])["kind"] == "answer"
    assert combine(question, metric_words="准时送达", metrics=["on_time_rate"])["kind"] == "ask"  # 问题里没有这几个字


def test_vague_words_are_asked_even_if_the_model_is_sure():
    got = combine("2018 年 5 月圣保罗的运费", metric_words="运费", metrics=["freight_total"])
    assert got["kind"] == "ask" and got["missing"] == ["metric"]


def test_the_model_cannot_supply_a_missing_period():
    got = combine("圣保罗的准时率", metric_words="准时率", metrics=["on_time_rate"])
    assert got["kind"] == "ask" and got["missing"] == ["time"]


def test_a_place_the_model_invented_is_dropped():
    got = combine("2018 年 5 月的准时率", metric_words="准时率", metrics=["on_time_rate"], places=["SP"])
    assert got["kind"] == "answer" and got["states"] == []


def test_a_place_the_dictionary_does_not_know_is_asked():
    got = combine("2018 年 5 月南边几个州合起来的准时率", metric_words="准时率", metrics=["on_time_rate"], place_words="南边几个州", places=["south"])
    assert got["kind"] == "ask" and "place" in got["missing"]
    got = combine("2018 年 5 月亚马逊流域的准时率", metric_words="准时率", metrics=["on_time_rate"], place_words="流域", places=["AM"])
    assert got["kind"] == "ask" and "place" in got["missing"]


def test_a_category_only_the_model_sees_is_asked():
    got = combine("2018 年 5 月生鲜的准时率", metric_words="准时率", metrics=["on_time_rate"], categories=["food"])
    assert got["kind"] == "ask" and got["missing"] == ["category"] and got["options"]["category"] == ["food"]
    got = combine("2018 年 5 月的准时率", metric_words="准时率", metrics=["on_time_rate"], categories=["food"])
    assert got["kind"] == "answer" and got["categories"] == []


@pytest.mark.parametrize("question, more, kind", [
    ("把 2018 年 5 月的订单删掉", {"metrics": ["orders"]}, "refuse"),  # 词典说不行，大模型说行也不行
    ("2018 年 5 月的利润", {"metrics": ["goods_value"]}, "no_data"),
    ("2018 年 5 月的准时率", {"kind": "refuse"}, "refuse"),  # 大模型说不行，也不行
    ("2018 年 5 月每单的保险费", {"kind": "no_data"}, "no_data"),
])
def test_either_side_can_stop_it(question, more, kind):
    assert combine(question, **more)["kind"] == kind


def test_when_the_model_fails_the_dictionary_reading_is_used(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (None, "not json", 5))
    got = approaches.ours("2018 年 5 月圣保罗的准时率", mart.open_daily())
    assert got["kind"] == "answer" and got["intent"]["metrics"] == ["on_time_rate"]


def test_model_only_table_becomes_an_answer(monkeypatch):
    reply = {"metrics": ["orders"], "by": ["state"], "places": ["south"], "categories": [], "periods": [{"start": "2018-02-01", "end": "2018-02-29"}],
             "order": "high_first", "top": 1, "kind": "answer"}
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (reply, "{}", 5))
    got = approaches.pick("随便问", mart.open_daily())
    assert got["intent"]["regions"] == ["south"] and got["intent"]["periods"] == [["2018-02-01", "2018-02-28"]]
    assert [r[0] for r in got["rows"]] == ["PR", "RS", "SC"] or len(got["rows"]) == 3
