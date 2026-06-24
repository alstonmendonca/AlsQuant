from __future__ import annotations

import glob
import json
import os
import re
from datetime import date

import pandas as pd

manifest_built_fresh: bool = False

MONTH_MAP = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

ATM_ROUND = {"NIFTY": 50, "BANKNIFTY": 100, "SENSEX": 100}

_INDEX_FILES = {
    "NIFTY": "index_nifty.parquet",
    "BANKNIFTY": "index_banknifty.parquet",
    "SENSEX": "index_sensex.parquet",
}

_BATCH_PREFIX = {
    "NIFTY": "_batch",
    "BANKNIFTY": "bnf_batch",
    "SENSEX": "bfo_batch",
}

_UNDERLYING = {
    "NIFTY": "NIFTY",
    "BANKNIFTY": "BANKNIFTY",
    "SENSEX": "SENSEX",
}


def _parse_expiry(sym: str) -> pd.Timestamp | None:
    """Extract expiry date from option symbol body after stripping underlying.

    e.g. NIFTY13JAN2626650CE -> body is 13JAN2626650CE -> expiry 2026-01-13.
    """
    m = re.match(r"(\d{2})([A-Z]{3})(\d{2})", sym)
    if not m:
        return None
    day, mon, yr = m.groups()
    month = MONTH_MAP.get(mon)
    if month is None:
        return None
    try:
        return pd.Timestamp(year=2000 + int(yr), month=month, day=int(day))
    except ValueError:
        return None


def _load_spot(instrument: str, date_str: str, data_dir: str) -> pd.DataFrame:
    """Load spot index data for a single trading day."""
    path = os.path.join(data_dir, _INDEX_FILES[instrument])
    dt = pd.Timestamp(date_str)
    start = dt.replace(hour=9, minute=15, second=0)
    end = dt.replace(hour=15, minute=30, second=0)
    target_date = dt.date()

    df = pd.read_parquet(
        path,
        filters=[("datetime", ">=", start), ("datetime", "<=", end)],
    )
    df = df[df["datetime"].dt.date == target_date].copy()
    df.rename(columns={"datetime": "timestamp"}, inplace=True)

    # VWAP with zero-volume fallback
    tp = (df["high"] + df["low"] + df["close"]) / 3
    vol_proxy = df["volume"].where(df["volume"] > 0, 1)
    cum_tp_vol = (tp * vol_proxy).cumsum()
    cum_vol = vol_proxy.cumsum()
    df["vwap"] = (cum_tp_vol / cum_vol).round(2)

    return df[["timestamp", "open", "high", "low", "close", "volume", "vwap"]].reset_index(drop=True)


def _find_batch(instrument: str, date_str: str, data_dir: str) -> str | None:
    """Find which batch parquet contains the requested date.

    Reads only the datetime column for cheap predicate checking.
    """
    target_date = pd.Timestamp(date_str).date()
    prefix = "_batch" if instrument == "NIFTY" else "bnf_batch"
    batch_files = sorted(glob.glob(os.path.join(data_dir, f"{prefix}_*.parquet")))

    for path in batch_files:
        dates = pd.read_parquet(path, columns=["datetime"])["datetime"]
        if (dates.dt.date == target_date).any():
            return path
    return None


