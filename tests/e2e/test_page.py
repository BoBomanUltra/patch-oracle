"""A real browser uses the real page and server. Only Claude is faked."""

import socket
import threading
import time

import pytest
import uvicorn

from patch_oracle import api


@pytest.fixture
def site(filled_db, claude):
    api.app.dependency_overrides = {api.collection: lambda: filled_db, api.claude_client: lambda: claude}
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(api.app, port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)
    api.app.dependency_overrides = {}


def ask(page, question):
    page.get_by_label("Your question").fill(question)
    page.get_by_role("button", name="Ask").click()


def test_ask_a_question_and_see_the_sources(page, site):
    page.goto(site)
    ask(page, "How long is Yoru's Gatecrash?")
    page.get_by_text("15s to 20s [Patch 13.01]").wait_for()
    assert page.get_by_role("link", name="Patch 13.01").first.is_visible()
    ask(page, "How long is Yoru's Gatecrash?")
    page.get_by_text("Saved answer from earlier.").wait_for()


def test_errors_are_shown(page, site, monkeypatch):
    monkeypatch.setattr(api.limiter, "per_minute", 0)
    page.goto(site)
    ask(page, "Any Sage changes?")
    page.get_by_text("Too many questions").wait_for()
