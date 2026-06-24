from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Optional


@dataclass
class OptionBar:
    symbol: str
    strike: float
    option_type: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    oi: int
    delta: float = 0.0
    gamma: float = 0.0
    vega: float = 0.0
    theta: float = 0.0
    iv: float = 0.0
    spread: float = 0.0


class Chain:
    def __init__(self, snapshot, atm_round: float = 50, spot: float = 0.0,
                 trading_date: date = None, option_bars: dict = None):
        self._snapshot = snapshot
        self._atm_round = atm_round
        self._spot = spot
        self._trading_date = trading_date
        self._option_bars = option_bars or {}

    def atm(self, option_type: str) -> Optional[OptionBar]:
        if self._snapshot is None:
            return None
        atm_sub = self._snapshot.get_atm(self._atm_round)
        if atm_sub is None:
            return None
        for q in atm_sub.all_quotes():
            if q.option_type == option_type:
                key = (q.symbol, q.option_type)
                extra = self._option_bars.get(key, {})
                return OptionBar(
                    symbol=q.symbol, strike=q.strike,
                    option_type=q.option_type,
                    open=q.open, high=q.high, low=q.low, close=q.close,
                    volume=q.volume, oi=q.oi,
                    delta=extra.get("delta", 0.0),
                    gamma=extra.get("gamma", 0.0),
                    vega=extra.get("vega", 0.0),
                    theta=extra.get("theta", 0.0),
                    iv=extra.get("iv", 0.0),
                    spread=extra.get("spread", 0.0),
                )
        return None

    def get(self, strike: float, option_type: str) -> Optional[OptionBar]:
        if self._snapshot is None:
            return None
        quote = self._snapshot.get_strike(strike, option_type)
        if quote is None:
            return None
        key = (quote.symbol, quote.option_type)
        extra = self._option_bars.get(key, {})
        return OptionBar(
            symbol=quote.symbol, strike=quote.strike,
            option_type=quote.option_type,
            open=quote.open, high=quote.high, low=quote.low, close=quote.close,
            volume=quote.volume, oi=quote.oi,
            delta=extra.get("delta", 0.0),
            gamma=extra.get("gamma", 0.0),
            vega=extra.get("vega", 0.0),
            theta=extra.get("theta", 0.0),
            iv=extra.get("iv", 0.0),
            spread=extra.get("spread", 0.0),
        )

    def all(self) -> list[OptionBar]:
        if self._snapshot is None:
            return []
        result = []
        for q in self._snapshot.all_quotes():
            key = (q.symbol, q.option_type)
            extra = self._option_bars.get(key, {})
            result.append(OptionBar(
                symbol=q.symbol, strike=q.strike,
                option_type=q.option_type,
                open=q.open, high=q.high, low=q.low, close=q.close,
                volume=q.volume, oi=q.oi,
                delta=extra.get("delta", 0.0),
                gamma=extra.get("gamma", 0.0),
                vega=extra.get("vega", 0.0),
                theta=extra.get("theta", 0.0),
                iv=extra.get("iv", 0.0),
                spread=extra.get("spread", 0.0),
            ))
        return result


@dataclass
class Bar:
    time: datetime
    spot: float
    vwap: float
    chain: Chain
    vix: float = 0.0
