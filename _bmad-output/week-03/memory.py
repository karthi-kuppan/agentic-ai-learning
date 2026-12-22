# /// script
# requires-python = ">=3.10"
# ///
"""Short-term memory (bounded conversation) and a long-term fact store. Self-test: uv run memory.py"""
import json, tempfile
from datetime import date, timedelta
from pathlib import Path


class ShortTerm:
    """Keeps the last max_turns question/answer pairs, whole pairs only."""

    def __init__(self, max_turns: int = 6):
        self.max_turns, self.turns = max_turns, []

    def add(self, question: str, answer: str):
        self.turns = (self.turns + [(question, answer)])[-self.max_turns:]

    def as_messages(self) -> list[dict]:
        return [m for q, a in self.turns
                for m in ({"role": "user", "content": q}, {"role": "assistant", "content": a})]


class FactStore:
    """One record per (user, key). The user id comes from authentication, never from model output."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}

    def _save(self):
        self.path.write_text(json.dumps(self.data, indent=2, sort_keys=True))

    def remember(self, user: str, key: str, value: str, source: str, ttl_days: int = 90, today: date | None = None):
        expires = (today or date.today()) + timedelta(days=ttl_days)
        self.data.setdefault(user, {})[key] = {"value": value, "source": source, "expires": expires.isoformat()}
        self._save()

    def recall(self, user: str, today: date | None = None) -> dict:
        now = (today or date.today()).isoformat()
        return {k: v["value"] for k, v in self.data.get(user, {}).items() if v["expires"] >= now}

    def forget(self, user: str, key: str | None = None):
        if key is None:
            self.data.pop(user, None)
        else:
            self.data.get(user, {}).pop(key, None)
        self._save()


if __name__ == "__main__":
    short = ShortTerm(max_turns=2)
    for i in range(3):
        short.add(f"q{i}", f"a{i}")
    assert [m["content"] for m in short.as_messages()] == ["q1", "a1", "q2", "a2"]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "facts.json")
        store = FactStore(path)
        store.remember("u1", "team", "search", "user said so", ttl_days=1, today=date(2030, 1, 1))
        assert FactStore(path).recall("u1", today=date(2030, 1, 2)) == {"team": "search"}
        assert store.recall("u2", today=date(2030, 1, 2)) == {}
        assert store.recall("u1", today=date(2030, 1, 3)) == {}
        store.forget("u1")
        assert FactStore(path).recall("u1") == {}
    print("memory: self-test passed")
