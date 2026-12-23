"""Build the database on a server, reusing the tags already worked out.

    python -m scripts.build_db

A small server is too weak to run DistilBERT, so its tags are saved in eval/distilbert_tags.jsonl.
"""

import json
from pathlib import Path

from patch_oracle import pipeline
from patch_oracle.fetch import fetch_all, make_client
from patch_oracle.store import get_collection, upsert_changes


def saved_tags(folder=Path("eval")):
    def read(name):
        return [json.loads(line) for line in (folder / name).read_text(encoding="utf-8").splitlines()]

    tags = {row["id"]: row["label"] for row in read("labels.jsonl")}
    tags.update({row["id"]: row["tag"] for row in read("distilbert_tags.jsonl")})
    return tags


def main():
    with make_client() as client:
        pages, failed = fetch_all(client)
    changes, bad, _ = pipeline.validate(pages)
    tags = saved_tags()
    for change in changes:
        change.tag = tags.get(change.id)
    stored, _ = upsert_changes(get_collection(), changes)
    untagged = sum(change.tag is None for change in changes)
    print(f"stored {stored}, untagged {untagged}, rejected {len(bad)}, failed downloads {len(failed)}")


if __name__ == "__main__":
    main()
