import json
from types import SimpleNamespace
from unittest.mock import Mock

import anthropic
import pytest

from patch_oracle import classifier, config
from patch_oracle.pipeline import write_jsonl
from tests.conftest import make_change


class FakeLabeler:
    """Stands in for Claude: labels every note "nerf", except the numbers in `skip`."""

    def __init__(self, skip=()):
        self.messages, self.skip, self.calls = self, skip, 0

    def create(self, messages, **kwargs):
        self.calls += 1
        count = len(messages[0]["content"].splitlines())
        text = "\n".join(f"{i} nerf" for i in range(count) if i not in self.skip)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text + "\n999 buff\n0 banana")])


@pytest.fixture
def ten_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(classifier, "LABELS_FILE", tmp_path / "labels.jsonl")
    changes = [make_change(text=f"Cooldown is {i}s") for i in range(10)]
    write_jsonl(config.CHANGES_FILE, [c.model_dump(mode="json") for c in changes])


def test_label_carries_on_where_it_left_off(ten_changes, capsys):
    classifier.cmd_label(FakeLabeler(skip=[1]), batch=5)
    assert len(classifier.read_labels()[0]) == 8  # note 1 of each batch got no answer
    assert "2 not labeled" in capsys.readouterr().out

    again = FakeLabeler()
    classifier.cmd_label(again, batch=5)
    assert again.calls == 1
    rows = [json.loads(line) for line in classifier.LABELS_FILE.read_text().splitlines()]
    assert len({r["id"] for r in rows}) == len(rows) == 10


def test_label_reports_a_failed_call(ten_changes, capsys):
    create = Mock(side_effect=anthropic.AnthropicError("no credit"))
    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    classifier.cmd_label(client)
    assert "problem: no credit" in capsys.readouterr().out


def test_read_labels_skips_blanks_and_refuses_typos(tmp_path):
    file = tmp_path / "l.jsonl"
    write_jsonl(file, [{"text": "a", "label": "buff"}, {"text": "b", "label": ""}])
    assert classifier.read_labels(file) == (["a"], ["buff"])
    write_jsonl(file, [{"text": "a", "label": "buff"}, {"text": "a", "label": "buff"}])
    assert classifier.read_labels(file) == (["a"], ["buff"])
    write_jsonl(file, [{"text": "a", "label": "bufff"}])
    with pytest.raises(ValueError):
        classifier.read_labels(file)


def easy_examples(n=15):
    texts = [f"Damage increased by {i}" for i in range(n)] + [f"Fixed a bug with door {i}" for i in range(n)]
    return texts, ["buff"] * n + ["bug fix"] * n


def test_split_holds_back_a_tenth_and_never_shares_a_text():
    train, test, _, test_labels = classifier.split(*easy_examples(50))
    assert (len(train), len(test)) == (90, 10)
    assert not set(train) & set(test)
    assert sorted(test_labels) == ["buff"] * 5 + ["bug fix"] * 5


def test_baseline_learns_an_easy_pattern():
    train, test, train_labels, test_labels = classifier.split(*easy_examples())
    guesses = classifier.baseline_fit_predict(train, train_labels, test)
    assert classifier.score(test_labels, guesses)["macro_f1"] == 1.0
