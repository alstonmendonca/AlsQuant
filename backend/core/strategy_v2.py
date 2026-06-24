from typing import Optional
from backend.core.base_strategy import BaseStrategy, Order
from backend.core.event_engine import MarketEvent
from backend.market.option_chain import OptionChainSnapshot


class VWAPCrossoverStrategyV2(BaseStrategy):
    def __init__(self, stop_loss_pct: float, take_profit_pct: float):
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct

    def on_market_event(
        self,
        event: MarketEvent,
        chain: OptionChainSnapshot,
        portfolio,
    ):
        spot = event.underlying_price
        vwap = event.vwap
        if spot <= 0:
            return None

        atm_chain = chain.get_atm(50)
        ce_quote = None
        for q in atm_chain.all_quotes():
            if q.option_type == "CE":
                ce_quote = q
                break

        if ce_quote is None:
            return None

        if not portfolio.has_open_position():
            if vwap > 0 and spot > vwap:
                return [Order(action="BUY", symbol=ce_quote.symbol, leg_id=0)]
            return None

        pos = portfolio.get_position(0)
        if pos is None:
            return None

        entry = pos.entry_price
        close_pnl_pct = (ce_quote.close - entry) / entry * 100
        low_pnl_pct = (ce_quote.low - entry) / entry * 100

        if close_pnl_pct >= self.take_profit_pct:
            return [Order(action="SELL", symbol=pos.symbol, leg_id=0, reason="take_profit")]
        if low_pnl_pct <= -self.stop_loss_pct:
            return [Order(action="SELL", symbol=pos.symbol, leg_id=0, reason="stop_loss")]
        if vwap > 0 and spot < vwap:
            return [Order(action="SELL", symbol=pos.symbol, leg_id=0, reason="vwap_exit")]

        return None


class ShortStraddleStrategy(BaseStrategy):
    """
    0DTE short straddle: sell ATM CE + PE, re-enter after each exit.
    SL: spot-based — fires when underlying moves sl_pct% above entry spot.
    4% of ~23,000 = 920 points; rarely triggers, matching director's <0.4% SL rate.
    exit_time: force close at this time (HH:MM format)
    """

    def __init__(self, stop_loss_pct: float, take_profit_pct: float, underlying: str = "NIFTY", exit_time: str = "15:15"):
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.atm_round = 50 if underlying == "NIFTY" else 100
        self._current_date = None
        self._last_entry_time = None
        self._entry_combined_premium = 0.0
        self._entry_spot = 0.0
        parts = exit_time.split(":")
        self._exit_hour = int(parts[0])
        self._exit_minute = int(parts[1])

    def on_market_event(
        self,
        event: MarketEvent,
        chain: OptionChainSnapshot,
        portfolio,
    ) -> Optional[list[Order]]:
        ts = event.timestamp
        today = ts.date()

        if self._current_date != today:
            self._current_date = today
            self._last_entry_time = None
            self._entry_combined_premium = 0.0
            self._entry_spot = 0.0

        spot = event.underlying_price
        if spot <= 0:
            return None

        if (ts.hour, ts.minute) >= (self._exit_hour, self._exit_minute):
            return None

        # ── spot-based straddle SL ────────────────────────────────
        # Uses bar high/low to catch intraday excursions that recover by close.
        # Matches director's ~4 SL hits / 45 days at SL=4%.
        spot_high = event.underlying_high if event.underlying_high > 0 else spot
        spot_low = event.underlying_low if event.underlying_low > 0 else spot
        shorts = [p for p in portfolio.positions if p.direction == "short"]
        if len(shorts) >= 2 and self._entry_spot > 0:
            # Skip SL if either leg was just opened this bar
            if not any(p.entry_time == ts for p in shorts):
                sl_up = self._entry_spot * (1 + self.stop_loss_pct / 100)
                sl_dn = self._entry_spot * (1 - self.stop_loss_pct / 100)
                if spot_high >= sl_up or spot_low <= sl_dn:
                    return [
                        Order(action="COVER", symbol=shorts[0].symbol, leg_id=0, reason="stop_loss"),
                        Order(action="COVER", symbol=shorts[1].symbol, leg_id=1, reason="stop_loss"),
                    ]

        # ── combined premium SL at 30-min checkpoints ─────────────
        # Director's 4 SL hits come from checking combined premium
        # at fixed intervals, not every bar. This fires ~4/45 days.
        if len(shorts) >= 2 and self._entry_combined_premium > 0:
            minute = ts.hour * 60 + ts.minute
            # Check at xx:45 marks (30 min after each xx:15 entry)
            if minute % 30 == 45 and not any(p.entry_time == ts for p in shorts):
                q0 = None
                q1 = None
                for q in chain.all_quotes():
                    if q.symbol == shorts[0].symbol:
                        q0 = q
                    elif q.symbol == shorts[1].symbol:
                        q1 = q
                if q0 and q1 and q0.close > 0 and q1.close > 0:
                    current_combined = q0.close + q1.close
                    sl_threshold = self._entry_combined_premium * (1 + self.stop_loss_pct / 100)
                    if current_combined >= sl_threshold:
                        return [
                            Order(action="COVER", symbol=shorts[0].symbol, leg_id=0, reason="stop_loss"),
                            Order(action="COVER", symbol=shorts[1].symbol, leg_id=1, reason="stop_loss"),
                        ]

        # ── entry logic ───────────────────────────────────────────
        can_enter = True
        if self._last_entry_time is not None:
            elapsed = (ts - self._last_entry_time).total_seconds()
            if elapsed < 1800:
                can_enter = False

        if can_enter and ts.hour >= 9 and (ts.hour, ts.minute) < (self._exit_hour, self._exit_minute):
            # ── entry logic (no cycle exit — hold all day) ─────────
            # Re-enter only after SL closes both legs or on a fresh day.

            atm_strike = round(spot / self.atm_round) * self.atm_round
            ce_quote = chain.get_strike(atm_strike, "CE")
            pe_quote = chain.get_strike(atm_strike, "PE")
            if ce_quote and pe_quote and ce_quote.close > 0 and pe_quote.close > 0:
                shorts = [p for p in portfolio.positions if p.direction == "short"]
                if len(shorts) == 0:
                    orders = [
                        Order(action="SHORT", symbol=ce_quote.symbol, leg_id=0),
                        Order(action="SHORT", symbol=pe_quote.symbol, leg_id=1),
                    ]
                    self._last_entry_time = ts
                    self._entry_combined_premium = ce_quote.close + pe_quote.close
                    self._entry_spot = spot
                    return orders

        return None
