"""The polling loop.

Two things the first version got wrong, beyond the missing timeout.

Drift: it called time.sleep(10) after doing the work, so each cycle took
ten seconds plus however long the request took. Over a day the schedule
slides by minutes. This version computes the next deadline from a fixed
origin, so polls land on ten-second boundaries regardless of request time.

Shutdown: Ctrl-C produced a traceback and could leave the CSV mid-write.
This version handles SIGINT and SIGTERM, finishes the row it is on, closes
the file and exits cleanly. SIGTERM matters because that is what systemd
sends on stop and reboot.
"""
import logging
import signal
import threading
import time
from datetime import datetime, timezone

from .client import PriceUnavailable

log = logging.getLogger(__name__)


class Engine:
    def __init__(self, config, client, detector, sink, clock=time.monotonic):
        self.config = config
        self.client = client
        self.detector = detector
        self.sink = sink
        self._clock = clock
        self._stop = threading.Event()
        self.polls = 0
        self.failures = 0
        self.anomalies = 0

    def request_stop(self, *_args):
        log.info("shutdown requested; finishing the current cycle")
        self._stop.set()

    def install_signal_handlers(self):
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, self.request_stop)

    def poll_once(self):
        """One cycle. Returns the Verdict, or None if the fetch failed."""
        self.polls += 1
        try:
            price = self.client.fetch()
        except PriceUnavailable as exc:
            self.failures += 1
            log.error("poll %d: %s", self.polls, exc)
            return None

        verdict = self.detector.observe(price)
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.sink.write(timestamp, self.config.pair, price, verdict)

        if verdict.anomalous:
            self.anomalies += 1
            log.warning("ALERT %s $%.2f  z=%+.2f  %+.4f%% from mean $%.2f",
                        self.config.pair, price, verdict.z_score,
                        verdict.deviation_pct, verdict.mean)
        else:
            log.info("%s $%.2f  z=%+.2f  (%d samples)",
                     self.config.pair, price, verdict.z_score, verdict.samples)
        return verdict

    def run(self, max_polls=None):
        """Poll until stopped, or until max_polls cycles have run."""
        interval = self.config.poll_interval
        origin = self._clock()
        log.info("Titan online. %s every %.0fs, window %d, |z| >= %.1f",
                 self.config.pair, interval, self.config.window,
                 self.config.z_threshold)

        while not self._stop.is_set():
            self.poll_once()
            if max_polls is not None and self.polls >= max_polls:
                break
            # Next deadline from a fixed origin, so the schedule cannot drift.
            elapsed = self._clock() - origin
            wait = interval - (elapsed % interval)
            if self._stop.wait(wait):
                break

        log.info("Titan stopped. %d polls, %d anomalies, %d failed fetches.",
                 self.polls, self.anomalies, self.failures)
        return self
