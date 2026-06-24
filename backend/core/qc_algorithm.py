from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class QueuedOrder:
    action: str
    symbol: str
    quantity: Optional[int]
    reason: str


class QCAlgorithm:
    def __init__(self):
        self._orders: list[QueuedOrder] = []
        self._logs: list[str] = []
        self.stop_loss_pct: float = 0.0
        self.take_profit_pct: float = 0.0
        self.portfolio = None

    @property
    def open_positions(self):
        if self.portfolio is None:
            return []
        return self.portfolio.positions

    def initialize(self): pass
    def on_start_of_day(self, date): pass
    def on_bar(self, bar): pass
    def on_end_of_day(self, date): pass

    def buy(self, symbol: str, quantity: int = None, reason: str = ""):
        self._orders.append(QueuedOrder("BUY", symbol, quantity, reason))

    def sell(self, symbol: str, quantity: int = None, reason: str = ""):
        self._orders.append(QueuedOrder("SELL", symbol, quantity, reason))

    def short(self, symbol: str, quantity: int = None, reason: str = ""):
        self._orders.append(QueuedOrder("SHORT", symbol, quantity, reason))

    def cover(self, symbol: str, quantity: int = None, reason: str = ""):
        self._orders.append(QueuedOrder("COVER", symbol, quantity, reason))

    def log(self, msg: str):
        self._logs.append(msg)

    def _flush_orders(self) -> list[QueuedOrder]:
        orders = self._orders[:]
        self._orders.clear()
        return orders
