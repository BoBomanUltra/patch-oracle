import pytest
from pydantic import ValidationError

from tests.conftest import make_change


def test_same_content_same_id():
    assert make_change().id == make_change().id
    assert make_change().id.startswith("13.01-")


def test_different_content_different_id():
    assert make_change().id != make_change(text="Something else changed").id


@pytest.mark.parametrize("bad", [{"patch": "thirteen"}, {"text": ""}, {"text": "ok"}, {"tag": "rework"}])
def test_bad_records_are_refused(bad):
    with pytest.raises(ValidationError):
        make_change(**bad)


def test_document_without_a_subject():
    assert make_change(subject="").document == "Duration increased from 15s to 20s"
