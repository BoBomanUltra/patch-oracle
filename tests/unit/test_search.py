from patch_oracle.schemas import Source
from patch_oracle.search import find_filters, find_tags, rank, search, wants_latest
from patch_oracle.store import upsert_changes
from tests.conftest import make_change


def test_find_filters():
    assert find_filters("what did yoru get in 9.8?") == (["Yoru"], ["9.08"])
    assert find_filters("was KAY/O changed") == (["KAY/O"], [])
    assert find_filters("any new modes?") == ([], [])


def test_names_limit_results_and_match_old_capital_letters(filled_db):
    patches = {s.patch for s in search(filled_db, "Yoru gatecrash duration", k=2)}
    assert patches == {"13.01", "9.08"}


def test_patch_number_limits_results(filled_db):
    assert {s.patch for s in search(filled_db, "what changed in 13.00?")} == {"13.00"}


def test_tops_up_when_a_name_has_few_matches(filled_db):
    found = search(filled_db, "Outlaw spread", k=4)
    assert len(found) == 4 and "Outlaw" in found[0].text
    assert len({s.id for s in found}) == 4


def test_two_names(filled_db):
    text = " ".join(s.text for s in search(filled_db, "Killjoy or Sage changes", k=2))
    assert "Killjoy" in text and "Sage" in text


def test_find_tags():
    assert find_tags("When was Chamber buffed last") == ["buff"]
    assert find_tags("nerfs and bug fixes") == ["nerf", "bug fix"]
    assert find_tags("what changed?") == []


def test_last_buffed_finds_the_newest_buff_not_a_bug_fix(db):
    def chamber(patch, released, text, tag):
        return make_change(patch=patch, released=released, subject="Chamber", text=text, tag=tag)

    upsert_changes(db, [
        chamber("5.10", "2022-11-15", "Fixed when Chamber was last buffed wrongly", "bug fix"),
        chamber("6.11", "2023-06-06", "Trap range increased", "buff"),
        chamber("11.04", "2025-08-19", "Range limit has been removed", "buff"),
    ])
    found = search(db, "When was Chamber buffed last", k=5)
    assert [s.patch for s in found] == ["11.04", "6.11"]


def test_latest_without_tags_sorts_by_date(filled_db):
    upsert_changes(filled_db, [make_change(patch="13.11", released="2026-12-01", text="New Yoru audio")])
    assert search(filled_db, "latest Yoru changes", k=1)[0].patch == "13.11"


def test_asking_about_nerfs_still_works_before_tagging(db):
    upsert_changes(db, [make_change()])
    assert len(search(db, "was Yoru nerfed in 13.01?")) == 1


def test_how_long_does_it_last_is_not_about_the_latest_change():
    assert wants_latest("When was Chamber buffed last")
    assert not wants_latest("How long does Yoru's Gatecrash last?")


def test_a_new_change_moves_up_and_leftovers_are_dropped():
    def source(patch, released, text):
        return Source(id=patch + text, patch=patch, released=released, text=text, url="", distance=0)

    found = rank("How long does Yoru's Gatecrash last?", [
        source("5.12", "2022-12-06", "Yoru: Gatecrash"),
        source("5.12", "2022-12-06", "Yoru - Gatecrash (E): Health decreased 100 to 60"),
        source("3.00", "2021-06-22", "YORU - Gatecrash (E): Cooldown time increased 35 to 40"),
        source("13.01", "2026-07-14", "Yoru - Gatecrash: Active Beacon Duration increased from 15s to 20s"),
    ])
    assert [s.patch for s in found] == ["13.01", "5.12", "3.00"]
    assert "Yoru: Gatecrash" not in [s.text for s in found]
