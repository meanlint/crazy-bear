"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  BookOpenCheck,
  ExternalLink,
  FileText,
  Loader2,
  Plus,
  ShieldAlert,
  Sparkles,
  Trash2,
} from "lucide-react";
import { api } from "@/lib/api";
import { signColorClass } from "@/lib/format";
import { useTerminalStore } from "@/store/terminalStore";

export function FundamentalsPanel({ isVisible = true }: { isVisible?: boolean }) {
  const { activeSymbol, colorMode, dispatchCopilotPrompt } = useTerminalStore();

  const [wacc, setWacc] = useState(9.5);
  const [termG, setTermG] = useState(3.0);
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const lastLoadedKeyRef = useRef<string>("");

  // Add thesis drawer
  const [showAddThesis, setShowAddThesis] = useState(false);
  const [thesisText, setThesisText] = useState("");
  const [breakersText, setBreakersText] = useState("");
  const [targetPrice, setTargetPrice] = useState("");
  const [stopPrice, setStopPrice] = useState("");

  const load = (sym: string, w: number, tg: number) => {
    lastLoadedKeyRef.current = `${sym}:${w}:${tg}`;
    setLoading(true);
    api
      .getFundamentals(sym, w, tg)
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (!isVisible) return;
    const reqKey = `${activeSymbol}:${wacc}:${termG}`;
    if (lastLoadedKeyRef.current === reqKey && data) return;
    const t = setTimeout(() => load(activeSymbol, wacc, termG), 140);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeSymbol, wacc, termG, isVisible]);

  const handleSaveThesis = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!thesisText.trim()) return;
    await api.createThesis({
      symbol: activeSymbol,
      horizon: "long",
      stance: "bullish",
      thesis: thesisText.trim(),
      breakers: breakersText,
      target_price: targetPrice ? Number(targetPrice) : null,
      stop_price: stopPrice ? Number(stopPrice) : null,
    });
    setThesisText("");
    setBreakersText("");
    setTargetPrice("");
    setStopPrice("");
    setShowAddThesis(false);
    load(activeSymbol, wacc, termG);
  };

  const handleDeleteThesis = async (id: number) => {
    await api.deleteThesis(id);
    load(activeSymbol, wacc, termG);
  };

  const m = data?.metrics || {};
  const rdcf = data?.reverse_dcf || {};

  return (
    <div className="h-full w-full flex flex-col bg-[#0b1019] overflow-hidden">
      {/* Header */}
      <div className="px-3 py-1.5 border-b border-slate-800/80 bg-[#0d1320]/70 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <BookOpenCheck className="w-3.5 h-3.5 text-sky-400 shrink-0" />
          <span className="text-[12px] font-semibold text-slate-100 truncate">
            {activeSymbol} · SEC 官方溯源与 Reverse-DCF
          </span>
          {data?.sector && (
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 hidden sm:inline">
              {data.sector}
            </span>
          )}
        </div>
        <button
          onClick={() =>
            dispatchCopilotPrompt(
              `请针对 ${activeSymbol} 做一个长线机构级基本面穿透：结合最新 SEC 10-K/10-Q、Reverse-DCF 市场隐含增长率、护城河与资本配置，并帮我列出 3 条最关键的逻辑证伪条件（Thesis Breakers）以及 LEAPS/PMCC 替代方案。`,
              "debate",
              "long"
            )
          }
          className="flex items-center gap-1 px-2 py-1 rounded bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/35 text-sky-200 text-[10.5px] font-medium cursor-pointer shrink-0"
        >
          <Sparkles className="w-3 h-3" />
          长线机构深研
        </button>
      </div>

      {loading && !data ? (
        <div className="flex-1 flex items-center justify-center gap-2 text-xs text-sky-300 font-mono-num">
          <Loader2 className="w-4 h-4 animate-spin" />
          <span>连接 SEC EDGAR 官方库并求解 {activeSymbol} Reverse-DCF...</span>
        </div>
      ) : (
        <div className="flex-1 min-h-0 overflow-y-auto p-2.5 space-y-2.5">
          {/* Fundamental KPI Grid */}
          <div className="grid grid-cols-3 xl:grid-cols-6 gap-1.5 font-mono-num">
            {[
              { label: "市值 / EV", val: `$${m.market_cap_b || 0}B / $${m.enterprise_value_b || 0}B` },
              { label: "营收增速 YoY", val: `${m.revenue_growth_pct || 0}%`, cls: signColorClass(m.revenue_growth_pct || 0, colorMode) },
              { label: "毛利率 / 营业率", val: `${m.gross_margin_pct || 0}% / ${m.operating_margin_pct || 0}%` },
              { label: "自由现金流 FCF", val: `$${m.fcf_b || 0}B`, cls: "text-sky-300" },
              { label: "Fwd PE / EV·EBITDA", val: `${m.forward_pe || "--"}x / ${m.ev_to_ebitda || "--"}x` },
              { label: "ROE / 做空占比", val: `${m.roe_pct || 0}% / ${m.short_percent_of_float || 0}%` },
            ].map((k) => (
              <div key={k.label} className="px-2 py-1.5 rounded bg-[#0d1320] border border-slate-800/80">
                <div className="text-[9.5px] text-slate-500 font-sans">{k.label}</div>
                <div className={`text-[11.5px] font-bold mt-0.5 ${k.cls || "text-slate-100"}`}>{k.val}</div>
              </div>
            ))}
          </div>

          {/* Interactive Reverse-DCF Card */}
          <div className="rounded-lg bg-[#0d1320]/80 border border-slate-800/80 p-2.5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-[12px] font-semibold text-slate-100">
                  Reverse-DCF 市场隐含预期反推
                </div>
                <div className="text-[10.5px] text-slate-400">
                  {rdcf.valid ? rdcf.verdict : rdcf.note || "当前标的不适用股权 FCF 折现模型"}
                </div>
              </div>
              {rdcf.valid && (
                <div className="flex items-center gap-3 font-mono-num">
                  <div className="text-right">
                    <div className="text-[9.5px] text-slate-500">隐含 10Y FCF CAGR</div>
                    <div className="text-[16px] font-bold text-sky-300">
                      {rdcf.implied_fcf_cagr_pct !== null ? `${rdcf.implied_fcf_cagr_pct}%` : "N/A"}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-[9.5px] text-slate-500">FCF Yield</div>
                    <div className="text-[13px] font-semibold text-slate-200">{rdcf.fcf_yield_pct}%</div>
                  </div>
                </div>
              )}
            </div>

            {rdcf.valid && (
              <>
                <div className="grid grid-cols-2 gap-3 pt-1">
                  <div>
                    <div className="flex justify-between text-[10.5px] mb-1">
                      <span className="text-slate-400">折现率 WACC</span>
                      <span className="font-mono-num text-sky-300">{wacc.toFixed(1)}%</span>
                    </div>
                    <input
                      type="range"
                      min={6.5}
                      max={14}
                      step={0.5}
                      value={wacc}
                      onChange={(e) => setWacc(Number(e.target.value))}
                      className="cb-slider w-full"
                    />
                  </div>
                  <div>
                    <div className="flex justify-between text-[10.5px] mb-1">
                      <span className="text-slate-400">永续增长率 g</span>
                      <span className="font-mono-num text-indigo-300">{termG.toFixed(1)}%</span>
                    </div>
                    <input
                      type="range"
                      min={1.5}
                      max={4.5}
                      step={0.5}
                      value={termG}
                      onChange={(e) => setTermG(Number(e.target.value))}
                      className="cb-slider w-full"
                    />
                  </div>
                </div>

                {/* WACC x Growth Sensitivity Heatmap */}
                {rdcf.sensitivity?.length > 0 && (
                  <div className="overflow-x-auto">
                    <table className="w-full text-[10.5px] font-mono-num border-collapse mt-1">
                      <thead>
                        <tr className="text-slate-500">
                          <th className="text-left py-1 px-1.5 border border-slate-800/80 bg-[#080c14]">
                            WACC \ FCF增速
                          </th>
                          {rdcf.sensitivity[0].cells.map((c: any) => (
                            <th key={c.growth_pct} className="text-center py-1 px-1.5 border border-slate-800/80 bg-[#080c14]">
                              {c.growth_pct}%
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {rdcf.sensitivity.map((row: any) => (
                          <tr key={row.wacc_pct}>
                            <td className="py-1 px-1.5 border border-slate-800/80 bg-[#080c14] text-slate-300 font-semibold">
                              {row.wacc_pct}%
                            </td>
                            {row.cells.map((c: any) => (
                              <td
                                key={c.growth_pct}
                                className={`text-center py-1 px-1.5 border border-slate-800/80 font-semibold ${
                                  c.upside_pct > 10
                                    ? `${signColorClass(1, colorMode)} bg-slate-900/70`
                                    : c.upside_pct < -10
                                      ? `${signColorClass(-1, colorMode)} bg-slate-900/40`
                                      : "text-slate-300 bg-[#0b1019]"
                                }`}
                              >
                                {c.upside_pct > 0 ? "+" : ""}
                                {c.upside_pct}%
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </>
            )}
          </div>

          {/* Row 2: SEC EDGAR Filings + Personal Thesis Breakers */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-2.5">
            {/* SEC Filings */}
            <div className="rounded-lg bg-[#0d1320]/80 border border-slate-800/80 p-2.5 flex flex-col">
              <div className="text-[11.5px] font-semibold text-slate-100 flex items-center justify-between mb-2">
                <span className="flex items-center gap-1.5">
                  <FileText className="w-3.5 h-3.5 text-sky-400" />
                  SEC EDGAR 官方文件溯源 (edgartools)
                </span>
                <span className="text-[10px] text-slate-500 font-mono-num">10-K / 10-Q / 8-K / Form 4</span>
              </div>
              <div className="space-y-1 max-h-[210px] overflow-y-auto pr-1">
                {(data?.filings || []).length === 0 ? (
                  <div className="text-[11px] text-slate-500 py-6 text-center">
                    {data?.is_equity ? "暂无 SEC 申报文件或连接限流中" : "ETF / 期货标的无需常规 10-K 财报"}
                  </div>
                ) : (
                  (data.filings || []).map((f: any, idx: number) => (
                    <a
                      key={idx}
                      href={f.url || "https://www.sec.gov/edgar/searchedgar/companysearch"}
                      target="_blank"
                      rel="noreferrer"
                      className="flex items-center justify-between gap-2 px-2 py-1.5 rounded bg-[#080c14] hover:bg-slate-900 border border-slate-800/70 hover:border-sky-500/40 text-[11px] transition-colors"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <span
                          className={`px-1.5 py-0.5 rounded font-mono-num text-[10px] font-bold shrink-0 ${
                            f.form === "10-K"
                              ? "bg-indigo-500/20 text-indigo-300"
                              : f.form === "10-Q"
                                ? "bg-sky-500/20 text-sky-300"
                                : f.form === "8-K"
                                  ? "bg-amber-500/20 text-amber-300"
                                  : "bg-slate-800 text-slate-300"
                          }`}
                        >
                          {f.form}
                        </span>
                        <span className="text-slate-300 truncate">{f.description || f.form}</span>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0 font-mono-num text-[10px] text-slate-500">
                        <span>{f.filing_date}</span>
                        <ExternalLink className="w-3 h-3 text-slate-500" />
                      </div>
                    </a>
                  ))
                )}
              </div>
            </div>

            {/* Thesis & Falsification Tracker */}
            <div className="rounded-lg bg-[#0d1320]/80 border border-slate-800/80 p-2.5 flex flex-col">
              <div className="flex items-center justify-between mb-2">
                <span className="text-[11.5px] font-semibold text-slate-100 flex items-center gap-1.5">
                  <ShieldAlert className="w-3.5 h-3.5 text-amber-400" />
                  投资逻辑 & 证伪触发器 (Thesis Tracker)
                </span>
                <button
                  onClick={() => setShowAddThesis(!showAddThesis)}
                  className="flex items-center gap-1 px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700 text-[10.5px] text-slate-200 cursor-pointer"
                >
                  <Plus className="w-3 h-3" /> 记录逻辑
                </button>
              </div>

              {showAddThesis && (
                <form onSubmit={handleSaveThesis} className="mb-2 p-2 rounded bg-[#080c14] border border-slate-700 space-y-1.5 text-[11px]">
                  <textarea
                    rows={2}
                    placeholder={`写下你投资 ${activeSymbol} 的核心逻辑...`}
                    value={thesisText}
                    onChange={(e) => setThesisText(e.target.value)}
                    className="w-full bg-slate-900 border border-slate-800 rounded p-1.5 text-slate-100 outline-none focus:border-sky-500"
                  />
                  <textarea
                    rows={2}
                    placeholder="证伪条件（每行一条，例如：毛利率跌破 70%）"
                    value={breakersText}
                    onChange={(e) => setBreakersText(e.target.value)}
                    className="w-full bg-slate-900 border border-slate-800 rounded p-1.5 text-slate-100 outline-none focus:border-amber-500"
                  />
                  <div className="grid grid-cols-2 gap-1.5">
                    <input
                      type="number"
                      step="0.01"
                      placeholder="目标价 ($)"
                      value={targetPrice}
                      onChange={(e) => setTargetPrice(e.target.value)}
                      className="bg-slate-900 border border-slate-800 rounded px-2 py-1 text-slate-100 font-mono-num"
                    />
                    <input
                      type="number"
                      step="0.01"
                      placeholder="哨兵止损预警价 ($)"
                      value={stopPrice}
                      onChange={(e) => setStopPrice(e.target.value)}
                      className="bg-slate-900 border border-slate-800 rounded px-2 py-1 text-slate-100 font-mono-num"
                    />
                  </div>
                  <div className="flex justify-end gap-1.5">
                    <button type="button" onClick={() => setShowAddThesis(false)} className="px-2 py-1 text-slate-400 cursor-pointer">
                      取消
                    </button>
                    <button type="submit" className="px-2.5 py-1 rounded bg-sky-500 text-slate-950 font-semibold cursor-pointer">
                      保存至本地库
                    </button>
                  </div>
                </form>
              )}

              <div className="space-y-2 max-h-[210px] overflow-y-auto pr-1">
                {(data?.theses || []).length === 0 ? (
                  <div className="text-[11px] text-slate-500 py-6 text-center">
                    尚未为 {activeSymbol} 建立投资逻辑追踪卡，点击右上角添加后，后台哨兵将自动盯防你的证伪止损位。
                  </div>
                ) : (
                  (data.theses || []).map((th: any) => (
                    <div key={th.id} className="p-2 rounded bg-[#080c14] border border-slate-800/80 space-y-1.5">
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-[11.5px] text-slate-200 leading-relaxed">{th.thesis}</p>
                        <button
                          onClick={() => handleDeleteThesis(th.id)}
                          className="text-slate-600 hover:text-rose-400 cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      {(th.target_price || th.stop_price) && (
                        <div className="flex gap-3 text-[10.5px] font-mono-num">
                          {th.target_price && <span className={signColorClass(1, colorMode)}>目标价 ${th.target_price}</span>}
                          {th.stop_price && <span className="text-amber-300">哨兵预警位 ${th.stop_price}</span>}
                        </div>
                      )}
                      {th.breakers?.length > 0 && (
                        <div className="pt-1 border-t border-slate-800/70 space-y-0.5">
                          <div className="text-[10px] text-amber-400 font-medium">证伪红线 (Thesis Breakers):</div>
                          {th.breakers.map((b: string, i: number) => (
                            <div key={i} className="text-[10.5px] text-slate-400 flex items-start gap-1">
                              <span className="text-amber-500">•</span>
                              <span>{b}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
