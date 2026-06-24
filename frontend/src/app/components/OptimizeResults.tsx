"use client";

import { useState } from "react";
import { OptimizeRow } from "../lib/api";

type SortKey = keyof OptimizeRow;

export default function OptimizeResults({ rows }: { rows: OptimizeRow[] }) {
  const [sortKey, setSortKey] = useState<SortKey>("sharpe_ratio");
  const [sortAsc, setSortAsc] = useState(false);

  const sorted = [...rows].sort((a, b) => {
    const diff = a[sortKey] - b[sortKey];
    return sortAsc ? diff : -diff;
  });

  const handleSort = (key: SortKey) => {
    if (sortKey === key) setSortAsc(!sortAsc);
    else { setSortKey(key); setSortAsc(false); }
  };

  const cols: { key: SortKey; label: string; fmt?: (v: number) => string; right?: boolean }[] = [
    { key: "sl_pct", label: "SL %", fmt: (v) => `${v}%` },
    { key: "tp_pct", label: "TP %", fmt: (v) => `${v}%` },
    { key: "total_pnl", label: "P&L", fmt: (v) => `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`, right: true },
    { key: "sharpe_ratio", label: "Sharpe", fmt: (v) => v.toFixed(2), right: true },
    { key: "win_rate", label: "Win Rate", fmt: (v) => `${v}%`, right: true },
    { key: "max_drawdown_pct", label: "Max DD", fmt: (v) => `${v}%`, right: true },
    { key: "total_trades", label: "Trades", right: true },
    { key: "total_fees", label: "Fees", fmt: (v) => `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`, right: true },
    { key: "psr", label: "PSR", fmt: (v) => `${v}%`, right: true },
  ];

  const best = sorted[0];

  return (
    <div className="flex flex-col gap-4">
      {best && (
        <div className="bg-white border border-[#e4e7ec] border-l-4 border-l-[#2563eb] rounded-lg px-5 py-4 flex items-center gap-8">
          <div>
            <p className="text-[11px] font-medium text-[#9ca3af] uppercase tracking-wide mb-0.5">Best Combination</p>
            <p className="text-lg font-semibold text-[#0d1117]">
              SL {best.sl_pct}% · TP {best.tp_pct}%
            </p>
          </div>
          <div className="h-8 w-px bg-[#e4e7ec]" />
          <div>
            <p className="text-[11px] text-[#9ca3af] mb-0.5">Sharpe</p>
            <p className="text-lg font-semibold text-[#16a34a]">{best.sharpe_ratio.toFixed(2)}</p>
          </div>
          <div>
            <p className="text-[11px] text-[#9ca3af] mb-0.5">Total P&L</p>
            <p className={`text-lg font-semibold ${best.total_pnl >= 0 ? "text-[#16a34a]" : "text-[#dc2626]"}`}>
              {best.total_pnl >= 0 ? "+" : ""}₹{best.total_pnl.toLocaleString("en-IN", { maximumFractionDigits: 0 })}
            </p>
          </div>
          <div>
            <p className="text-[11px] text-[#9ca3af] mb-0.5">Win Rate</p>
            <p className="text-lg font-semibold text-[#0d1117]">{best.win_rate}%</p>
          </div>
          <div className="ml-auto text-[11px] text-[#9ca3af]">
            {rows.length} combinations tested
          </div>
        </div>
      )}

      <div className="bg-white border border-[#e4e7ec] rounded-lg overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-[#f5f6f8] border-b border-[#e4e7ec]">
              <tr>
                {cols.map((c) => (
                  <th
                    key={c.key}
                    onClick={() => handleSort(c.key)}
                    className={`px-4 py-3 text-[11px] font-medium text-[#9ca3af] uppercase tracking-wide cursor-pointer hover:text-[#4b5563] select-none whitespace-nowrap transition-colors ${c.right ? "text-right" : "text-left"}`}
                  >
                    {c.label}
                    {sortKey === c.key && (
                      <span className="ml-1 text-[#2563eb]">
                        {sortAsc ? "↑" : "↓"}
                      </span>
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map((row, i) => {
                const isBest = i === 0 && sortKey === "sharpe_ratio" && !sortAsc;
                return (
                  <tr
                    key={`${row.sl_pct}-${row.tp_pct}`}
                    className={`border-b border-[#f0f1f3] last:border-b-0 transition-colors ${
                      isBest ? "bg-blue-50" : "hover:bg-[#f5f6f8]"
                    }`}
                  >
                    {cols.map((c) => (
                      <td
                        key={c.key}
                        className={`px-4 py-2.5 tabular-nums whitespace-nowrap text-xs ${
                          c.right ? "text-right" : "text-left"
                        } ${
                          isBest
                            ? "text-[#1d4ed8] font-semibold"
                            : c.key === "total_pnl"
                            ? row[c.key] >= 0
                              ? "text-[#16a34a]"
                              : "text-[#dc2626]"
                            : c.key === "max_drawdown_pct"
                            ? "text-[#dc2626]"
                            : "text-[#4b5563]"
                        }`}
                      >
                        {c.fmt ? c.fmt(row[c.key]) : row[c.key]}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
