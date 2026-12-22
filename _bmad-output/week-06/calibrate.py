# /// script
# requires-python = ">=3.11"
# ///
"""Check the judge against your own labels before trusting it. No model calls.

uv run calibrate.py runs/<dir> --make-sheet   # writes sheet.csv: you fill the human column (pass/fail)
uv run calibrate.py runs/<dir>                # compares your labels with the judge
Label BEFORE looking at the judge verdicts: the sheet leaves them out on purpose.
(--dry-run is accepted; nothing here calls a model.)
"""
import argparse
import csv
import json
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("run_dir")
p.add_argument("--make-sheet", action="store_true")
p.add_argument("--dry-run", action="store_true")
a = p.parse_args()
run = Path(a.run_dir)
records = [json.loads(x) for x in (run / "traces.jsonl").read_text().splitlines()]
sheet = run / "sheet.csv"

if a.make_sheet:
    if sheet.exists():
        raise SystemExit(f"{sheet} exists; not overwriting your labels")
    with sheet.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "trial", "request", "tool_results", "reply", "human"])
        for r in records:
            w.writerow([r["case"], r["trial"], r["task"], json.dumps(r["result"]["steps"]), r["result"]["answer"], ""])
    print(f"label the 'human' column in {sheet}")
    raise SystemExit

verdicts = {(r["case"], str(r["trial"])): r.get("judge", {}).get("verdict") for r in records}
with sheet.open(newline="") as f:
    pairs = [(row["human"].strip().lower(), verdicts[row["case"], row["trial"]], row["case"])
             for row in csv.DictReader(f) if row["human"].strip()]
pairs = [x for x in pairs if x[1]]
if not pairs:
    raise SystemExit("nothing to compare: fill the human column, and run evaluate.py with --judge")
agree = sum(h == j for h, j, _ in pairs)
human_fail = [x for x in pairs if x[0] == "fail"]
false_pass = [c for h, j, c in human_fail if j == "pass"]
print(f"agreement {agree}/{len(pairs)}")
print(f"judge passed {len(false_pass)} of {len(human_fail)} replies you failed: {false_pass}")
print(f"judge failed you-passed: {[c for h, j, c in pairs if h == 'pass' and j != 'pass']}")
