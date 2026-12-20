"""Writing results to disk so they survive a restart."""
import csv
import os

FIELDS = ["timestamp", "pair", "price", "status", "z_score",
          "deviation_pct", "mean", "stdev", "samples"]


class CsvSink:
    """Append-only CSV. Opened once, flushed per row.

    Flushing every row costs little at one row per ten seconds and means a
    killed process loses nothing. The first version reopened the file for
    every single write, which is slower and no safer.
    """

    def __init__(self, path):
        self.path = path
        is_new = not os.path.exists(path) or os.path.getsize(path) == 0
        self._handle = open(path, "a", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._handle, fieldnames=FIELDS)
        if is_new:
            self._writer.writeheader()
            self._handle.flush()

    def write(self, timestamp, pair, price, verdict):
        self._writer.writerow({
            "timestamp": timestamp,
            "pair": pair,
            "price": f"{price:.2f}",
            "status": verdict.status,
            "z_score": f"{verdict.z_score:.4f}",
            "deviation_pct": f"{verdict.deviation_pct:.6f}",
            "mean": f"{verdict.mean:.2f}",
            "stdev": f"{verdict.stdev:.4f}",
            "samples": verdict.samples,
        })
        self._handle.flush()

    def close(self):
        if not self._handle.closed:
            self._handle.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
