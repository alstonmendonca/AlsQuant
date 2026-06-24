"use client";

import { Trade } from "../lib/api";

interface TradeLogProps {
  trades: Trade[];
  totalFees: number;
  totalPnl: number;
}

function formatDateTime(ts: string) {
  const d = new Date(ts);
  const date = d.toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
  const time = `${d.getHours().toString().padStart(2, "0")}:${d.getMinutes().toString().padStart(2, "0")}`;
  return { date, time };
}

function shortSymbol(sym: string) {
  if (!sym) return "—";
  return sym.length > 16 ? "…" + sym.slice(-14) : sym;
}

const reasonBadge: Record<string, { label: string; cls: string }> = {
  take_profit: {
    label: "TP",
    cls: "bg-green-50 text-[#16a34a] border border-green-200",
  },
  stop_loss: {
    label: "SL",
    cls: "bg-red-50 text-[#dc2626] border border-red-200",
  },
  vwap_exit: {
    label: "VWAP",
    cls: "bg-amber-50 text-amber-700 border border-amber-200",
  },
  square_off: {
    label: "3:15",
    cls: "bg-[#f5f6f8] text-[#6b7280] border border-[#e4e7ec]",
  },
};

export default function TradeLog({ trades, totalFees, totalPnl }: TradeLogProps) {
  return (
    <div className="bg-white border border-[#e4e7ec] rounded-lg overflow-hidden">
      <div className="px-5 py-3 border-b border-[#e4e7ec] flex items-center justify-between">
        <p className="text-[11px] font-medium text-[#9ca3af] uppercase tracking-wide">
          Trade Log
        </p>
        {trades.length > 0 && (
          <p className="text-[11px] text-[#9ca3af]">{trades.length} trades</p>
        )}
      </div>

      <div className="overflow-auto max-h-[340px]">
        <table className="w-full text-sm">
          <thead className="sticky top-0 bg-[#f5f6f8] z-10">
            <tr className="text-[11px] font-medium text-[#9ca3af] uppercase tracking-wide border-b border-[#e4e7ec]">
              <th className="text-left px-5 py-2.5">#</th>
              <th className="text-left px-4 py-2.5">Symbol</th>
              <th className="text-left px-4 py-2.5">Entry</th>
              <th className="text-left px-4 py-2.5">Exit</th>
              <th className="text-right px-4 py-2.5">Bought ₹</th>
              <th className="text-right px-4 py-2.5">Sold ₹</th>
              <th className="text-right px-4 py-2.5">P&L</th>
              <th className="text-right px-4 py-2.5">Fees</th>
              <th className="text-left px-4 py-2.5">Exit</th>
            </tr>
          </thead>
          <tbody>
            {trades.map((t, i) => {
              const entry = formatDateTime(t.entry_time);
              const exit = formatDateTime(t.exit_time);
              const badge = reasonBadge[t.exit_reason] || {
                label: t.exit_reason,
                cls: "bg-[#f5f6f8] text-[#6b7280] border border-[#e4e7ec]",
              };
              return (
                <tr
                  key={i}
                  className="border-b border-[#f0f1f3] last:border-b-0 hover:bg-[#f5f6f8] transition-colors"
                >
                  <td className="px-5 py-2.5 text-[#9ca3af] tabular-nums text-xs">
                    {i + 1}
                  </td>
                  <td className="px-4 py-2.5 text-[#4b5563] font-mono text-xs tabular-nums">
                    {shortSymbol(t.symbol)}
                  </td>
                  <td className="px-4 py-2.5 tabular-nums">
                    <span className="text-[#0d1117] text-xs">{entry.time}</span>
                    <span className="text-[#9ca3af] text-[10px] ml-1">{entry.date}</span>
                  </td>
                  <td className="px-4 py-2.5 tabular-nums">
                    <span className="text-[#0d1117] text-xs">{exit.time}</span>
                    <span className="text-[#9ca3af] text-[10px] ml-1">{exit.date}</span>
                  </td>
                  <td className="px-4 py-2.5 text-right text-[#4b5563] tabular-nums text-xs">
                    ₹{t.entry_price.toFixed(2)}
                  </td>
                  <td className="px-4 py-2.5 text-right text-[#4b5563] tabular-nums text-xs">
                    ₹{t.exit_price.toFixed(2)}
                  </td>
                  <td
                    className={`px-4 py-2.5 text-right font-semibold tabular-nums text-xs ${
                      t.pnl >= 0 ? "text-[#16a34a]" : "text-[#dc2626]"
                    }`}
                  >
                    {t.pnl >= 0 ? "+" : ""}₹
                    {t.pnl.toLocaleString("en-IN", {
                      minimumFractionDigits: 0,
                      maximumFractionDigits: 0,
                    })}
                  </td>
                  <td className="px-4 py-2.5 text-right text-[#9ca3af] tabular-nums text-xs">
                    ₹{t.fees.toFixed(0)}
                  </td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold ${badge.cls}`}
                    >
                      {badge.label}
                    </span>
                  </td>
                </tr>
              );
            })}
            {trades.length === 0 && (
              <tr>
                <td
                  colSpan={9}
                  className="px-5 py-10 text-center text-sm text-[#9ca3af]"
                >
                  No trades yet — run a backtest
                </td>
              </tr>
            )}
          </tbody>
          {trades.length > 0 && (
            <tfoot className="sticky bottom-0 bg-[#f5f6f8]">
              <tr className="border-t border-[#e4e7ec]">
                <td
                  colSpan={6}
                  className="px-5 py-2.5 text-[11px] font-medium text-[#9ca3af] uppercase tracking-wide"
                >
                  Total
                </td>
                <td
                  className={`px-4 py-2.5 text-right font-semibold tabular-nums text-sm ${
                    totalPnl >= 0 ? "text-[#16a34a]" : "text-[#dc2626]"
                  }`}
                >
                  {totalPnl >= 0 ? "+" : ""}₹
                  {totalPnl.toLocaleString("en-IN", {
                    minimumFractionDigits: 0,
                    maximumFractionDigits: 0,
                  })}
                </td>
                <td className="px-4 py-2.5 text-right text-[#9ca3af] tabular-nums text-sm">
                  ₹
                  {totalFees.toLocaleString("en-IN", {
                    minimumFractionDigits: 0,
                    maximumFractionDigits: 0,
                  })}
                </td>
                <td />
              </tr>
            </tfoot>
          )}
        </table>
      </div>
    </div>
  );
}
