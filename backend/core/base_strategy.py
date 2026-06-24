from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
from backend.core.event_engine import MarketEvent
from backend.market.option_chain import OptionChainSnapshot


@dataclass
class Order:
    action: str
    symbol: str
    leg_id: int = 0
    reason: str = ""
    quantity: int = 1


class BaseStrategy(ABC):
    @abstractmethod
    def on_market_event(
        self,
        event: MarketEvent,
        chain: OptionChainSnapshot,
        portfolio,
    ) -> Optional[list[Order]]:
        ...
