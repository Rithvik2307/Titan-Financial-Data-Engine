"""Titan: a small, tested price monitor for the Coinbase spot API."""
from .client import PriceClient, PriceUnavailable
from .config import Config
from .detector import RollingZScoreDetector, Verdict
from .engine import Engine
from .storage import CsvSink

__version__ = "2.0.0"
__all__ = ["Config", "PriceClient", "PriceUnavailable",
           "RollingZScoreDetector", "Verdict", "CsvSink", "Engine"]
