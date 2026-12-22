"""Read state/runs.db and report breached thresholds. Exit code 1 if any alert fires.

  python3 alerts.py [--window-minutes 60]
"""
import argparse
import os
import sqlite3
import sys
import time
from pathlib import Path

STATE = Path(os.environ.get("STATE_DIR", Path(__file__).parent / "state"))
p = argparse.ArgumentParser()
p.add_argument("--window-minutes", type=float, default=60)
args = p.parse_args()

db_file = STATE / "runs.db"
if not db_file.exists():
    sys.exit("no runs yet")
db = sqlite3.connect(db_file)
now = time.time()
runs = db.execute("SELECT status, cost, updated FROM runs WHERE updated > ?",
                  (now - args.window_minutes * 60,)).fetchall()
total = len(runs)
failed = sum(s == "failed" for s, _, _ in runs)
old_approvals = db.execute("SELECT COUNT(*) FROM runs WHERE status='waiting_approval' AND updated < ?",
                           (now - 15 * 60,)).fetchone()[0]
stuck = db.execute("SELECT COUNT(*) FROM runs WHERE status='running' AND updated < ?", (now - 5 * 60,)).fetchone()[0]
spend = sum(c for _, c, _ in runs)

alerts = []
if total >= 5 and failed / total > 0.10:
    alerts.append(f"failure rate {failed}/{total} above 10%")
if old_approvals:
    alerts.append(f"{old_approvals} approval(s) waiting over 15 minutes: page on-call")
if stuck:
    alerts.append(f"{stuck} run(s) stuck in 'running' for over 5 minutes: resume them")
if spend > float(os.environ.get("MAX_WINDOW_USD", "1.00")):
    alerts.append(f"spend ${spend:.2f} in window above budget")

print(f"runs={total} failed={failed} spend=${spend:.4f}")
for a in alerts:
    print("ALERT:", a)
sys.exit(1 if alerts else 0)
