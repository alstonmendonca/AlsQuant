from dataclasses import dataclass, field
from datetime import date
from typing import Optional
import re


MONTH_MAP = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

UNDERLYINGS = ("NIFTY", "BANKNIFTY", "SENSEX")


@dataclass
class Instrument:
    underlying: str
    strike: float = 0.0
    option_type: str = ""
    expiry: Optional[date] = None
    instrument_type: str = ""
    futures_month: int = 0


class InstrumentMaster:
    def __init__(self):
        self._cache: dict[str, Instrument] = {}

    def parse_symbol(self, sym: str) -> Instrument:
        if sym in self._cache:
            return self._cache[sym]

        inst = self._parse(sym)
        self._cache[sym] = inst
        return inst

    def _parse(self, sym: str) -> Instrument:
        for underlying in UNDERLYINGS:
            if not sym.startswith(underlying):
                continue
            body = sym[len(underlying):]

            futures_match = re.match(r"-(I{1,3})$", body)
            if futures_match:
                month_map = {"I": 1, "II": 2, "III": 3}
                return Instrument(
                    underlying=underlying,
                    instrument_type="FUTURES",
                    futures_month=month_map[futures_match.group(1)],
                )

            if body.endswith("FUT"):
                return Instrument(
                    underlying=underlying,
                    instrument_type="FUTURES",
                )

            opt_match = re.match(
                r"^(\d{2})([A-Z]{3})(\d{2})(\d+)(CE|PE)$", body
            )
            if opt_match:
                day, mon, yr, strike_str, opt_type = opt_match.groups()
                month_num = MONTH_MAP.get(mon)
                if month_num is None:
                    break
                try:
                    expiry = date(2000 + int(yr), month_num, int(day))
                except ValueError:
                    break
                return Instrument(
                    underlying=underlying,
                    strike=float(strike_str),
                    option_type=opt_type,
                    expiry=expiry,
                    instrument_type="OPTION",
                )

            break

        return Instrument(underlying=sym)
