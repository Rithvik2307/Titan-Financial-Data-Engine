import csv
from titan.detector import RollingZScoreDetector
from titan.storage import CsvSink, FIELDS


def a_verdict():
    d = RollingZScoreDetector(window=10, z_threshold=3.0, min_samples=2)
    for p in [100.0, 101.0, 99.0, 100.5]:
        d.observe(p)
    return d.observe(100.2)


def test_writes_a_header_then_rows(tmp_path):
    path = tmp_path / "out.csv"
    with CsvSink(str(path)) as sink:
        sink.write("2026-01-01T00:00:00+00:00", "BTC-USD", 100.2, a_verdict())
    rows = list(csv.DictReader(path.open()))
    assert list(rows[0]) == FIELDS
    assert rows[0]["pair"] == "BTC-USD"
    assert rows[0]["status"] in {"NORMAL", "ANOMALY"}


def test_appending_does_not_repeat_the_header(tmp_path):
    path = tmp_path / "out.csv"
    for _ in range(2):
        with CsvSink(str(path)) as sink:
            sink.write("2026-01-01T00:00:00+00:00", "BTC-USD", 100.2, a_verdict())
    assert path.read_text().count("timestamp,pair") == 1
    assert len(list(csv.DictReader(path.open()))) == 2


def test_rows_are_flushed_so_a_kill_loses_nothing(tmp_path):
    path = tmp_path / "out.csv"
    sink = CsvSink(str(path))
    sink.write("2026-01-01T00:00:00+00:00", "BTC-USD", 100.2, a_verdict())
    # No close() here: the data must already be on disk.
    assert len(list(csv.DictReader(path.open()))) == 1
    sink.close()
