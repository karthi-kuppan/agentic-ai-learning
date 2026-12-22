# /// script
# requires-python = ">=3.10"
# ///
"""Flag things that should not be in a public portfolio. A clean result is not proof.

uv run publish_check.py <folder> [--deny employer-name --deny internal-domain]
"""
import argparse, re, sys
from pathlib import Path

PATTERNS = {
    "api key": re.compile(r"sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}"),
    "private key": re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    "credential": re.compile(r"(?i)\b(password|passwd|token|secret|api_key)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{8,}"),
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "internal host": re.compile(r"(?i)\b[\w-]+(\.[\w-]+)*\.(internal|corp|local)\b"),
    "private IP": re.compile(r"\b(10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)\b"),
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--deny", action="append", default=[], help="word that must not appear")
    args = p.parse_args()
    if not args.folder.is_dir():
        sys.exit(f"not a folder: {args.folder}")
    patterns = dict(PATTERNS)
    for word in args.deny:
        patterns[f"denied: {word}"] = re.compile(re.escape(word), re.I)
    hits = scanned = 0
    unread = []
    for path in sorted(args.folder.rglob("*")):
        if not path.is_file() or ".git" in path.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            unread.append(path)
            continue
        scanned += 1
        for number, line in enumerate(text.splitlines(), 1):
            for label, pattern in patterns.items():
                if pattern.search(line):
                    print(f"{path}:{number}: {label}")  # the match itself is not echoed
                    hits += 1
    for path in unread:
        print(f"check by hand (not text): {path}")
    print(f"\n{scanned} text files scanned, {hits} findings. Git history is NOT scanned.")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
