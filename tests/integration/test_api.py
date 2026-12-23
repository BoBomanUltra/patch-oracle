import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient

from patch_oracle import api
from tests.conftest import FakeClaude


@pytest.fixture
def web(filled_db, claude):
    api.app.dependency_overrides = {api.collection: lambda: filled_db, api.claude_client: lambda: claude}
    yield TestClient(api.app)
    api.app.dependency_overrides = {}


def test_home_page(web):
    assert "Patch Oracle" in web.get("/").text


def test_health(web):
    assert web.get("/health").json() == {"status": "ok", "changes": 5}


def test_health_is_503_with_an_empty_database(db):
    api.app.dependency_overrides = {api.collection: lambda: db}
    assert TestClient(api.app).get("/health").status_code == 503
    api.app.dependency_overrides = {}


def test_ask_then_ask_again_uses_the_cache(web, claude):
    first = web.post("/ask", json={"question": "How long is Yoru's Gatecrash?"}).json()
    assert "[Patch 13.01]" in first["answer"] and first["cached"] is False
    assert first["sources"][0]["patch"] in ("13.01", "9.08")
    again = web.post("/ask", json={"question": "  how long is yoru's  gatecrash "}).json()
    assert again["cached"] is True and again["answer"] == first["answer"]
    assert len(claude.calls) == 1


@pytest.mark.parametrize("body", [{}, {"question": "a"}, {"question": "x" * 301}])
def test_bad_requests_get_422(web, body):
    assert web.post("/ask", json=body).status_code == 422


def test_claude_down_gives_503_and_is_not_cached(web):
    down = anthropic.APIConnectionError(request=httpx.Request("POST", "http://x"))
    api.app.dependency_overrides[api.claude_client] = lambda: FakeClaude(error=down)
    assert web.post("/ask", json={"question": "Yoru changes?"}).status_code == 503
    assert len(api.cache) == 0


def test_too_many_questions_gives_429(web, monkeypatch):
    monkeypatch.setattr(api.limiter, "per_minute", 2)
    codes = [web.post("/ask", json={"question": f"Yoru question {i}"}).status_code for i in range(3)]
    assert codes == [200, 200, 429]


def test_limiter_resets_after_a_minute_and_has_a_daily_cap():
    limiter = api.RateLimiter(per_minute=1, per_day=2)
    assert limiter.allow("a", now=0)
    assert not limiter.allow("a", now=30)
    assert limiter.allow("a", now=61)
    assert not limiter.allow("b", now=62)
    assert limiter.allow("b", now=90000)


def test_search_and_patch_pages(web):
    assert len(web.get("/search", params={"q": "Outlaw spread", "k": 1}).json()) == 1
    patch = web.get("/patches/13.01").json()
    assert len(patch["changes"]) == 2 and {"buff", None} == {c["tag"] for c in patch["changes"]}
    assert web.get("/patches/1.99").status_code == 404


def test_defaults(monkeypatch):
    monkeypatch.setattr(api, "get_collection", lambda: "db")
    api.collection.cache_clear()
    assert api.collection() == "db" and api.claude_client() is None
    api.collection.cache_clear()
