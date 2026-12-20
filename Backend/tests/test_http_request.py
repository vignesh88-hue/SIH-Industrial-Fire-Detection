import pytest
import requests

from pipeline import utils


class FakeResponse:
    def __init__(self, status):
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(response=self)


@pytest.fixture
def sleeps(monkeypatch):
    waits = []
    monkeypatch.setattr(utils.time, "sleep", waits.append)
    return waits


def fake_requests(monkeypatch, outcomes):
    """Make requests.request return or raise each outcome in turn; returns the kwargs of each call."""
    calls = []

    def request(method, url, **kwargs):
        calls.append(kwargs)
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(utils.requests, "request", request)
    return calls


def test_recovers_from_outage_with_growing_waits(monkeypatch, sleeps):
    down = requests.exceptions.ConnectionError("Network is unreachable")
    calls = fake_requests(monkeypatch, [down, down, down, FakeResponse(200)])

    response = utils.http_request("GET", "https://example.test")

    assert response.status_code == 200
    assert sleeps == [30, 60, 120]
    assert calls[0]["timeout"] == utils.DEFAULT_TIMEOUT


def test_gives_up_after_last_attempt(monkeypatch, sleeps):
    down = requests.exceptions.ConnectionError("Network is unreachable")
    fake_requests(monkeypatch, [down] * 4)

    with pytest.raises(requests.exceptions.ConnectionError):
        utils.http_request("GET", "https://example.test")
    assert sleeps == [30, 60, 120]


def test_client_error_fails_without_retry(monkeypatch, sleeps):
    fake_requests(monkeypatch, [FakeResponse(403)])

    with pytest.raises(requests.exceptions.HTTPError):
        utils.http_request("GET", "https://example.test")
    assert sleeps == []


def test_explicit_timeout_is_kept(monkeypatch, sleeps):
    calls = fake_requests(monkeypatch, [FakeResponse(200)])

    utils.http_request("POST", "https://example.test", retries=1, timeout=120)

    assert calls[0]["timeout"] == 120
