import anthropic
import httpx
import pytest

from patch_oracle.answer import DONT_KNOW, AnswerError, answer_question, bad_citations, build_prompt, generate
from patch_oracle.search import search
from tests.conftest import FakeClaude, read_log


@pytest.fixture
def sources(filled_db):
    return search(filled_db, "Yoru gatecrash", k=2)


def test_prompt_has_the_notes_and_the_question(sources):
    prompt = build_prompt("How long?", sources)
    assert "[Patch 13.01]" in prompt and "15s to 20s" in prompt and "How long?" in prompt


def test_answer_is_logged_for_replay(sources, claude):
    assert "20s" in answer_question("How long?", sources, claude).answer
    row = read_log()[0]
    assert row["question"] == "How long?" and row["error"] is None and len(row["sources"]) == 2


def test_no_sources_means_no_paid_call(claude):
    assert generate("anything", [], claude) == DONT_KNOW
    assert claude.calls == []


def test_made_up_citation_is_refused(sources):
    assert bad_citations("Changed [Patch 99.99] and [Patch 13.01]", sources) == ["99.99"]
    with pytest.raises(AnswerError, match="99.99"):
        generate("q", sources, FakeClaude("Changed [Patch 99.99]"))


def test_empty_reply_is_refused(sources):
    with pytest.raises(AnswerError, match="no text"):
        generate("q", sources, FakeClaude(""))


def test_api_failure_is_logged(sources):
    down = anthropic.APIConnectionError(request=httpx.Request("POST", "http://x"))
    with pytest.raises(AnswerError):
        answer_question("q", sources, FakeClaude(error=down))
    assert read_log()[0]["error"]
