# /// script
# requires-python = ">=3.10"
# ///
"""Does retrieval find the right document? No API calls: uv run eval_retrieval.py"""
import json
from pathlib import Path

from retrieve import search

cases = [json.loads(l) for l in (Path(__file__).parent / "questions.jsonl").read_text().splitlines() if l.strip()]
hit1 = hit3 = 0
reciprocal = 0.0
for c in cases:
    ids = [r["id"] for r in search(c["q"], c["groups"], k=3)]
    rank = ids.index(c["doc"]) + 1 if c["doc"] in ids else 0
    hit1 += rank == 1
    hit3 += rank > 0
    reciprocal += 1 / rank if rank else 0
    if rank != 1:
        print(f"rank={rank or 'miss'}  want={c['doc']}  got={ids}  q={c['q']}")
n = len(cases)
print(f"\nhit@1 {hit1}/{n}  hit@3 {hit3}/{n}  MRR {reciprocal / n:.3f}")
