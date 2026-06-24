import math
import os
from dataclasses import dataclass, field
from datetime import date
from typing import Optional
import pandas as pd

from backend.core.event_engine import MarketEvent
from backend.market.option_chain import OptionChainSnapshot

DEFAULT_DATA_DIR = os.environ.get(
    "QUANTCLONE_DATA_DIR",
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "GDFL_DATA", "clean"),
)


def calculate_fees(price: float, lot_size: int, action: str) -> float:
    turnover = price * lot_size
    brokerage = 20.0
    stt = turnover * 0.0005 if action == "SELL" else 0.0
    exchange_charges = turnover * 0.00000325
    gst = (brokerage + exchange_charges) * 0.18
    sebi_fees = turnover * 0.000001
    return round(brokerage + stt + exchange_charges + gst + sebi_fees, 2)


@dataclass
class Position:
    symbol: str
    entry_time: object
    entry_price: float
    entry_fees: float
    lot_size: int
    leg_id: int = 0
    direction: str = "long"  # "long" or "short"
    current_price: float = 0.0


class Portfolio:
    def __init__(self, starting_capital: float, lot_size: int):
        self.starting_capital = starting_capital
        self.lot_size = lot_size
        self.cash = starting_capital
        self.positions: list[Position] = []
        self.closed_trades: list[dict] = []
        self.equity_curve: list[dict] = []

    def has_open_position(self, leg_id: int = None, symbol: str = None) -> bool:
        if leg_id is None and symbol is None:
            return len(self.positions) > 0
        return any(
            (leg_id is None or p.leg_id == leg_id) and
            (symbol is None or p.symbol == symbol)
            for p in self.positions
        )

    def get_position(self, leg_id: int = None, symbol: str = None) -> Optional[Position]:
        for p in self.positions:
            if (leg_id is None or p.leg_id == leg_id) and (symbol is None or p.symbol == symbol):
                return p
        return None

    def buy(self, timestamp, symbol: str, price: float, lot_size: int = None, leg_id: int = 0) -> bool:
        ls = lot_size or self.lot_size
        fees = calculate_fees(price, ls, "BUY")
        cost = price * ls + fees
        if cost > self.cash:
            return False
        self.cash -= cost
        self.positions.append(Position(
            symbol=symbol,
            entry_time=timestamp,
            entry_price=price,
            entry_fees=fees,
            lot_size=ls,
            leg_id=leg_id,
            direction="long",
        ))
        return True

    def sell(self, timestamp, leg_id: int, price: float, reason: str, symbol: str = None) -> None:
        pos = self.get_position(leg_id, symbol)
        if pos is None:
            return
        fees = calculate_fees(price, pos.lot_size, "SELL")
        proceeds = price * pos.lot_size
        cost = pos.entry_price * pos.lot_size
        total_fees = pos.entry_fees + fees
        pnl = proceeds - cost - total_fees
        pnl_pct = round((pnl / cost) * 100, 1) if cost > 0 else 0.0

        self.cash += proceeds - fees
        self.closed_trades.append({
            "symbol": pos.symbol,
            "entry_time": pos.entry_time,
            "exit_time": timestamp,
            "entry_price": pos.entry_price,
            "exit_price": round(price, 2),
            "pnl": round(pnl, 2),
            "pnl_pct": pnl_pct,
            "exit_reason": reason,
            "fees": round(total_fees, 2),
        })
        self.positions = [p for p in self.positions if p is not pos]

    def short(self, timestamp, symbol: str, price: float, lot_size: int = None, leg_id: int = 0) -> bool:
        if self.get_position(symbol=symbol) is not None:
            return False  # duplicate symbol guard
        ls = lot_size or self.lot_size
        fees = calculate_fees(price, ls, "SELL")
        self.cash += price * ls - fees
        self.positions.append(Position(
            symbol=symbol,
            entry_time=timestamp,
            entry_price=price,
            entry_fees=fees,
            lot_size=ls,
            leg_id=leg_id,
            direction="short",
        ))
        return True

    def cover(self, timestamp, leg_id: int, price: float, reason: str, symbol: str = None) -> None:
        pos = self.get_position(leg_id, symbol)
        if pos is None:
            return
        fees = calculate_fees(price, pos.lot_size, "BUY")
        cost = price * pos.lot_size + fees
        entry_proceeds = pos.entry_price * pos.lot_size - pos.entry_fees
        pnl = entry_proceeds - cost
        pnl_pct = round((pnl / (pos.entry_price * pos.lot_size)) * 100, 1) if pos.entry_price > 0 else 0.0

        self.cash -= cost
        self.closed_trades.append({
            "symbol": pos.symbol,
            "entry_time": pos.entry_time,
            "exit_time": timestamp,
            "entry_price": pos.entry_price,
            "exit_price": round(price, 2),
            "pnl": round(pnl, 2),
            "pnl_pct": pnl_pct,
            "exit_reason": reason,
            "fees": round(pos.entry_fees + fees, 2),
        })
        self.positions = [p for p in self.positions if p is not pos]

    def record_equity(self, timestamp, prices: dict = None) -> None:
        unrealized = 0.0
        for pos in self.positions:
            if prices and pos.symbol in prices:
                pos.current_price = prices[pos.symbol]
            # fall back to last known price, then entry price — never leave position unpriced
            current = pos.current_price if pos.current_price > 0 else pos.entry_price
            if pos.direction == "long":
                unrealized += current * pos.lot_size
            else:
                unrealized -= current * pos.lot_size
        total = self.cash + unrealized
        self.equity_curve.append({"timestamp": timestamp, "value": round(total, 2)})


def _psr(returns: list, benchmark_sharpe: float = 0.0) -> float:
    n = len(returns)
    if n < 4:
        return 0.0
    mean_r = sum(returns) / n
    std_r = (sum((r - mean_r) ** 2 for r in returns) / (n - 1)) ** 0.5
    if std_r == 0:
        return 0.0
    sr = mean_r / std_r
    skew = (sum((r - mean_r) ** 3 for r in returns) / n) / (std_r ** 3)
    kurt = (sum((r - mean_r) ** 4 for r in returns) / n) / (std_r ** 4)
    denom = (1 - skew * sr + ((kurt - 1) / 4) * sr ** 2) ** 0.5
    if denom == 0:
        return 0.0
    z = (sr - benchmark_sharpe) * math.sqrt(n - 1) / denom
    psr = 0.5 * math.erfc(-z / math.sqrt(2))
    return round(psr * 100, 2)


