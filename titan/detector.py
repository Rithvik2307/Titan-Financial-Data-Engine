"""Anomaly detection.

The first version compared the price to a 10-point rolling mean and alerted
when it differed by more than a fixed 0.05%. That is not a statistical test.
A fixed percentage means something completely different in a calm market
than in a volatile one, so the alert rate depends on conditions rather than
on anything being unusual.

This version uses a rolling z-score: how many standard deviations the price
sits from the recent mean, with both estimated from the window and the
current price excluded so a point cannot influence its own verdict.
"""
import math
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Verdict:
    anomalous: bool
    z_score: float
    deviation_pct: float
    mean: float
    stdev: float
    samples: int

    @property
    def status(self) -> str:
        return "ANOMALY" if self.anomalous else "NORMAL"


class RollingZScoreDetector:
    def __init__(self, window=30, z_threshold=3.0, min_samples=10):
        if window < 2:
            raise ValueError("window must be at least 2")
        if min_samples < 2:
            raise ValueError("min_samples must be at least 2")
        self.window = window
        self.z_threshold = z_threshold
        self.min_samples = min_samples
        self._prices = deque(maxlen=window)

    def __len__(self):
        return len(self._prices)

    def observe(self, price):
        """Judge a price against the window, then add it to the window.

        Judging before adding is deliberate. If the price were added first it
        would shift the mean toward itself and shrink its own z-score, which
        hides exactly the large moves the detector exists to catch.
        """
        verdict = self._judge(price)
        self._prices.append(price)
        return verdict

    def _judge(self, price):
        n = len(self._prices)
        if n < self.min_samples:
            return Verdict(False, 0.0, 0.0, price, 0.0, n)

        mean = sum(self._prices) / n
        # Sample standard deviation, Bessel-corrected.
        variance = sum((p - mean) ** 2 for p in self._prices) / (n - 1)
        stdev = math.sqrt(variance)
        deviation_pct = (price - mean) / mean * 100.0 if mean else 0.0

        if stdev == 0.0:
            # A flat window. Any change at all is a move, but a z-score is
            # undefined, so fall back to asking whether the price moved.
            return Verdict(price != mean, 0.0, deviation_pct, mean, 0.0, n)

        z = (price - mean) / stdev
        return Verdict(abs(z) >= self.z_threshold, z, deviation_pct,
                       mean, stdev, n)
