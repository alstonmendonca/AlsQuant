"use client";

import { Metrics } from "../lib/api";

interface MetricsBarProps {
  metrics: Metrics | null;
  capital: number;
}

function MetricCard({
  label,
  value,
  sub,
  valueColor = "text-[#0d1117]",
  accent,
  hero,
}: {
  label: string;
  value: string;
  sub?: string;
  valueColor?: string;
  accent?: "profit" | "loss";
  hero?: boolean;
}) {
  const borderColor =
    accent === "profit"
      ? "border-l-[#16a34a]"
      : accent === "loss"
      ? "border-l-[#dc2626]"
      : "border-l-transparent";

  return (
    <div
      className={`bg-white border border-[#e4e7ec] rounded-lg px-4 py-3.5 border-l-4 ${borderColor}`}
    >
      <p className="text-[11px] font-medium text-[#9ca3af] mb-1.5 uppercase tracking-wide">
        {label}
      </p>
      <p
        className={`tabular-nums font-semibold ${valueColor} ${
          hero ? "text-2xl" : "text-lg"
        }`}
      >
        {value}
      </p>
      {sub && (
        <p className="text-[11px] text-[#9ca3af] mt-0.5 tabular-nums">{sub}</p>
      )}
    </div>
  );
}

function EmptyCard({ label, hero }: { label: string; hero?: boolean }) {
  return (
    <div className="bg-white border border-[#e4e7ec] rounded-lg px-4 py-3.5 border-l-4 border-l-transparent">
      <p className="text-[11px] font-medium text-[#9ca3af] mb-1.5 uppercase tracking-wide">
        {label}
      </p>
      <p
        className={`text-[#e4e7ec] font-semibold ${hero ? "text-2xl" : "text-lg"}`}
      >
        —
      </p>
    </div>
  );
}

export default function MetricsBar({ metrics, capital }: MetricsBarProps) {
  const m = metrics;

  if (!m) {
    return (
      <div className="grid grid-cols-4 gap-3 mb-1">
        <EmptyCard label="Total P&L" hero />
        <EmptyCard label="Sharpe Ratio" hero />
        <EmptyCard label="Final Capital" hero />
        <EmptyCard label="PSR" hero />
        <EmptyCard label="Trades" />
        <EmptyCard label="Win Rate" />
        <EmptyCard label="Max Drawdown" />
        <EmptyCard label="Total Fees" />
      </div>
    );
  }

  const pnlPositive = m.total_pnl >= 0;
  const feesRatio =
    m.total_pnl !== 0
      ? `${(m.total_fees / Math.abs(m.total_pnl)).toFixed(2)}× of P&L`
      : "—";

  return (
    <div className="grid grid-cols-4 gap-3 mb-1">
      {/* Hero row */}
      <MetricCard
        label="Total P&L"
        value={`₹${m.total_pnl.toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`}
        sub={`${pnlPositive ? "+" : ""}${m.total_pnl_pct}% on capital`}
        valueColor={pnlPositive ? "text-[#16a34a]" : "text-[#dc2626]"}
        accent={pnlPositive ? "profit" : "loss"}
        hero
      />
      <MetricCard
        label="Sharpe Ratio"
        value={m.sharpe_ratio.toFixed(2)}
        sub={m.sharpe_ratio >= 1 ? "above threshold" : "below 1.0"}
        valueColor={m.sharpe_ratio >= 1 ? "text-[#16a34a]" : "text-[#0d1117]"}
        hero
      />
      <MetricCard
        label="Final Capital"
        value={`₹${m.final_capital.toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`}
        sub={`started ₹${capital.toLocaleString("en-IN")}`}
        hero
      />
      <MetricCard
        label="PSR"
        value={`${m.psr}%`}
        sub="prob. Sharpe > 0"
        valueColor={m.psr >= 50 ? "text-[#16a34a]" : "text-[#dc2626]"}
        hero
      />

      {/* Supporting row */}
      <MetricCard
        label="Trades"
        value={String(m.total_trades)}
        sub={`${m.winning_trades}W  ${m.losing_trades}L`}
      />
      <MetricCard
        label="Win Rate"
        value={`${m.win_rate}%`}
        sub={`avg win ₹${m.avg_win.toLocaleString("en-IN")}`}
        valueColor={m.win_rate >= 50 ? "text-[#16a34a]" : "text-[#0d1117]"}
      />
      <MetricCard
        label="Max Drawdown"
        value={`${m.max_drawdown_pct}%`}
        valueColor="text-[#dc2626]"
        accent="loss"
      />
      <MetricCard
        label="Total Fees"
        value={`₹${m.total_fees.toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`}
        sub={feesRatio}
      />
    </div>
  );
}
