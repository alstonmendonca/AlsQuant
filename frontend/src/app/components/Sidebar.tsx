"use client";

import { useState } from "react";
import { Instrument } from "../lib/api";
import StrategyEditor from "./StrategyEditor";

interface SidebarProps {
  onBacktest: (instrument: Instrument, capital: number, stopLoss: number, takeProfit: number, lots: number, slippage: number, startDate: string | null, endDate: string | null, strategy: string, sourceCode?: string) => void;
  onOptimize: (instrument: Instrument, capital: number, lots: number, slippage: number, strategy: string, startDate: string, endDate: string, slRange: number[], tpRange: number[], exitTimeRange: string[]) => void;
  onWalkForward: (instrument: Instrument, capital: number, lots: number, slippage: number, strategy: string, startDate: string, endDate: string, slRange: number[], tpRange: number[], isWindow: number, oosWindow: number) => void;
  onCustomStrategy: (sourceCode: string, className: string) => void;
  loading: boolean;
  capital: number;
  onCapitalChange: (capital: number) => void;
}

const STRATEGIES = [
  {
    id: "vwap_crossover",
    name: "VWAP Crossover",
    bullets: [
      "Buy ATM Call when spot > VWAP",
      "Exit when spot < VWAP",
      "Per-leg SL / TP exit",
      "Square off at 3:15 PM",
    ],
  },
  {
    id: "short_straddle",
    name: "Short Straddle",
    bullets: [
      "Sell ATM CE + PE at 9:15 AM",
      "Hold until 3:00 PM exit",
      "SL: spot moves ±SL% from entry",
      "Re-enter daily at 9:15",
    ],
  },
  { id: "orb", name: "Opening Range Breakout", bullets: ["Coming soon"], disabled: true },
  { id: "ema", name: "EMA Momentum", bullets: ["Coming soon"], disabled: true },
  { id: "iron_condor", name: "Iron Condor", bullets: ["Coming soon"], disabled: true },
];

type Mode = "backtest" | "optimize" | "walk_forward";

function Label({ children }: { children: React.ReactNode }) {
  return (
    <p className="text-[11px] font-medium text-[#9ca3af] mb-1.5">{children}</p>
  );
}

function SegmentedControl<T extends string>({
  options,
  value,
  onChange,
  labels,
}: {
  options: T[];
  value: T;
  onChange: (v: T) => void;
  labels?: Record<T, string>;
}) {
  return (
    <div className="flex rounded-md border border-[#e4e7ec] overflow-hidden">
      {options.map((opt) => (
        <button
          key={opt}
          onClick={() => onChange(opt)}
          className={`flex-1 py-1.5 text-xs font-medium transition-colors ${
            value === opt
              ? "bg-[#2563eb] text-white"
              : "bg-white text-[#6b7280] hover:text-[#0d1117]"
          }`}
        >
          {labels ? labels[opt] : opt}
        </button>
      ))}
    </div>
  );
}

function NumberInput({
  value,
  onChange,
  step,
  min,
  max,
}: {
  value: number;
  onChange: (v: number) => void;
  step?: number;
  min?: number;
  max?: number;
}) {
  return (
    <input
      type="number"
      value={value}
      onChange={(e) => onChange(Number(e.target.value))}
      step={step}
      min={min}
      max={max}
      className="w-full bg-[#f5f6f8] border border-[#e4e7ec] rounded-md px-3 py-1.5 text-[#0d1117] text-sm text-right focus:outline-none focus:border-[#2563eb] tabular-nums transition-colors"
    />
  );
}

function Divider() {
  return <div className="border-t border-[#e4e7ec]" />;
}

