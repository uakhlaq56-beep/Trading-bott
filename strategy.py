from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
import ccxt

Signal = Literal["BUY", "SELL", "HOLD"]


@dataclass
class StrategyResult:
    symbol: str
    timeframe: str
    close: float
    fast_sma: float
    slow_sma: float
    signal: Signal


def fetch_closes(
    exchange_id: str,
    symbol: str,
    timeframe: str,
    limit: int = 60,
) -> list[float]:
    exchange_cls = getattr(ccxt, exchange_id)
    exchange = exchange_cls({"enableRateLimit": True})
    ohlcv = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
    closes = [float(candle[4]) for candle in ohlcv if len(candle) >= 5]
    if len(closes) < 25:
        raise ValueError(f"Not enough candles returned for {symbol} ({len(closes)})")
    return closes


def compute_sma_crossover(
    closes: list[float],
    fast_period: int = 9,
    slow_period: int = 21,
) -> tuple[float, float, float, float, float]:
    if len(closes) < slow_period + 2:
        raise ValueError("Need at least slow_period + 2 candles for crossover check")

    prev_fast = sum(closes[-fast_period - 1 : -1]) / fast_period
    prev_slow = sum(closes[-slow_period - 1 : -1]) / slow_period
    curr_fast = sum(closes[-fast_period:]) / fast_period
    curr_slow = sum(closes[-slow_period:]) / slow_period
    latest_close = closes[-1]
    return latest_close, prev_fast, prev_slow, curr_fast, curr_slow


def evaluate_market(
    exchange_id: str = "binance",
    symbol: str = "BTC/USDT",
    timeframe: str = "15m",
    fast_period: int = 9,
    slow_period: int = 21,
) -> StrategyResult:
    closes = fetch_closes(
        exchange_id=exchange_id,
        symbol=symbol,
        timeframe=timeframe,
        limit=max(60, slow_period + 15),
    )
    close, prev_fast, prev_slow, curr_fast, curr_slow = compute_sma_crossover(
        closes=closes,
        fast_period=fast_period,
        slow_period=slow_period,
    )

    signal: Signal = "HOLD"
    if prev_fast <= prev_slow and curr_fast > curr_slow:
        signal = "BUY"
    elif prev_fast >= prev_slow and curr_fast < curr_slow:
        signal = "SELL"

    return StrategyResult(
        symbol=symbol,
        timeframe=timeframe,
        close=close,
        fast_sma=curr_fast,
        slow_sma=curr_slow,
        signal=signal,
    )
