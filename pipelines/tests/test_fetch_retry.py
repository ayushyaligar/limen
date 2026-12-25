import httpx
import pytest

from pipelines.common import fetch
from pipelines.common.source import Source


def source_that(*outcomes):
    calls = iter(outcomes)

    def fetch_board(client, slug):
        outcome = next(calls)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return Source("test", fetch_board, None, None, None)


def http_error(status):
    request = httpx.Request("GET", "https://example.com")
    return httpx.HTTPStatusError("x", request=request, response=httpx.Response(status))


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: None)


def test_timeout_is_retried():
    source = source_that(httpx.ReadTimeout("slow"), http_error(503), {"jobs": []})
    assert fetch.fetch_with_retry(source, None, "stripe") == {"jobs": []}


def test_gives_up_after_three_attempts():
    source = source_that(*[httpx.ReadTimeout("slow")] * 3)
    with pytest.raises(httpx.ReadTimeout):
        fetch.fetch_with_retry(source, None, "stripe")


def test_client_errors_are_not_retried():
    with pytest.raises(httpx.HTTPStatusError):
        fetch.fetch_with_retry(source_that(http_error(403), {"jobs": []}), None, "stripe")
