"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  Calculator,
  Compass,
  Flame,
  Gauge,
  Loader2,
  Mountain,
  RefreshCw,
  Search,
  Sparkles,
  Swords,
  TrendingDown,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import { fmtPct, signBadgeClass, signColorClass } from "@/lib/format";
import { useTerminalStore } from "@/store/terminalStore";

const LENS_TABS = [
  { id: "short_momentum", label: "短线突破", icon: <Flame className="w-3 h-3" /> },
  { id: "short_oversold", label: "超卖反弹", icon: <TrendingDown className="w-3 h-3" /> },
  { id: "options_wheel_sell", label: "期权收租", icon: <Zap className="w-3 h-3" /> },
  { id: "options_gamma_breakout", label: "波动突破", icon: <Compass className="w-3 h-3" /> },
  { id: "commodities_macro", label: "大宗错配", icon: <Gauge className="w-3 h-3" /> },
  { id: "long_compounders", label: "长线复利", icon: <Mountain className="w-3 h-3" /> },
];

export function OpportunityRadarPanel({ isVisible = true }: { isVisible?: boolean }) {
  const {
    colorMode,
    setActiveSymbol,
    setActiveOptionsTab,
    requestFocusPanel,
    dispatchCopilotPrompt,
  } = useTerminalStore();

  const [lens, setLens] = useState("short_momentum");
  const [assetFilter, setAssetFilter] = useState("all");
  const [demandInput, setDemandInput] = useState("");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const lastScanKeyRef = useRef<string>("");

  const loadScan = useCallback(
    (l: string, af: string) => {
      lastScanKeyRef.current = `${l}:${af}`;
      setLoading(true);
      api
        .getScreenerOpportunities({
          lens: l,
          asset_filter: af,
          limit: 8,
          enrich_options: l === "options_wheel_sell" || l === "options_gamma_breakout",
        })
        .then(setData)
        .catch(() => {})
        .finally(() => setLoading(false));
    },
    []
  );

  useEffect(() => {
    if (!isVisible) return;
    const key = `${lens}:${assetFilter}`;
    if (lastScanKeyRef.current === key && data) return;
    loadScan(lens, assetFilter);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lens, assetFilter, isVisible, loadScan]);

  const handleAiCustomDiscover = (e: React.FormEvent) => {
    e.preventDefault();
    const q = demandInput.trim();
    if (!q) return;
    dispatchCopilotPrompt(
      `【AI 需求选标】我的投资需求是：${q}。请先调用 discover_opportunities 工具从真实全市场扫描候选标的，再结合我现有持仓做去重与互补性筛选，最后精选 3 个最契合的标的，给出推荐理由、关键入场位、期权/仓位方案与止损红线。`,
      "balanced",
      "auto"
    );
    setDemandInput("");
  };

  return (
    <div className="h-full w-full flex flex-col bg-[#0b1019] overflow-hidden @container">
      {/* Top Natural Language Demand Bar */}
      <div className="px-3 py-2 border-b border-slate-800/80 bg-[#0d1320]/80 space-y-2">
        <form onSubmit={handleAiCustomDiscover} className="flex items-center gap-1.5">
          <div className="flex-1 flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-[#06090f] border border-slate-700/80 focus-within:border-sky-500/60">
            <Search className="w-3.5 h-3.5 text-sky-400 shrink-0" />
            <input
              value={demandInput}
              onChange={(e) => setDemandInput(e.target.value)}
              placeholder="说需求让 AI 选标：如“找 3 个回踩均线适合卖 Put 收租的 AI 股”或“大宗里贴水最强的机会”..."
              className="flex-1 bg-transparent text-[11.5px] text-slate-100 placeholder-slate-500 outline-none min-w-0"
            />
          </div>
          <button
            type="submit"
            disabled={!demandInput.trim()}
            className="flex items-center gap-1 px-3 py-1.5 rounded-lg bg-gradient-to-r from-sky-500 to-indigo-500 hover:from-sky-400 hover:to-indigo-400 disabled:opacity-55 text-white font-bold text-[11px] shrink-0 cursor-pointer shadow-sm"
          >
            <Sparkles className="w-3.5 h-3.5" />
            AI 定制选标
          </button>
        </form>

        {/* Strategy Lens Tabs + Asset Filter */}
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-1 bg-[#070a10] p-0.5 rounded border border-slate-800 overflow-x-auto no-scrollbar">
            {LENS_TABS.map((t) => (
              <button
                key={t.id}
                onClick={() => setLens(t.id)}
                className={`flex items-center gap-1 px-2 py-1 rounded text-[10.5px] font-medium whitespace-nowrap transition-colors cursor-pointer ${
                  lens === t.id
                    ? "bg-sky-500/20 text-sky-300 border border-sky-500/35"
                    : "text-slate-400 hover:text-slate-200 border border-transparent"
                }`}
              >
                {t.icon}
                <span>{t.label}</span>
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1.5 text-[10.5px]">
            {lens !== "commodities_macro" && (
              <div className="flex items-center bg-[#070a10] p-0.5 rounded border border-slate-800">
                {[
                  ["all", "全资产"],
                  ["stock", "正股"],
                  ["etf", "ETF"],
                  ["commodity", "大宗ETF"],
                ].map(([val, lbl]) => (
                  <button
                    key={val}
                    onClick={() => setAssetFilter(val)}
                    className={`px-1.5 py-0.5 rounded cursor-pointer ${
                      assetFilter === val ? "bg-slate-800 text-sky-300 font-semibold" : "text-slate-500 hover:text-slate-300"
                    }`}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            )}
            <button
              onClick={() => loadScan(lens, assetFilter)}
              className="p-1 rounded bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-sky-300 cursor-pointer"
              title="重新扫描"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin text-sky-400" : ""}`} />
            </button>
          </div>
        </div>
      </div>

      {/* Lens Description Banner */}
      {data?.lens_meta && (
        <div className="px-3 py-1.5 bg-[#090d16] border-b border-slate-800/70 flex items-center justify-between text-[10.5px]">
          <span className="text-slate-400 truncate">
            <strong className="text-sky-300">{data.lens_meta.label}</strong> · {data.lens_meta.desc}
          </span>
          <span className="font-mono-num text-slate-500 shrink-0 ml-2">
            已扫描 {data.universe_scanned} 个高流动性标的
          </span>
        </div>
      )}

      {/* Results List */}
      <div className="flex-1 min-h-0 overflow-y-auto p-2.5">
        {loading ? (
          <div className="h-full flex items-center justify-center gap-2 text-xs text-sky-300 font-mono-num">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>正在实时批量扫描美股/期权/大宗全市场因子...</span>
          </div>
        ) : (
          <div className="grid grid-cols-1 @[660px]:grid-cols-2 gap-2">
            {(data?.candidates || []).map((c: any) => (
              <div
                key={c.symbol}
                className="p-2.5 rounded-xl bg-[#0d1320]/90 hover:bg-[#11192b] border border-slate-800/90 hover:border-sky-500/40 transition-all flex flex-col justify-between gap-2"
              >
                <div className="space-y-1.5">
                  {/* Top row: Symbol + Price + Score */}
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span className="font-mono-num text-[13.5px] font-bold text-white">{c.symbol}</span>
                        <span className="text-[11px] text-slate-300 truncate">{c.name}</span>
                        <span className="text-[9.5px] px-1.5 py-0.5 rounded bg-slate-800/90 text-slate-400 shrink-0">
                          {c.sector}
                        </span>
                      </div>
                      <div className="text-[10px] text-slate-400 mt-0.5">{c.regime}</div>
                    </div>

                    <div className="text-right font-mono-num shrink-0">
                      <div className="flex items-center justify-end gap-1.5">
                        <span className="text-[13px] font-bold text-slate-100">${c.price}</span>
                        <span className="px-1.5 py-0.5 rounded bg-sky-500/15 border border-sky-500/35 text-sky-300 text-[10px] font-bold">
                          {c.score}分
                        </span>
                      </div>
                      {c.change_1d_pct !== 0 && (
                        <span className={`text-[10.5px] font-semibold ${signColorClass(c.change_1d_pct, colorMode)}`}>
                          1D {fmtPct(c.change_1d_pct)}
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Factor Pills */}
                  <div className="flex flex-wrap gap-1 font-mono-num text-[10px]">
                    {c.return_5d_pct !== 0 && (
                      <span className={`px-1.5 py-0.5 rounded border ${signBadgeClass(c.return_5d_pct, colorMode)}`}>
                        5D {fmtPct(c.return_5d_pct)}
                      </span>
                    )}
                    {c.return_20d_pct !== 0 && (
                      <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-300">
                        20D {fmtPct(c.return_20d_pct)}
                      </span>
                    )}
                    <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-300">
                      RSI {c.rsi14}
                    </span>
                    {c.hv20_pct > 0 && (
                      <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-amber-300">
                        HV20 {c.hv20_pct}%
                      </span>
                    )}
                    {c.atm_iv_pct && (
                      <span className="px-1.5 py-0.5 rounded bg-indigo-500/15 border border-indigo-500/30 text-indigo-300">
                        IV {c.atm_iv_pct}% · PutWall ${c.put_wall}
                      </span>
                    )}
                    {c.roll_yield_pct !== undefined && (
                      <span className="px-1.5 py-0.5 rounded bg-amber-500/15 border border-amber-500/30 text-amber-300">
                        展期 {c.roll_yield_pct >= 0 ? "+" : ""}
                        {c.roll_yield_pct}%
                      </span>
                    )}
                    {c.cot_percentile !== undefined && c.cot_percentile !== null && (
                      <span className="px-1.5 py-0.5 rounded bg-indigo-500/15 border border-indigo-500/30 text-indigo-300">
                        COT {c.cot_percentile}%
                      </span>
                    )}
                  </div>

                  {/* Reasons */}
                  <div className="space-y-0.5 pt-0.5">
                    {(c.reasons || []).slice(0, 2).map((rs: string, i: number) => (
                      <div key={i} className="text-[10.5px] text-slate-300 leading-snug">
                        • {rs}
                      </div>
                    ))}
                  </div>
                </div>

                {/* Bottom Action Strip */}
                <div className="pt-1.5 border-t border-slate-800/70 flex items-center justify-between gap-1.5">
                  <span className="text-[10px] text-sky-300/90 truncate">{c.strategy_idea}</span>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      onClick={() => {
                        setActiveSymbol(c.symbol);
                        requestFocusPanel("chart");
                      }}
                      className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700 text-[10px] text-slate-200 flex items-center gap-0.5 cursor-pointer"
                    >
                      看盘 <ArrowUpRight className="w-2.5 h-2.5" />
                    </button>
                    <button
                      onClick={() => {
                        setActiveSymbol(c.etf_proxy || c.symbol);
                        setActiveOptionsTab("payoff");
                        requestFocusPanel("options");
                      }}
                      className="px-2 py-0.5 rounded bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/30 text-[10px] text-emerald-300 flex items-center gap-0.5 cursor-pointer"
                    >
                      <Calculator className="w-2.5 h-2.5" /> 期权
                    </button>
                    <button
                      onClick={() => {
                        setActiveSymbol(c.symbol);
                        dispatchCopilotPrompt(
                          `我对雷达选出的 ${c.symbol} (${c.name}) 很感兴趣（${c.strategy_idea}），请发起旗舰红蓝军辩论，验证是否值得现在介入并给具体策略。`,
                          "debate",
                          "auto"
                        );
                      }}
                      className="px-2 py-0.5 rounded bg-indigo-500/20 hover:bg-indigo-500/35 border border-indigo-400/35 text-[10px] text-indigo-200 flex items-center gap-0.5 cursor-pointer"
                    >
                      <Swords className="w-2.5 h-2.5" /> 辩论
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