export default function Sidebar({ onBacktest, onOptimize, onWalkForward, onCustomStrategy, loading, capital, onCapitalChange }: SidebarProps) {
  const [instrument, setInstrument] = useState<Instrument>("NIFTY");
  const [lots, setLots] = useState(1);
  const [stopLoss, setStopLoss] = useState(4);
  const [takeProfit, setTakeProfit] = useState(15);
  const [slippage, setSlippage] = useState(0.5);
  const [strategyId, setStrategyId] = useState("short_straddle");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [mode, setMode] = useState<Mode>("backtest");

  const [slMin, setSlMin] = useState(2);
  const [slMax, setSlMax] = useState(6);
  const [slStep, setSlStep] = useState(0.5);
  const [tpMin, setTpMin] = useState(15);
  const [tpMax, setTpMax] = useState(30);
  const [tpStep, setTpStep] = useState(5);
  const [isWindow, setIsWindow] = useState(30);
  const [oosWindow, setOosWindow] = useState(10);

  const [customStrategy, setCustomStrategy] = useState<{ id: string; name: string; source_code: string } | null>(null);
  const [editorOpen, setEditorOpen] = useState(false);
  const [exitTimeRange, setExitTimeRange] = useState<string[]>(["15:15"]);

  const selectedStrategy = STRATEGIES.find((s) => s.id === strategyId)!;

  const genRange = (min: number, max: number, step: number): number[] => {
    const out: number[] = [];
    for (let v = min; v <= max; v += step) out.push(v);
    return out;
  };

  const slRange = genRange(slMin, slMax, slStep);
  const tpRange = genRange(tpMin, tpMax, tpStep);

  const handleRun = () => {
    if (mode === "backtest") {
      const src = strategyId === "custom" && customStrategy ? customStrategy.source_code : undefined;
      onBacktest(instrument, capital, stopLoss, takeProfit, lots, slippage, startDate || null, endDate || null, strategyId, src);
    } else {
      if (!startDate || !endDate) return;
      if (mode === "walk_forward") {
        onWalkForward(instrument, capital, lots, slippage, strategyId, startDate, endDate, slRange, tpRange, isWindow, oosWindow);
      } else {
        onOptimize(instrument, capital, lots, slippage, strategyId, startDate, endDate, slRange, tpRange, exitTimeRange);
      }
    }
  };

  const canRun = !loading && (mode === "backtest" || (startDate && endDate && slRange.length > 0 && tpRange.length > 0));

  return (
    <div className="w-[256px] min-w-[256px] h-screen bg-white flex flex-col border-r border-[#e4e7ec] overflow-y-auto">
      {/* Brand */}
      <div className="px-5 pt-5 pb-4 border-b border-[#e4e7ec]">
        <h1 className="text-base font-semibold text-[#0d1117] tracking-tight">QuantClone</h1>
        <p className="text-[11px] text-[#9ca3af] mt-0.5">NSE Options Backtester</p>
      </div>

      <div className="flex flex-col gap-4 px-5 py-4 flex-1">
        {/* Mode */}
        <div>
          <Label>Mode</Label>
          <SegmentedControl
            options={["backtest", "optimize", "walk_forward"] as Mode[]}
            value={mode}
            onChange={setMode}
            labels={{ backtest: "Backtest", optimize: "Optimize", walk_forward: "Walk-Fwd" }}
          />
        </div>

        <Divider />

        {/* Instrument + Capital */}
        <div>
          <Label>Instrument</Label>
          <SegmentedControl
            options={["NIFTY", "BANKNIFTY", "SENSEX"] as Instrument[]}
            value={instrument}
            onChange={setInstrument}
          />
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label>Capital ₹</Label>
            <NumberInput value={capital} onChange={onCapitalChange} step={10000} min={10000} />
          </div>
          <div>
            <Label>Lots</Label>
            <NumberInput value={lots} onChange={setLots} min={1} max={50} />
          </div>
        </div>

        <Divider />

        {/* SL / TP — backtest mode */}
        {mode === "backtest" && (
          <>
            <div>
              <div className="flex justify-between items-center mb-1.5">
                <Label>Stop Loss</Label>
                <span className="text-xs font-semibold tabular-nums text-[#dc2626]">{stopLoss}%</span>
              </div>
              <input
                type="range"
                min={1}
                max={10}
                step={0.5}
                value={stopLoss}
                onChange={(e) => setStopLoss(Number(e.target.value))}
              />
            </div>

            <div>
              <div className="flex justify-between items-center mb-1.5">
                <Label>Take Profit</Label>
                <span className="text-xs font-semibold tabular-nums text-[#16a34a]">{takeProfit}%</span>
              </div>
              <input
                type="range"
                min={5}
                max={50}
                step={5}
                value={takeProfit}
                onChange={(e) => setTakeProfit(Number(e.target.value))}
              />
              {strategyId === "short_straddle" && (
                <p className="text-[10px] text-[#9ca3af] mt-1">Not used — short straddle exits at SL or EOD</p>
              )}
            </div>
          </>
        )}

        {/* Grid ranges — optimize + walk_forward modes */}
        {(mode === "optimize" || mode === "walk_forward") && (
          <div className="space-y-3">
            <div>
              <div className="flex justify-between items-center mb-1.5">
                <Label>SL Range %</Label>
                <span className="text-[10px] text-[#9ca3af]">{slRange.length} values</span>
              </div>
              <div className="grid grid-cols-3 gap-1.5">
                {[
                  { label: "Min", value: slMin, set: setSlMin },
                  { label: "Max", value: slMax, set: setSlMax },
                  { label: "Step", value: slStep, set: setSlStep },
                ].map(({ label, value, set }) => (
                  <div key={label}>
                    <p className="text-[10px] text-[#9ca3af] mb-1">{label}</p>
                    <input
                      type="number"
                      value={value}
                      onChange={(e) => set(Number(e.target.value))}
                      min={1}
                      className="w-full bg-[#f5f6f8] border border-[#e4e7ec] rounded px-2 py-1 text-xs text-right tabular-nums focus:outline-none focus:border-[#2563eb]"
                    />
                  </div>
                ))}
              </div>
              <p className="text-[10px] text-[#9ca3af] mt-1.5">{slRange.join(", ") || "—"}</p>
            </div>

            <div>
              <div className="flex justify-between items-center mb-1.5">
                <Label>TP Range %</Label>
                <span className="text-[10px] text-[#9ca3af]">{tpRange.length} values</span>
              </div>
              <div className="grid grid-cols-3 gap-1.5">
                {[
                  { label: "Min", value: tpMin, set: setTpMin },
                  { label: "Max", value: tpMax, set: setTpMax },
                  { label: "Step", value: tpStep, set: setTpStep },
                ].map(({ label, value, set }) => (
                  <div key={label}>
                    <p className="text-[10px] text-[#9ca3af] mb-1">{label}</p>
                    <input
                      type="number"
                      value={value}
                      onChange={(e) => set(Number(e.target.value))}
                      min={1}
                      className="w-full bg-[#f5f6f8] border border-[#e4e7ec] rounded px-2 py-1 text-xs text-right tabular-nums focus:outline-none focus:border-[#2563eb]"
                    />
                  </div>
                ))}
              </div>
              <p className="text-[10px] text-[#9ca3af] mt-1.5">{tpRange.join(", ") || "—"}</p>
            </div>

            {mode === "optimize" && (
              <div>
                <div className="flex justify-between items-center mb-1.5">
                  <Label>Exit Times</Label>
                  <span className="text-[10px] text-[#9ca3af]">{exitTimeRange.length} values</span>
                </div>
                <input
                  type="text"
                  value={exitTimeRange.join(", ")}
                  onChange={(e) => {
                    const times = e.target.value.split(",").map(s => s.trim()).filter(s => /^\d{1,2}:\d{2}$/.test(s));
                    if (times.length > 0) setExitTimeRange(times);
                  }}
                  placeholder="14:50, 14:55, 15:00, 15:15"
                  className="w-full bg-[#f5f6f8] border border-[#e4e7ec] rounded px-2 py-1 text-xs focus:outline-none focus:border-[#2563eb]"
                />
                <p className="text-[10px] text-[#9ca3af] mt-1">Comma-separated HH:MM (e.g. 14:50, 15:00, 15:15)</p>
              </div>
            )}

            {mode === "walk_forward" && (
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <Label>IS Window</Label>
                  <NumberInput value={isWindow} onChange={setIsWindow} min={5} max={120} />
                  <p className="text-[10px] text-[#9ca3af] mt-1">In-sample days</p>
                </div>
                <div>
                  <Label>OOS Window</Label>
                  <NumberInput value={oosWindow} onChange={setOosWindow} min={1} max={60} />
                  <p className="text-[10px] text-[#9ca3af] mt-1">Out-of-sample days</p>
                </div>
              </div>
            )}

            <div className="bg-[#eff6ff] border border-[#bfdbfe] rounded-md px-3 py-2">
              <p className="text-[11px] font-semibold text-[#2563eb]">
                {slRange.length * tpRange.length * (mode === "optimize" ? exitTimeRange.length : 1)} combinations
                {mode === "walk_forward" && ` × ${isWindow}+${oosWindow}d windows`}
              </p>
            </div>
          </div>
        )}

        <Divider />

        {/* Slippage */}
        <div>
          <div className="flex justify-between items-center mb-1.5">
            <Label>Slippage</Label>
            <span className="text-xs tabular-nums text-[#6b7280]">{slippage.toFixed(1)}%</span>
          </div>
          <input
            type="range"
            min={0}
            max={3}
            step={0.1}
            value={slippage}
            onChange={(e) => setSlippage(Number(e.target.value))}
          />
        </div>

        {/* Date range */}
        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label>Start Date</Label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              min="2025-04-01"
              max="2026-06-22"
              className="w-full bg-[#f5f6f8] border border-[#e4e7ec] rounded-md px-2 py-1.5 text-[#0d1117] text-xs focus:outline-none focus:border-[#2563eb] transition-colors"
            />
          </div>
          <div>
            <Label>End Date</Label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              min="2025-04-01"
              max="2026-06-22"
              className="w-full bg-[#f5f6f8] border border-[#e4e7ec] rounded-md px-2 py-1.5 text-[#0d1117] text-xs focus:outline-none focus:border-[#2563eb] transition-colors"
            />
          </div>
        </div>
        {mode === "backtest" && (
          <p className="text-[10px] text-[#9ca3af] -mt-2">Leave blank for synthetic data</p>
        )}

        <Divider />

        {/* Strategy selector */}
        <div>
          <Label>Strategy</Label>
          <div className="flex flex-col border border-[#e4e7ec] rounded-md overflow-hidden">
            {STRATEGIES.filter((s) => !s.disabled).map((s) => (
              <button
                key={s.id}
                onClick={() => setStrategyId(s.id)}
                className={`text-left px-3 py-2 text-xs transition-colors border-b border-[#e4e7ec] last:border-b-0 ${
                  s.id === strategyId
                    ? "border-l-2 border-l-[#2563eb] bg-[#eff6ff] text-[#1d4ed8] font-medium pl-2.5"
                    : "bg-white text-[#4b5563] hover:bg-[#f5f6f8]"
                }`}
              >
                {s.name}
              </button>
            ))}
            {customStrategy && (
              <button
                onClick={() => setStrategyId("custom")}
                className={`text-left px-3 py-2 text-xs transition-colors border-b border-[#e4e7ec] last:border-b-0 ${
                  strategyId === "custom"
                    ? "border-l-2 border-l-[#2563eb] bg-[#eff6ff] text-[#1d4ed8] font-medium pl-2.5"
                    : "bg-white text-[#4b5563] hover:bg-[#f5f6f8]"
                }`}
              >
                {customStrategy.name}
              </button>
            )}
          </div>
          <button
            onClick={() => setEditorOpen(true)}
            className="text-[11px] text-[#2563eb] hover:underline mt-1.5 text-left"
          >
            + Add custom strategy
          </button>
        </div>

        {/* Strategy description */}
        <div className="bg-[#f5f6f8] rounded-md p-3 border border-[#e4e7ec]">
          <p className="text-[10px] font-semibold text-[#6b7280] mb-1.5 uppercase tracking-wide">
            {strategyId === "custom" && customStrategy ? customStrategy.name : selectedStrategy.name}
          </p>
          <ul className="space-y-1">
            {(strategyId === "custom"
              ? ["Custom strategy from editor", "Inherits from QCAlgorithm", "Uses on_bar() lifecycle"]
              : selectedStrategy.bullets
            ).map((b, i) => (
              <li key={i} className="text-[10px] text-[#9ca3af] leading-relaxed">
                · {b}
              </li>
            ))}
          </ul>
        </div>

        {editorOpen && (
          <StrategyEditor
            onConfirm={(code, name) => {
              setCustomStrategy({ id: "custom", name: name, source_code: code });
              setStrategyId("custom");
              setEditorOpen(false);
            }}
            onClose={() => setEditorOpen(false)}
          />
        )}

        {/* Run button */}
        <button
          onClick={handleRun}
          disabled={!canRun}
          className="w-full bg-[#2563eb] hover:bg-[#1d4ed8] disabled:opacity-40 disabled:cursor-not-allowed text-white py-2.5 rounded-md text-xs font-semibold tracking-widest uppercase transition-colors"
        >
          {loading ? (
            <span className="inline-flex gap-0.5 items-center">
              {mode === "optimize" ? "Optimizing" : mode === "walk_forward" ? "Running WF" : "Running"}
              <span className="animate-pulse">...</span>
            </span>
          ) : mode === "walk_forward" ? (
            "Run Walk-Forward"
          ) : mode === "optimize" ? (
            `Run ${slRange.length * tpRange.length} Combos`
          ) : (
            "Run Backtest"
          )}
        </button>
      </div>
    </div>
  );
}