def calculate_metrics(portfolio: Portfolio, capital: float) -> dict:
    trades = portfolio.closed_trades
    equity = portfolio.equity_curve
    winners = [t for t in trades if t["pnl"] > 0]
    losers = [t for t in trades if t["pnl"] <= 0]

    total_pnl = sum(t["pnl"] for t in trades)
    total_fees = sum(t["fees"] for t in trades)
    gross_pnl = total_pnl + total_fees
    avg_win = round(sum(t["pnl"] for t in winners) / len(winners), 2) if winners else 0
    avg_loss = round(sum(t["pnl"] for t in losers) / len(losers), 2) if losers else 0
    win_rate = round(len(winners) / len(trades) * 100, 1) if trades else 0

    daily_pnl = {}
    for t in trades:
        day = t["entry_time"].date() if hasattr(t["entry_time"], "date") else t["entry_time"]
        daily_pnl[day] = daily_pnl.get(day, 0.0) + t["pnl"]

    winning_days = sum(1 for v in daily_pnl.values() if v > 0)
    total_days = len(daily_pnl) if daily_pnl else 1
    daily_win_rate = round(winning_days / total_days * 100, 1) if daily_pnl else 0

    volume = sum(
        (t["entry_price"] + t["exit_price"]) * portfolio.lot_size
        for t in trades
    )

    # Collect all trading days from equity curve (used for day ordering only)
    daily_values = {}
    for pt in equity:
        day = pt["timestamp"].date() if hasattr(pt["timestamp"], "date") else pt["timestamp"]
        daily_values[day] = pt["value"]

    # Build realized equity from closed trade PnL — immune to mark-to-market gaps in the
    # equity curve (loader only supplies ATM prices; positions at off-ATM strikes go unpriced)
    net_pnl_by_day: dict = {}
    gross_pnl_by_day: dict = {}
    for t in trades:
        d = t["exit_time"].date() if hasattr(t["exit_time"], "date") else t["exit_time"]
        net_pnl_by_day[d] = net_pnl_by_day.get(d, 0.0) + t["pnl"]
        gross_pnl_by_day[d] = gross_pnl_by_day.get(d, 0.0) + t["pnl"] + t["fees"]

    all_days = sorted(set(daily_values.keys()) | set(net_pnl_by_day.keys()))

    net_running = capital
    gross_running = capital
    net_realized: list[float] = []
    gross_realized: list[float] = []
    for d in all_days:
        net_running += net_pnl_by_day.get(d, 0.0)
        gross_running += gross_pnl_by_day.get(d, 0.0)
        net_realized.append(net_running)
        gross_realized.append(gross_running)

    def _daily_returns(eq_series: list[float]) -> list[float]:
        rets = []
        for i in range(1, len(eq_series)):
            prev = eq_series[i - 1]
            if prev > 0:
                rets.append((eq_series[i] - prev) / prev)
        return rets

    def _sharpe(rets: list[float]) -> float:
        n = len(rets)
        if n < 2:
            return 0.0
        mean_r = sum(rets) / n
        std_r = (sum((r - mean_r) ** 2 for r in rets) / (n - 1)) ** 0.5
        return round((mean_r / std_r) * math.sqrt(252), 2) if std_r > 0 else 0.0

    returns = _daily_returns(net_realized)
    gross_returns = _daily_returns(gross_realized)
    sharpe = _sharpe(returns)
    gross_sharpe = _sharpe(gross_returns)

    # MaxDD from realized net equity
    peak = -math.inf
    max_dd = 0.0
    for v in net_realized:
        if v > peak:
            peak = v
        dd = (v - peak) / peak * 100 if peak > 0 else 0
        if dd < max_dd:
            max_dd = dd

    psr = _psr(returns)

    return {
        "total_pnl": round(total_pnl, 2),
        "total_pnl_pct": round(total_pnl / capital * 100, 1),
        "gross_pnl": round(gross_pnl, 2),
        "total_trades": len(trades),
        "winning_trades": len(winners),
        "losing_trades": len(losers),
        "win_rate": win_rate,
        "daily_win_rate": daily_win_rate,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "max_drawdown_pct": round(max_dd, 1),
        "sharpe_ratio": sharpe,
        "gross_sharpe": gross_sharpe,
        "psr": psr,
        "volume": round(volume, 2),
        "total_fees": round(total_fees, 2),
        "final_capital": round(portfolio.cash, 2),
    }


def _run_day_legacy(spot_df, options_df, portfolio, strat, stop_loss_pct, take_profit_pct, slippage_pct):
    ce_df = options_df[options_df["type"] == "CE"].set_index("timestamp") if not options_df.empty else pd.DataFrame()
    pending_order = None

    for _, row in spot_df.iterrows():
        ts = row["timestamp"]
        spot = row["close"]
        vwap = row["vwap"]

        option_price = None
        option_low = None
        option_high = None
        option_symbol = None

        if not ce_df.empty and ts in ce_df.index:
            opt_row = ce_df.loc[ts]
            if isinstance(opt_row, pd.DataFrame):
                opt_row = opt_row.iloc[0]
            option_price = opt_row["close"]
            option_low = opt_row["low"]
            option_high = opt_row["high"]
            option_symbol = opt_row["symbol"]

        if pending_order and option_price is not None:
            if pending_order["action"] == "BUY":
                fill_price = round(option_price * (1 + slippage_pct / 100), 2)
                portfolio.buy(ts, option_symbol, fill_price)
            elif pending_order["action"] == "SELL":
                fill_price = round(option_price * (1 - slippage_pct / 100), 2)
                portfolio.sell(ts, 0, fill_price, pending_order["reason"])
            pending_order = None

        prices = {option_symbol: option_price} if option_symbol and option_price else None
        portfolio.record_equity(ts, prices)

        if ts.hour == 15 and ts.minute >= 15:
            if portfolio.has_open_position():
                pending_order = {"action": "SELL", "reason": "square_off"}
            continue

        if portfolio.has_open_position() and option_low is not None and option_high is not None:
            pos = portfolio.positions[0]
            entry = pos.entry_price
            sl_price = entry * (1 - stop_loss_pct / 100)
            tp_price = entry * (1 + take_profit_pct / 100)

            if option_low <= sl_price:
                fill_price = round(sl_price * (1 - slippage_pct / 100), 2)
                portfolio.sell(ts, 0, fill_price, "stop_loss")
                continue
            elif option_high >= tp_price:
                fill_price = round(tp_price * (1 - slippage_pct / 100), 2)
                portfolio.sell(ts, 0, fill_price, "take_profit")
                continue

        if option_price is not None:
            bar = {
                "timestamp": ts,
                "spot": spot,
                "vwap": vwap,
                "option_price": option_price,
                "option_low": option_low,
                "option_symbol": option_symbol,
            }
            signal = strat.on_data(bar, portfolio)
            if signal:
                action, reason = signal
                pending_order = {"action": action, "reason": reason}

    return portfolio