def _load_options(
    instrument: str, date_str: str, spot_df: pd.DataFrame, data_dir: str
) -> pd.DataFrame:
    """Load options for the date, select ATM CE per bar."""
    target_file = _find_batch(instrument, date_str, data_dir)
    if target_file is None:
        return pd.DataFrame()

    dt = pd.Timestamp(date_str)
    start = dt.replace(hour=0, minute=0, second=0)
    end = dt.replace(hour=23, minute=59, second=59)
    target_date = dt.date()

    opts = pd.read_parquet(
        target_file,
        filters=[("datetime", ">=", start), ("datetime", "<=", end)],
    )
    opts = opts[opts["datetime"].dt.date == target_date].copy()
    if opts.empty:
        return pd.DataFrame()

    # Exclude futures
    opts = opts[~opts["symbol"].str.contains(r"-I{1,3}$|FUT", regex=True, na=False)].copy()

    # Parse type and strike from symbol
    underlying = "NIFTY" if instrument == "NIFTY" else "BANKNIFTY"

    def parse_symbol(sym):
        body = sym.replace(underlying, "", 1)
        m = re.match(r"(\d{2}[A-Z]{3}\d{2})(\d+)(CE|PE)$", body)
        if m:
            return float(m.group(2)), m.group(3)
        return None, None

    opts[["strike", "type"]] = opts["symbol"].apply(lambda s: pd.Series(parse_symbol(s)))
    opts = opts.dropna(subset=["strike", "type"])

    # Filter to market hours
    opts = opts[
        (opts["datetime"].dt.time >= pd.Timestamp("09:15").time()) &
        (opts["datetime"].dt.time <= pd.Timestamp("15:30").time())
    ].copy()

    # Parse expiry from symbol
    opts["expiry"] = opts["symbol"].apply(
        lambda s: _parse_expiry(s.replace(underlying, "", 1))
    )
    opts = opts.dropna(subset=["expiry"])

    # Find nearest weekly expiry >= trading date
    trade_ts = pd.Timestamp(date_str)
    valid_expiries = opts["expiry"].unique()
    valid_expiries = [e for e in valid_expiries if pd.notna(e) and e >= trade_ts]
    if not valid_expiries:
        valid_expiries = [e for e in opts["expiry"].unique() if pd.notna(e)]
    if not valid_expiries:
        return pd.DataFrame()
    nearest_expiry = min(valid_expiries)

    opts = opts[opts["expiry"] == nearest_expiry].copy()

    # Keep CE + PE
    opts = opts[opts["type"].isin(["CE", "PE"])].copy()

    # Map spot close to each option row via timestamp
    spot_map = spot_df.set_index("timestamp")["close"]
    opts["spot"] = opts["datetime"].map(spot_map)
    opts = opts.dropna(subset=["spot"])

    # Compute ATM strike
    atm_round = ATM_ROUND[instrument]
    opts["atm_strike"] = (opts["spot"] / atm_round).round() * atm_round

    # Prefer exact ATM, fallback to nearest strike within 1 step
    exact = opts[opts["strike"] == opts["atm_strike"]].copy()
    missed_ts = set(opts["datetime"].unique()) - set(exact["datetime"].unique())

    results = [exact]
    if missed_ts:
        missed = opts[opts["datetime"].isin(missed_ts)].copy()
        missed["_dist"] = (missed["strike"] - missed["atm_strike"]).abs()
        missed = missed.sort_values("_dist").drop_duplicates(subset=["datetime", "type"], keep="first")
        results.append(missed)

    atm_opts = pd.concat(results).drop(columns=["spot", "atm_strike", "expiry", "_dist"], errors="ignore")
    atm_opts.rename(columns={"datetime": "timestamp"}, inplace=True)
    return atm_opts[["timestamp", "symbol", "type", "strike", "open", "high", "low", "close", "volume", "oi"]].reset_index(drop=True)


# ────────────────────────────────────────────────────────────────
# MANIFEST: date → batch file mapping (built once, cached to disk)
# ────────────────────────────────────────────────────────────────

def _manifest_path(instrument: str, data_dir: str) -> str:
    prefix = _BATCH_PREFIX[instrument]
    return os.path.join(data_dir, f"manifest_{prefix}.json")


def build_manifest(instrument: str, data_dir: str) -> dict[str, str]:
    """Scan all batch files once, build {date_str: batch_file} mapping.

    Caches result to manifest_<prefix>.json in data_dir.
    Regenerates if cache is missing or batch files changed.
    """
    cache_path = _manifest_path(instrument, data_dir)
    prefix = _BATCH_PREFIX[instrument]
    batch_files = sorted(glob.glob(os.path.join(data_dir, f"{prefix}_*.parquet")))

    # Check if cache is still valid (same number of batch files)
    if os.path.exists(cache_path):
        with open(cache_path, "r") as f:
            cached = json.load(f)
        cached_files = set(v for v in cached.values())
        actual_files = set(os.path.basename(bf) for bf in batch_files)
        if cached_files == actual_files:
            return cached

    # Build fresh manifest by reading datetime column from each batch
    global manifest_built_fresh
    manifest_built_fresh = True
    manifest: dict[str, str] = {}
    for bf in batch_files:
        fname = os.path.basename(bf)
        dates = pd.read_parquet(bf, columns=["datetime"])["datetime"]
        for d in dates.dt.date.unique():
            manifest[d.isoformat()] = fname

    # Save cache
    with open(cache_path, "w") as f:
        json.dump(manifest, f)

    return manifest


def get_manifest(instrument: str, data_dir: str) -> dict[str, str]:
    """Get manifest, building if needed."""
    global manifest_built_fresh
    cache_path = _manifest_path(instrument, data_dir)
    if os.path.exists(cache_path):
        manifest_built_fresh = False
        with open(cache_path, "r") as f:
            return json.load(f)
    return build_manifest(instrument, data_dir)


# ────────────────────────────────────────────────────────────────
# RANGE LOADER: load full date range in one shot, no per-day I/O
# ────────────────────────────────────────────────────────────────

