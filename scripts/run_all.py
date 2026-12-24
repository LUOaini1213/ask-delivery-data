"""一条命令重算全部。

    python scripts/run_all.py                用存下来的大模型回答，几分钟
    python scripts/run_all.py --ask-model    让本机大模型把 60 道题重新答一遍，约一小时，结果会和第一次成绩不同
    python scripts/run_all.py --live-sources 顺便重新打开调研里的每个网址核对
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ("下载原始数据并核对哈希", ["fetch_data.py"]),
    ("建数仓，导出日汇总", ["build_mart.py"]),
    ("用独立代码核对每个指标", ["check_metrics.py"]),
    ("用独立代码算标准答案", ["make_gold.py", "test"]),
    ("给练习题算标准答案", ["make_gold.py", "dev"]),
    ("给第二套练习题算标准答案", ["make_gold.py", "dev2"]),
    ("打分", ["score_run.py", "test"]),
    ("统计解读的核对结果", ["score_sentences.py"]),
    ("查调研有没有漏出处", ["check_sources.py"]),
    ("生成网页", ["build_web.py"]),
    ("生成文档", ["build_docs.py"]),
]


def run(name, command):
    start = time.time()
    print(f"== {name}", flush=True)
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / command[0]), *command[1:]], cwd=ROOT)
    if done.returncode:
        raise SystemExit(f"{name} 没成功")
    print(f"   {time.time() - start:.0f} 秒", flush=True)


def main():
    steps = list(STEPS)
    if "--live-sources" in sys.argv:
        steps[8] = ("重新打开每个网址核对", ["check_sources.py", "--live"])
    if "--ask-model" in sys.argv:
        for name in ("words", "sql", "pick", "ours"):
            (ROOT / "eval" / "runs" / "test" / f"{name}.jsonl").unlink(missing_ok=True)
        (ROOT / "eval" / "runs" / "test" / "sentences.jsonl").unlink(missing_ok=True)
        asked = [(f"答题：{name}", ["run_eval.py", "test", name]) for name in ("words", "sql", "pick", "ours")]
        steps[6:6] = asked + [("写解读", ["run_sentences.py", "test"])]
    for name, command in steps:
        run(name, command)
    print("全部完成")


if __name__ == "__main__":
    main()