def _run_day_events(access, trading_date, portfolio, strat, stop_loss_pct, take_profit_pct, slippage_pct, spot_df=None, exit_time="15:15"):
    events_by_ts: dict = {}
    for event in access.iter_events_for_day(trading_date):
        events_by_ts.setdefault(event.timestamp, []).append(event)

    vwap_map: dict = {}
    if spot_df is not None and "vwap" in spot_df.columns:
        for _, row in spot_df.iterrows():
            vwap_map[row["timestamp"]] = row["vwap"]

    pending_orders: list[dict] = []
    last_spot = 0.0
    all_prices: dict = {}

    for ts in sorted(events_by_ts.keys()):
        events = events_by_ts[ts]
        open_prices: dict = {}

        for event in events:
            if event.underlying_price > 0:
                last_spot = event.underlying_price
                break

        for event in events:
            if last_spot > 0:
                event.underlying_price = last_spot
            if event.option_type and event.close > 0:
                all_prices[event.symbol] = event.close
                open_prices[event.symbol] = event.open if event.open > 0 else event.close
            if ts in vwap_map:
                event.vwap = vwap_map[ts]
                event.spot = event.underlying_price

        exit_h, exit_m = map(int, exit_time.split(":"))
        if (ts.hour, ts.minute) >= (exit_h, exit_m):
            pending_orders.clear()
            for pos in portfolio.positions[:]:
                if pos.symbol not in all_prices:
                    continue
                price = all_prices[pos.symbol]
                if pos.direction == "short":
                    fill_price = round(price * (1 + slippage_pct / 100), 2)
                    portfolio.cover(ts, pos.leg_id, fill_price, "square_off", symbol=pos.symbol)
                else:
                    fill_price = round(price * (1 - slippage_pct / 100), 2)
                    portfolio.sell(ts, pos.leg_id, fill_price, "square_off", symbol=pos.symbol)
            portfolio.record_equity(ts, all_prices)
            continue

        filled = []
        opened_this_bar: set[int] = set()
        for pending in pending_orders[:]:
            sym = pending["symbol"]
            if sym in all_prices:
                price = open_prices.get(sym, all_prices[sym])
                action = pending["action"]
                leg_id = pending.get("leg_id", 0)
                if action == "BUY":
                    fill_price = round(price * (1 + slippage_pct / 100), 2)
                    if portfolio.buy(ts, sym, fill_price, leg_id=leg_id):
                        pos = portfolio.get_position(leg_id, sym)
                        if pos:
                            opened_this_bar.add(id(pos))
                elif action == "SELL":
                    fill_price = round(price * (1 - slippage_pct / 100), 2)
                    portfolio.sell(ts, leg_id, fill_price, pending["reason"], symbol=sym)
                elif action == "SHORT":
                    fill_price = round(price * (1 - slippage_pct / 100), 2)
                    if portfolio.short(ts, sym, fill_price, leg_id=leg_id):
                        pos = portfolio.get_position(leg_id, sym)
                        if pos:
                            opened_this_bar.add(id(pos))
                elif action == "COVER":
                    fill_price = round(price * (1 + slippage_pct / 100), 2)
                    portfolio.cover(ts, leg_id, fill_price, pending["reason"], symbol=sym)
                filled.append(pending)
        for f in filled:
            pending_orders.remove(f)

        portfolio.record_equity(ts, all_prices)

        for pos in portfolio.positions[:]:
            if id(pos) in opened_this_bar or ts == pos.entry_time:
                continue
            matching = [e for e in events if e.symbol == pos.symbol]
            if not matching:
                continue
            ev = matching[0]
            entry = pos.entry_price
            if pos.direction == "long":
                sl_price = entry * (1 - stop_loss_pct / 100)
                tp_price = entry * (1 + take_profit_pct / 100)
                if ev.low <= sl_price:
                    portfolio.sell(ts, pos.leg_id, round(sl_price * (1 - slippage_pct / 100), 2), "stop_loss", symbol=pos.symbol)
                elif ev.high >= tp_price:
                    portfolio.sell(ts, pos.leg_id, round(tp_price * (1 - slippage_pct / 100), 2), "take_profit", symbol=pos.symbol)
            else:  # short — SL when close rises past threshold
                sl_price = entry * (1 + stop_loss_pct / 100)
                if ev.close >= sl_price:
                    portfolio.cover(ts, pos.leg_id, round(sl_price * (1 + slippage_pct / 100), 2), "stop_loss", symbol=pos.symbol)

        option_events = [e for e in events if e.option_type]
        if option_events:
            first_opt = option_events[0]
            expiry = access.get_nearest_expiry(first_opt.underlying, trading_date)
            if expiry is not None:
                chain = access.get_option_chain(
                    first_opt.underlying, ts, expiry, first_opt.underlying_price,
                )
                orders = strat.on_market_event(first_opt, chain, portfolio)
                if orders:
                    for order in orders:
                        pending_orders.append({
                            "action": order.action,
                            "symbol": order.symbol,
                            "leg_id": order.leg_id,
                            "reason": order.reason,
                        })

    return portfolio


