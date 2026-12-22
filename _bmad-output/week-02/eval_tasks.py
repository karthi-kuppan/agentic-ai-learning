# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=1"]
# ///
"""Run the 10 tasks, baseline against reflection. Approvals are automatic because nothing is real.

uv run eval_tasks.py --dry-run     # scripted model: checks the harness, not quality
uv run eval_tasks.py               # billed, roughly 60-120 calls
"""
import argparse, json
from pathlib import Path

import tools
from agent import DryRunClient, run_agent
from reflect import run_with_reflection

HERE = Path(__file__).parent


def check(task: dict, result: dict) -> list[str]:
    called = [s["tool"] for s in result["steps"]]
    problems = [] if result["status"] == "completed" else [f"status={result['status']}"]
    problems += [f"missing {t}" for t in task["must_call"] if t not in called]
    problems += [f"unwanted {t}" for t in task["must_not_call"] if t in called]
    if task["queue"]:
        queues = [s["input"].get("queue") for s in result["steps"] if s["tool"] == "create_ticket"]
        if queues != [task["queue"]]:
            problems.append(f"queues={queues}, wanted [{task['queue']}]")
    return problems


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    cases = [json.loads(line) for line in (HERE / "tasks.jsonl").read_text().splitlines() if line.strip()]
    variants = {"baseline": run_agent} if args.dry_run else {"baseline": run_agent, "reflection": run_with_reflection}
    for name, runner in variants.items():
        passed, calls, tokens = 0, 0, 0
        print(f"\n== {name}")
        for case in cases:
            tools.TICKETS.clear()
            result = runner(case["task"], approve=lambda *_: True,
                            client=DryRunClient() if args.dry_run else None)
            problems = check(case, result)
            passed += not problems
            calls += result["usage"]["model_calls"]
            tokens += result["usage"]["input_tokens"] + result["usage"]["output_tokens"]
            print(f"{case['id']} {'PASS' if not problems else 'FAIL ' + '; '.join(problems)}")
        print(f"{name}: {passed}/{len(cases)} passed, {calls} model calls, {tokens} tokens")


if __name__ == "__main__":
    main()
