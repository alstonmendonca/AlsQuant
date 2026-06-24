"use client";

import { useState } from "react";
import Editor from "@monaco-editor/react";
import { validateStrategy } from "../lib/api";

const TEMPLATE = `from backend.core.qc_algorithm import QCAlgorithm

class MyStrategy(QCAlgorithm):

    def initialize(self):
        # Called once before the backtest starts.
        # self.stop_loss_pct and self.take_profit_pct are set from the sidebar.
        self._entered_today = False

    def on_start_of_day(self, date):
        self._entered_today = False

    def on_bar(self, bar):
        # Called every 1-minute bar.
        # bar.time   -> datetime
        # bar.spot   -> float  (NIFTY spot price)
        # bar.vwap   -> float
        # bar.chain.atm("CE") -> OptionBar or None
        # bar.chain.atm("PE") -> OptionBar or None

        if bar.time.hour == 9 and bar.time.minute == 20:
            if not self._entered_today:
                ce = bar.chain.atm("CE")
                pe = bar.chain.atm("PE")
                if ce and pe:
                    self.short(ce.symbol)
                    self.short(pe.symbol)
                    self._entered_today = True

        # Cover legs that hit stop loss
        for pos in list(self.portfolio.positions):
            if pos.direction == "short":
                threshold = pos.entry_price * (1 + self.stop_loss_pct / 100)
                if pos.current_price >= threshold:
                    self.cover(pos.symbol, reason="stop_loss")
`;

interface StrategyEditorProps {
  onConfirm: (sourceCode: string, className: string) => void;
  onClose: () => void;
}

export default function StrategyEditor({ onConfirm, onClose }: StrategyEditorProps) {
  const [code, setCode] = useState(TEMPLATE);
  const [validating, setValidating] = useState(false);
  const [result, setResult] = useState<{ valid: boolean; class_name: string | null; error: string | null } | null>(null);

  const handleValidate = async () => {
    setValidating(true);
    try {
      const res = await validateStrategy(code);
      setResult(res);
    } catch (err) {
      setResult({ valid: false, class_name: null, error: "Failed to connect to backend" });
    } finally {
      setValidating(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center">
      <div className="bg-white rounded-xl border border-[#e4e7ec] w-[90vw] max-w-[1100px] h-[80vh] flex flex-col shadow-2xl">
        {/* Header */}
        <div className="h-12 border-b border-[#e4e7ec] flex items-center justify-between px-5 shrink-0">
          <span className="text-sm font-semibold text-[#0d1117]">Strategy Editor</span>
          <div className="flex items-center gap-2">
            <button
              onClick={handleValidate}
              disabled={validating}
              className="px-3 py-1.5 text-xs font-medium bg-[#f5f6f8] border border-[#e4e7ec] rounded-md hover:bg-[#eff6ff] hover:border-[#bfdbfe] disabled:opacity-50 transition-colors"
            >
              {validating ? "Validating..." : "Validate"}
            </button>
            <button
              onClick={onClose}
              className="w-7 h-7 flex items-center justify-center text-[#9ca3af] hover:text-[#0d1117] rounded-md hover:bg-[#f5f6f8] transition-colors"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="flex flex-1 min-h-0">
          {/* Editor */}
          <div className="w-[60%] border-r border-[#e4e7ec]">
            <Editor
              language="python"
              theme="vs"
              value={code}
              onChange={(v) => setCode(v || "")}
              options={{
                fontSize: 13,
                fontFamily: '"JetBrains Mono", "Fira Code", monospace',
                minimap: { enabled: false },
                padding: { top: 12 },
                lineNumbers: "on",
                scrollBeyondLastLine: false,
                wordWrap: "on",
              }}
            />
          </div>

          {/* Right pane */}
          <div className="w-[40%] bg-[#f5f6f8] p-4 overflow-y-auto flex flex-col gap-4">
            {/* Validation result */}
            <div>
              <p className="text-[10px] font-semibold text-[#6b7280] uppercase tracking-wide mb-2">Validation</p>
              {result ? (
                result.valid ? (
                  <div className="bg-green-50 border border-green-200 rounded-md p-3">
                    <p className="text-xs font-medium text-green-800">✓ {result.class_name}</p>
                    <p className="text-[11px] text-green-600 mt-1">Ready to use</p>
                  </div>
                ) : (
                  <div className="bg-red-50 border border-red-200 rounded-md p-3">
                    <p className="text-xs font-medium text-red-800">✕ Error</p>
                    <p className="text-[11px] text-red-600 mt-1 whitespace-pre-wrap">{result.error}</p>
                  </div>
                )
              ) : (
                <p className="text-[11px] text-[#9ca3af]">Click Validate to check your strategy</p>
              )}
            </div>

            {/* How to use */}
            <div>
              <p className="text-[10px] font-semibold text-[#6b7280] uppercase tracking-wide mb-2">How to use</p>
              <div className="space-y-1.5 text-[11px] text-[#4b5563]">
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">bar.spot</code> NIFTY spot price</p>
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">bar.vwap</code> VWAP</p>
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">bar.chain.atm(&quot;CE&quot;)</code> ATM Call</p>
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">bar.chain.atm(&quot;PE&quot;)</code> ATM Put</p>
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">bar.chain.get(strike, &quot;CE&quot;)</code> Specific strike</p>
                <div className="border-t border-[#e4e7ec] my-2" />
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">self.short(symbol)</code> Short an option</p>
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">self.cover(symbol)</code> Cover a short</p>
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">self.buy(symbol)</code> Buy an option</p>
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">self.sell(symbol)</code> Sell a long</p>
                <div className="border-t border-[#e4e7ec] my-2" />
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">self.portfolio.cash</code> Available cash</p>
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">self.portfolio.positions</code> Open positions</p>
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">self.stop_loss_pct</code> SL from sidebar</p>
                <p><code className="bg-white px-1 py-0.5 rounded border border-[#e4e7ec]">self.log(msg)</code> Debug logging</p>
              </div>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="h-12 border-t border-[#e4e7ec] flex items-center justify-end gap-2 px-5 shrink-0">
          <button
            onClick={onClose}
            className="px-4 py-1.5 text-xs font-medium text-[#6b7280] bg-[#f5f6f8] border border-[#e4e7ec] rounded-md hover:bg-[#eff6ff] transition-colors"
          >
            Cancel
          </button>
          <button
            onClick={() => result?.valid && result.class_name && onConfirm(code, result.class_name)}
            disabled={!result?.valid}
            className="px-4 py-1.5 text-xs font-medium text-white bg-[#2563eb] rounded-md hover:bg-[#1d4ed8] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            Use This
          </button>
        </div>
      </div>
    </div>
  );
}
