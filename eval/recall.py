"""recall@5: for how many questions is the right change in the top 5 results?

    python -m eval.recall            small fixed set (4 patches), used in CI
    python -m eval.recall --full     your whole database
"""

import argparse
import json
import sys
import tempfile
from pathlib import Path

from patch_oracle.schemas import PatchChange
from patch_oracle.search import search
from patch_oracle.store import get_collection, upsert_changes

QUESTIONS = Path("eval/questions.jsonl")
CORPUS = Path("Planning")


def load_corpus(folder=CORPUS):
    """The hand-cleaned files: patch1301.txt holds patch 13.01, one change per paragraph."""
    changes = []
    for file in sorted(folder.glob("patch*.txt")):
        digits = file.stem.removeprefix("patch")
        for block in file.read_text(encoding="utf-8").split("\n\n"):
            if block.strip():
                changes.append(PatchChange(
                    patch=f"{digits[:-2]}.{digits[-2:]}", released="2026-01-01",
                    text=block.strip(), url="local",
                ))
    return changes


def recall_at_k(collection, questions, k=5):
    misses = []
    for q in questions:
        found = search(collection, q["question"], k)
        if not any(s.patch == q["patch"] and q["phrase"] in s.text.lower() for s in found):
            misses.append(q["question"])
    return 1 - len(misses) / len(questions), misses


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--min", type=float, default=0.80, help="fail below this score")
    args = parser.parse_args()
    questions = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line]

    if args.full:
        collection = get_collection()
    else:
        collection = get_collection(path=tempfile.mkdtemp())
        upsert_changes(collection, load_corpus())
    score, misses = recall_at_k(collection, questions)
    print(f"recall@5 = {score:.2f} on {len(questions)} questions, {collection.count()} changes")
    for miss in misses:
        print("  missed:", miss)
    sys.exit(score < args.min)


if __name__ == "__main__":
    main()
