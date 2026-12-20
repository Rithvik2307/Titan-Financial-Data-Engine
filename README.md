# Titan

A small price monitor for the Coinbase spot API: polls on a fixed schedule,
flags statistically unusual moves, and writes every observation to CSV.

Version 2 exists because version 1 claimed things it did not do. This README
says what the code does and what it does not.

## What was wrong with version 1

I wrote on my resume that Titan was a "fault-tolerant pipeline" with
"statistical anomaly detection." Reading my own code, neither was true.

| Claim | Reality in v1 | Fixed in v2 |
| :--- | :--- | :--- |
| Fault tolerant | `requests.get(URL)` with **no timeout**. A hung connection blocks forever; the engine stops polling and prints nothing. No retries. | Timeout on every request, 4 attempts with exponential backoff and jitter |
| 24/7 uptime | `screen`, which does not survive a reboot, a crash, or the OOM killer | A systemd unit with `Restart=always` and start at boot |
| Statistical anomaly detection | A fixed 0.05% deviation from a 10-point mean. Not a statistical test: it means something different in a calm market than a volatile one | Rolling z-score against a 30-point window, alerting at \|z\| >= 3 |
| — | No tests | 27 tests, none touching the network |
| — | README said to change `THRESHOLD = 0.05` to `2.0`; the code actually read `0.0005`, so following the instructions gave a 200% threshold | Thresholds are CLI flags, and the README is accurate |
| — | `requirements.txt` listed pandas and python-dotenv, neither imported | Only what is used |

A no-timeout HTTP call is the most common way a Python service dies quietly:
the process stays up, the logs stop, and nothing reports an error.

## How detection works

A fixed percentage threshold answers "did the price move by more than X?"
That is not the interesting question, because X% is routine in a volatile
hour and unheard of in a calm one.

Titan asks "is this move unusual **for current conditions**?" It keeps a
rolling window of the last 30 prices, computes their mean and sample
standard deviation, and reports the z-score of the newest price:

```latex
z = \frac{p_t - \mu_{t-1}}{\sigma_{t-1}}
```

A price is flagged when |z| >= 3, meaning it sits at least three standard
deviations from the recent mean.

**The current price is judged before it joins the window.** This matters: if
it were added first it would pull the mean toward itself and shrink its own
z-score, which is exactly how a naive implementation misses the large moves
it was built to catch. `test_a_price_cannot_hide_its_own_spike` pins that
behaviour.

## Running it

```bash
pip install -r requirements.txt
python3 main.py                       # defaults: BTC-USD, 10s, window 30, |z|>=3
python3 main.py --pair ETH-USD --z 2.5 --interval 5
python3 main.py --max-polls 3 -v      # a quick smoke test
python3 -m pytest                     # 27 tests, no network needed
```

Every setting is also an environment variable, `TITAN_PAIR`, `TITAN_Z_THRESHOLD`
and so on, which is how the systemd unit configures it.

## Deploying

```bash
sudo cp deploy/titan.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now titan
journalctl -u titan -f
```

## Design notes

- **No drift.** v1 called `sleep(10)` after each cycle, so every poll took ten
  seconds plus the request time and the schedule slid by minutes over a day.
  v2 computes each deadline from a fixed origin.
- **Clean shutdown.** SIGINT and SIGTERM finish the current row, close the
  file and exit. SIGTERM is what systemd sends on stop and reboot.
- **Dependency injection.** The HTTP transport, the sleep function and the
  clock are all injectable, which is why the tests run in 0.04 seconds and
  never touch the network.
- **Flush per row.** One row per ten seconds makes flushing free, and a killed
  process then loses nothing.

## Layout

| Path | Purpose |
| :--- | :--- |
| `titan/config.py` | Settings, with environment overrides |
| `titan/client.py` | HTTP with timeout, retries, backoff and validation |
| `titan/detector.py` | Rolling z-score detector |
| `titan/storage.py` | Append-only CSV sink |
| `titan/engine.py` | Poll loop, drift-free scheduling, signal handling |
| `main.py` | CLI entry point |
| `deploy/titan.service` | systemd unit |
| `tests/` | 27 tests |

## What this is not

A trading system. There is no order execution, no backtesting and no claim
that z-score alerts predict anything. It is a monitoring service, and it is
built to be a correct one.