def _load_shared_index_data(data_dir: str) -> tuple[dict, dict, dict, dict]:
    """Load all index parquets once.

    Returns:
        series_map:    {underlying: pd.Series(close, index=datetime)}
        by_date:       {underlying: {date: {timestamp: close}}}
        by_date_high:  {underlying: {date: {timestamp: high}}}
        by_date_low:   {underlying: {date: {timestamp: low}}}
    """
    index_files = {
        "NIFTY": "index_nifty.parquet",
        "BANKNIFTY": "index_banknifty.parquet",
        "VIX": "index_vix.parquet",
        "SENSEX": "index_sensex.parquet",
    }
    series_map = {}
    by_date = {}
    by_date_high = {}
    by_date_low = {}
    for underlying, fname in index_files.items():
        path = os.path.join(data_dir, fname)
        if os.path.exists(path):
            try:
                idf = pd.read_parquet(path)
                idf["datetime"] = pd.to_datetime(idf["datetime"])
                idf = idf.set_index("datetime")
                series_map[underlying] = idf["close"]
                by_date[underlying] = {d: grp.to_dict() for d, grp in idf["close"].groupby(idf.index.date)}
                if "high" in idf.columns:
                    by_date_high[underlying] = {d: grp.to_dict() for d, grp in idf["high"].groupby(idf.index.date)}
                if "low" in idf.columns:
                    by_date_low[underlying] = {d: grp.to_dict() for d, grp in idf["low"].groupby(idf.index.date)}
            except Exception:
                pass
    return series_map, by_date, by_date_high, by_date_low


def _build_strategy(strategy_id: str, stop_loss_pct: float, take_profit_pct: float):
    if strategy_id == "vwap_crossover":
        from backend.core.strategy import VWAPCrossoverStrategy
        return VWAPCrossoverStrategy(stop_loss_pct, take_profit_pct)
    raise ValueError(f"Strategy '{strategy_id}' is not implemented yet.")


def _build_strategy_v2(strategy_id: str, stop_loss_pct: float, take_profit_pct: float, instrument: str = "NIFTY", exit_time: str = "15:15"):
    if strategy_id == "vwap_crossover":
        from backend.core.strategy_v2 import VWAPCrossoverStrategyV2
        return VWAPCrossoverStrategyV2(stop_loss_pct, take_profit_pct)
    if strategy_id == "short_straddle":
        from backend.core.strategy_v2 import ShortStraddleStrategy
        return ShortStraddleStrategy(stop_loss_pct, take_profit_pct, instrument, exit_time)
    raise ValueError(f"Strategy '{strategy_id}' is not implemented yet.")


def _get_price_for_symbol(symbol, events, slippage_pct, action):
    for e in events:
        if e.symbol == symbol and e.close > 0:
            slip = e.close * (slippage_pct / 100)
            return e.close + slip if action in ("BUY", "COVER") else e.close - slip
    return None


def _estimate_spread(close: float, volume: int, oi: int) -> float:
    if close <= 0:
        return 0.0
    base = close * 0.01
    if volume == 0 and oi == 0:
        return close * 0.05
    if volume < 100:
        base *= 2.0
    if oi < 1000:
        base *= 1.5
    return round(base, 2)


def _can_fill(volume: int, oi: int, lot_size: int) -> bool:
    if volume == 0 and oi == 0:
        return False
    if volume < lot_size * 0.1:
        return False
    return True


def _compute_option_greeks(spot: float, strike: float, option_type: str,
                           close: float, expiry_date, trading_date, vix: float):
    from backend.core.greeks import black_scholes, implied_volatility

    if spot <= 0 or strike <= 0 or close <= 0:
        return {}

    raw_days = (expiry_date - trading_date).days
    if raw_days < 0:
        return {}
    tte = max(raw_days / 365.0, 1.0 / (365 * 24))  # floor at 1 hour for 0DTE

    iv = implied_volatility(close, spot, strike, tte, 0.065, option_type)
    if iv <= 0:
        iv = vix / 100.0 if vix > 0 else 0.3

    g = black_scholes(spot, strike, tte, iv, 0.065, option_type)
    return {"delta": g.delta, "gamma": g.gamma, "vega": g.vega, "theta": g.theta, "iv": g.iv}


def _run_day_qc(pre, portfolio, algo, trading_date, lot_size, slippage_pct, instrument="NIFTY"):
    from backend.core.bar import Bar, Chain

    events_by_ts = pre["events_by_ts"]
    chains_by_ts = pre["chains_by_ts"]
    vwap_map = pre["vwap_map"]
    vix_map = pre.get("vix_map", {})
    atm_round = 50 if instrument == "NIFTY" else 100

    algo.portfolio = portfolio
    algo.on_start_of_day(trading_date)

    square_off_time = pd.Timestamp(trading_date).replace(hour=15, minute=15)
    all_prices: dict = {}
    all_option_info: dict = {}

    for ts in sorted(events_by_ts.keys()):
        events = events_by_ts[ts]

        for event in events:
            if event.option_type and event.close > 0:
                all_prices[event.symbol] = event.close
                if event.symbol not in all_option_info:
                    all_option_info[event.symbol] = {
                        "strike": event.strike,
                        "option_type": event.option_type,
                        "volume": event.volume,
                        "oi": event.oi,
                        "expiry": event.expiry,
                    }

        chain_snapshot = chains_by_ts.get(ts)
        spot = next((e.underlying_price for e in events if e.underlying_price > 0), 0.0)
        vwap = vwap_map.get(ts, 0.0)
        vix = vix_map.get(ts.date(), 0.0)

        option_bars = {}
        if chain_snapshot and spot > 0:
            for q in chain_snapshot.all_quotes():
                info = all_option_info.get(q.symbol, {})
                expiry = info.get("expiry")
                if expiry and q.close > 0:
                    greeks = _compute_option_greeks(
                        spot, q.strike, q.option_type,
                        q.close, expiry, trading_date, vix,
                    )
                    spread = _estimate_spread(q.close, q.volume, q.oi)
                    option_bars[(q.symbol, q.option_type)] = {**greeks, "spread": spread}

        if ts >= square_off_time:
            for pos in list(portfolio.positions):
                sym = pos.symbol
                if sym in all_prices:
                    price = all_prices[sym]
                    info = all_option_info.get(sym, {})
                    vol = info.get("volume", 0)
                    oi = info.get("oi", 0)
                    spread = option_bars.get((sym, info.get("option_type", "")), {}).get("spread", 0)
                    if pos.direction == "long":
                        fill_price = round(max(price - spread / 2, 0.05), 2)
                        portfolio.sell(ts, pos.leg_id, fill_price, "square_off", symbol=pos.symbol)
                    else:
                        fill_price = round(price + spread / 2, 2)
                        portfolio.cover(ts, pos.leg_id, fill_price, "square_off", symbol=pos.symbol)
            portfolio.record_equity(ts, all_prices)
            break

        chain = Chain(chain_snapshot, atm_round=atm_round, spot=spot,
                      trading_date=trading_date, option_bars=option_bars)
        bar = Bar(time=ts.to_pydatetime(), spot=spot, vwap=vwap, chain=chain, vix=vix)

        for pos in portfolio.positions:
            if pos.symbol in all_prices:
                pos.current_price = all_prices[pos.symbol]

        algo.on_bar(bar)

        for order in algo._flush_orders():
            if order.symbol in all_prices:
                price = all_prices[order.symbol]
                info = all_option_info.get(order.symbol, {})
                vol = info.get("volume", 0)
                oi = info.get("oi", 0)
                opt_type = info.get("option_type", "")
                spread = option_bars.get((order.symbol, opt_type), {}).get("spread", 0)

                if not _can_fill(vol, oi, lot_size):
                    continue

                if order.action in ("BUY", "COVER"):
                    fill = round(price + spread / 2, 2)
                else:
                    fill = round(max(price - spread / 2, 0.05), 2)

                if order.action == "BUY":
                    ls = order.quantity if order.quantity is not None else lot_size
                    leg_id = len(portfolio.positions)
                    portfolio.buy(ts, order.symbol, fill, lot_size=ls, leg_id=leg_id)
                elif order.action == "SELL":
                    pos = next((p for p in portfolio.positions if p.symbol == order.symbol), None)
                    if pos:
                        portfolio.sell(ts, pos.leg_id, fill, order.reason or "sell", symbol=pos.symbol)
                elif order.action == "SHORT":
                    ls = order.quantity if order.quantity is not None else lot_size
                    leg_id = len(portfolio.positions)
                    portfolio.short(ts, order.symbol, fill, lot_size=ls, leg_id=leg_id)
                elif order.action == "COVER":
                    pos = next((p for p in portfolio.positions if p.symbol == order.symbol), None)
                    if pos:
                        portfolio.cover(ts, pos.leg_id, fill, order.reason or "cover", symbol=pos.symbol)

        portfolio.record_equity(ts, all_prices)

    algo.on_end_of_day(trading_date)
    return portfolio


