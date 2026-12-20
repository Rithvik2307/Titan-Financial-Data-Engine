"""Entry point.  python3 main.py --help"""
import argparse
import logging
import sys

from titan import Config, CsvSink, Engine, PriceClient, RollingZScoreDetector


def build_parser():
    p = argparse.ArgumentParser(description="Titan price monitor")
    p.add_argument("--pair", help="trading pair, e.g. BTC-USD")
    p.add_argument("--interval", type=float, help="seconds between polls")
    p.add_argument("--window", type=int, help="prices in the rolling window")
    p.add_argument("--z", type=float, dest="z_threshold",
                   help="standard deviations that count as anomalous")
    p.add_argument("--csv", dest="csv_path", help="output CSV path")
    p.add_argument("--max-polls", type=int,
                   help="stop after this many polls (useful for a smoke test)")
    p.add_argument("-v", "--verbose", action="store_true")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    base = Config.from_env()
    config = Config(
        pair=args.pair or base.pair,
        poll_interval=args.interval or base.poll_interval,
        window=args.window or base.window,
        z_threshold=args.z_threshold or base.z_threshold,
        min_samples=base.min_samples,
        request_timeout=base.request_timeout,
        max_retries=base.max_retries,
        csv_path=args.csv_path or base.csv_path,
    )

    client = PriceClient(config.url, timeout=config.request_timeout,
                         max_retries=config.max_retries,
                         backoff_base=config.backoff_base,
                         backoff_cap=config.backoff_cap)
    detector = RollingZScoreDetector(config.window, config.z_threshold,
                                     config.min_samples)
    with CsvSink(config.csv_path) as sink:
        engine = Engine(config, client, detector, sink)
        engine.install_signal_handlers()
        engine.run(max_polls=args.max_polls)
    return 0


if __name__ == "__main__":
    sys.exit(main())
