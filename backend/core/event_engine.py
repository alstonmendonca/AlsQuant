from dataclasses import dataclass, field
from datetime import datetime, date
from enum import Enum, auto
from typing import Optional


class EventType(Enum):
    MARKET = auto()
    SIGNAL = auto()
    ORDER = auto()
    FILL = auto()


@dataclass
class MarketEvent:
    timestamp: datetime
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    oi: int
    underlying: str
    strike: float
    option_type: str
    expiry: Optional[date]
    underlying_price: float
    underlying_high: float = 0.0
    underlying_low: float = 0.0
    spot: float = 0.0
    vwap: float = 0.0