def run_backtest(params: dict):
    from backend.core.dataset import generate_synthetic_data

    capital = params["capital"]
    stop_loss_pct = params["stop_loss_pct"]
    take_profit_pct = params["take_profit_pct"]
    lot_size = params["lot_size"]
    instrument = params["instrument"]
    slippage_pct = params.get("slippage_pct", 0.0)
    strategy_id = params.get("strategy", "vwap_crossover")

    start_date = params.get("start_date")
    end_date = params.get("end_date")
    date_str = params.get("date")
    data_dir = params.get("data_dir") or DEFAULT_DATA_DIR

    if date_str and not start_date:
        start_date = date_str
        end_date = date_str

    if not start_date:
        strat_legacy = _build_strategy(strategy_id, stop_loss_pct, take_profit_pct)
        spot_df, options_df = generate_synthetic_data(instrument)
        portfolio = Portfolio(capital, lot_size)
        portfolio = _run_day_legacy(
            spot_df, options_df, portfolio, strat_legacy,
            stop_loss_pct, take_profit_pct, slippage_pct,
        )
        return portfolio, spot_df, options_df, {}

    from backend.core.loader import load_date_range, manifest_built_fresh
    from backend.core.data_access import DataAccess
    from backend.market.instruments import InstrumentMaster

    day_data = load_date_range(instrument, start_date, end_date, data_dir)
    if not day_data:
        raise ValueError(
            f"No data found for {instrument} between {start_date} and {end_date}."
        )

    info = {}
    if manifest_built_fresh:
        info["manifest"] = "built"

    shared_index_data, shared_index_by_date, shared_index_by_date_high, shared_index_by_date_low = _load_shared_index_data(data_dir)
    vix_df = None
    if "VIX" in shared_index_data:
        vix_df = shared_index_data["VIX"].reset_index()
        vix_df.columns = ["datetime", "close"]

    source_code = params.get("source_code")

    if source_code:
        from backend.core.strategy_loader import load_algorithm_class
        AlgoClass = load_algorithm_class(source_code)
        algo = AlgoClass()
        algo.stop_loss_pct = stop_loss_pct
        algo.take_profit_pct = take_profit_pct
        algo.initialize()
        use_qc = True
    else:
        strat_event = _build_strategy_v2(strategy_id, stop_loss_pct, take_profit_pct, instrument)
        use_qc = False

    master = InstrumentMaster()
    portfolio = Portfolio(capital, lot_size)
    all_spot_dfs = []

    for td_str in sorted(day_data.keys()):
        td = pd.Timestamp(td_str).date()
        spot_df, options_df = day_data[td_str]

        if options_df.empty:
            all_spot_dfs.append(spot_df)
            continue

        opts = options_df.rename(columns={"timestamp": "datetime"})

        access = DataAccess(
            df=opts,
            instrument_master=master,
            preloaded_index_data=shared_index_data,
            preloaded_index_by_date=shared_index_by_date,
            preloaded_index_by_date_high=shared_index_by_date_high,
            preloaded_index_by_date_low=shared_index_by_date_low,
        )

        if use_qc:
            pre = precompute_day(access, td, spot_df, data_dir, vix_df)
            portfolio = _run_day_qc(pre, portfolio, algo, td, lot_size, slippage_pct, instrument)
        else:
            exit_time = params.get("exit_time", "15:15")
            portfolio = _run_day_events(
                access, td, portfolio, strat_event,
                stop_loss_pct, take_profit_pct, slippage_pct,
                spot_df, exit_time,
            )
        all_spot_dfs.append(spot_df)

    combined_spot = pd.concat(all_spot_dfs, ignore_index=True)
    return portfolio, combined_spot, pd.DataFrame(), info


