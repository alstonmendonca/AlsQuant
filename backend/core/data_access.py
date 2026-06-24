import os
import pandas as pd
from datetime import datetime, date, time as dtime
from typing import Generator, Optional, Dict, List
from backend.core.event_engine import MarketEvent, EventType
from backend.market.instruments import InstrumentMaster
from backend.market.option_chain import OptionChainSnapshot, OptionQuote


class DataAccess:
    def __init__(
        self,
        df: pd.DataFrame,
        instrument_master: InstrumentMaster = None,
        underlying_spot_df: pd.DataFrame = None,
        index_data_dir: str = None,
        preloaded_index_data: Dict[str, "pd.Series"] = None,
        preloaded_index_by_date: Dict[str, Dict] = None,
        preloaded_index_by_date_high: Dict[str, Dict] = None,
        preloaded_index_by_date_low: Dict[str, Dict] = None,
    ):
        self.df = df.copy()
        self.instrument_master = instrument_master or InstrumentMaster()
        self.underlying_spot_df = underlying_spot_df

        if "datetime" in self.df.columns:
            self.df["datetime"] = pd.to_datetime(self.df["datetime"])

        self._parse_instruments()

        if "datetime" in self.df.columns:
            self.df["date"] = self.df["datetime"].dt.date

        self._index_data: Dict[str, pd.Series] = {}
        self._index_by_date: Dict[str, Dict] = {}
        self._index_by_date_high: Dict[str, Dict] = {}
        self._index_by_date_low: Dict[str, Dict] = {}
        if preloaded_index_data is not None:
            self._index_data = preloaded_index_data
            self._index_by_date = preloaded_index_by_date or {}
            self._index_by_date_high = preloaded_index_by_date_high or {}
            self._index_by_date_low = preloaded_index_by_date_low or {}
        else:
            self._load_index_data(index_data_dir)

    def _parse_instruments(self):
        if "symbol" not in self.df.columns:
            return

        unique_symbols = self.df["symbol"].unique()
        self._instrument_map: Dict[str, dict] = {}
        for symbol in unique_symbols:
            inst = self.instrument_master.parse_symbol(symbol)
            self._instrument_map[symbol] = {
                "underlying": inst.underlying,
                "strike": inst.strike,
                "option_type": inst.option_type,
                "expiry": inst.expiry,
                "instrument_type": inst.instrument_type,
                "futures_month": inst.futures_month,
            }

    def _load_index_data(self, index_data_dir: str = None):
        if index_data_dir is None:
            this_dir = os.path.dirname(os.path.abspath(__file__))
            index_data_dir = os.path.join(
                os.path.dirname(os.path.dirname(this_dir)),
                "..", "GDFL_DATA", "clean"
            )
            index_data_dir = os.path.normpath(index_data_dir)

        index_files = {
            "NIFTY": os.path.join(index_data_dir, "index_nifty.parquet"),
            "BANKNIFTY": os.path.join(index_data_dir, "index_banknifty.parquet"),
            "VIX": os.path.join(index_data_dir, "index_vix.parquet"),
            "SENSEX": os.path.join(index_data_dir, "index_sensex.parquet"),
        }

        for underlying, path in index_files.items():
            if os.path.exists(path):
                idf = pd.read_parquet(path)
                idf["datetime"] = pd.to_datetime(idf["datetime"])
                self._index_data[underlying] = idf.set_index("datetime")["close"]

    def _get_index_price(self, underlying: str, timestamp) -> Optional[float]:
        if underlying not in self._index_data:
            return None
        idx_series = self._index_data[underlying]
        if timestamp in idx_series.index:
            return float(idx_series[timestamp])
        return None

    def get_vix(self, timestamp) -> Optional[float]:
        return self._get_index_price("VIX", timestamp)

    def get_trading_dates(self) -> List[date]:
        if "date" in self.df.columns:
            return sorted(self.df["date"].unique())
        return []

    def get_data_for_day(self, trading_date: date) -> pd.DataFrame:
        return self.df[self.df["date"] == trading_date].copy()

    def iter_events_for_day(
        self,
        trading_date: date,
        underlying_price_col: str = None
    ) -> Generator[MarketEvent, None, None]:
        day_data = self.get_data_for_day(trading_date)
        if day_data.empty:
            return

        day_index_prices: Dict[str, Dict] = {}
        if self._index_by_date:
            for underlying, by_date in self._index_by_date.items():
                if trading_date in by_date:
                    day_index_prices[underlying] = by_date[trading_date]
        else:
            for underlying, idx_series in self._index_data.items():
                day_mask = idx_series.index.date == trading_date
                day_prices = idx_series[day_mask]
                if not day_prices.empty:
                    day_index_prices[underlying] = day_prices.to_dict()

        day_data = day_data.sort_values("datetime")

        for _, row in day_data.iterrows():
            symbol = row.get("symbol", "")
            inst_info = self._instrument_map.get(symbol, {})
            underlying = inst_info.get("underlying", "")
            timestamp = row["datetime"]
            close_price = float(row.get("close", 0))

            underlying_price = 0.0
            if underlying in day_index_prices:
                underlying_price = day_index_prices[underlying].get(timestamp, 0.0)

            if underlying_price == 0.0:
                is_futures_proxy = (
                    inst_info.get("instrument_type") == "FUTURES"
                    and inst_info.get("futures_month", 0) == 1
                )
                if is_futures_proxy:
                    underlying_price = close_price

            event = MarketEvent(
                timestamp=timestamp,
                symbol=symbol,
                open=float(row.get("open", 0)),
                high=float(row.get("high", 0)),
                low=float(row.get("low", 0)),
                close=close_price,
                volume=int(row.get("volume", 0)),
                oi=int(row.get("oi", 0)),
                underlying=underlying,
                strike=inst_info.get("strike", 0.0),
                option_type=inst_info.get("option_type", ""),
                expiry=inst_info.get("expiry"),
                underlying_price=underlying_price,
            )

            yield event

    def get_nearest_expiry(
        self,
        underlying: str,
        trading_date: date,
    ) -> Optional[date]:
        day_data = self.df[self.df["date"] == trading_date]
        if day_data.empty:
            return None

        expiries = set()
        for sym in day_data["symbol"].unique():
            info = self._instrument_map.get(sym, {})
            if (info.get("underlying") == underlying
                    and info.get("instrument_type") == "OPTION"
                    and info.get("expiry") is not None):
                expiries.add(info["expiry"])

        if not expiries:
            return None

        future_expiries = [e for e in expiries if e >= trading_date]
        if future_expiries:
            return min(future_expiries)
        return min(expiries, key=lambda e: abs((e - trading_date).days))

    def get_option_chain(
        self,
        underlying: str,
        timestamp: datetime,
        expiry: date,
        underlying_price: float = 0.0
    ) -> OptionChainSnapshot:
        mask = (self.df["datetime"] == timestamp)
        snapshot_data = self.df[mask]

        options_at_ts = []
        for _, row in snapshot_data.iterrows():
            symbol = row.get("symbol", "")
            inst_info = self._instrument_map.get(symbol, {})
            if (inst_info.get("underlying") == underlying
                    and inst_info.get("instrument_type") == "OPTION"):
                options_at_ts.append((row, inst_info))

        actual_expiry = expiry
        matching = [o for o in options_at_ts if o[1].get("expiry") == expiry]
        if not matching and options_at_ts:
            available_expiries = set(o[1].get("expiry") for o in options_at_ts if o[1].get("expiry"))
            future_expiries = [e for e in available_expiries if e >= timestamp.date()]
            if future_expiries:
                actual_expiry = min(future_expiries)
            elif available_expiries:
                actual_expiry = min(available_expiries, key=lambda e: abs((e - timestamp.date()).days))
            matching = [o for o in options_at_ts if o[1].get("expiry") == actual_expiry]

        chain = OptionChainSnapshot(
            underlying=underlying,
            underlying_price=underlying_price,
            expiry=actual_expiry,
            timestamp=timestamp,
        )

        for row, inst_info in matching:
            quote = OptionQuote(
                symbol=row.get("symbol", ""),
                strike=inst_info.get("strike", 0.0),
                option_type=inst_info.get("option_type", ""),
                expiry=actual_expiry,
                ltp=float(row.get("close", 0)),
                open=float(row.get("open", 0)),
                high=float(row.get("high", 0)),
                low=float(row.get("low", 0)),
                close=float(row.get("close", 0)),
                volume=int(row.get("volume", 0)),
                oi=int(row.get("oi", 0)),
                timestamp=timestamp,
            )
            chain.add_quote(quote)

        return chain

    def get_spot_price(
        self,
        underlying: str,
        timestamp: datetime
    ) -> Optional[float]:
        idx_price = self._get_index_price(underlying, timestamp)
        if idx_price is not None:
            return idx_price

        if self.underlying_spot_df is not None:
            mask = (
                (self.underlying_spot_df["datetime"] == timestamp) &
                (self.underlying_spot_df["symbol"].str.contains(underlying))
            )
            rows = self.underlying_spot_df[mask]
            if not rows.empty:
                return float(rows.iloc[0]["close"])

        return None
