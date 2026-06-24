from __future__ import annotations


class VWAPCrossoverStrategy:
    def __init__(self, stop_loss_pct: float, take_profit_pct: float):
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct

    def on_data(self, bar: dict, portfolio) -> tuple | None:
        spot = bar["spot"]
        vwap = bar["vwap"]
        option_price = bar["option_price"]

        if not portfolio.has_open_position():
            if spot > vwap:
                return ("BUY", None)
        else:
            pos = portfolio.get_position(0)
            if pos is None:
                return None
            entry_price = pos.entry_price
            close_pnl_pct = (option_price - entry_price) / entry_price * 100
            option_low = bar.get("option_low", option_price)
            low_pnl_pct = (option_low - entry_price) / entry_price * 100

            if close_pnl_pct >= self.take_profit_pct:
                return ("SELL", "take_profit")
            if low_pnl_pct <= -self.stop_loss_pct:
                return ("SELL", "stop_loss")
            if spot < vwap:
                return ("SELL", "vwap_exit")

        return None
