"""Runs the real training code on a tiny untrained DistilBERT, so nothing is downloaded."""

import json

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")

from patch_oracle import classifier, config, store  # noqa: E402
from patch_oracle.pipeline import read_changes, write_jsonl  # noqa: E402
from tests.conftest import make_change  # noqa: E402
from tests.unit.test_classifier import easy_examples  # noqa: E402


@pytest.fixture
def tiny_model(tmp_path, monkeypatch):
    torch.manual_seed(1)  # the same starting weights every time
    folder = tmp_path / "tiny"
    folder.mkdir()
    words = "[PAD] [UNK] [CLS] [SEP] [MASK] damage increased by fixed a bug with door".split()
    (folder / "vocab.txt").write_text("\n".join(words))
    transformers.DistilBertTokenizerFast(vocab_file=str(folder / "vocab.txt")).save_pretrained(folder)
    shape = transformers.DistilBertConfig(vocab_size=len(words), dim=16, hidden_dim=32, n_layers=1, n_heads=2)
    transformers.DistilBertModel(shape).save_pretrained(folder)
    monkeypatch.setattr(classifier, "BASE_MODEL", str(folder))
    monkeypatch.setattr(classifier, "MODEL_DIR", tmp_path / "saved")
    monkeypatch.setattr(classifier, "LABELS_FILE", tmp_path / "labels.jsonl")
    monkeypatch.setattr(classifier, "RESULTS_FILE", tmp_path / "results.json")


def test_fine_tuning_learns(tiny_model):
    texts, labels = easy_examples()
    tokenizer, model = classifier.fine_tune(texts, labels, epochs=120, lr=5e-3)
    assert classifier.predict(tokenizer, model, ["Damage increased by 3"]) == ["buff"]
    assert classifier.predict(tokenizer, model, ["Fixed a bug with door 3"]) == ["bug fix"]


def test_train_then_tag(tiny_model, db, monkeypatch):
    texts, labels = easy_examples()
    write_jsonl(classifier.LABELS_FILE, [{"text": t, "label": n} for t, n in zip(texts, labels)])
    classifier.cmd_train()
    results = json.loads(classifier.RESULTS_FILE.read_text())
    assert (results["train"], results["test"]) == (27, 3) and {"baseline", "distilbert"} <= set(results)

    write_jsonl(config.CHANGES_FILE, [make_change().model_dump(mode="json")])
    monkeypatch.setattr(store, "get_collection", lambda: db)
    classifier.cmd_tag()
    assert read_changes()[0].tag in classifier.LABELS
    assert db.get()["metadatas"][0]["tag"] in classifier.LABELS


def test_tag_only_uses_distilbert_on_unseen_changes(tiny_model, db, monkeypatch):
    changes = [make_change(text=f"Cooldown is {i}s") for i in range(20)]
    texts = [classifier.model_text(c) for c in changes]
    labels = ["buff", "nerf"] * 10
    write_jsonl(classifier.LABELS_FILE, [{"text": t, "label": n} for t, n in zip(texts, labels)])
    classifier.cmd_train()

    new = make_change(text="Damage increased by 3")
    write_jsonl(config.CHANGES_FILE, [c.model_dump(mode="json") for c in [*changes, new]])
    monkeypatch.setattr(store, "get_collection", lambda: db)
    asked = []

    def fake_predict(tokenizer, model, some):
        asked.extend(some)
        return ["other"] * len(some)

    monkeypatch.setattr(classifier, "predict", fake_predict)
    classifier.cmd_tag()

    assert len(asked) == 3 and classifier.model_text(new) in asked  # 2 held back for testing, 1 new
    tags = {classifier.model_text(c): c.tag for c in read_changes()}
    assert all(tags[t] == ("other" if t in asked else n) for t, n in zip(texts, labels))
