# /// script
# requires-python = ">=3.10"
# ///
"""Stretch lab: redact obvious secrets and emails before a model call (ADR 001, data handling).

uv run redact.py      # runs the self-test, no API calls
This catches easy patterns only. It is not a data loss prevention system.
"""
import re

PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("API_KEY", re.compile(r"\b(?:sk|ghp|xoxb|AKIA)[-_A-Za-z0-9]{12,}")),
    ("PASSWORD", re.compile(r"(?i)\b(password|passwd|token|secret)\s*[:=]\s*\S+")),
]


def redact(text: str) -> str:
    for label, pattern in PATTERNS:
        text = pattern.sub(f"[{label}]", text)
    return text


if __name__ == "__main__":
    assert redact("mail sam@example.com now") == "mail [EMAIL] now"
    assert redact("key sk-test-000000000000 leaked") == "key [API_KEY] leaked"
    assert redact("password: hunter2") == "[PASSWORD]"
    assert redact("Where are the CPU dashboards?") == "Where are the CPU dashboards?"
    print("redact: 4 checks passed")
