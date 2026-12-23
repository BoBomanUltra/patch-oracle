"""LOAD: put changes into ChromaDB, and search them."""

from collections import defaultdict

import chromadb

from patch_oracle import config

BATCH = 500


def get_collection(path=None, embedding_function=None):
    client = chromadb.PersistentClient(path=path or config.CHROMA_DIR)
    options = {"embedding_function": embedding_function} if embedding_function else {}
    return client.get_or_create_collection(
        config.COLLECTION, metadata={"hnsw:space": "cosine"}, **options
    )


def upsert_changes(collection, changes):
    """Insert or update by stable ID, then remove records that no longer exist."""
    unique = {change.id: change for change in changes}
    rows = list(unique.values())
    for start in range(0, len(rows), BATCH):
        batch = rows[start : start + BATCH]
        collection.upsert(
            ids=[c.id for c in batch],
            documents=[c.document for c in batch],
            metadatas=[
                {
                    "patch": c.patch,
                    "released": c.released.isoformat(),
                    "section": c.section,
                    "url": c.url,
                    "tag": c.tag or "",
                }
                for c in batch
            ],
        )

    wanted = defaultdict(set)
    for change in rows:
        wanted[change.patch].add(change.id)
    stale = []
    for patch, ids in wanted.items():
        stale += [i for i in collection.get(where={"patch": patch}, include=[])["ids"] if i not in ids]
    if stale:
        collection.delete(ids=stale)
    return len(rows), len(stale)
