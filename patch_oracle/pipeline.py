"""Run the whole ETL: python -m patch_oracle.pipeline"""

import argparse
import json

from pydantic import ValidationError

from patch_oracle import config
from patch_oracle.fetch import fetch_all, make_client
from patch_oracle.parse import parse_page
from patch_oracle.schemas import PatchChange
from patch_oracle.store import get_collection, upsert_changes


def validate(pages):
    """Check every record with Pydantic. Bad ones are kept aside, not stored."""
    good, bad, skipped = {}, [], []
    for url, html in pages.items():
        patch, released, rows = parse_page(html)
        if patch is None:
            skipped.append(url)
            continue
        for row in rows:
            try:
                change = PatchChange(patch=patch, released=released, url=url, **row)
            except ValidationError as exc:
                bad.append({"url": url, **row, "error": exc.errors()[0]["msg"]})
            else:
                good[change.id] = change
    return list(good.values()), bad, skipped


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_changes(path=None):
    path = path or config.CHANGES_FILE
    with open(path, encoding="utf-8") as f:
        return [PatchChange.model_validate_json(line) for line in f if line.strip()]


def keep_tags(changes):
    """A re-run keeps classifier tags that were already worked out."""
    if config.CHANGES_FILE.exists():
        old = {c.id: c.tag for c in read_changes()}
        for change in changes:
            change.tag = old.get(change.id)
    return changes


def run(client, collection, refresh=False, delay=0.3):
    pages, failed = fetch_all(client, delay=delay, refresh=refresh)
    changes, bad, skipped = validate(pages)
    changes = keep_tags(changes)
    write_jsonl(config.CHANGES_FILE, [c.model_dump(mode="json") for c in changes])
    write_jsonl(config.REJECTED_FILE, bad)
    stored, removed = upsert_changes(collection, changes)
    return {
        "pages": len(pages),
        "patches": len({c.patch for c in changes}),
        "stored": stored,
        "removed_stale": removed,
        "rejected": len(bad),
        "skipped_pages": skipped,
        "failed_downloads": failed,
        "total_in_db": collection.count(),
    }


def main():
    parser = argparse.ArgumentParser(description="Download, clean and store all patch notes")
    parser.add_argument("--refresh", action="store_true", help="download pages again")
    args = parser.parse_args()
    print("Working... the first run takes a few minutes.")
    with make_client() as client:
        report = run(client, get_collection(), refresh=args.refresh)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
