"""一条命令重算全部。

    python scripts/run_all.py                用存下来的大模型回答，几分钟
    python scripts/run_all.py --ask-model    另外让本机大模型把第一次考试的 60 道题重新答一遍，约半小时。
                                             只把新成绩打印出来，不动第一次的记录
    python scripts/run_all.py --live-sources 顺便重新打开调研里的每个网址核对
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def steps():
    yield "下载原始数据并核对哈希", ["fetch_data.py"]
    yield "建数仓，导出日汇总", ["build_mart.py"]
    yield "用独立代码核对每个指标", ["check_metrics.py"]
    for name in ("dev", "dev2", "test", "test2", "free"):
        yield f"用独立代码算标准答案：{name}", ["make_gold.py", name]
    for name in ("test", "test2"):
        yield f"打分：{name}", ["score_run.py", name]
        yield f"统计解读的核对结果：{name}", ["score_sentences.py", name]
    yield "打分：复核时随口问的 40 句", ["score_run.py", "free"]
    yield "打分：直接写 SQL、但允许追问", ["score_run.py", "sql_ask"]
    yield "看过考题以后改了系统，同一套题重算一遍（不算成绩）", ["replay.py"]
    if "--live-sources" in sys.argv:
        yield "重新打开每个网址核对", ["check_sources.py", "--live"]
    else:
        yield "查调研有没有漏出处", ["check_sources.py"]
    yield "生成网页", ["build_web.py"]
    yield "生成文档", ["build_docs.py"]
    if "--ask-model" in sys.argv:
        for approach in ("words", "sql", "pick", "ours"):
            yield f"重新答题：{approach}", ["run_eval.py", "again", approach]
        yield "给重新答的打分", ["score_run.py", "again"]


def main():
    for name, command in steps():
        start = time.time()
        print(f"== {name}", flush=True)
        done = subprocess.run([sys.executable, str(ROOT / "scripts" / command[0]), *command[1:]], cwd=ROOT)
        if done.returncode:
            raise SystemExit(f"{name} 没成功")
        print(f"   {time.time() - start:.0f} 秒", flush=True)
    print("全部完成")


if __name__ == "__main__":
    main()