def precompute_day(access, trading_date, spot_df, data_dir=None, vix_df=None):
    from backend.market.option_chain import OptionChainSnapshot, OptionQuote
    from backend.core.event_engine import MarketEvent

    df = access.df  # already filtered to this trading day

    # ── underlying and expiry (looked up once, not per row) ───────
    underlying = ""
    for sym, info in access._instrument_map.items():
        if info.get("instrument_type") == "OPTION":
            underlying = info.get("underlying", "")
            break
    expiry = access.get_nearest_expiry(underlying, trading_date) if underlying else None

    # ── spot prices per timestamp from pre-loaded index data ──────
    spot_ts_map: dict = {}
    spot_high_ts_map: dict = {}
    spot_low_ts_map: dict = {}
    if access._index_by_date and underlying:
        if underlying in access._index_by_date and trading_date in access._index_by_date[underlying]:
            spot_ts_map = access._index_by_date[underlying][trading_date]
            spot_high_ts_map = access._index_by_date_high.get(underlying, {}).get(trading_date, {})
            spot_low_ts_map = access._index_by_date_low.get(underlying, {}).get(trading_date, {})
    elif access._index_data:
        for ul, idx_series in access._index_data.items():
            if ul == underlying or (not underlying):
                mask = idx_series.index.date == trading_date
                day_p = idx_series[mask]
                if not day_p.empty:
                    spot_ts_map = day_p.to_dict()
                    break

    # ── detect columns added by the new loader ────────────────────
    vwap_map: dict = {}
    if spot_df is not None and "vwap" in spot_df.columns:
        vwap_map = dict(zip(spot_df["timestamp"], spot_df["vwap"]))

    # ── vix map ───────────────────────────────────────────────────
    vix_map: dict = {}
    if vix_df is not None:
        target_date = pd.Timestamp(trading_date).date()
        vix_day = vix_df[vix_df["datetime"].dt.date == target_date]
        for _, row in vix_day.iterrows():
            vix_map[row["datetime"].date()] = float(row["close"])

    # ── underlying and expiry (looked up once, not per row) ───────
    underlying = ""
    for sym, info in access._instrument_map.items():
        if info.get("instrument_type") == "OPTION":
            underlying = info.get("underlying", "")
            break
    expiry = access.get_nearest_expiry(underlying, trading_date) if underlying else None

    # ── detect columns added by the new loader ────────────────────
    has_type_col = "type" in df.columns
    has_strike_col = "strike" in df.columns

    # ── single groupby pass: build events_by_ts + chains_by_ts ───
    # itertuples is ~10× faster than iterrows; building both dicts
    # in one pass halves the number of Python iterations vs the old code.
    events_by_ts: dict = {}
    chains_by_ts: dict = {}

    for ts, group in df.groupby("datetime", sort=True):
        spot = spot_ts_map.get(ts, 0.0)
        spot_high = spot_high_ts_map.get(ts, spot)
        spot_low = spot_low_ts_map.get(ts, spot)
        chain = OptionChainSnapshot(
            underlying=underlying, underlying_price=spot,
            expiry=expiry, timestamp=ts,
        )
        events: list = []

        for row in group.itertuples(index=False):
            sym = row.symbol
            if has_type_col and has_strike_col:
                opt_type = row.type
                strike = float(row.strike)
            else:
                inst = access._instrument_map.get(sym, {})
                opt_type = inst.get("option_type", "")
                strike = float(inst.get("strike", 0.0))

            events.append(MarketEvent(
                timestamp=ts, symbol=sym,
                open=float(row.open), high=float(row.high),
                low=float(row.low), close=float(row.close),
                volume=int(row.volume), oi=int(row.oi),
                underlying=underlying, strike=strike,
                option_type=opt_type, expiry=expiry,
                underlying_price=spot,
                underlying_high=spot_high,
                underlying_low=spot_low,
            ))

            if expiry is not None and opt_type in ("CE", "PE"):
                chain.add_quote(OptionQuote(
                    symbol=sym, strike=strike, option_type=opt_type,
                    expiry=expiry, ltp=float(row.close),
                    open=float(row.open), high=float(row.high),
                    low=float(row.low), close=float(row.close),
                    volume=int(row.volume), oi=int(row.oi),
                    timestamp=ts,
                ))

        events_by_ts[ts] = events
        if chain._quotes:
            chains_by_ts[ts] = chain

    # ── fill spot forward; populate all_prices; attach vwap ───────
    last_spot = 0.0
    all_prices: dict = {}
    for ts in sorted(events_by_ts.keys()):
        events = events_by_ts[ts]
        for event in events:
            if event.underlying_price > 0:
                last_spot = event.underlying_price
                break
        vwap = vwap_map.get(ts, 0.0)
        for event in events:
            if last_spot > 0:
                event.underlying_price = last_spot
            if event.option_type and event.close > 0:
                all_prices[event.symbol] = event.close
            if vwap:
                event.vwap = vwap
                event.spot = event.underlying_price
        # backfill chain spot too
        if ts in chains_by_ts and chains_by_ts[ts].underlying_price == 0 and last_spot > 0:
            chains_by_ts[ts].underlying_price = last_spot

    return {
        "events_by_ts": events_by_ts,
        "chains_by_ts": chains_by_ts,
        "vwap_map": vwap_map,
        "vix_map": vix_map,
        "expiry": expiry,
    }


