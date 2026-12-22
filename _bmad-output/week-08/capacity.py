"""What breaks first at N times the load? Edit the assumptions, then: python3 capacity.py [--scale 10]

All workload figures are invented. Limits are the standard Start-tier values for Claude Sonnet 5.5 and the
Start-tier monthly spend cap, checked 2026-12-20; read your own in the Console.
"""
import argparse

p = argparse.ArgumentParser()
p.add_argument("--scale", type=float, default=10)
p.add_argument("--tasks-per-day", type=float, default=60)       # ADR 001 sample volume
p.add_argument("--peak-hour-share", type=float, default=0.25)   # share of a day's tasks in the busiest hour
p.add_argument("--burst", type=float, default=3)                # busiest minute vs average minute of that hour
p.add_argument("--calls-per-task", type=float, default=4)
p.add_argument("--uncached-in", type=float, default=3000, help="uncached + cache-write tokens per call")
p.add_argument("--cached-in", type=float, default=0, help="cache-read tokens per call")
p.add_argument("--out", type=float, default=300, help="output tokens per call")
p.add_argument("--ticket-share", type=float, default=0.4)
p.add_argument("--approval-minutes", type=float, default=1.5)
p.add_argument("--approver-hours-per-day", type=float, default=2.0)
a = p.parse_args()

PRICE_IN, PRICE_READ, PRICE_OUT = 2.00, 0.10, 10.00
tasks = a.tasks_per_day * a.scale
peak_calls = tasks * a.peak_hour_share / 60 * a.burst * a.calls_per_task
per_task = a.calls_per_task * (a.uncached_in * PRICE_IN + a.cached_in * PRICE_READ + a.out * PRICE_OUT) / 1e6
rows = [
    ("requests per minute (peak)", peak_calls, 4_000),
    ("uncached input tokens per minute", peak_calls * a.uncached_in, 2_000_000),
    ("output tokens per minute", peak_calls * a.out, 400_000),
    ("monthly spend USD (30 days)", per_task * tasks * 30, 500),
    ("approver hours per day", tasks * a.ticket_share * a.approval_minutes / 60, a.approver_hours_per_day),
]
print(f"{tasks:.0f} tasks/day, ${per_task:.4f} per task (cache-write premium not included)\n")
print(f"{'limit':34}{'need':>14}{'have':>14}{'used':>8}")
for name, need, have in sorted(rows, key=lambda r: r[1] / r[2], reverse=True):
    print(f"{name:34}{need:14,.1f}{have:14,.1f}{need / have:8.0%}{'  <-- over' if need > have else ''}")
