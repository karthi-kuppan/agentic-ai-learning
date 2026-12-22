# /// script
# requires-python = ">=3.10"
# ///
"""Restricted documents must never appear for the wrong user. uv run test_access.py"""
import tempfile, unittest
from pathlib import Path

from retrieve import load_docs, search


class AccessTests(unittest.TestCase):
    def test_no_leak_for_any_group_set_and_document(self):
        docs = load_docs()
        for groups in (["all-eng"], ["platform-oncall"], ["security"], ["all-eng", "security"], ["nobody"], []):
            for target in docs:        # ask with each document's own words: the hardest case
                for r in search(f"{target['title']} {target['text']}", groups, k=100):
                    allowed = next(d for d in docs if d["id"] == r["id"])["allowed_groups"]
                    self.assertTrue(allowed & set(groups), f"{r['id']} leaked to {groups}")

    def test_hidden_document_does_not_change_scores(self):
        before = search("database account", ["all-eng"])
        everyone = [d["id"] for d in load_docs() if "all-eng" in d["allowed_groups"]]
        self.assertTrue(all(r["id"] in everyone for r in before))
        with tempfile.TemporaryDirectory() as tmp:
            for doc in load_docs():
                if "all-eng" in doc["allowed_groups"]:
                    Path(tmp, doc["id"] + ".md").write_text(
                        f"---\ntitle: {doc['title']}\nallowed_groups: [all-eng]\n---\n{doc['text']}\n")
            self.assertEqual(before, search("database account", ["all-eng"], docs_dir=Path(tmp)))

    def test_missing_front_matter_or_groups_is_invisible(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.md").write_text("secret words")
            Path(tmp, "b.md").write_text("---\ntitle: B\n---\nsecret words\n")
            self.assertEqual(search("secret words", ["all-eng"], docs_dir=Path(tmp)), [])

    def test_string_groups_rejected(self):
        with self.assertRaises(TypeError):
            search("x", "all-eng")


if __name__ == "__main__":
    unittest.main(verbosity=2)
