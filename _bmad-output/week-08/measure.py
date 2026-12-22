# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=1"]
# ///
"""Cost and latency per COMPLETED task, for several variants.

  uv run measure.py --dry-run                 # scripted model: checks plumbing, numbers are meaningless
  uv run measure.py --variants baseline,cached --max-usd 0.50     # real, billed

A task is completed when the ticket queue (or the absence of a ticket) matches tasks.jsonl.
Tickets go to a throwaway database and are auto-approved.
"""
import argparse
import csv
import json
import statistics
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "week-07"))
import helpdesk

# A stable block long enough to be worth caching (and above the 512-token minimum of the 5.5 models).
HANDBOOK = """
Help desk handbook.
Severity: high means customers, money, security or data may be affected now. Medium means a team is blocked
with no workaround. Low means a request or an annoyance with a workaround.
Incidents: when in doubt, use the incidents queue. Never ask the reporter to prove an incident before filing it.
Suspected data exposure between users is always incidents with priority high, even if service status is healthy.
Duplicate or missing payments are always incidents with priority high.
cicd: builds, pipelines, caches, runners and deploys to non-production environments. A production deploy that is
harming customers is an incident, not a cicd ticket.
access: permissions, accounts and sign-in. Name the system and the data owner in the summary.
platform: clusters, namespaces, resource limits, message queues, dashboards and performance that is not yet
harming customers.
Summaries: one line, what is wrong and where, no personal data, no secrets, no speculation about causes.
Status checks: a healthy status does not rule out a problem a user reports. Say what the status shows and what it
does not show.
Runbooks: quote the runbook identifier you relied on. If no runbook applies, say so plainly.
Questions: if the user asks only for information, do not open a ticket.
""" * 3

SYSTEM = helpdesk.SYSTEM + "\n" + HANDBOOK

VARIANTS = {
    "baseline": {"model": helpdesk.DEFAULT_MODEL, "cache": False, "effort": "medium", "route": False},
    "cached": {"model": helpdesk.DEFAULT_MODEL, "cache": True, "effort": "medium", "route": False},
    "cached-low": {"model": helpdesk.DEFAULT_MODEL, "cache": True, "effort": "low", "route": False},
    "small": {"model": "claude-haiku-5-5", "cache": True, "effort": "low", "route": False},
    "routed": {"model": helpdesk.DEFAULT_MODEL, "cache": True, "effort": "low", "route": True},
}
# Deliberately crude: a router you can read and test. Anything that smells of harm stays on the larger model.
RISKY = ("error", "payment", "users", "leak", "security", "slow", "data", "orders", "down")


def pick_model(v, task):
    if v["route"] and not any(w in task.lower() for w in RISKY):
        return "claude-haiku-5-5"
    return v["model"]


def run_task(client, v, task, db_path, run_key):
    model = pick_model(v, task)
    messages = [{"role": "user", "content": task}]
    total = {"input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": 0,
             "cache_read_input_tokens": 0}
    cost, queues, calls, start = 0.0, [], 0, time.perf_counter()
    for _ in range(8):
        r = helpdesk.call_model(client, model=model, messages=messages, system=SYSTEM,
                                effort=v["effort"], cache=v["cache"])
        calls += 1
        for k in total:
            total[k] += r["usage"][k]
        cost += helpdesk.cost_usd(r["model"] if r["model"] in helpdesk.PRICES else model, r["usage"])
        messages.append({"role": "assistant", "content": r["content"]})
        if r["stop_reason"] != "tool_use":
            break
        results = []
        for b in (b for b in r["content"] if b["type"] == "tool_use"):
            try:
                out = helpdesk.run_tool(b["name"], b["input"], idempotency_key=f"{run_key}:{b['id']}",
                                        db_path=db_path)
                if b["name"] == "create_ticket":
                    queues.append(out["queue"])
                content, err = json.dumps(out), False
            except Exception as e:
                content, err = f"{type(e).__name__}: {e}", True
            results.append({"type": "tool_result", "tool_use_id": b["id"], "content": content, "is_error": err})
        messages.append({"role": "user", "content": results})
    return {"model": model, "queues": queues, "calls": calls, "seconds": time.perf_counter() - start,
            "cost": cost, **total}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--variants", default=",".join(VARIANTS))
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--max-usd", type=float, default=1.00, help="stop when this much has been spent")
    a = p.parse_args()
    client = None if a.dry_run else helpdesk.make_client()
    tasks = [json.loads(line) for line in (HERE / "tasks.jsonl").read_text().splitlines() if line.strip()]
    db_path = Path(tempfile.mkdtemp()) / "tickets.db"
    spent, rows, table = 0.0, [], []
    for name in a.variants.split(","):
        v, res = VARIANTS[name], []
        for n in range(a.repeat):
            for t in tasks:
                if spent >= a.max_usd:
                    sys.exit(f"budget of ${a.max_usd} reached; results so far are incomplete")
                try:
                    r = run_task(client, v, t["task"], db_path, f"{name}-{n}-{t['id']}")
                except Exception as e:  # count a failed task rather than lose the run
                    print(f"  {name} {t['id']} failed: {type(e).__name__}: {e}")
                    r = {"model": v["model"], "queues": ["error"], "calls": 0, "seconds": 0.0, "cost": 0.0,
                         "input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": 0,
                         "cache_read_input_tokens": 0}
                spent += r["cost"]
                expected = [t["ticket_queue"]] if t["ticket_queue"] else []
                r["ok"] = r["queues"] == expected
                res.append(r)
                rows.append({"variant": name, "task": t["id"], **r, "queues": "|".join(r["queues"])})
        ok = sum(r["ok"] for r in res)
        secs = sorted(r["seconds"] for r in res)
        cost = sum(r["cost"] for r in res)
        all_in = sum(r["input_tokens"] + r["cache_read_input_tokens"] + r["cache_creation_input_tokens"] for r in res)
        hit = sum(r["cache_read_input_tokens"] for r in res) / all_in if all_in else 0
        table.append(f"| {name} | {ok}/{len(res)} | {cost / ok if ok else float('nan'):.5f} | "
                     f"{statistics.median(secs):.2f} | {secs[int(0.95 * (len(secs) - 1))]:.2f} | "
                     f"{sum(r['calls'] for r in res) / len(res):.1f} | {hit:.0%} |")
    print("\n| Variant | Completed | USD per completed task | Median s | p95 s | Calls/task | Input from cache |")
    print("|---|---|---|---|---|---|---|")
    print("\n".join(table))
    print(f"\nTotal spend this run: ${spent:.4f}" + (" (dry run: invented usage)" if a.dry_run else ""))
    out = HERE / f"measure-{'dry' if a.dry_run else 'real'}-{datetime.now():%Y%m%d-%H%M%S}.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"Per-task rows: {out}")


if __name__ == "__main__":
    main()
