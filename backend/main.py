from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from backend.core.engine import run_backtest, run_optimization, run_walk_forward, calculate_metrics

app = FastAPI(title="QuantClone API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class BacktestParams(BaseModel):
    instrument: str = "NIFTY"
    capital: float = 100000
    stop_loss_pct: float = 4
    take_profit_pct: float = 15
    lots: int = 1
    slippage_pct: float = 0.5
    strategy: str = "short_straddle"
    date: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    data_dir: Optional[str] = None
    source_code: Optional[str] = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/backtest")
def run_backtest_endpoint(params: BacktestParams):
    if params.instrument not in ("NIFTY", "BANKNIFTY", "SENSEX"):
        raise HTTPException(status_code=422, detail="instrument must be NIFTY, BANKNIFTY, or SENSEX")

    lot_size_map = {"NIFTY": 75, "BANKNIFTY": 35, "SENSEX": 20}
    lot_size = lot_size_map.get(params.instrument, 75) * params.lots

    try:
        portfolio, spot_df, options_df, info = run_backtest({
            "capital": params.capital,
            "stop_loss_pct": params.stop_loss_pct,
            "take_profit_pct": params.take_profit_pct,
            "lot_size": lot_size,
            "instrument": params.instrument,
            "slippage_pct": params.slippage_pct,
            "strategy": params.strategy,
            "date": params.date,
            "start_date": params.start_date,
            "end_date": params.end_date,
            "data_dir": params.data_dir,
            "source_code": params.source_code,
        })
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    metrics = calculate_metrics(portfolio, params.capital)

    equity_curve = [
        {"timestamp": pt["timestamp"].isoformat(), "value": pt["value"]}
        for pt in portfolio.equity_curve
    ]

    trade_list = [
        {
            "symbol": t["symbol"],
            "entry_time": t["entry_time"].isoformat(),
            "exit_time": t["exit_time"].isoformat(),
            "entry_price": t["entry_price"],
            "exit_price": t["exit_price"],
            "pnl": t["pnl"],
            "pnl_pct": t["pnl_pct"],
            "exit_reason": t["exit_reason"],
            "fees": t["fees"],
        }
        for t in portfolio.closed_trades
    ]

    spot_data = [
        {"timestamp": row["timestamp"].isoformat(), "close": row["close"], "vwap": row["vwap"]}
        for _, row in spot_df.iterrows()
    ]

    return {
        "metrics": metrics,
        "equity_curve": equity_curve,
        "trades": trade_list,
        "spot_data": spot_data,
        "info": info,
    }


class OptimizeParams(BaseModel):
    instrument: str = "NIFTY"
    capital: float = 100000
    lots: int = 1
    slippage_pct: float = 0.5
    strategy: str = "short_straddle"
    start_date: str
    end_date: str
    data_dir: Optional[str] = None
    sl_range: list[float] = [3, 4, 5]
    tp_range: list[float] = [15, 20, 25, 30]
    exit_time_range: list[str] = ["15:15"]


@app.post("/optimize")
def run_optimize_endpoint(params: OptimizeParams):
    if params.instrument not in ("NIFTY", "BANKNIFTY", "SENSEX"):
        raise HTTPException(status_code=422, detail="instrument must be NIFTY, BANKNIFTY, or SENSEX")

    lot_size_map = {"NIFTY": 75, "BANKNIFTY": 35, "SENSEX": 20}
    lot_size = lot_size_map.get(params.instrument, 75) * params.lots

    try:
        results = run_optimization({
            "capital": params.capital,
            "lot_size": lot_size,
            "instrument": params.instrument,
            "slippage_pct": params.slippage_pct,
            "strategy": params.strategy,
            "start_date": params.start_date,
            "end_date": params.end_date,
            "data_dir": params.data_dir,
            "sl_range": params.sl_range,
            "tp_range": params.tp_range,
            "exit_time_range": params.exit_time_range,
        })
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"results": results}


class WalkForwardParams(BaseModel):
    instrument: str = "NIFTY"
    capital: float = 100000
    lots: int = 1
    slippage_pct: float = 0.5
    strategy: str = "short_straddle"
    start_date: str
    end_date: str
    is_window: int = 30
    oos_window: int = 10
    sl_range: list[float] = [20, 30, 40, 50]
    tp_range: list[float] = [25, 50, 75, 100]
    data_dir: Optional[str] = None


@app.post("/walk_forward")
def walk_forward_endpoint(params: WalkForwardParams):
    if params.instrument not in ("NIFTY", "BANKNIFTY", "SENSEX"):
        raise HTTPException(status_code=422, detail="instrument must be NIFTY, BANKNIFTY, or SENSEX")

    lot_size_map = {"NIFTY": 75, "BANKNIFTY": 35, "SENSEX": 20}
    lot_size = lot_size_map.get(params.instrument, 75) * params.lots

    try:
        result = run_walk_forward({
            "capital": params.capital,
            "lot_size": lot_size,
            "instrument": params.instrument,
            "slippage_pct": params.slippage_pct,
            "strategy": params.strategy,
            "start_date": params.start_date,
            "end_date": params.end_date,
            "is_window": params.is_window,
            "oos_window": params.oos_window,
            "data_dir": params.data_dir,
            "sl_range": params.sl_range,
            "tp_range": params.tp_range,
        })
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return result


class ValidateRequest(BaseModel):
    source_code: str


@app.post("/strategy/validate")
def validate_strategy(body: ValidateRequest):
    from backend.core.strategy_loader import load_algorithm_class
    try:
        cls = load_algorithm_class(body.source_code)
        return {"valid": True, "class_name": cls.__name__, "error": None}
    except ValueError as e:
        return {"valid": False, "class_name": None, "error": str(e)}
