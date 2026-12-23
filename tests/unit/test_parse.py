import pytest

from patch_oracle.parse import clean, parse_page, read_version
from tests import pages


@pytest.mark.parametrize("title, version", [
    ("VALORANT Patch Notes 13.01", "13.01"),
    ("VALORANT Patch Notes 9.6", "9.06"),
    ("VALORANT Patch Notes 11.07b", "11.07b"),
    ("VALORANT Patch Notes 2004", None),
    ("VALORANT Patch Notes 33 \u2153: The Final Patch", None),
])
def test_read_version(title, version):
    assert read_version(title) == version


def test_clean_turns_arrows_into_words():
    assert clean("15s\u00a0>>>  20s") == "15s to 20s"
    assert clean("a \u2192 b") == "a to b"


def test_new_layout_keeps_agent_and_ability_with_the_change():
    version, released, rows = parse_page(pages.NEW_STYLE)
    assert (version, released) == ("13.01", "2026-07-14")
    assert rows[0] == {
        "section": "AGENTS UPDATES",
        "subject": "Yoru - Gatecrash",
        "text": "Duration increased from 15s to 20s",
    }
    assert rows[1]["text"] == "Fixed a bug with Sage's wall"


def test_menu_summary_and_related_articles_are_left_out():
    text = " ".join(r["text"] for r in parse_page(pages.NEW_STYLE)[2])
    for junk in ("Menu item", "summary line", "Another article"):
        assert junk not in text


def test_old_layout_uses_headings_and_bold_labels():
    rows = parse_page(pages.OLD_STYLE)[2]
    assert [r["subject"] for r in rows] == ["RAZE - Blast Pack", "JETT"]


def test_page_without_sections_keeps_its_bullets():
    assert parse_page(pages.NO_SECTIONS)[2][0]["text"] == "Fixed the stairs on Ascent"


def test_empty_page():
    assert parse_page("<p>nothing</p>") == (None, "", [])
