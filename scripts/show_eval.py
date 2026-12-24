"""把一套题的结果逐题打出来看（开发时用）。"""
import json
import sys

import _path  # noqa: F401
from askdata import score
from askdata.paths import EVAL


def main(name, only=None):
    gold = {g["id"]: g for g in json.loads((EVAL / f"{name}_gold.json").read_text(encoding="utf-8"))}
    for path in sorted((EVAL / "runs" / name).glob("*.jsonl")):
        approach = path.stem
        if only and approach != only:
            continue
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        right = wrong = 0
        lines = []
        for r in rows:
            verdict, good, silent = score.judge(gold[r["id"]], r)
            right += good
            wrong += silent
            if not good:
                lines.append(f"  {r['id']} {verdict} | {r['question'][:80]} | {r['kind']} {r.get('missing') or ''} {r.get('why') or ''} "
                             f"{json.dumps({k: v for k, v in (r.get('intent') or r.get('partial') or {}).items() if v and k != 'kind'}, ensure_ascii=False)} {(r.get('sql') or '')[:300] if approach == 'sql' else ''}")
        ms = sorted(r["ms"] for r in rows)
        print(f"== {approach}: {right}/{len(rows)} 对，{wrong} 道错但看着正常，中位耗时 {ms[len(ms) // 2]} ms")
        print("\n".join(lines))


if __name__ == "__main__":
    main(*sys.argv[1:])
