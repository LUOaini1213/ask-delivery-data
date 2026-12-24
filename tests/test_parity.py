"""网页（JavaScript）和后台（Python）必须给出一样的答案。"""
import datetime
import json
import random
import subprocess

import pytest
from conftest import ROOT

from askdata import answer, config, cube, mart, rules

RANDOM = 300
SETS = [ROOT / "eval" / f"{name}_questions.jsonl" for name in ("dev", "dev2", "test", "test2")]
MORE = (ROOT / "tests" / "questions.txt").read_text(encoding="utf-8").splitlines()


def all_questions():
    found = [q for q in MORE if q.strip()]
    for path in SETS:
        if path.exists():
            found += [json.loads(line)["question"] for line in path.read_text(encoding="utf-8").splitlines()]
    return list(dict.fromkeys(found))  # 两套考题里有一句一模一样的，只算一次


def random_intents(count):
    """随机搭配指标、分组、筛选和时间，把词典问不到的组合也比一遍。"""
    rng, cfg = random.Random(5), config.load()
    pick = lambda kind, most: rng.sample([r["id"] for r in cfg[kind]], rng.randint(0, most)) if rng.random() < 0.5 else []
    out = []
    for _ in range(count):
        periods = []
        for _ in range(rng.choice([1, 1, 1, 2, 3])):
            days = sorted(rng.sample(range(774), 2))
            periods.append([str(datetime.date(2016, 9, 4) + datetime.timedelta(d)) for d in days])
        out.append({"lang": rng.choice(["zh", "en"]), "intent": {
            "metrics": rng.sample([m["id"] for m in cfg["metrics"]], rng.randint(1, 3)),
            "by": rng.sample([d["id"] for d in cfg["dims"]], rng.randint(0, 2)),
            "states": pick("states", 4), "regions": pick("regions", 2), "categories": pick("categories", 3),
            "periods": periods, "order": rng.choice([None, "high_first", "low_first"]), "top": rng.choice([1, 3, 7])}})
    return out


@pytest.fixture(scope="module")
def both(tmp_path_factory):
    con = mart.open_daily()
    packed = tmp_path_factory.mktemp("cube") / "daily.bin.gz"
    packed.write_bytes(cube.pack(con))
    questions, intents = all_questions(), random_intents(RANDOM)
    body = {"config": config.load(), "cube": str(packed), "questions": questions, "intents": intents}
    done = subprocess.run(["node", str(ROOT / "tests" / "run_engine.js")], input=json.dumps(body), capture_output=True,
                          text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    return con, questions, intents, json.loads(done.stdout)


def same(ours, theirs, where):
    """逐项比。小数允许最后几位不同，别的必须一样。"""
    if isinstance(ours, float) or isinstance(theirs, float):
        assert ours is not None and theirs is not None, where
        assert abs(ours - theirs) <= 1e-6 * max(1.0, abs(ours)), f"{where}: {ours} != {theirs}"
    elif isinstance(ours, dict):
        assert set(ours) == set(theirs), f"{where}: {set(ours) ^ set(theirs)}"
        for k in ours:
            same(ours[k], theirs[k], f"{where}.{k}")
    elif isinstance(ours, (list, tuple)):
        assert len(ours) == len(theirs), f"{where}: {ours} != {theirs}"
        for i, (a, b) in enumerate(zip(ours, theirs)):
            same(a, b, f"{where}[{i}]")
    else:
        assert ours == theirs, f"{where}: {ours!r} != {theirs!r}"


def test_same_reading_and_same_answer(both):
    con, questions, _, theirs = both
    assert len(questions) >= 80
    for q, js in zip(questions, theirs["questions"]):
        parsed = rules.parse(q)
        same(json.loads(json.dumps(parsed)), js["parsed"], q)
        if parsed["kind"] == "answer":
            same(answer.respond(con, parsed, rules.language(q)), js["answer"], q)


def test_same_answer_for_random_requests(both):
    con, _, intents, theirs = both
    for item, js in zip(intents, theirs["intents"]):
        same(answer.respond(con, item["intent"], item["lang"]), js, json.dumps(item, ensure_ascii=False))
