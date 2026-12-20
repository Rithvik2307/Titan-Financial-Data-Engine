"""Configuration, in one place, overridable from the environment."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    pair: str = "BTC-USD"
    poll_interval: float = 10.0      # seconds between polls
    window: int = 30                 # prices held for the rolling statistics
    z_threshold: float = 3.0         # standard deviations that count as anomalous
    min_samples: int = 10            # no verdict until the window has this many
    request_timeout: float = 5.0     # seconds before a request is abandoned
    max_retries: int = 4             # attempts per poll before giving up
    backoff_base: float = 0.5        # first retry waits this long, then doubles
    backoff_cap: float = 8.0         # never wait longer than this between retries
    csv_path: str = "titan_data.csv"

    @property
    def url(self) -> str:
        return f"https://api.coinbase.com/v2/prices/{self.pair}/spot"

    @classmethod
    def from_env(cls, env=None):
        import os
        env = os.environ if env is None else env
        def get(name, cast, default):
            raw = env.get(f"TITAN_{name.upper()}")
            return default if raw is None else cast(raw)
        return cls(
            pair=get("pair", str, cls.pair),
            poll_interval=get("poll_interval", float, cls.poll_interval),
            window=get("window", int, cls.window),
            z_threshold=get("z_threshold", float, cls.z_threshold),
            min_samples=get("min_samples", int, cls.min_samples),
            request_timeout=get("request_timeout", float, cls.request_timeout),
            max_retries=get("max_retries", int, cls.max_retries),
            csv_path=get("csv_path", str, cls.csv_path),
        )
