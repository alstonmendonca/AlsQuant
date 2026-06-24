"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ReferenceLine,
  ResponsiveContainer,
} from "recharts";
import { SpotPoint, Trade } from "../lib/api";

interface SpotChartProps {
  spotData: SpotPoint[];
  trades: Trade[];
  hasResult: boolean;
}

function formatTime(ts: string, multiDay: boolean) {
  const d = new Date(ts);
  const hh = d.getHours().toString().padStart(2, "0");
  const mm = d.getMinutes().toString().padStart(2, "0");
  if (multiDay) {
    const mon = (d.getMonth() + 1).toString().padStart(2, "0");
    const day = d.getDate().toString().padStart(2, "0");
    return `${mon}/${day} ${hh}:${mm}`;
  }
  return `${hh}:${mm}`;
}

export default function SpotChart({ spotData, trades, hasResult }: SpotChartProps) {
  if (!hasResult) {
    return (
      <div className="bg-white border border-[#e4e7ec] rounded-lg p-5 h-[320px] flex flex-col">
        <p className="text-[11px] font-medium text-[#9ca3af] uppercase tracking-wide mb-4">
          Spot vs VWAP
        </p>
        <div className="flex-1 flex flex-col items-center justify-center gap-2">
          <div className="w-full h-px border-t border-dashed border-[#e4e7ec]" style={{ marginBottom: 40 }} />
          <p className="text-sm text-[#9ca3af]">Run a backtest to see the spot chart</p>
        </div>
      </div>
    );
  }

  const uniqueDays = new Set(spotData.map((p) => new Date(p.timestamp).toDateString())).size;
  const multiDay = uniqueDays > 1;

  const chartData = spotData.map((p) => ({
    ...p,
    time: formatTime(p.timestamp, multiDay),
  }));

  const entryTimes = trades.map((t) => formatTime(t.entry_time, multiDay));
  const exitTimes = trades.map((t) => formatTime(t.exit_time, multiDay));

  return (
    <div className="bg-white border border-[#e4e7ec] border-t-2 border-t-[#2563eb] rounded-lg p-5">
      <div className="flex items-center justify-between mb-4">
        <p className="text-[11px] font-medium text-[#9ca3af] uppercase tracking-wide">
          Spot vs VWAP
        </p>
        <div className="flex items-center gap-4 text-[11px] text-[#6b7280]">
          <span className="flex items-center gap-1.5">
            <span className="inline-block w-4 h-0 border-t-2 border-[#2563eb]" />
            Spot
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block w-4 h-0 border-t border-dashed border-[#f59e0b]" />
            VWAP
          </span>
        </div>
      </div>
      <ResponsiveContainer width="100%" height={265}>
        <LineChart data={chartData} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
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
            width={52}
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
          />
          {entryTimes.map((t, i) => (
            <ReferenceLine
              key={`entry-${i}`}
              x={t}
              stroke="#16a34a"
              strokeWidth={1}
              strokeOpacity={0.5}
            />
          ))}
          {exitTimes.map((t, i) => (
            <ReferenceLine
              key={`exit-${i}`}
              x={t}
              stroke="#dc2626"
              strokeWidth={1}
              strokeOpacity={0.5}
            />
          ))}
          <Line
            type="monotone"
            dataKey="close"
            stroke="#2563eb"
            strokeWidth={1.5}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="vwap"
            stroke="#f59e0b"
            strokeWidth={1}
            strokeDasharray="4 4"
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
