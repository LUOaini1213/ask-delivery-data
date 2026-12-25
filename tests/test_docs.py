"""说明文档、调研出处、网页和公开文字的检查。"""
import json
import re
import subprocess
import sys

import check_sources
import pytest
from conftest import ROOT

from askdata import config, rules


def test_documents_match_the_results():
    done = subprocess.run([sys.executable, "scripts/build_docs.py", "--check"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("command", [["score_run.py", "test"], ["score_run.py", "test2"], ["score_run.py", "free"], ["score_run.py", "sql_ask"], ["replay.py"]])
def test_scores_can_be_recomputed_from_the_saved_answers(command):
    done = subprocess.run([sys.executable, "scripts/" + command[0], *command[1:], "--check"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert done.returncode == 0, done.stderr


def test_every_cell_of_the_comparison_has_an_official_source_and_a_date():
    table = json.loads((ROOT / "research" / "cells.json").read_text(encoding="utf-8"))
    assert check_sources.problems(table) == []
    assert len(table["cells"]) == len(table["products"]) * len(table["topics"]) == 44


@pytest.mark.parametrize("change, said", [
    (lambda c: c.update(sources=[]), "没有出处"), (lambda c: c.update(checked_on=""), "没写查看日期"),
    (lambda c: c["sources"][0].update(url="https://example.com/a"), "不是官方网址"), (lambda c: c["sources"][0].update(words=[]), "没有可核对的关键词"),
    (lambda c: c.update(text=" "), "没写内容"),
])
def test_the_source_checker_notices(change, said):
    table = json.loads((ROOT / "research" / "cells.json").read_text(encoding="utf-8"))
    change(table["cells"][0])
    assert any(said in p for p in check_sources.problems(table))


def test_the_live_check_notices_a_phrase_that_is_gone(monkeypatch):
    monkeypatch.setattr(check_sources, "page_text", lambda url: (200, check_sources.squeeze("Respects row-level security")))
    monkeypatch.setattr(check_sources.time, "sleep", lambda s: None)
    table = {"products": [], "cells": [{"product": "tableau", "topic": "x", "sources": [{"url": "u", "words": ["row-level security", "gone"]}]}]}
    assert check_sources.live(table)["bad"][0]["missing"] == ["gone"]


def test_live_check_result_is_clean():
    got = json.loads((ROOT / "results" / "sources.json").read_text(encoding="utf-8"))
    table = json.loads((ROOT / "research" / "cells.json").read_text(encoding="utf-8"))
    words = sum(len(s["words"]) for row in table["cells"] + table["products"] for s in row["sources"])
    assert got["bad"] == [] and got["keywords"] == words


def test_the_number_of_tests_in_the_readme_is_current():
    done = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    count = int(re.search(r"(\d+) tests? collected", done.stdout).group(1))
    assert json.loads((ROOT / "results" / "broken_on_purpose.json").read_text(encoding="utf-8"))["tests"] == count


def test_every_example_in_the_user_guide_works():
    """手册「怎么问」那张表里的每一句，都要能直接得到答案。"""
    text = (ROOT / "docs" / "使用手册.md").read_text(encoding="utf-8")
    table = text.split("## 怎么问")[1].split("能查的数有")[0]
    asked = [q.strip() for line in table.splitlines() if line.startswith("| ") and "可以这样问" not in line for q in line.split("|")[2].split("；")]
    assert len(asked) >= 7
    for q in asked:
        assert rules.parse(q)["kind"] == "answer", q


def public_files():
    listed = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    names = listed.stdout.splitlines() if listed.returncode == 0 and listed.stdout else [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file()]
    return [ROOT / n for n in names if n.endswith((".md", ".py", ".js", ".cjs", ".json", ".jsonl", ".html", ".css", ".sql", ".csv", ".yml", ".txt")) and (ROOT / n).exists()]


def test_no_raw_rows_and_no_machine_paths_in_public_files():
    """原始数据里的编号是 32 位十六进制；本机路径和邮箱也不该出现。"""
    for path in public_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        if path.name not in ("raw_manifest.json", "test_docs.py"):
            assert not re.search(r"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])", text), path
        assert not re.search(r"[A-Z]:[\\/]+Users[\\/]", text) or path.name == "test_docs.py", path
        assert not re.search(r"[\w.]+@(?!v\d)[\w-]+\.(?:com|edu|sg|cn)\b", text) or path.name == "test_docs.py", path


def test_page_is_built_from_the_current_sources():
    """网页里嵌的代码、词典和口径，要和仓里现在的一样。"""
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    for name in ("engine.js", "cube.js", "app.js"):
        assert (ROOT / "web" / "src" / name).read_text(encoding="utf-8").replace("</", "<\\/") in page, name
    inside = json.loads(re.search(r'<script id="config" type="application/json">(.*?)</script>', page, re.S).group(1).replace("<\\/", "</"))
    assert inside == json.loads(json.dumps(config.load()))
    # 页面不联网：除了「说明」里的数据来源和许可两个网址，不能再有别的
    for url in ("https://github.com/olist/work-at-olist-data", "https://creativecommons.org/licenses/by-nc-sa/4.0/"):
        assert page.count(url) == 2, url  # 中文一处，英文一处
        page = page.replace(url, "")
    assert "http://" not in re.sub(r"http://www\.w3\.org/\S+", "", page) and "https://" not in page


FOUR = ("words", "sql", "pick", "ours")


@pytest.mark.parametrize("name, size, approaches", [("test", 60, (*FOUR, "sql_ask")), ("test2", 40, (*FOUR, "sql_ask")), ("free", 40, ("words", "sql_ask", "ours"))])
def test_every_test_question_was_answered_exactly_once(name, size, approaches):
    asked = {r["id"]: r["question"] for r in map(json.loads, (ROOT / "eval" / f"{name}_questions.jsonl").read_text(encoding="utf-8").splitlines())}
    assert len(asked) == size and all(q.strip() for q in asked.values())
    for approach in approaches:
        rows = [json.loads(line) for line in (ROOT / "eval" / "runs" / name / f"{approach}.jsonl").read_text(encoding="utf-8").splitlines()]
        assert len(rows) == size and {r["id"]: r["question"] for r in rows} == asked, approach
