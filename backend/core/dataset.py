import pandas as pd
import numpy as np
from datetime import datetime, timedelta


INSTRUMENTS = {
    "NIFTY": {"start": 24000.0, "lot_size": 75, "atm_round": 50, "vol": 12, "label": "NIFTY"},
    "BANKNIFTY": {"start": 52000.0, "lot_size": 35, "atm_round": 100, "vol": 25, "label": "BANKNIFTY"},
}


def add_vwap(spot_df: pd.DataFrame) -> pd.DataFrame:
    df = spot_df.copy()
    df["typical_price"] = (df["high"] + df["low"] + df["close"]) / 3
    df["cum_tp_vol"] = (df["typical_price"] * df["volume"]).cumsum()
    df["cum_vol"] = df["volume"].cumsum()
    df["vwap"] = (df["cum_tp_vol"] / df["cum_vol"]).round(2)
    return df


def generate_synthetic_data(instrument: str = "NIFTY"):
    cfg = INSTRUMENTS[instrument]
    np.random.seed(42)

    start = datetime(2024, 1, 15, 9, 15)
    timestamps = [start + timedelta(minutes=i) for i in range(375)]

    spot_prices = [cfg["start"]]
    for _ in range(374):
        change = np.random.normal(0, cfg["vol"])
        spot_prices.append(round(spot_prices[-1] + change, 2))

    spot_rows = []
    for i, (ts, close) in enumerate(zip(timestamps, spot_prices)):
        open_ = spot_prices[i - 1] if i > 0 else close
        high = round(max(open_, close) + abs(np.random.normal(0, cfg["vol"] / 2)), 2)
        low = round(min(open_, close) - abs(np.random.normal(0, cfg["vol"] / 2)), 2)
        volume = max(100, int(np.random.normal(5000, 800)))
        spot_rows.append({
            "timestamp": ts,
            "symbol": f"{cfg['label']}_SPOT",
            "open": round(open_, 2),
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
            "oi": 0,
        })

    spot_df = pd.DataFrame(spot_rows)
    spot_df = add_vwap(spot_df)

    strike = round(cfg["start"] / cfg["atm_round"]) * cfg["atm_round"]
    option_rows = []

    for i, row in spot_df.iterrows():
        ts = row["timestamp"]
        spot = row["close"]

        minutes_remaining = 375 - i
        time_value = (minutes_remaining / 375) * (cfg["start"] * 0.003)

        call_intrinsic = max(0, spot - strike)
        call_premium = max(0.5, round(call_intrinsic + time_value + np.random.normal(0, cfg["vol"] * 0.25), 2))

        put_intrinsic = max(0, strike - spot)
        put_premium = max(0.5, round(put_intrinsic + time_value + np.random.normal(0, cfg["vol"] * 0.25), 2))

        for opt_type, premium in [("CE", call_premium), ("PE", put_premium)]:
            option_rows.append({
                "timestamp": ts,
                "symbol": f"{cfg['label']}15JAN{strike}{opt_type}",
                "type": opt_type,
                "strike": strike,
                "expiry": "2024-01-25",
                "open": round(premium * 0.99, 2),
                "high": round(premium * 1.015, 2),
                "low": round(premium * 0.985, 2),
                "close": premium,
                "volume": max(50, int(np.random.normal(2000, 400))),
                "oi": max(1000, int(np.random.normal(40000, 3000))),
            })

    options_df = pd.DataFrame(option_rows)
    return spot_df, options_df