def _run_day_precomputed(pre, portfolio, strat, stop_loss_pct, take_profit_pct, slippage_pct):
    events_by_ts = pre["events_by_ts"]
    chains_by_ts = pre["chains_by_ts"]

    exit_hour = getattr(strat, '_exit_hour', 15)
    exit_minute = getattr(strat, '_exit_minute', 15)

    pending_orders: list[dict] = []
    all_prices: dict = {}

    for ts in sorted(events_by_ts.keys()):
        events = events_by_ts[ts]
        open_prices: dict = {}

        for event in events:
            if event.option_type and event.close > 0:
                all_prices[event.symbol] = event.close
                open_prices[event.symbol] = event.open if event.open > 0 else event.close

        if (ts.hour, ts.minute) >= (exit_hour, exit_minute):
            pending_orders.clear()
            for pos in portfolio.positions[:]:
                if pos.symbol not in all_prices:
                    continue
                price = all_prices[pos.symbol]
                if pos.direction == "short":
                    fill_price = round(price * (1 + slippage_pct / 100), 2)
                    portfolio.cover(ts, pos.leg_id, fill_price, "square_off", symbol=pos.symbol)
                else:
                    fill_price = round(price * (1 - slippage_pct / 100), 2)
                    portfolio.sell(ts, pos.leg_id, fill_price, "square_off", symbol=pos.symbol)
            portfolio.record_equity(ts, all_prices)
            continue

        filled = []
        opened_this_bar: set[int] = set()
        for pending in pending_orders[:]:
            sym = pending["symbol"]
            if sym in all_prices:
                price = open_prices.get(sym, all_prices[sym])
                action = pending["action"]
                leg_id = pending.get("leg_id", 0)
                if action == "BUY":
                    fill_price = round(price * (1 + slippage_pct / 100), 2)
                    if portfolio.buy(ts, sym, fill_price, leg_id=leg_id):
                        pos = portfolio.get_position(leg_id, sym)
                        if pos:
                            opened_this_bar.add(id(pos))
                elif action == "SELL":
                    fill_price = round(price * (1 - slippage_pct / 100), 2)
                    portfolio.sell(ts, leg_id, fill_price, pending["reason"], symbol=sym)
                elif action == "SHORT":
                    fill_price = round(price * (1 - slippage_pct / 100), 2)
                    if portfolio.short(ts, sym, fill_price, leg_id=leg_id):
                        pos = portfolio.get_position(leg_id, sym)
                        if pos:
                            opened_this_bar.add(id(pos))
                elif action == "COVER":
                    fill_price = round(price * (1 + slippage_pct / 100), 2)
                    portfolio.cover(ts, leg_id, fill_price, pending["reason"], symbol=sym)
                filled.append(pending)
        for f in filled:
            pending_orders.remove(f)

        portfolio.record_equity(ts, all_prices)

        # ── strategy first (combined SL for straddles) ────────────
        if ts in chains_by_ts:
            chain = chains_by_ts[ts]
            opt_events = [e for e in events if e.option_type]
            if opt_events:
                orders = strat.on_market_event(opt_events[0], chain, portfolio)
                if orders:
                    for order in orders:
                        if order.action in ("COVER", "SELL"):
                            # Execute immediately — combined SL fires this bar
                            if order.action == "COVER":
                                pos = portfolio.get_position(symbol=order.symbol)
                                if pos and order.symbol in all_prices:
                                    price = all_prices[order.symbol]
                                    fill_price = round(price * (1 + slippage_pct / 100), 2)
                                    portfolio.cover(ts, pos.leg_id, fill_price, order.reason, symbol=order.symbol)
                            elif order.action == "SELL":
                                pos = portfolio.get_position(symbol=order.symbol)
                                if pos and order.symbol in all_prices:
                                    price = all_prices[order.symbol]
                                    fill_price = round(price * (1 - slippage_pct / 100), 2)
                                    portfolio.sell(ts, pos.leg_id, fill_price, order.reason, symbol=order.symbol)
                        elif order.action == "SHORT":
                            # Execute immediately at current bar's close — matches
                            # director's fill model and avoids open-price undercut.
                            if order.symbol in all_prices:
                                price = all_prices[order.symbol]
                                fill_price = round(price * (1 - slippage_pct / 100), 2)
                                if portfolio.short(ts, order.symbol, fill_price, leg_id=order.leg_id):
                                    pos = portfolio.get_position(order.leg_id, order.symbol)
                                    if pos:
                                        opened_this_bar.add(id(pos))
                        else:
                            pending_orders.append({
                                "action": order.action,
                                "symbol": order.symbol,
                                "leg_id": order.leg_id,
                                "reason": order.reason,
                            })

        # ── per-leg SL fallback (for single-leg positions) ────────
        for pos in portfolio.positions[:]:
            if id(pos) in opened_this_bar or ts == pos.entry_time:
                continue
            matching = [e for e in events if e.symbol == pos.symbol]
            if not matching:
                continue
            ev = matching[0]
            entry = pos.entry_price
            if pos.direction == "long":
                sl_price = entry * (1 - stop_loss_pct / 100)
                tp_price = entry * (1 + take_profit_pct / 100)
                if ev.low <= sl_price:
                    portfolio.sell(ts, pos.leg_id, round(sl_price * (1 - slippage_pct / 100), 2), "stop_loss", symbol=pos.symbol)
                elif ev.high >= tp_price:
                    portfolio.sell(ts, pos.leg_id, round(tp_price * (1 - slippage_pct / 100), 2), "take_profit", symbol=pos.symbol)

    return portfolio


def run_optimization(params: dict) -> list[dict]:
    from backend.core.loader import load_date_range, manifest_built_fresh
    from backend.core.data_access import DataAccess
    from backend.market.instruments import InstrumentMaster

    capital = params["capital"]
    lot_size = params["lot_size"]
    instrument = params["instrument"]
    slippage_pct = params.get("slippage_pct", 0.0)
    strategy_id = params.get("strategy", "short_straddle")
    start_date = params["start_date"]
    end_date = params["end_date"]
    data_dir = params.get("data_dir") or DEFAULT_DATA_DIR
    sl_range = params.get("sl_range", [3, 4, 5])
    tp_range = params.get("tp_range", [15, 20, 25, 30])
    exit_time_range = params.get("exit_time_range", ["15:15"])

    day_data = load_date_range(instrument, start_date, end_date, data_dir)
    if not day_data:
        raise ValueError(f"No data found for {instrument} between {start_date} and {end_date}.")

    day_keys = sorted(day_data.keys())

    shared_index_data, shared_index_by_date, shared_index_by_date_high, shared_index_by_date_low = _load_shared_index_data(data_dir)
    vix_df = None
    if "VIX" in shared_index_data:
        vix_df = shared_index_data["VIX"].reset_index()
        vix_df.columns = ["datetime", "close"]

    master = InstrumentMaster()
    day_precomputed: list[tuple] = []
    for td_str in day_keys:
        td = pd.Timestamp(td_str).date()
        spot_df, options_df = day_data[td_str]
        if options_df.empty:
            continue
        opts = options_df.rename(columns={"timestamp": "datetime"})
        access = DataAccess(df=opts, instrument_master=master,
                            preloaded_index_data=shared_index_data,
                            preloaded_index_by_date=shared_index_by_date,
                            preloaded_index_by_date_high=shared_index_by_date_high,
                            preloaded_index_by_date_low=shared_index_by_date_low)
        pre = precompute_day(access, td, spot_df, data_dir, vix_df)
        day_precomputed.append((td, pre))

    results = []
    for sl in sl_range:
        for tp in tp_range:
            for exit_time in exit_time_range:
                portfolio = Portfolio(capital, lot_size)
                strat = _build_strategy_v2(strategy_id, sl, tp, instrument, exit_time)

                for td, pre in day_precomputed:
                    portfolio = _run_day_precomputed(pre, portfolio, strat, sl, tp, slippage_pct)

                metrics = calculate_metrics(portfolio, capital)
                results.append({
                    "sl_pct": sl,
                    "tp_pct": tp,
                    "exit_time": exit_time,
                    **metrics,
                })

    return sorted(results, key=lambda r: r["sharpe_ratio"], reverse=True)


