"use client";

import { WalkForwardWindow, WalkForwardAggregate, EquityPoint } from "../lib/api";
import EquityCurve from "./EquityCurve";

function fmtDate(d: string) {
  const dt = new Date(d + "T00:00:00");
  const day = dt.getDate().toString().padStart(2, "0");
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${day} ${months[dt.getMonth()]}`;
}

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div className="text-center">
      <p className="text-[10px] text-[#9ca3af] uppercase tracking-wide mb-1">{label}</p>
      <p className={`text-lg font-semibold tabular-nums ${color || "text-[#0d1117]"}`}>{value}</p>
    </div>
  );
}

interface WalkForwardResultsProps {
  windows: WalkForwardWindow[];
  aggregate: WalkForwardAggregate;
  equityCurve: EquityPoint[];
  capital: number;
}

export default function WalkForwardResults({ windows, aggregate, equityCurve, capital }: WalkForwardResultsProps) {
  return (
    <div className="flex flex-col gap-5">
      {/* Aggregate summary */}
      <div className="bg-white border border-[#e4e7ec] rounded-lg p-5">
        <p className="text-[11px] font-semibold text-[#6b7280] uppercase tracking-wide mb-4">
          Out-of-Sample Aggregate — {windows.length} Windows
        </p>
        <div className="grid grid-cols-5 gap-4">
          <Stat
            label="Total P&L"
            value={`₹${aggregate.total_pnl.toLocaleString()}`}
            color={aggregate.total_pnl >= 0 ? "text-[#16a34a]" : "text-[#dc2626]"}
          />
          <Stat
            label="Sharpe"
            value={aggregate.sharpe.toFixed(2)}
            color={aggregate.sharpe >= 1 ? "text-[#16a34a]" : aggregate.sharpe < 0 ? "text-[#dc2626]" : "text-[#0d1117]"}
          />
          <Stat label="Win Rate" value={`${aggregate.win_rate}%`} />
          <Stat label="Max DD" value={`${aggregate.max_drawdown_pct}%`} color="text-[#dc2626]" />
          <Stat label="Trades" value={String(aggregate.total_trades)} />
        </div>
      </div>

      {/* OOS Equity Curve */}
      {equityCurve.length > 0 && (
        <EquityCurve data={equityCurve} startingCapital={capital} hasResult={true} />
      )}

      {/* Windows table */}
      <div className="bg-white border border-[#e4e7ec] rounded-lg overflow-hidden">
        <div className="px-5 py-3 border-b border-[#e4e7ec]">
          <p className="text-[11px] font-semibold text-[#6b7280] uppercase tracking-wide">
            Walk-Forward Windows
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-[#f9fafb] border-b border-[#e4e7ec]">
                {[
                  "IS Period", "OOS Period", "Best SL", "Best TP", "IS Sharpe",
                  "OOS P&L", "OOS Sharpe", "Win %", "Trades",
                ].map((h) => (
                  <th
                    key={h}
                    className="px-3 py-2.5 text-left text-[10px] font-semibold uppercase tracking-wider text-[#9ca3af] whitespace-nowrap"
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {windows.map((w, i) => (
                <tr key={i} className="border-b border-[#f0f1f3] last:border-b-0 hover:bg-[#f9fafb]">
                  <td className="px-3 py-2 text-xs text-[#4b5563] whitespace-nowrap">
                    {fmtDate(w.is_start)} — {fmtDate(w.is_end)}
                  </td>
                  <td className="px-3 py-2 text-xs text-[#4b5563] whitespace-nowrap">
                    {fmtDate(w.oos_start)} — {fmtDate(w.oos_end)}
                  </td>
                  <td className="px-3 py-2 text-xs tabular-nums text-[#0d1117]">{w.best_sl}%</td>
                  <td className="px-3 py-2 text-xs tabular-nums text-[#0d1117]">{w.best_tp}%</td>
                  <td className="px-3 py-2 text-xs tabular-nums text-[#0d1117]">{w.is_sharpe.toFixed(2)}</td>
                  <td className={`px-3 py-2 text-xs tabular-nums font-medium ${w.oos_pnl >= 0 ? "text-[#16a34a]" : "text-[#dc2626]"}`}>
                    ₹{w.oos_pnl.toLocaleString()}
                  </td>
                  <td className={`px-3 py-2 text-xs tabular-nums font-medium ${w.oos_sharpe >= 1 ? "text-[#16a34a]" : w.oos_sharpe < 0 ? "text-[#dc2626]" : "text-[#0d1117]"}`}>
                    {w.oos_sharpe.toFixed(2)}
                  </td>
                  <td className="px-3 py-2 text-xs tabular-nums text-[#0d1117]">{w.oos_win_rate}%</td>
                  <td className="px-3 py-2 text-xs tabular-nums text-[#0d1117]">{w.oos_trades}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
