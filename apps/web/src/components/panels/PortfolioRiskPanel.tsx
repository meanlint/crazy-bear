"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Briefcase,
  Loader2,
  Plus,
  ShieldAlert,
  Sparkles,
  Trash2,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import { fmtPct, fmtSignedUsd, fmtUsd, signColorClass } from "@/lib/format";
import { useTerminalStore } from "@/store/terminalStore";

export function PortfolioRiskPanel() {
  const {
    colorMode,
    portfolioVersion,
    setPortfolioTotals,
    setActiveSymbol,
    dispatchCopilotPrompt,
  } = useTerminalStore();

  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [showAdd, setShowAdd] = useState(false);

  // Add Position form
  const [symbol, setSymbol] = useState("NVDA");
  const [assetType, setAssetType] = useState<"stock" | "option" | "commodity">("stock");
  const [quantity, setQuantity] = useState("100");
  const [avgCost, setAvgCost] = useState("130");
  const [optType, setOptType] = useState<"call" | "put">("call");
  const [strike, setStrike] = useState("150");
  const [expiry, setExpiry] = useState("2027-02-19");
  const [notes, setNotes] = useState("");

  const fetchPortfolio = useCallback(() => {
    setLoading(true);
    api
      .getPortfolio()
      .then((res) => {
        setData(res);
        if (res?.totals) setPortfolioTotals(res.totals);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [setPortfolioTotals]);

  useEffect(() => {
    fetchPortfolio();
  }, [fetchPortfolio, portfolioVersion]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!symbol.trim()) return;
    await api.addPosition({
      symbol: symbol.trim().toUpperCase(),
      asset_type: assetType,
      quantity: Number(quantity),
      avg_cost: Number(avgCost),
      option_type: assetType === "option" ? optType : null,
      strike: assetType === "option" ? Number(strike) : null,
      expiry: assetType === "option" ? expiry : null,
      notes,
    });
    setShowAdd(false);
    setNotes("");
    fetchPortfolio();
  };

  const handleDelete = async (id: number) => {
    await api.deletePosition(id);
    fetchPortfolio();
  };

  const handleClearSamples = async () => {
    await api.clearSamplePositions();
    fetchPortfolio();
  };

  const tot = data?.totals || {};

  return (
    <div className="h-full w-full flex flex-col bg-[#0b1019] overflow-hidden">
      {/* Header */}
      <div className="px-3 py-1.5 border-b border-slate-800/80 bg-[#0d1320]/70 flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <Briefcase className="w-3.5 h-3.5 text-sky-400" />
          <span className="text-[12px] font-semibold text-slate-100">
            持仓感知风险账本 & 压力测试
          </span>
          {data?.has_sample && (
            <button
              onClick={handleClearSamples}
              className="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/15 border border-amber-500/30 text-amber-300 hover:bg-amber-500/25 cursor-pointer"
            >
              含示例仓位 · 点此清空
            </button>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <button
            onClick={() => setShowAdd(!showAdd)}
            className="flex items-center gap-1 px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-[10.5px] text-slate-200 cursor-pointer"
          >
            <Plus className="w-3 h-3" /> 录入仓位
          </button>
          <button
            onClick={() =>
              dispatchCopilotPrompt(
                "请对我当前的全部持仓组合做一次深度风控体检（评估 Beta-Weighted Delta、日 Theta、Net Vega 与集中度），针对压力测试中最危险的情景，推荐性价比最高的期权或大宗对冲方案。",
                "balanced",
                "medium"
              )
            }
            className="flex items-center gap-1 px-2 py-1 rounded bg-indigo-500/20 hover:bg-indigo-500/30 border border-indigo-400/40 text-[10.5px] text-indigo-200 cursor-pointer"
          >
            <Sparkles className="w-3 h-3" /> AI 组合对冲体检
          </button>
        </div>
      </div>

      {loading && !data ? (
        <div className="flex-1 flex items-center justify-center gap-2 text-xs text-sky-300 font-mono-num">
          <Loader2 className="w-4 h-4 animate-spin" />
          <span>按实时报价重估组合 Greeks 与黑天鹅压力场景...</span>
        </div>
      ) : (
        <div className="flex-1 min-h-0 overflow-y-auto p-2.5 space-y-2.5">
          {/* Top Risk KPIs */}
          <div className="grid grid-cols-2 xl:grid-cols-5 gap-1.5 font-mono-num">
            <div className="px-2.5 py-1.5 rounded bg-[#0d1320] border border-slate-800">
              <div className="text-[9.5px] text-slate-500 font-sans">组合总市值</div>
              <div className="text-[13px] font-bold text-slate-100">{fmtUsd(tot.market_value_usd, 0)}</div>
            </div>
            <div className="px-2.5 py-1.5 rounded bg-[#0d1320] border border-slate-800">
              <div className="text-[9.5px] text-slate-500 font-sans">未实现盈亏</div>
              <div className={`text-[13px] font-bold ${signColorClass(tot.unrealized_pnl_usd || 0, colorMode)}`}>
                {fmtSignedUsd(tot.unrealized_pnl_usd, 0)} ({fmtPct(tot.unrealized_pnl_pct)})
              </div>
            </div>
            <div className="px-2.5 py-1.5 rounded bg-[#0d1320] border border-slate-800">
              <div className="text-[9.5px] text-slate-500 font-sans">SPY Beta-Weighted Δ</div>
              <div className="text-[13px] font-bold text-sky-300">
                {(tot.beta_weighted_spy_delta || 0) >= 0 ? "+" : ""}
                {tot.beta_weighted_spy_delta || 0} 股
              </div>
            </div>
            <div className="px-2.5 py-1.5 rounded bg-[#0d1320] border border-slate-800">
              <div className="text-[9.5px] text-slate-500 font-sans">每日 Theta 时间衰减</div>
              <div className={`text-[13px] font-bold ${signColorClass(tot.daily_theta_usd || 0, colorMode)}`}>
                {fmtSignedUsd(tot.daily_theta_usd, 1)}/d
              </div>
            </div>
            <div className="px-2.5 py-1.5 rounded bg-[#0d1320] border border-slate-800">
              <div className="text-[9.5px] text-slate-500 font-sans">Net Vega (每1% IV)</div>
              <div className="text-[13px] font-bold text-indigo-300">{fmtSignedUsd(tot.net_vega_usd, 1)}</div>
            </div>
          </div>

          {/* Inline Add Position Form */}
          {showAdd && (
            <form
              onSubmit={handleAdd}
              className="p-2.5 rounded-lg bg-[#080c14] border border-sky-500/35 space-y-2 text-[11px]"
            >
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                <label className="space-y-0.5">
                  <span className="text-slate-400">标的代码</span>
                  <input
                    value={symbol}
                    onChange={(e) => setSymbol(e.target.value)}
                    placeholder="NVDA / GLD / CL=F"
                    className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono-num text-white uppercase"
                  />
                </label>
                <label className="space-y-0.5">
                  <span className="text-slate-400">资产类别</span>
                  <select
                    value={assetType}
                    onChange={(e) => setAssetType(e.target.value as any)}
                    className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 text-white"
                  >
                    <option value="stock">美股正股</option>
                    <option value="option">美股期权</option>
                    <option value="commodity">大宗 ETF/期货</option>
                  </select>
                </label>
                <label className="space-y-0.5">
                  <span className="text-slate-400">数量 (卖方填负数)</span>
                  <input
                    type="number"
                    step="any"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                    className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono-num text-white"
                  />
                </label>
                <label className="space-y-0.5">
                  <span className="text-slate-400">均价 / 权利金 ($)</span>
                  <input
                    type="number"
                    step="any"
                    value={avgCost}
                    onChange={(e) => setAvgCost(e.target.value)}
                    className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono-num text-white"
                  />
                </label>
              </div>

              {assetType === "option" && (
                <div className="grid grid-cols-3 gap-2">
                  <label className="space-y-0.5">
                    <span className="text-slate-400">期权类型</span>
                    <select
                      value={optType}
                      onChange={(e) => setOptType(e.target.value as any)}
                      className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 text-white"
                    >
                      <option value="call">CALL 看涨</option>
                      <option value="put">PUT 看跌</option>
                    </select>
                  </label>
                  <label className="space-y-0.5">
                    <span className="text-slate-400">行权价 ($)</span>
                    <input
                      type="number"
                      step="0.5"
                      value={strike}
                      onChange={(e) => setStrike(e.target.value)}
                      className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono-num text-white"
                    />
                  </label>
                  <label className="space-y-0.5">
                    <span className="text-slate-400">到期日</span>
                    <input
                      type="date"
                      value={expiry}
                      onChange={(e) => setExpiry(e.target.value)}
                      className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono-num text-white"
                    />
                  </label>
                </div>
              )}

              <div className="flex items-center gap-2">
                <input
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="可选备注（如：财报前保护性 Put）"
                  className="flex-1 bg-slate-900 border border-slate-700 rounded px-2 py-1 text-slate-200"
                />
                <button type="button" onClick={() => setShowAdd(false)} className="px-2 py-1 text-slate-400 cursor-pointer">
                  取消
                </button>
                <button type="submit" className="px-3 py-1 rounded bg-sky-500 text-slate-950 font-semibold cursor-pointer">
                  确认入账
                </button>
              </div>
            </form>
          )}

          {/* Multi-Scenario Stress Test Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-1.5">
            {(data?.stress_tests || []).map((st: any) => (
              <div
                key={st.id}
                className="px-2.5 py-2 rounded-lg bg-[#0d1320]/80 border border-slate-800/80 flex flex-col justify-between"
              >
                <div className="text-[10.5px] text-slate-400 flex items-center gap-1">
                  <Zap className="w-3 h-3 text-amber-400 shrink-0" />
                  <span className="truncate">{st.name}</span>
                </div>
                <div className={`font-mono-num text-[13px] font-bold mt-1 ${signColorClass(st.estimated_pnl_usd, colorMode)}`}>
                  {fmtSignedUsd(st.estimated_pnl_usd, 0)}{" "}
                  <span className="text-[10.5px] font-normal">({fmtPct(st.estimated_pnl_pct)})</span>
                </div>
              </div>
            ))}
          </div>

          {/* Positions Table */}
          <div className="rounded-lg bg-[#0d1320]/80 border border-slate-800/80 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-[11px] font-mono-num">
                <thead className="bg-[#080c14] text-slate-500 text-[10px] whitespace-nowrap">
                  <tr>
                    <th className="text-left py-1.5 px-2.5">标的 / 合约</th>
                    <th className="text-right py-1.5 px-2">数量</th>
                    <th className="text-right py-1.5 px-2">成本 / 现价</th>
                    <th className="text-right py-1.5 px-2">市值</th>
                    <th className="text-right py-1.5 px-2">浮盈亏</th>
                    <th className="text-right py-1.5 px-2">βΔ / Θ / ν</th>
                    <th className="text-right py-1.5 px-2">操作</th>
                  </tr>
                </thead>
                <tbody>
                  {(data?.positions || []).length === 0 ? (
                    <tr>
                      <td colSpan={7} className="text-center py-6 text-slate-500 font-sans">
                        当前无持仓。点击「录入仓位」或在期权实验室中一键「模拟加入持仓」。
                      </td>
                    </tr>
                  ) : (
                    (data.positions || []).map((p: any) => (
                      <tr key={p.id} className="border-t border-slate-800/60 hover:bg-slate-800/35">
                        <td className="py-1.5 px-2.5">
                          <button
                            onClick={() => setActiveSymbol(p.symbol)}
                            className="text-left group cursor-pointer"
                          >
                            <div className="font-semibold text-slate-100 group-hover:text-sky-300 flex items-center gap-1.5">
                              <span>{p.display_label}</span>
                              <span className="text-[9px] px-1 py-0.2 rounded bg-slate-800 text-slate-400 font-sans uppercase">
                                {p.asset_type}
                              </span>
                            </div>
                            {p.notes && <div className="text-[9.5px] text-slate-500 font-sans">{p.notes}</div>}
                          </button>
                        </td>
                        <td className="text-right py-1.5 px-2 text-slate-200">{p.quantity}</td>
                        <td className="text-right py-1.5 px-2 text-slate-300">
                          ${p.avg_cost} → <span className="text-white">${p.mark_price}</span>
                        </td>
                        <td className="text-right py-1.5 px-2 text-slate-200">{fmtUsd(p.market_value_usd, 0)}</td>
                        <td className={`text-right py-1.5 px-2 font-semibold ${signColorClass(p.unrealized_pnl_usd, colorMode)}`}>
                          {fmtSignedUsd(p.unrealized_pnl_usd, 0)} ({fmtPct(p.unrealized_pnl_pct)})
                        </td>
                        <td className="text-right py-1.5 px-2 text-slate-400">
                          {p.beta_weighted_delta} / {p.theta_usd} / {p.vega_usd}
                        </td>
                        <td className="text-right py-1.5 px-2">
                          <button
                            onClick={() => handleDelete(p.id)}
                            className="text-slate-600 hover:text-rose-400 cursor-pointer"
                            title="删除仓位"
                          >
                            <Trash2 className="w-3.5 h-3.5 inline" />
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
