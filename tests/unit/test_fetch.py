import httpx
import pytest

from patch_oracle import config, fetch
from tests import pages

URL = "https://playvalorant.com/en-us/news/game-updates/valorant-patch-notes-13-01"


def client_for(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_find_articles_ignores_repeats_and_other_news():
    found = set(fetch.find_articles(pages.LISTING))
    assert found == {"valorant-patch-notes-13-01", "valorant-patch-notes-2004"}


def test_retries_server_errors_then_succeeds():
    replies = iter([503, 200])
    client = client_for(lambda r: httpx.Response(next(replies), text="hello"))
    assert fetch.get_with_retry(client, URL, wait=0) == "hello"


def test_gives_up_after_three_tries():
    calls = []

    def broken(request):
        calls.append(1)
        raise httpx.ConnectError("no network")

    with pytest.raises(RuntimeError, match="no network"):
        fetch.get_with_retry(client_for(broken), URL, wait=0)
    assert len(calls) == 3


def test_a_404_is_not_retried():
    calls = []

    def missing(request):
        calls.append(1)
        return httpx.Response(404)

    with pytest.raises(httpx.HTTPStatusError):
        fetch.get_with_retry(client_for(missing), URL, wait=0)
    assert len(calls) == 1


def test_one_bad_page_does_not_stop_the_rest_and_saved_pages_are_reused():
    asked = []

    def site(request):
        asked.append(request.url.path)
        if request.url.path.endswith("patch-notes/"):
            return httpx.Response(200, text=pages.LISTING)
        return httpx.Response(404) if "2004" in request.url.path else httpx.Response(200, text="page")

    found, failed = fetch.fetch_all(client_for(site), delay=0)
    assert found == {URL: "page"} and len(failed) == 1
    assert (config.RAW_DIR / "valorant-patch-notes-13-01.html").exists()

    asked.clear()
    fetch.fetch_all(client_for(site), delay=0)
    assert not any("13-01" in path for path in asked)


def test_empty_listing_is_an_error():
    with pytest.raises(RuntimeError, match="site may have changed"):
        fetch.fetch_all(client_for(lambda r: httpx.Response(200, text="")), delay=0)


def test_make_client_names_itself():
    with fetch.make_client() as client:
        assert "patch-oracle" in client.headers["user-agent"]
