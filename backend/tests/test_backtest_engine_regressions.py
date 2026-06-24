import unittest
from datetime import date, datetime

from backend.core.engine import Portfolio, _run_day_precomputed
from backend.core.event_engine import MarketEvent
from backend.core.strategy_v2 import ShortStraddleStrategy
from backend.market.option_chain import OptionChainSnapshot, OptionQuote


EXPIRY = date(2024, 1, 25)


def make_quote(ts, strike, option_type, close, open_=None, high=None, low=None):
    open_ = close if open_ is None else open_
    high = close if high is None else high
    low = close if low is None else low
    symbol = f"NIFTY{EXPIRY:%y%m%d}{int(strike)}{option_type}"
    return OptionQuote(
        symbol=symbol,
        strike=strike,
        option_type=option_type,
        expiry=EXPIRY,
        ltp=close,
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=1000,
        oi=1000,
        timestamp=ts,
    )


def make_event(quote, spot):
    return MarketEvent(
        timestamp=quote.timestamp,
        symbol=quote.symbol,
        open=quote.open,
        high=quote.high,
        low=quote.low,
        close=quote.close,
        volume=quote.volume,
        oi=quote.oi,
        underlying="NIFTY",
        strike=quote.strike,
        option_type=quote.option_type,
        expiry=quote.expiry,
        underlying_price=spot,
    )


def make_precomputed(bars):
    events_by_ts = {}
    chains_by_ts = {}
    for ts, spot, quote_defs in bars:
        quotes = [make_quote(ts, *quote_def) for quote_def in quote_defs]
        events_by_ts[ts] = [make_event(quote, spot) for quote in quotes]
        chain = OptionChainSnapshot("NIFTY", spot, EXPIRY, ts)
        for quote in quotes:
            chain.add_quote(quote)
        chains_by_ts[ts] = chain
    return {"events_by_ts": events_by_ts, "chains_by_ts": chains_by_ts}


class BacktestEngineRegressionTests(unittest.TestCase):
    def run_straddle(self, bars, exit_time="15:15"):
        portfolio = Portfolio(1_000_000, 50)
        strategy = ShortStraddleStrategy(4, 15, exit_time=exit_time)
        return _run_day_precomputed(
            make_precomputed(bars),
            portfolio,
            strategy,
            stop_loss_pct=4,
            take_profit_pct=15,
            slippage_pct=0,
        )

    def test_short_straddle_enters_one_straddle_and_skips_fill_bar_sl(self):
        """Strategy enters one straddle per day (no cycle exit). Verify fill-bar SL guard works."""
        bars = [
            (
                datetime(2024, 1, 1, 9, 15),
                10000,
                [
                    (10000, "CE", 100, 100, 101, 99),
                    (10000, "PE", 100, 100, 101, 99),
                ],
            ),
            (
                datetime(2024, 1, 1, 9, 16),
                10000,
                [
                    (10000, "CE", 80, 100, 120, 79),
                    (10000, "PE", 80, 100, 120, 79),
                ],
            ),
            (
                datetime(2024, 1, 1, 9, 17),
                10000,
                [
                    (10000, "CE", 50, 50, 60, 45),
                    (10000, "PE", 50, 50, 60, 45),
                ],
            ),
        ]

        portfolio = self.run_straddle(bars)

        # Only one straddle (2 legs) — no cycle exit means no re-entry
        self.assertEqual(len(portfolio.positions), 2)
        self.assertEqual(
            sorted((p.symbol[-7:], p.entry_price, p.entry_time.strftime("%H:%M")) for p in portfolio.positions),
            [
                ("10000CE", 100.0, "09:15"),
                ("10000PE", 100.0, "09:15"),
            ],
        )
        self.assertFalse(
            any(t["entry_time"] == t["exit_time"] and t["exit_reason"] == "stop_loss" for t in portfolio.closed_trades)
        )

    def test_exit_time_squares_off_positions_entered_before_cutoff(self):
        """Strategy enters at 15:14 (before 15:15 exit), engine squares off at 15:15."""
        bars = [
            (
                datetime(2024, 1, 1, 15, 14),
                10000,
                [
                    (10000, "CE", 100, 100, 101, 99),
                    (10000, "PE", 100, 100, 101, 99),
                ],
            ),
            (
                datetime(2024, 1, 1, 15, 15),
                10000,
                [
                    (10000, "CE", 100, 100, 101, 99),
                    (10000, "PE", 100, 100, 101, 99),
                ],
            ),
        ]

        portfolio = self.run_straddle(bars)

        # Positions entered at 15:14, squared off at 15:15
        self.assertEqual(portfolio.positions, [])
        self.assertEqual(len(portfolio.closed_trades), 2)
        self.assertTrue(all(t["exit_reason"] == "square_off" for t in portfolio.closed_trades))

    def test_fill_bar_sl_guard_does_not_depend_only_on_timestamp_equality(self):
        class TimestampDriftPortfolio(Portfolio):
            def short(self, timestamp, symbol, price, lot_size=None, leg_id=0):
                opened = super().short(timestamp, symbol, price, lot_size=lot_size, leg_id=leg_id)
                if opened:
                    pos = self.get_position(leg_id, symbol)
                    pos.entry_time = timestamp.isoformat()
                return opened

        bars = [
            (
                datetime(2024, 1, 1, 9, 15),
                10000,
                [
                    (10000, "CE", 100, 100, 101, 99),
                    (10000, "PE", 100, 100, 101, 99),
                ],
            ),
            (
                datetime(2024, 1, 1, 9, 16),
                10000,
                [
                    (10000, "CE", 80, 100, 120, 79),
                    (10000, "PE", 80, 100, 120, 79),
                ],
            ),
        ]

        portfolio = _run_day_precomputed(
            make_precomputed(bars),
            TimestampDriftPortfolio(1_000_000, 50),
            ShortStraddleStrategy(4, 15),
            stop_loss_pct=4,
            take_profit_pct=15,
            slippage_pct=0,
        )

        self.assertEqual(len(portfolio.positions), 2)
        self.assertEqual(portfolio.closed_trades, [])


if __name__ == "__main__":
    unittest.main()
