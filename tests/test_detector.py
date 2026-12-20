import pytest
from titan.detector import RollingZScoreDetector


def feed(detector, prices):
    return [detector.observe(p) for p in prices]


def test_no_verdict_before_min_samples():
    d = RollingZScoreDetector(window=30, z_threshold=3.0, min_samples=10)
    verdicts = feed(d, [100.0] * 9)
    assert all(not v.anomalous for v in verdicts)
    assert all(v.samples < 10 for v in verdicts)


def test_steady_prices_are_not_anomalous():
    d = RollingZScoreDetector(window=30, z_threshold=3.0, min_samples=10)
    feed(d, [100.0 + (i % 3) * 0.1 for i in range(30)])
    assert not d.observe(100.1).anomalous


def test_large_jump_is_flagged():
    d = RollingZScoreDetector(window=30, z_threshold=3.0, min_samples=10)
    feed(d, [100.0 + (i % 3) * 0.1 for i in range(30)])
    v = d.observe(140.0)
    assert v.anomalous
    assert v.z_score > 3.0
    assert v.deviation_pct > 0


def test_a_price_cannot_hide_its_own_spike():
    """The price is judged BEFORE it enters the window.

    If it were added first it would pull the mean toward itself and shrink
    its own z-score, which is how a naive implementation misses real moves.
    """
    judged_first = RollingZScoreDetector(window=10, z_threshold=3.0, min_samples=5)
    feed(judged_first, [100.0, 100.1, 99.9, 100.0, 100.2, 99.8, 100.1])
    assert judged_first.observe(120.0).anomalous


def test_flat_window_has_no_standard_deviation():
    d = RollingZScoreDetector(window=10, z_threshold=3.0, min_samples=5)
    feed(d, [100.0] * 10)
    v = d.observe(100.0)
    assert v.stdev == 0.0 and not v.anomalous
    d2 = RollingZScoreDetector(window=10, z_threshold=3.0, min_samples=5)
    feed(d2, [100.0] * 10)
    assert d2.observe(101.0).anomalous      # any move off a flat line counts


def test_window_is_bounded():
    d = RollingZScoreDetector(window=5, z_threshold=3.0, min_samples=2)
    feed(d, range(100))
    assert len(d) == 5


def test_threshold_is_respected():
    loose = RollingZScoreDetector(window=30, z_threshold=10.0, min_samples=10)
    feed(loose, [100.0 + (i % 3) * 0.1 for i in range(30)])
    tight = RollingZScoreDetector(window=30, z_threshold=1.0, min_samples=10)
    feed(tight, [100.0 + (i % 3) * 0.1 for i in range(30)])
    assert tight.observe(100.5).anomalous
    assert not loose.observe(100.5).anomalous


@pytest.mark.parametrize("window,min_samples", [(1, 2), (10, 1)])
def test_invalid_configuration_is_rejected(window, min_samples):
    with pytest.raises(ValueError):
        RollingZScoreDetector(window=window, min_samples=min_samples)