def run_walk_forward(params: dict) -> dict:
    from backend.core.loader import load_date_range
    from backend.core.data_access import DataAccess
    from backend.market.instruments import InstrumentMaster

    capital = params["capital"]
    lot_size = params["lot_size"]
    instrument = params["instrument"]
    slippage_pct = params.get("slippage_pct", 0.0)
    strategy_id = params.get("strategy", "short_straddle")
    start_date = params["start_date"]
    end_date = params["end_date"]
    is_window = params.get("is_window", 30)
    oos_window = params.get("oos_window", 10)
    data_dir = params.get("data_dir") or DEFAULT_DATA_DIR
    sl_range = params.get("sl_range", [3, 4, 5])
    tp_range = params.get("tp_range", [15, 20, 25, 30])

    day_data = load_date_range(instrument, start_date, end_date, data_dir)
    if not day_data:
        raise ValueError(f"No data found for {instrument} between {start_date} and {end_date}.")

    all_day_keys = sorted(day_data.keys())
    master = InstrumentMaster()

    shared_index_data, shared_index_by_date, shared_index_by_date_high, shared_index_by_date_low = _load_shared_index_data(data_dir)
    vix_df = None
    if "VIX" in shared_index_data:
        vix_df = shared_index_data["VIX"].reset_index()
        vix_df.columns = ["datetime", "close"]

    all_precomputed: dict[str, tuple] = {}
    for td_str in all_day_keys:
        td = pd.Timestamp(td_str).date()
        spot_df, options_df = day_data[td_str]
        if options_df.empty:
            continue
        opts = options_df.rename(columns={"timestamp": "datetime"})
        access = DataAccess(df=opts, instrument_master=master,
                            preloaded_index_data=shared_index_data,
                            preloaded_index_by_date=shared_index_by_date,
                            preloaded_index_by_date_high=shared_index_by_date_high,
                            preloaded_index_by_date_low=shared_index_by_date_low)
        all_precomputed[td_str] = (td, precompute_day(access, td, spot_df, data_dir, vix_df))

    trading_days = [k for k in all_day_keys if k in all_precomputed]

    windows: list[dict] = []
    oos_equity_all: list[dict] = []
    running_capital = capital

    i = 0
    while i + is_window + oos_window <= len(trading_days):
        is_days = trading_days[i:i + is_window]
        oos_days = trading_days[i + is_window:i + is_window + oos_window]

        best_sl, best_tp, is_sharpe = 0.0, 0.0, 0.0
        best_score = -math.inf
        for sl in sl_range:
            for tp in tp_range:
                p = Portfolio(capital, lot_size)
                strat = _build_strategy_v2(strategy_id, sl, tp, instrument)
                for d in is_days:
                    td, pre = all_precomputed[d]
                    p = _run_day_precomputed(pre, p, strat, sl, tp, slippage_pct)
                m = calculate_metrics(p, capital)
                if m["sharpe_ratio"] > best_score:
                    best_score = m["sharpe_ratio"]
                    best_sl, best_tp, is_sharpe = sl, tp, m["sharpe_ratio"]

        strat = _build_strategy_v2(strategy_id, best_sl, best_tp, instrument)
        oos_portfolio = Portfolio(running_capital, lot_size)
        for d in oos_days:
            td, pre = all_precomputed[d]
            oos_portfolio = _run_day_precomputed(pre, oos_portfolio, strat, best_sl, best_tp, slippage_pct)

        oos_metrics = calculate_metrics(oos_portfolio, running_capital)

        windows.append({
            "is_start": is_days[0],
            "is_end": is_days[-1],
            "oos_start": oos_days[0],
            "oos_end": oos_days[-1],
            "best_sl": best_sl,
            "best_tp": best_tp,
            "is_sharpe": is_sharpe,
            "oos_pnl": oos_metrics["total_pnl"],
            "oos_sharpe": oos_metrics["sharpe_ratio"],
            "oos_win_rate": oos_metrics["win_rate"],
            "oos_trades": oos_metrics["total_trades"],
        })

        for pt in oos_portfolio.equity_curve:
            oos_equity_all.append(pt)

        running_capital = oos_portfolio.cash
        i += oos_window

    agg_eq = {}
    for pt in oos_equity_all:
        day = pt["timestamp"].date() if hasattr(pt["timestamp"], "date") else pt["timestamp"]
        agg_eq[day] = pt["value"]

    agg_daily = [agg_eq[d] for d in sorted(agg_eq)]
    agg_returns = []
    for j in range(1, len(agg_daily)):
        prev = agg_daily[j - 1]
        if prev > 0:
            agg_returns.append((agg_daily[j] - prev) / prev)

    if len(agg_returns) > 1:
        mean_r = sum(agg_returns) / len(agg_returns)
        std_r = (sum((r - mean_r) ** 2 for r in agg_returns) / (len(agg_returns) - 1)) ** 0.5
        agg_sharpe = round((mean_r / std_r) * math.sqrt(252), 2) if std_r > 0 else 0.0
    else:
        agg_sharpe = 0.0

    peak = -math.inf
    max_dd = 0.0
    for v in agg_daily:
        if v > peak:
            peak = v
        dd = (v - peak) / peak * 100 if peak > 0 else 0
        if dd < max_dd:
            max_dd = dd

    total_trades = sum(w["oos_trades"] for w in windows)
    total_wins = int(sum(w["oos_trades"] * w["oos_win_rate"] / 100 for w in windows))
    agg_win_rate = round(total_wins / total_trades * 100, 1) if total_trades > 0 else 0.0

    equity_curve = [
        {"timestamp": (pt["timestamp"].isoformat() if hasattr(pt["timestamp"], "isoformat") else str(pt["timestamp"])), "value": pt["value"]}
        for pt in oos_equity_all
    ]

    return {
        "windows": windows,
        "aggregate": {
            "total_pnl": round(sum(w["oos_pnl"] for w in windows), 2),
            "sharpe": agg_sharpe,
            "win_rate": agg_win_rate,
            "max_drawdown_pct": round(max_dd, 1),
            "total_trades": total_trades,
        },
        "equity_curve": equity_curve,
    }
