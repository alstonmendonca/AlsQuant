from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Optional


@dataclass
class OptionQuote:
    symbol: str
    strike: float
    option_type: str
    expiry: Optional[date]
    ltp: float
    open: float
    high: float
    low: float
    close: float
    volume: int
    oi: int
    timestamp: datetime


class OptionChainSnapshot:
    def __init__(
        self,
        underlying: str,
        underlying_price: float,
        expiry: Optional[date],
        timestamp: datetime,
    ):
        self.underlying = underlying
        self.underlying_price = underlying_price
        self.expiry = expiry
        self.timestamp = timestamp
        self._quotes: dict[tuple[float, str], OptionQuote] = {}

    def add_quote(self, quote: OptionQuote):
        key = (quote.strike, quote.option_type)
        self._quotes[key] = quote

    def get_atm(self, atm_round: float) -> "OptionChainSnapshot":
        if not self._quotes or self.underlying_price <= 0:
            return OptionChainSnapshot(self.underlying, self.underlying_price, self.expiry, self.timestamp)

        atm_strike = round(self.underlying_price / atm_round) * atm_round

        filtered = OptionChainSnapshot(
            underlying=self.underlying,
            underlying_price=self.underlying_price,
            expiry=self.expiry,
            timestamp=self.timestamp,
        )
        for key, quote in self._quotes.items():
            if key[0] == atm_strike:
                filtered._quotes[key] = quote
        return filtered

    def get_strike(
        self, strike: float, option_type: str
    ) -> Optional[OptionQuote]:
        return self._quotes.get((strike, option_type))

    def all_quotes(self) -> list[OptionQuote]:
        return list(self._quotes.values())
