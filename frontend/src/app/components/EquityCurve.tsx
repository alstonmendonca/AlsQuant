"use client";

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ReferenceLine,
  ResponsiveContainer,
} from "recharts";
import { EquityPoint } from "../lib/api";

interface EquityCurveProps {
  data: EquityPoint[];
  startingCapital: number;
  hasResult: boolean;
}

function formatTime(ts: string) {
  const d = new Date(ts);
  return `${d.getHours().toString().padStart(2, "0")}:${d.getMinutes().toString().padStart(2, "0")}`;
}

function formatYAxis(v: number) {
  if (v >= 100000) return `${(v / 100000).toFixed(1)}L`;
  return `${(v / 1000).toFixed(0)}k`;
}

export default function EquityCurve({ data, startingCapital, hasResult }: EquityCurveProps) {
  if (!hasResult) {
    return (
      <div className="bg-white border border-[#e4e7ec] rounded-lg p-5 h-[320px] flex flex-col">
        <p className="text-[11px] font-medium text-[#9ca3af] uppercase tracking-wide mb-4">
          Portfolio Value
        </p>
        <div className="flex-1 flex flex-col items-center justify-center gap-2">
          <div className="w-full h-px border-t border-dashed border-[#e4e7ec]" style={{ marginBottom: 40 }} />
          <p className="text-sm text-[#9ca3af]">Run a backtest to see the equity curve</p>
        </div>
      </div>
    );
  }

  const chartData = data.map((p) => ({
    ...p,
    time: formatTime(p.timestamp),
  }));

  const last = chartData[chartData.length - 1];
  const isProfitable = last && last.value >= startingCapital;
  const strokeColor = isProfitable ? "#16a34a" : "#dc2626";
  const topBorder = isProfitable ? "border-t-[#16a34a]" : "border-t-[#dc2626]";

  return (
    <div className={`bg-white border border-[#e4e7ec] border-t-2 ${topBorder} rounded-lg p-5`}>
      <p className="text-[11px] font-medium text-[#9ca3af] uppercase tracking-wide mb-4">
        Portfolio Value
      </p>
      <ResponsiveContainer width="100%" height={265}>
        <AreaChart data={chartData} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="equityFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={strokeColor} stopOpacity={0.1} />
              <stop offset="100%" stopColor={strokeColor} stopOpacity={0} />
            </linearGradient>
          </defs>
          <XAxis
            dataKey="time"
            tick={{ fill: "#9ca3af", fontSize: 10 }}
            tickLine={false}
            axisLine={false}
            interval={Math.floor(chartData.length / 5)}
          />
          <YAxis
            tick={{ fill: "#9ca3af", fontSize: 10 }}
            tickLine={false}
            axisLine={false}
            tickFormatter={formatYAxis}
            width={44}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "#fff",
              border: "1px solid #e4e7ec",
              borderRadius: "8px",
              color: "#0d1117",
              fontSize: 12,
              boxShadow: "0 4px 12px rgba(0,0,0,0.08)",
            }}
            formatter={(value: number) => [
              `₹${value.toLocaleString("en-IN")}`,
              "Value",
            ]}
            labelFormatter={(label: string) => label}
          />
          <ReferenceLine
            y={startingCapital}
            stroke="#e4e7ec"
            strokeDasharray="4 4"
            label={{
              value: "Start",
              fill: "#9ca3af",
              fontSize: 10,
              position: "right",
            }}
          />
          <Area
            type="monotone"
            dataKey="value"
            stroke={strokeColor}
            strokeWidth={1.5}
            fill="url(#equityFill)"
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
