from patch_oracle.classifier import LABELS
from patch_oracle.pipeline import write_jsonl
from scripts.build_db import saved_tags


def test_distilbert_tags_replace_claude_labels(tmp_path):
    write_jsonl(tmp_path / "labels.jsonl", [{"id": "a", "label": "buff"}, {"id": "b", "label": "nerf"}])
    write_jsonl(tmp_path / "distilbert_tags.jsonl", [{"id": "b", "tag": "other"}])
    assert saved_tags(tmp_path) == {"a": "buff", "b": "other"}


def test_the_real_files_have_valid_tags():
    assert set(saved_tags().values()) == set(LABELS)
