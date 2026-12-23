import hashlib
import json
import re
from types import SimpleNamespace

import pytest
from chromadb import Documents, EmbeddingFunction, Embeddings

from patch_oracle import api, config
from patch_oracle.schemas import PatchChange
from patch_oracle.store import get_collection, upsert_changes


class WordEmbedding(EmbeddingFunction):
    """A tiny stand-in for the real model: texts that share words end up close."""

    def __init__(self):
        pass

    @staticmethod
    def name():
        return "word-embedding-for-tests"

    def get_config(self):
        return {}

    @staticmethod
    def build_from_config(config):
        return WordEmbedding()

    def __call__(self, input: Documents) -> Embeddings:
        rows = []
        for text in input:
            row = [0.01] * 256
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                row[int(hashlib.md5(word.encode()).hexdigest(), 16) % 256] += 1.0
            rows.append(row)
        return rows


class FakeClaude:
    """Stands in for the Claude API, so tests are free and always the same."""

    def __init__(self, reply="Its duration went from 15s to 20s [Patch 13.01].", error=None):
        self.reply, self.error, self.calls = reply, error, []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.reply)])


def make_change(**changes):
    normal = {
        "patch": "13.01",
        "released": "2026-07-14",
        "subject": "Yoru - Gatecrash",
        "text": "Duration increased from 15s to 20s",
        "url": "http://x",
    }
    return PatchChange(**(normal | changes))


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    """Every test writes to a temporary folder, never to the real data."""
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "CHANGES_FILE", tmp_path / "changes.jsonl")
    monkeypatch.setattr(config, "REJECTED_FILE", tmp_path / "rejected.jsonl")
    monkeypatch.setattr(config, "LOG_FILE", tmp_path / "log.jsonl")
    api.cache.clear()
    api.limiter.reset()


@pytest.fixture
def db(tmp_path):
    return get_collection(str(tmp_path / "db"), WordEmbedding())


@pytest.fixture
def filled_db(db):
    upsert_changes(db, [
        make_change(tag="buff"),
        make_change(subject="Outlaw", text="Spread from 0 to 2.25 after first shot"),
        make_change(patch="13.00", subject="Killjoy - Turret", text="Rate of fire increased by 50%"),
        make_change(patch="13.00", subject="Sage - Healing Orb", text="Self heal increased from 50 to 100"),
        make_change(patch="9.08", subject="YORU", text="Gatecrash duration decreased from 30s to 15s"),
    ])
    return db


@pytest.fixture
def claude():
    return FakeClaude()


def read_log():
    return [json.loads(line) for line in config.LOG_FILE.read_text().splitlines()]
