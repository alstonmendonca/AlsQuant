const BASE = "http://localhost:8000";

export type Instrument = "NIFTY" | "BANKNIFTY" | "SENSEX";

export interface BacktestParams {
  instrument: Instrument;
  capital: number;
  stop_loss_pct: number;
  take_profit_pct: number;
  lots: number;
  slippage_pct: number;
  strategy: string;
  date: string | null;
  start_date: string | null;
  end_date: string | null;
  source_code?: string;
}

export interface Trade {
  symbol: string;
  entry_time: string;
  exit_time: string;
  entry_price: number;
  exit_price: number;
  pnl: number;
  pnl_pct: number;
  exit_reason: string;
  fees: number;
}

export interface EquityPoint {
  timestamp: string;
  value: number;
}

export interface SpotPoint {
  timestamp: string;
  close: number;
  vwap: number;
}

export interface Metrics {
  total_pnl: number;
  total_pnl_pct: number;
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number;
  avg_win: number;
  avg_loss: number;
  max_drawdown_pct: number;
  sharpe_ratio: number;
  psr: number;
  volume: number;
  total_fees: number;
  final_capital: number;
}

export interface BacktestResult {
  metrics: Metrics;
  equity_curve: EquityPoint[];
  trades: Trade[];
  spot_data: SpotPoint[];
  info: Record<string, string>;
}

export interface OptimizeParams {
  instrument: Instrument;
  capital: number;
  lots: number;
  slippage_pct: number;
  strategy: string;
  start_date: string;
  end_date: string;
  sl_range: number[];
  tp_range: number[];
  exit_time_range: string[];
}

export interface OptimizeRow {
  sl_pct: number;
  tp_pct: number;
  exit_time: string;
  total_pnl: number;
  total_pnl_pct: number;
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number;
  avg_win: number;
  avg_loss: number;
  max_drawdown_pct: number;
  sharpe_ratio: number;
  psr: number;
  volume: number;
  total_fees: number;
  final_capital: number;
}

export interface OptimizeResult {
  results: OptimizeRow[];
}

export interface WalkForwardWindow {
  is_start: string;
  is_end: string;
  oos_start: string;
  oos_end: string;
  best_sl: number;
  best_tp: number;
  is_sharpe: number;
  oos_pnl: number;
  oos_sharpe: number;
  oos_win_rate: number;
  oos_trades: number;
}

export interface WalkForwardAggregate {
  total_pnl: number;
  sharpe: number;
  win_rate: number;
  max_drawdown_pct: number;
  total_trades: number;
}

export interface WalkForwardResult {
  windows: WalkForwardWindow[];
  aggregate: WalkForwardAggregate;
  equity_curve: EquityPoint[];
}

export interface WalkForwardParams {
  instrument: Instrument;
  capital: number;
  lots: number;
  slippage_pct: number;
  strategy: string;
  start_date: string;
  end_date: string;
  is_window: number;
  oos_window: number;
  sl_range: number[];
  tp_range: number[];
}

export async function runBacktest(params: BacktestParams): Promise<BacktestResult> {
  const res = await fetch(`${BASE}/backtest`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (body.detail) detail = body.detail;
    } catch {}
    throw new Error(detail);
  }
  return res.json();
}

export async function runOptimize(params: OptimizeParams): Promise<OptimizeResult> {
  const res = await fetch(`${BASE}/optimize`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (body.detail) detail = body.detail;
    } catch {}
    throw new Error(detail);
  }
  return res.json();
}

export async function runWalkForward(params: WalkForwardParams): Promise<WalkForwardResult> {
  const res = await fetch(`${BASE}/walk_forward`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (body.detail) detail = body.detail;
    } catch {}
    throw new Error(detail);
  }
  return res.json();
}

export async function validateStrategy(sourceCode: string): Promise<{
  valid: boolean;
  class_name: string | null;
  error: string | null;
}> {
  const res = await fetch(`${BASE}/strategy/validate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source_code: sourceCode }),
  });
  return res.json();
}
