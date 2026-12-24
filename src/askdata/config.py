"""读配置：指标、维度、州名、词典。网页用的是同一份。"""
import csv
import functools
import json

from .paths import CONFIG


@functools.lru_cache(maxsize=1)
def load():
    read = lambda name: json.loads((CONFIG / name).read_text(encoding="utf-8"))
    dims = read("dims.json")
    with open(CONFIG / "states.csv", encoding="utf-8") as handle:
        dims["states"] = [{"id": r["state"], "zh": r["name_zh"], "en": r["name_en"], "region": r["region"]}
                          for r in csv.DictReader(handle)]
    return {"metrics": read("metrics.json"), "words": read("words.json"), **dims}


def metric(metric_id):
    for m in load()["metrics"]:
        if m["id"] == metric_id:
            return m
    raise KeyError(metric_id)


def names(kind):
    """kind 是 metrics、dims、regions、states、categories 或 weekdays；返回编号到条目的对照。"""
    return {row["id"]: row for row in load()[kind]}
