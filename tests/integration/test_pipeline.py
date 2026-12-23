import json

import httpx

from patch_oracle import config, pipeline
from patch_oracle.pipeline import read_changes, run, write_jsonl
from patch_oracle.store import upsert_changes
from tests import pages
from tests.conftest import make_change


def site(request):
    path = request.url.path
    if path.endswith("patch-notes/"):
        return httpx.Response(200, text=pages.LISTING)
    return httpx.Response(200, text=pages.JOKE if "2004" in path else pages.NEW_STYLE)


def make_client():
    return httpx.Client(transport=httpx.MockTransport(site))


def test_whole_pipeline_and_running_it_twice(db):
    first = run(make_client(), db, delay=0)
    assert first["patches"] == 1 and first["stored"] == 2
    assert first["rejected"] == 1  # the bullet that only says "ok" is too short
    assert len(first["skipped_pages"]) == 1  # the joke patch
    assert json.loads(config.REJECTED_FILE.read_text())["text"] == "ok"

    second = run(make_client(), db, delay=0)
    assert second["total_in_db"] == first["total_in_db"] == 2


def test_rerun_keeps_tags(db):
    run(make_client(), db, delay=0)
    changes = read_changes()
    changes[0].tag = "buff"
    write_jsonl(config.CHANGES_FILE, [c.model_dump(mode="json") for c in changes])
    run(make_client(), db, delay=0)
    assert read_changes()[0].tag == "buff"


def test_records_that_disappear_are_removed(db):
    upsert_changes(db, [make_change(), make_change(text="This line gets edited later")])
    assert upsert_changes(db, [make_change()]) == (1, 1)
    assert db.count() == 1


def test_command_prints_a_report(db, monkeypatch, capsys):
    monkeypatch.setattr(pipeline, "make_client", make_client)
    monkeypatch.setattr(pipeline, "get_collection", lambda: db)
    monkeypatch.setattr("sys.argv", ["pipeline"])
    pipeline.main()
    assert '"stored": 2' in capsys.readouterr().out
