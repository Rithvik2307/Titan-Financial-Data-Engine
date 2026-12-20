"""Fetching the price, with the failure handling the first version lacked.

The original call was `requests.get(URL)` with no timeout. A request with no
timeout can block forever: if the server accepts the connection and then
stops sending, the process waits indefinitely and the engine stops polling
without printing anything. It looks alive and is not. That is the single
most common way a Python service dies quietly.

This client sets a timeout on every request, retries transient failures with
exponential backoff and jitter, and reuses one connection.
"""
import logging
import random
import time

log = logging.getLogger(__name__)


class PriceUnavailable(RuntimeError):
    """Every attempt for this poll failed."""


def _requests_transport(url, timeout):
    import requests
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return response.json()


class PriceClient:
    def __init__(self, url, timeout=5.0, max_retries=4, backoff_base=0.5,
                 backoff_cap=8.0, transport=None, sleep=time.sleep,
                 rng=random.random):
        self.url = url
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.backoff_cap = backoff_cap
        # Injected so the tests never touch the network.
        self._transport = transport or _requests_transport
        self._sleep = sleep
        self._rng = rng

    def _delay(self, attempt):
        """Exponential backoff with full jitter.

        Jitter matters: without it, every client retrying a failed service
        comes back at the same instant and knocks it over again.
        """
        ceiling = min(self.backoff_cap, self.backoff_base * (2 ** attempt))
        return self._rng() * ceiling

    @staticmethod
    def _parse(payload):
        try:
            price = float(payload["data"]["amount"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"unexpected response shape: {payload!r}") from exc
        if price <= 0 or price != price:          # price != price catches NaN
            raise ValueError(f"implausible price: {price!r}")
        return price

    def fetch(self):
        """Return the current price, or raise PriceUnavailable."""
        last = None
        for attempt in range(self.max_retries):
            try:
                return self._parse(self._transport(self.url, self.timeout))
            except Exception as exc:                  # noqa: BLE001
                last = exc
                if attempt + 1 < self.max_retries:
                    delay = self._delay(attempt)
                    log.warning("fetch failed (attempt %d/%d): %s; "
                                "retrying in %.2fs",
                                attempt + 1, self.max_retries, exc, delay)
                    self._sleep(delay)
        raise PriceUnavailable(
            f"{self.max_retries} attempts failed; last error: {last}") from last
