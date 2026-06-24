"use client";

import { useState } from "react";
import Sidebar from "./components/Sidebar";
import MetricsBar from "./components/MetricsBar";
import EquityCurve from "./components/EquityCurve";
import SpotChart from "./components/SpotChart";
import TradeLog from "./components/TradeLog";
import OptimizeResults from "./components/OptimizeResults";
import WalkForwardResults from "./components/WalkForwardResults";
import { runBacktest, runOptimize, runWalkForward, BacktestResult, OptimizeRow, WalkForwardResult, Instrument } from "./lib/api";

export default function Home() {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BacktestResult | null>(null);
  const [optResult, setOptResult] = useState<OptimizeRow[] | null>(null);
  const [wfResult, setWfResult] = useState<WalkForwardResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [capital, setCapital] = useState(100000);
  const [lastRun, setLastRun] = useState<string | null>(null);

  const handleBacktest = async (
    instrument: Instrument,
    cap: number,
    stopLoss: number,
    takeProfit: number,
    lots: number,
    slippage: number,
    startDate: string | null,
    endDate: string | null,
    strategy: string,
    sourceCode?: string
  ) => {
    setLoading(true);
    setError(null);
    setOptResult(null);
    setWfResult(null);
    try {
      const data = await runBacktest({
        instrument,
        capital: cap,
        stop_loss_pct: stopLoss,
        take_profit_pct: takeProfit,
        lots,
        slippage_pct: slippage,
        strategy,
        date: null,
        start_date: startDate,
        end_date: endDate,
        source_code: sourceCode,
      });
      setResult(data);
      setLastRun(new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }));
    } catch (err) {
      const msg = err instanceof Error
        ? err.message
        : "Engine error — check that the backend is running on port 8000";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleOptimize = async (
    instrument: Instrument,
    cap: number,
    lots: number,
    slippage: number,
    strategy: string,
    startDate: string,
    endDate: string,
    slRange: number[],
    tpRange: number[],
    exitTimeRange: string[]
  ) => {
    setLoading(true);
    setError(null);
    setResult(null);
    setWfResult(null);
    try {
      const data = await runOptimize({
        instrument,
        capital: cap,
        lots,
        slippage_pct: slippage,
        strategy,
        start_date: startDate,
        end_date: endDate,
        sl_range: slRange,
        tp_range: tpRange,
        exit_time_range: exitTimeRange,
      });
      setOptResult(data.results);
      setLastRun(new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }));
    } catch (err) {
      const msg = err instanceof Error
        ? err.message
        : "Engine error — check that the backend is running on port 8000";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleWalkForward = async (
    instrument: Instrument,
    cap: number,
    lots: number,
    slippage: number,
    strategy: string,
    startDate: string,
    endDate: string,
    slRange: number[],
    tpRange: number[],
    isWindow: number,
    oosWindow: number
  ) => {
    setLoading(true);
    setError(null);
    setResult(null);
    setOptResult(null);
    try {
      const data = await runWalkForward({
        instrument,
        capital: cap,
        lots,
        slippage_pct: slippage,
        strategy,
        start_date: startDate,
        end_date: endDate,
        is_window: isWindow,
        oos_window: oosWindow,
        sl_range: slRange,
        tp_range: tpRange,
      });
      setWfResult(data);
      setLastRun(new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }));
    } catch (err) {
      const msg = err instanceof Error
        ? err.message
        : "Engine error — check that the backend is running on port 8000";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-screen bg-[#f5f6f8] text-[#0d1117] overflow-hidden">
      <Sidebar
        onBacktest={handleBacktest}
        onOptimize={handleOptimize}
        onWalkForward={handleWalkForward}
        onCustomStrategy={() => {}}
        loading={loading}
        capital={capital}
        onCapitalChange={setCapital}
      />

      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top bar */}
        <div className="h-12 bg-white border-b border-[#e4e7ec] flex items-center justify-between px-6 shrink-0">
          <span className="text-xs font-medium text-[#6b7280]">
            {wfResult
              ? "Walk-Forward Results"
              : optResult
              ? "Optimization Results"
              : result
              ? "Backtest Results"
              : "Ready"}
          </span>
          {lastRun && (
            <span className="text-xs text-[#9ca3af]">Last run {lastRun}</span>
          )}
        </div>

        <main className="flex-1 overflow-y-auto p-6 flex flex-col gap-5">
          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg px-4 py-3 text-sm text-[#dc2626] flex items-center gap-2">
              <span className="text-red-400">⚠</span>
              {error}
            </div>
          )}

          {result?.info?.manifest === "built" && (
            <div className="bg-amber-50 border border-amber-200 rounded-lg px-4 py-2.5 text-xs text-amber-700">
              Index built for the first time — subsequent runs will be faster.
            </div>
          )}

          {wfResult ? (
            <WalkForwardResults
              windows={wfResult.windows}
              aggregate={wfResult.aggregate}
              equityCurve={wfResult.equity_curve}
              capital={capital}
            />
          ) : optResult ? (
            <OptimizeResults rows={optResult} />
          ) : (
            <>
              <MetricsBar metrics={result?.metrics ?? null} capital={capital} />

              <div className="grid grid-cols-2 gap-5">
                <EquityCurve
                  data={result?.equity_curve ?? []}
                  startingCapital={capital}
                  hasResult={!!result}
                />
                <SpotChart
                  spotData={result?.spot_data ?? []}
                  trades={result?.trades ?? []}
                  hasResult={!!result}
                />
              </div>

              <TradeLog
                trades={result?.trades ?? []}
                totalFees={result?.metrics?.total_fees ?? 0}
                totalPnl={result?.metrics?.total_pnl ?? 0}
              />
            </>
          )}
        </main>
      </div>
    </div>
  );
}
