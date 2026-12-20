import csv
from titan.client import PriceClient, PriceUnavailable
from titan.config import Config
from titan.detector import RollingZScoreDetector
from titan.engine import Engine
from titan.storage import CsvSink


class FakeClock:
    def __init__(self):
        self.now = 0.0
    def __call__(self):
        return self.now


def build(tmp_path, prices, **cfg):
    config = Config(poll_interval=10.0, window=10, z_threshold=3.0,
                    min_samples=5, csv_path=str(tmp_path / "t.csv"), **cfg)
    queue = list(prices)
    def transport(url, timeout):
        if not queue:
            raise ConnectionError("exhausted")
        value = queue.pop(0)
        if isinstance(value, Exception):
            raise value
        return {"data": {"amount": str(value)}}
    client = PriceClient(config.url, transport=transport,
                         sleep=lambda s: None, rng=lambda: 0.0, max_retries=2)
    detector = RollingZScoreDetector(config.window, config.z_threshold,
                                     config.min_samples)
    sink = CsvSink(config.csv_path)
    engine = Engine(config, client, detector, sink, clock=FakeClock())
    engine._stop.wait = lambda timeout=None: False    # no real sleeping
    return engine, sink, config


def test_runs_a_fixed_number_of_polls(tmp_path):
    engine, sink, config = build(tmp_path, [100.0 + i * 0.1 for i in range(10)])
    engine.run(max_polls=6)
    sink.close()
    assert engine.polls == 6
    assert len(list(csv.DictReader(open(config.csv_path)))) == 6


def test_a_failed_fetch_does_not_stop_the_engine(tmp_path):
    prices = [100.0, 100.1, ConnectionError("x"), ConnectionError("x"),
              100.2, 100.3]
    engine, sink, config = build(tmp_path, prices)
    engine.run(max_polls=4)
    sink.close()
    assert engine.polls == 4
    assert engine.failures == 1          # one poll exhausted its retries
    rows = list(csv.DictReader(open(config.csv_path)))
    assert len(rows) == 3                # the failed poll writes no row


def test_counts_anomalies(tmp_path):
    steady = [100.0 + (i % 3) * 0.05 for i in range(12)]
    engine, sink, config = build(tmp_path, steady + [160.0])
    engine.run(max_polls=13)
    sink.close()
    assert engine.anomalies >= 1


def test_stop_request_ends_the_loop(tmp_path):
    engine, sink, _ = build(tmp_path, [100.0] * 50)
    engine._stop.wait = lambda timeout=None: True     # stop set during the wait
    engine.run()
    sink.close()
    assert engine.polls == 1
