import pytest
from titan.client import PriceClient, PriceUnavailable

GOOD = {"data": {"amount": "64250.17"}}


def client(transport, **kw):
    slept = []
    c = PriceClient("https://example.invalid", transport=transport,
                    sleep=slept.append, rng=lambda: 1.0, **kw)
    return c, slept


def test_parses_a_good_response():
    c, _ = client(lambda url, timeout: GOOD)
    assert c.fetch() == pytest.approx(64250.17)


def test_passes_a_timeout_on_every_request():
    """The bug this client exists to fix: a request with no timeout can
    block forever, and the engine stops polling without any error."""
    seen = []
    def transport(url, timeout):
        seen.append(timeout)
        return GOOD
    c, _ = client(transport, timeout=2.5)
    c.fetch()
    assert seen == [2.5]


def test_retries_then_succeeds():
    calls = {"n": 0}
    def flaky(url, timeout):
        calls["n"] += 1
        if calls["n"] < 3:
            raise ConnectionError("boom")
        return GOOD
    c, slept = client(flaky, max_retries=4)
    assert c.fetch() == pytest.approx(64250.17)
    assert calls["n"] == 3
    assert len(slept) == 2


def test_gives_up_after_max_retries():
    def always_fails(url, timeout):
        raise ConnectionError("down")
    c, slept = client(always_fails, max_retries=3)
    with pytest.raises(PriceUnavailable):
        c.fetch()
    assert len(slept) == 2          # it sleeps between attempts, not after the last


def test_backoff_grows_and_is_capped():
    c, _ = client(lambda url, timeout: GOOD, backoff_base=0.5, backoff_cap=4.0)
    delays = [c._delay(i) for i in range(6)]      # rng is pinned to 1.0
    assert delays[:4] == [0.5, 1.0, 2.0, 4.0]
    assert all(d <= 4.0 for d in delays)


@pytest.mark.parametrize("payload", [
    {}, {"data": {}}, {"data": {"amount": "not-a-number"}},
    {"data": {"amount": "-5"}}, {"data": {"amount": "0"}}, None,
])
def test_rejects_malformed_or_implausible_payloads(payload):
    c, _ = client(lambda url, timeout: payload, max_retries=1)
    with pytest.raises(PriceUnavailable):
        c.fetch()