def load_date_range(
    instrument: str, start_date: str, end_date: str, data_dir: str
) -> dict[str, tuple[pd.DataFrame, pd.DataFrame]]:
    """Load spot + options for every trading day in [start, end].

    Returns {date_str: (spot_df, options_df)}.
    File I/O happens once; the loop is pure pandas.
    """
    manifest = get_manifest(instrument, data_dir)

    # Find which batch files overlap our range
    range_dates = [
        d for d in sorted(manifest.keys())
        if start_date <= d <= end_date
    ]
    if not range_dates:
        return {}

    batch_files_needed = sorted(set(manifest[d] for d in range_dates))
    prefix = _BATCH_PREFIX[instrument]

    # Load all needed batches with full range predicate (one read per batch)
    dt_start = pd.Timestamp(start_date).replace(hour=0, minute=0, second=0)
    dt_end = pd.Timestamp(end_date).replace(hour=23, minute=59, second=59)

    all_opts = None
    for bf in batch_files_needed:
        path = os.path.join(data_dir, bf)
        df = pd.read_parquet(path, filters=[
            ("datetime", ">=", dt_start), ("datetime", "<=", dt_end),
        ])
        if len(df) > 0:
            all_opts = df if all_opts is None else pd.concat([all_opts, df], ignore_index=True)

    if all_opts is None or all_opts.empty:
        return {}

    underlying = _UNDERLYING[instrument]
    ul_len = len(underlying)

    # Fast early filter: keep only CE/PE rows (implicitly drops futures/indices)
    tail2 = all_opts["symbol"].str[-2:]
    all_opts = all_opts[tail2.isin(["CE", "PE"])].copy()

    if all_opts.empty:
        return {}

    # Market hours filter — use dt.hour/dt.minute (vectorised ints, no Python time objects)
    h = all_opts["datetime"].dt.hour
    m = all_opts["datetime"].dt.minute
    all_opts = all_opts[
        ((h > 9) | ((h == 9) & (m >= 15))) &
        ((h < 15) | ((h == 15) & (m <= 30)))
    ].copy()

    # Parse symbol using fixed-length slices — avoids slow full-row regex
    # NSE option symbol format: <UNDERLYING><DDMONYY><STRIKE><CE|PE>
    # expiry date is always 7 chars (DDMONYY), strike is everything between expiry and CE/PE
    all_opts["type"] = all_opts["symbol"].str[-2:]
    all_opts["strike"] = pd.to_numeric(all_opts["symbol"].str[ul_len + 7:-2], errors="coerce")

    # Parse expiry on unique values only (~10 distinct dates instead of 8M rows)
    expiry_str_col = all_opts["symbol"].str[ul_len:ul_len + 7]
    unique_exp = expiry_str_col.unique()
    exp_map = {}
    for s in unique_exp:
        if isinstance(s, str) and len(s) == 7:
            try:
                exp_map[s] = pd.to_datetime(s, format="%d%b%y")
            except Exception:
                pass
    all_opts["expiry"] = expiry_str_col.map(exp_map)
    all_opts = all_opts.dropna(subset=["strike", "expiry"])

    # Load spot data for full range (one read)
    spot_path = os.path.join(data_dir, _INDEX_FILES[instrument])
    all_spot = pd.read_parquet(spot_path, filters=[
        ("datetime", ">=", dt_start.replace(hour=9, minute=15)),
        ("datetime", "<=", dt_end.replace(hour=15, minute=30)),
    ])
    target_dates = set(pd.Timestamp(d).date() for d in range_dates)
    all_spot = all_spot[all_spot["datetime"].dt.date.isin(target_dates)].copy()

    # Compute VWAP per day
    all_spot.rename(columns={"datetime": "timestamp"}, inplace=True)
    all_spot["date"] = all_spot["timestamp"].dt.date
    tp = (all_spot["high"] + all_spot["low"] + all_spot["close"]) / 3
    vol_proxy = all_spot["volume"].where(all_spot["volume"] > 0, 1)
    all_spot["typical_price"] = tp
    all_spot["vol_proxy"] = vol_proxy

    # Pre-group options by day using floor("D") — stays in numpy, no Python date objects
    all_opts["_day"] = all_opts["datetime"].dt.floor("D")
    opts_by_day: dict = dict(tuple(all_opts.groupby("_day", sort=False)))

    # VWAP resets each day — compute per group
    result: dict[str, tuple[pd.DataFrame, pd.DataFrame]] = {}
    atm_round = ATM_ROUND[instrument]

    for td_str in sorted(range_dates):
        td = pd.Timestamp(td_str).date()
        td_ts = pd.Timestamp(td_str)  # Timestamp key matches floor("D") keys

        # Spot for this day
        day_spot = all_spot[all_spot["date"] == td].copy()
        if day_spot.empty:
            continue

        # Recompute VWAP within this day's slice
        day_tp = day_spot["typical_price"]
        day_vol = day_spot["vol_proxy"]
        day_spot["vwap"] = (day_tp * day_vol).cumsum() / day_vol.cumsum()
        day_spot["vwap"] = day_spot["vwap"].round(2)
        day_spot = day_spot[["timestamp", "open", "high", "low", "close", "volume", "vwap"]].reset_index(drop=True)

        # Options for this day — O(1) dict lookup instead of O(N) scan
        if td_ts not in opts_by_day:
            continue
        day_opts = opts_by_day[td_ts].copy()
        if day_opts.empty:
            continue
        trade_ts = pd.Timestamp(td)
        day_valid = [e for e in day_opts["expiry"].dropna().unique() if e >= trade_ts]
        if not day_valid:
            day_valid = [e for e in day_opts["expiry"].dropna().unique()]
        if day_valid:
            day_opts = day_opts[day_opts["expiry"] == min(day_valid)].copy()

        opts_df = day_opts.drop(columns=["expiry"]).rename(columns={"datetime": "timestamp"})
        opts_df = opts_df[
            ["timestamp", "symbol", "type", "strike", "open", "high", "low", "close", "volume", "oi"]
        ].reset_index(drop=True)

        result[td_str] = (day_spot, opts_df)

    return result
