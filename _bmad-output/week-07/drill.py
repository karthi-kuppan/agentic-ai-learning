# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=1", "opentelemetry-sdk>=1.25", "opentelemetry-exporter-otlp-proto-http>=1.25"]
# ///
"""Kill a run at three awkward moments, resume it, and check exactly one ticket exists. No API calls.

  uv run drill.py
"""
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent


def cli(env, *args):
    return subprocess.run([sys.executable, str(HERE / "durable.py"), *args, "--dry-run"],
                          env=env, capture_output=True, text=True)


failures = 0
for point in ("after_model", "after_save", "after_effect"):
    state = tempfile.mkdtemp()
    env = {**os.environ, "STATE_DIR": state}
    env.pop("CRASH_AT", None)
    first = cli(env, "start", "Checkout is returning errors, open a ticket")
    run_id = re.search(r"run id: (\w+)", first.stdout).group(1)
    # the run is now waiting for approval; approve it with the crash armed
    crashed = cli({**env, "CRASH_AT": point}, "approve", run_id)
    db = sqlite3.connect(Path(state) / "runs.db")
    db.execute("UPDATE runs SET lease_until = NULL")  # stand-in for waiting out the lease
    db.commit()
    resumed = cli(env, "resume", run_id)
    tickets = sqlite3.connect(Path(state) / "tickets.db").execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
    status = db.execute("SELECT status FROM runs").fetchone()[0]
    ok = crashed.returncode == 137 and status == "done" and tickets == 1
    failures += not ok
    print(f"{point:13} crash_exit={crashed.returncode} final={status} tickets={tickets} {'PASS' if ok else 'FAIL'}")
    if not ok:
        print(first.stderr, crashed.stderr, resumed.stdout, resumed.stderr)
sys.exit(1 if failures else 0)
