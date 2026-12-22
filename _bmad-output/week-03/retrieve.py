# /// script
# requires-python = ">=3.10"
# ///
"""Keyword (BM25) retrieval with access control. Pure Python, no API calls.

uv run retrieve.py "checkout errors" --groups all-eng
"""
import argparse, math, re
from collections import Counter
from pathlib import Path

DOCS_DIR = Path(__file__).parent / "docs"
STOPWORDS = set("a an and are at be can do for from how i if in is it my of on or our s the then to up what "
                "when where with will we you your not me has been".split())


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if w not in STOPWORDS]


def load_docs(docs_dir: Path = DOCS_DIR) -> list[dict]:
    docs = []
    for path in sorted(docs_dir.glob("*.md")):
        match = re.match(r"---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), re.S)
        if not match:
            continue                                  # no front matter: not indexed (deny by default)
        meta = dict(line.split(":", 1) for line in match[1].splitlines() if ":" in line)
        groups = {g.strip() for g in meta.get("allowed_groups", "").strip(" []").split(",") if g.strip()}
        docs.append({"id": path.stem, "title": meta.get("title", path.stem).strip(),
                     "text": match[2].strip(), "allowed_groups": groups})
    return docs


def search(query: str, user_groups, k: int = 3, docs_dir: Path = DOCS_DIR) -> list[dict]:
    """Top k documents the user may see. user_groups must come from your auth layer, never from the model."""
    if isinstance(user_groups, str):
        raise TypeError("user_groups must be a collection of group names, not a string")
    groups = set(user_groups)
    # Filter BEFORE scoring: hidden documents then cannot affect results, ranks or word statistics.
    visible = [d for d in load_docs(docs_dir) if d["allowed_groups"] & groups]
    if not visible:
        return []
    bags = [Counter(tokenize(d["title"] + " " + d["text"])) for d in visible]
    average = sum(sum(b.values()) for b in bags) / len(bags)
    df = Counter(word for bag in bags for word in bag)
    k1, b = 1.5, 0.75
    scored = []
    for doc, bag in zip(visible, bags):
        length = sum(bag.values())
        score = sum(
            math.log(1 + (len(bags) - df[w] + 0.5) / (df[w] + 0.5))
            * bag[w] * (k1 + 1) / (bag[w] + k1 * (1 - b + b * length / average))
            for w in set(tokenize(query)) if w in bag)
        if score > 0:
            scored.append({"id": doc["id"], "title": doc["title"], "text": doc["text"], "score": round(score, 3)})
    return sorted(scored, key=lambda r: (-r["score"], r["id"]))[:k]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("query")
    p.add_argument("--groups", default="all-eng", help="comma separated")
    args = p.parse_args()
    for r in search(args.query, args.groups.split(",")):
        print(f"{r['score']:6.3f}  {r['id']}: {r['title']}")
