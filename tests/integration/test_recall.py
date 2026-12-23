import json

from eval.recall import QUESTIONS, load_corpus, recall_at_k
from patch_oracle.store import upsert_changes


def test_every_eval_question_has_its_answer_in_the_corpus():
    corpus = load_corpus()
    for line in QUESTIONS.read_text().splitlines():
        q = json.loads(line)
        assert any(c.patch == q["patch"] and q["phrase"] in c.text.lower() for c in corpus), q


def test_recall_counts_hits_and_misses(db):
    upsert_changes(db, load_corpus())
    good = {"question": "Killjoy turret rate of fire", "patch": "13.00", "phrase": "rate of fire"}
    impossible = {"question": "Killjoy turret", "patch": "13.00", "phrase": "not in any note"}
    score, misses = recall_at_k(db, [good, impossible])
    assert score == 0.5 and misses == ["Killjoy turret"]
