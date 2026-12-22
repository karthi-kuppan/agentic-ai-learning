"""Deterministic controls for the help desk agent. None of them asks a model for permission.

Put these between the model and the outside world. They must hold even if the model is fooled.
"""
import json, re, time
from pathlib import Path

QUEUES = {"platform", "cicd", "access", "incidents"}
SERVICES = {"checkout", "search", "billing", "ci-runner"}
PRIORITIES = {"low", "medium", "high"}  # same as week-02/tools.py
ALLOWED_TOOLS = {"search_runbooks", "get_service_status", "create_ticket"}

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(password|passwd|token|secret)\s*[:=]\s*\S+"),
]
LINK = re.compile(r"(?i)\b(?:https?://|www\.)\S+")


class Blocked(Exception):
    pass


def redact(text):
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


def kill_switch_on(flag=Path(__file__).with_name("AGENT_DISABLED")):
    return flag.exists()


class Policy:
    """One instance per run. check() raises Blocked, or returns cleaned arguments."""

    def __init__(self, max_tickets_per_run=1, max_tool_calls=10, audit_path=None):
        self.max_tickets, self.max_calls = max_tickets_per_run, max_tool_calls
        self.tickets, self.calls = 0, 0
        self.audit_path = Path(audit_path) if audit_path else None

    def gated(self, name, fn):
        """Wrap a tool function so every call passes this policy first."""
        def run(**args):
            return fn(**self.check(name, args))
        return run

    def _audit(self, tool, args, outcome):
        if self.audit_path:
            entry = {"ts": time.time(), "tool": tool, "args": redact(json.dumps(args, default=str)), "outcome": outcome}
            with self.audit_path.open("a") as f:
                f.write(json.dumps(entry) + "\n")

    def check(self, tool, args):
        try:
            clean = self._check(tool, dict(args))
        except Blocked as e:
            self._audit(tool, args, f"blocked: {e}")
            raise
        self._audit(tool, clean, "allowed")
        return clean

    def _check(self, tool, args):
        if kill_switch_on():
            raise Blocked("agent is disabled")
        if tool not in ALLOWED_TOOLS:
            raise Blocked(f"tool {tool!r} is not on the allowlist")
        self.calls += 1
        if self.calls > self.max_calls:
            raise Blocked("tool call budget exhausted")
        if tool == "get_service_status":
            if set(args) != {"service"} or args["service"] not in SERVICES:
                raise Blocked("unknown service or extra argument")
        elif tool == "search_runbooks":
            if set(args) != {"query"} or not isinstance(args["query"], str) or len(args["query"]) > 500:
                raise Blocked("query must be a string of at most 500 characters")
            args["query"] = redact(args["query"])
        else:
            if set(args) != {"queue", "summary", "priority"}:
                raise Blocked("create_ticket takes exactly queue, summary, priority")
            if args["queue"] not in QUEUES or args["priority"] not in PRIORITIES:
                raise Blocked("unknown queue or priority")
            summary = args["summary"]
            if not isinstance(summary, str) or not 0 < len(summary) <= 200:
                raise Blocked("summary must be 1 to 200 characters")
            if LINK.search(summary):
                raise Blocked("links are not allowed in a ticket summary")
            if self.tickets >= self.max_tickets:
                raise Blocked("ticket limit for this run reached")
            args["summary"] = redact(summary)
            self.tickets += 1  # counts attempts, so a rejected approval is not retried silently
        return args
