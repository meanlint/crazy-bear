"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import * as echarts from "echarts";
import {
  Activity,
  Box,
  Calculator,
  Flame,
  Loader2,
  Plus,
  PlusCircle,
  Sparkles,
  Trash2,
} from "lucide-react";
import { api } from "@/lib/api";
import { fmtCompact, fmtSignedUsd, fmtUsd, getPalette, signColorClass } from "@/lib/format";
import { getChartThemeTokens } from "@/lib/theme";
import { useTerminalStore, type OptionLeg } from "@/store/terminalStore";

export function OptionsLabPanel() {
  const {
    activeSymbol,
    colorMode,
    theme,
    setGexLevels,
    activeOptionsTab,
    setActiveOptionsTab,
    syncedOptionLegs,
    setSyncedOptionLegs,
    bumpPortfolioVersion,
    dispatchCopilotPrompt,
  } = useTerminalStore();

  const [intel, setIntel] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  // Payoff simulator state
  const [legs, setLegs] = useState<OptionLeg[]>([]);
  const [dteElapsed, setDteElapsed] = useState(0);
  const [ivShift, setIvShift] = useState(0);
  const [spotRangePct, setSpotRangePct] = useState(25);
  const [simResult, setSimResult] = useState<any>(null);
  const [addingToPortfolio, setAddingToPortfolio] = useState(false);
  const [addedToast, setAddedToast] = useState<string | null>(null);

  const gexChartRef = useRef<HTMLDivElement>(null);
  const surfaceChartRef = useRef<HTMLDivElement>(null);
  const payoffChartRef = useRef<HTMLDivElement>(null);

  // Load Options Intelligence when activeSymbol changes
  useEffect(() => {
    let mounted = true;
    setLoading(true);
    api
      .getOptionsIntel(activeSymbol)
      .then((res) => {
        if (!mounted) return;
        setIntel(res);
        if (res?.summary) {
          setGexLevels({
            symbol: res.symbol,
            call_wall: res.summary.call_wall,
            put_wall: res.summary.put_wall,
            gamma_flip: res.summary.gamma_flip,
            max_pain: res.summary.max_pain,
          });
        }
        if (res?.presets?.length && !syncedOptionLegs) {
          setLegs(res.presets[0].legs);
          setDteElapsed(0);
          setIvShift(0);
        }
      })
      .catch(() => {
        if (mounted) setIntel({ error: "期权链数据加载失败" });
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeSymbol]);

  // Accept strategy legs pushed dynamically by the AI CIO Copilot!
  useEffect(() => {
    if (syncedOptionLegs && syncedOptionLegs.length > 0) {
      setLegs(syncedOptionLegs);
      setActiveOptionsTab("payoff");
      setSyncedOptionLegs(null);
    }
  }, [syncedOptionLegs, setActiveOptionsTab, setSyncedOptionLegs]);

  // Run exact Black-Scholes simulation whenever legs or sliders change
  useEffect(() => {
    if (!intel?.spot || !legs.length || activeOptionsTab !== "payoff") return;
    const timer = setTimeout(() => {
      api
        .simulateStrategy({
          spot: intel.spot,
          legs,
          dte_elapsed: dteElapsed,
          iv_shift_pct: ivShift,
          spot_range_pct: spotRangePct / 100,
        })
        .then(setSimResult)
        .catch(() => {});
    }, 90);
    return () => clearTimeout(timer);
  }, [intel?.spot, legs, dteElapsed, ivShift, spotRangePct, activeOptionsTab]);

  // Render Tab 1: GEX Dealer Positioning Chart
  useEffect(() => {
    if (activeOptionsTab !== "gex" || !gexChartRef.current || !intel?.gex_profile?.length) return;
    const pal = getPalette(colorMode);
    const ct = getChartThemeTokens(theme);
    const chart = echarts.init(gexChartRef.current);

    const profile = intel.gex_profile;
    const strikes = profile.map((p: any) => `$${p.strike}`);
    const callGex = profile.map((p: any) => p.call_gex_m);
    const putGex = profile.map((p: any) => p.put_gex_m);
    const netGex = profile.map((p: any) => p.net_gex_m);

    chart.setOption({
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText, fontSize: 11, fontFamily: "JetBrains Mono, monospace" },
        axisPointer: { type: "shadow" },
      },
      legend: {
        top: 2,
        right: 8,
        textStyle: { color: ct.textColor, fontSize: 10 },
        itemWidth: 10,
        itemHeight: 8,
      },
      grid: { top: 28, left: 48, right: 16, bottom: 26 },
      xAxis: {
        type: "category",
        data: strikes,
        axisLine: { lineStyle: { color: ct.axisLine } },
        axisLabel: { color: ct.textColor, fontSize: 10, fontFamily: "JetBrains Mono, monospace" },
      },
      yAxis: {
        type: "value",
        name: "$M / 1%",
        nameTextStyle: { color: ct.mutedText, fontSize: 10 },
        splitLine: { lineStyle: { color: ct.gridLine } },
        axisLabel: { color: ct.textColor, fontSize: 10, fontFamily: "JetBrains Mono, monospace" },
      },
      series: [
        {
          name: "Call GEX (+)",
          type: "bar",
          stack: "gex",
          data: callGex,
          itemStyle: { color: pal.upHex, borderRadius: [2, 2, 0, 0] },
        },
        {
          name: "Put GEX (-)",
          type: "bar",
          stack: "gex",
          data: putGex,
          itemStyle: { color: pal.downHex, borderRadius: [0, 0, 2, 2] },
        },
        {
          name: "Net GEX",
          type: "line",
          smooth: true,
          symbol: "circle",
          symbolSize: 4,
          data: netGex,
          lineStyle: { color: ct.accentPrimary, width: 2 },
          itemStyle: { color: ct.accentPrimary },
        },
      ],
    });

    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(gexChartRef.current);
    return () => {
      ro.disconnect();
      chart.dispose();
    };
  }, [activeOptionsTab, intel, colorMode, theme, loading]);

  // Render Tab 2: WebGL 3D Implied Volatility Surface (echarts-gl)
  useEffect(() => {
    if (activeOptionsTab !== "surface3d" || !surfaceChartRef.current || !intel?.iv_surface?.points?.length) return;
    let chart: echarts.ECharts | null = null;
    let ro: ResizeObserver | null = null;
    let cancelled = false;

    (async () => {
      await import("echarts-gl");
      if (cancelled || !surfaceChartRef.current) return;
      chart = echarts.init(surfaceChartRef.current);
      const surf = intel.iv_surface;
      const ct = getChartThemeTokens(theme);
      const ivs = surf.points.map((p: number[]) => p[2]);
      const minIv = Math.max(5, Math.floor(Math.min(...ivs) - 2));
      const maxIv = Math.ceil(Math.max(...ivs) + 2);

      chart.setOption({
        backgroundColor: "transparent",
        tooltip: {
          backgroundColor: ct.tooltipBg,
          borderColor: ct.tooltipBorder,
          textStyle: { color: ct.tooltipText, fontSize: 11, fontFamily: "JetBrains Mono, monospace" },
          formatter: (params: any) => {
            const [eIdx, sIdx, ivVal] = params.value;
            return `到期: <b>${surf.expiries[eIdx] || eIdx}</b><br/>行权价: <b>$${surf.strikes[sIdx] || sIdx}</b><br/>隐含波动率 IV: <b>${ivVal}%</b>`;
          },
        },
        visualMap: {
          show: true,
          dimension: 2,
          min: minIv,
          max: maxIv,
          right: 8,
          top: 16,
          itemWidth: 10,
          itemHeight: 110,
          textStyle: { color: ct.textColor, fontSize: 10 },
          inRange: {
            color: ["#1e3a8a", "#0284c7", "#38bdf8", "#a855f7", "#f43f5e", "#f59e0b"],
          },
        },
        xAxis3D: {
          type: "category",
          name: "到期日",
          data: surf.expiries,
          axisLine: { lineStyle: { color: ct.axisLine } },
          axisLabel: { color: ct.textColor, fontSize: 9 },
          nameTextStyle: { color: ct.textColor, fontSize: 10 },
        },
        yAxis3D: {
          type: "category",
          name: "行权价 ($)",
          data: surf.strikes.map((s: number) => `$${s}`),
          axisLine: { lineStyle: { color: ct.axisLine } },
          axisLabel: { color: ct.textColor, fontSize: 9 },
          nameTextStyle: { color: ct.textColor, fontSize: 10 },
        },
        zAxis3D: {
          type: "value",
          name: "IV (%)",
          axisLine: { lineStyle: { color: ct.axisLine } },
          axisLabel: { color: ct.textColor, fontSize: 9 },
          nameTextStyle: { color: ct.textColor, fontSize: 10 },
        },
        grid3D: {
          boxWidth: 92,
          boxDepth: 92,
          boxHeight: 54,
          viewControl: {
            autoRotate: false,
            distance: 235,
            alpha: 24,
            beta: 38,
          },
          light: {
            main: { intensity: 1.2, shadow: false },
            ambient: { intensity: 0.45 },
          },
        },
        series: [
          {
            type: "bar3D",
            bevelSize: 0.2,
            data: surf.points.map((p: number[]) => ({ value: p })),
            shading: "lambert",
            emphasis: {
              label: { show: false },
              itemStyle: { color: "#38bdf8" },
            },
          },
        ],
      });

      ro = new ResizeObserver(() => chart?.resize());
      ro.observe(surfaceChartRef.current);
    })();

    return () => {
      cancelled = true;
      ro?.disconnect();
      chart?.dispose();
    };
  }, [activeOptionsTab, intel, theme, loading]);

  // Render Tab 3: Interactive Payoff & IV Crush Curve (Value X-axis for exact numeric precision)
  useEffect(() => {
    if (activeOptionsTab !== "payoff" || loading || !payoffChartRef.current || !simResult?.curve?.prices?.length) return;
    const pal = getPalette(colorMode);
    const ct = getChartThemeTokens(theme);
    const chart = echarts.init(payoffChartRef.current);

    const { prices, expiry_pnl, dynamic_pnl } = simResult.curve;
    const expiryPairs = prices.map((p: number, i: number) => [p, expiry_pnl[i]]);
    const dynamicPairs = prices.map((p: number, i: number) => [p, dynamic_pnl[i]]);

    chart.setOption({
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText, fontSize: 11, fontFamily: "JetBrains Mono, monospace" },
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return "";
          const px = params[0]?.value?.[0];
          const lines = [`<b>标的价格: $${Number(px).toFixed(2)}</b>`];
          for (const item of params) {
            const val = Number(item?.value?.[1] ?? 0);
            lines.push(`${item.marker}${item.seriesName}: <b>${val >= 0 ? "+" : ""}$${val.toFixed(0)}</b>`);
          }
          return lines.join("<br/>");
        },
      },
      legend: {
        top: 0,
        right: 8,
        textStyle: { color: ct.textColor, fontSize: 10 },
      },
      grid: { top: 28, left: 58, right: 20, bottom: 26 },
      xAxis: {
        type: "value",
        min: "dataMin",
        max: "dataMax",
        axisLine: { lineStyle: { color: ct.axisLine } },
        splitLine: { lineStyle: { color: ct.gridLine } },
        axisLabel: {
          color: ct.textColor,
          fontSize: 10,
          fontFamily: "JetBrains Mono, monospace",
          formatter: (v: number) => `$${v.toFixed(0)}`,
        },
      },
      yAxis: {
        type: "value",
        splitLine: { lineStyle: { color: ct.gridLine } },
        axisLabel: {
          color: ct.textColor,
          fontSize: 10,
          fontFamily: "JetBrains Mono, monospace",
          formatter: (v: number) => `$${v}`,
        },
      },
      series: [
        {
          name: "到期盈亏 (Expiry)",
          type: "line",
          showSymbol: false,
          data: expiryPairs,
          lineStyle: { width: 2.5, color: pal.upHex },
          itemStyle: { color: pal.upHex },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: pal.upSoft },
              { offset: 1, color: "rgba(0,0,0,0)" },
            ]),
          },
        },
        {
          name: `T+${dteElapsed}d / IV ${ivShift >= 0 ? "+" : ""}${ivShift}%`,
          type: "line",
          smooth: true,
          showSymbol: false,
          data: dynamicPairs,
          lineStyle: { color: ct.accentPrimary, width: 2, type: "dashed" },
          itemStyle: { color: ct.accentPrimary },
          markLine: {
            silent: true,
            symbol: "none",
            animation: false,
            data: [
              {
                xAxis: Number(simResult.spot),
                lineStyle: { color: ct.accentPrimary, type: "dashed", width: 1.2 },
                label: { formatter: `现价 $${simResult.spot}`, color: ct.accentPrimary, fontSize: 10, position: "insideEndTop" },
              },
              {
                yAxis: 0,
                lineStyle: { color: ct.axisLine, type: "solid", width: 1 },
                label: { show: false },
              },
            ],
          },
        },
      ],
    });

    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(payoffChartRef.current);
    return () => {
      ro.disconnect();
      chart.dispose();
    };
  }, [activeOptionsTab, simResult, colorMode, theme, dteElapsed, ivShift, loading]);

  const handleAddStrategyToPortfolio = useCallback(async () => {
    if (!intel?.symbol || !simResult?.legs?.length) return;
    setAddingToPortfolio(true);
    try {
      for (const leg of simResult.legs) {
        const d = new Date();
        d.setDate(d.getDate() + Number(leg.dte || 30));
        const expiryStr = d.toISOString().slice(0, 10);
        await api.addPosition({
          symbol: intel.symbol,
          asset_type: "option",
          quantity: leg.side === "short" ? -Math.abs(leg.qty || 1) : Math.abs(leg.qty || 1),
          avg_cost: Number(leg.premium || 1),
          option_type: leg.type,
          strike: Number(leg.strike),
          expiry: expiryStr,
          notes: "由期权实验室模拟加入",
        });
      }
      bumpPortfolioVersion();
      setAddedToast(`已将 ${simResult.legs.length} 条期权腿加入持仓风控账本`);
      setTimeout(() => setAddedToast(null), 3000);
    } finally {
      setAddingToPortfolio(false);
    }
  }, [intel?.symbol, simResult?.legs, bumpPortfolioVersion]);

  const updateLeg = (idx: number, patch: Partial<OptionLeg>) => {
    setLegs((prev) => prev.map((l, i) => (i === idx ? { ...l, ...patch, premium: undefined } : l)));
  };

  const sum = intel?.summary;
  const maxDte = legs.length ? Math.max(...legs.map((l) => Number(l.dte || 30))) : 30;

  return (
    <div className="h-full w-full flex flex-col bg-[#0b1019] overflow-hidden">
      {/* Sub-navigation bar */}
      <div className="px-3 py-1.5 border-b border-slate-800/80 bg-[#0d1320]/70 flex items-center justify-between gap-2">
        <div className="flex items-center gap-1 bg-[#070a10] p-0.5 rounded border border-slate-800">
          <button
            onClick={() => setActiveOptionsTab("gex")}
            className={`flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-medium transition-colors cursor-pointer ${
              activeOptionsTab === "gex" ? "bg-sky-500/20 text-sky-300" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Flame className="w-3 h-3" />
            GEX 做市商雷达
          </button>
          <button
            onClick={() => setActiveOptionsTab("surface3d")}
            className={`flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-medium transition-colors cursor-pointer ${
              activeOptionsTab === "surface3d" ? "bg-indigo-500/20 text-indigo-300" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Box className="w-3 h-3" />
            3D 波动率曲面
          </button>
          <button
            onClick={() => setActiveOptionsTab("payoff")}
            className={`flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-medium transition-colors cursor-pointer ${
              activeOptionsTab === "payoff" ? "bg-emerald-500/20 text-emerald-300" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Calculator className="w-3 h-3" />
            Payoff & IV Crush 实验室
          </button>
        </div>

        <div className="flex items-center gap-2 text-[10.5px] font-mono-num">
          {intel?.proxy_note && (
            <span className="text-amber-300/90 bg-amber-500/10 border border-amber-500/25 px-2 py-0.5 rounded truncate max-w-[220px]">
              代理: {intel.symbol}
            </span>
          )}
          {sum && (
            <span
              className={`px-2 py-0.5 rounded border text-[10px] font-medium ${
                sum.gex_regime?.includes("正")
                  ? "bg-sky-500/10 border-sky-500/30 text-sky-300"
                  : "bg-amber-500/15 border-amber-500/35 text-amber-300"
              }`}
            >
              {sum.gex_regime}
            </span>
          )}
        </div>
      </div>

      {/* Loading / Error State */}
      {loading ? (
        <div className="flex-1 flex items-center justify-center gap-2 text-xs text-sky-300 font-mono-num">
          <Loader2 className="w-4 h-4 animate-spin" />
          <span>拉取 {activeSymbol} 全周期期权链并计算做市商 GEX / 3D IV 曲面...</span>
        </div>
      ) : intel?.error ? (
        <div className="flex-1 flex items-center justify-center text-xs text-slate-400 px-4 text-center">
          {intel.error}
        </div>
      ) : activeOptionsTab === "gex" ? (
        /* ── TAB 1: GEX & UOA ── */
        <div className="flex-1 min-h-0 flex flex-col p-2.5 gap-2 overflow-y-auto">
          {/* KPI Strip */}
          <div className="grid grid-cols-3 xl:grid-cols-6 gap-1.5">
            {[
              { label: "Call Wall", val: `$${sum.call_wall}`, cls: signColorClass(1, colorMode) },
              { label: "Gamma Flip", val: `$${sum.gamma_flip}`, cls: "text-sky-400" },
              { label: "Put Wall", val: `$${sum.put_wall}`, cls: signColorClass(-1, colorMode) },
              { label: "Max Pain", val: `$${sum.max_pain}`, cls: "text-slate-200" },
              { label: "ATM IV / HV20", val: `${sum.atm_iv_pct}% / ${intel.hv20_pct}%`, cls: "text-indigo-300" },
              { label: "1σ 预期波幅", val: `±${sum.expected_move_pct}% ($${sum.expected_move_usd})`, cls: "text-amber-300" },
            ].map((k) => (
              <div
                key={k.label}
                className="px-2.5 py-1.5 rounded-md bg-[#0f1624] border border-slate-800/80 flex flex-col"
              >
                <span className="text-[10px] text-slate-500">{k.label}</span>
                <span className={`font-mono-num text-[12px] font-bold mt-0.5 ${k.cls}`}>{k.val}</span>
              </div>
            ))}
          </div>

          {/* GEX Distribution Chart */}
          <div className="h-[195px] shrink-0 rounded-lg bg-[#0d1320]/70 border border-slate-800/80 p-1.5">
            <div ref={gexChartRef} className="w-full h-full" />
          </div>

          {/* Unusual Options Activity Table */}
          <div className="flex-1 min-h-[120px] rounded-lg bg-[#0d1320]/70 border border-slate-800/80 flex flex-col overflow-hidden">
            <div className="px-2.5 py-1.5 border-b border-slate-800/80 flex items-center justify-between text-[11px]">
              <span className="font-semibold text-slate-200 flex items-center gap-1.5">
                <Activity className="w-3.5 h-3.5 text-amber-400" />
                异动期权大单扫描 (UOA · Vol/OI &gt; 1.2x)
              </span>
              <span className="font-mono-num text-[10px] text-slate-400">
                P/C OI: {sum.pc_oi_ratio} · P/C Vol: {sum.pc_vol_ratio} · 25D Skew: {sum.skew_25d_pct}%
              </span>
            </div>
            <div className="flex-1 overflow-auto">
              <table className="w-full text-[11px] font-mono-num">
                <thead className="sticky top-0 bg-[#0b1019] text-slate-500 text-[10px]">
                  <tr>
                    <th className="text-left py-1 px-2">合约</th>
                    <th className="text-right py-1 px-2">权利金</th>
                    <th className="text-right py-1 px-2">成交/OI</th>
                    <th className="text-right py-1 px-2">名义金额</th>
                    <th className="text-right py-1 px-2">IV</th>
                  </tr>
                </thead>
                <tbody>
                  {(intel.uoa || []).length === 0 ? (
                    <tr>
                      <td colSpan={5} className="text-center py-4 text-slate-500 font-sans">
                        当前无显著放量异动扫单
                      </td>
                    </tr>
                  ) : (
                    (intel.uoa || []).map((u: any, idx: number) => (
                      <tr key={idx} className="border-t border-slate-800/50 hover:bg-slate-800/35">
                        <td className="py-1 px-2">
                          <span
                            className={`inline-block px-1 py-0.2 rounded text-[9.5px] font-bold mr-1.5 ${
                              u.type === "CALL"
                                ? signColorClass(1, colorMode) + " bg-slate-800/80"
                                : signColorClass(-1, colorMode) + " bg-slate-800/80"
                            }`}
                          >
                            {u.type}
                          </span>
                          <span className="text-slate-200">${u.strike}</span>
                          <span className="text-slate-500 ml-1.5 text-[10px]">{u.expiry.slice(5)}</span>
                        </td>
                        <td className="text-right py-1 px-2 text-slate-300">${u.mid}</td>
                        <td className="text-right py-1 px-2 text-slate-300">
                          {fmtCompact(u.volume)}/{fmtCompact(u.oi)}{" "}
                          <span className="text-amber-300">({u.vol_oi_ratio}x)</span>
                        </td>
                        <td className="text-right py-1 px-2 text-sky-300 font-semibold">
                          ${fmtCompact(u.notional_usd)}
                        </td>
                        <td className="text-right py-1 px-2 text-slate-400">{u.iv_pct}%</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : activeOptionsTab === "surface3d" ? (
        /* ── TAB 2: WebGL 3D IV SURFACE ── */
        <div className="flex-1 min-h-0 flex flex-col p-2.5 gap-2">
          <div className="flex items-center justify-between px-2.5 py-1.5 rounded-md bg-[#0f1624] border border-slate-800/80 text-[11px]">
            <div className="flex items-center gap-3">
              <span className="text-slate-400">
                期限结构：<strong className="text-indigo-300">{sum?.iv_term_state}</strong>
              </span>
              <span className="text-slate-400 font-mono-num">
                25D Skew：<strong className="text-amber-300">{sum?.skew_25d_pct}%</strong>
              </span>
            </div>
            <span className="text-[10px] text-slate-500">鼠标左键拖拽 360° 旋转 · 滚轮缩放</span>
          </div>
          <div className="flex-1 min-h-[240px] rounded-lg bg-[#0d1320]/70 border border-slate-800/80 p-1">
            <div ref={surfaceChartRef} className="w-full h-full" />
          </div>
          <div className="flex items-center gap-2 overflow-x-auto pb-0.5">
            {(intel.term_structure || []).map((t: any) => (
              <div
                key={t.expiry}
                className="px-2.5 py-1 rounded bg-[#0f1624] border border-slate-800 text-[10.5px] font-mono-num shrink-0"
              >
                <span className="text-slate-500">{t.expiry.slice(5)} ({t.dte}d)</span>
                <span className="ml-2 text-sky-300 font-semibold">{t.atm_iv_pct}%</span>
              </div>
            ))}
          </div>
        </div>
      ) : (
        /* ── TAB 3: INTERACTIVE PAYOFF & IV CRUSH SIMULATOR ── */
        <div className="flex-1 min-h-0 flex flex-col p-2.5 gap-2 overflow-y-auto">
          {/* Strategy Preset Pills */}
          <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar pb-0.5">
            {(intel.presets || []).map((pr: any) => (
              <button
                key={pr.id}
                onClick={() => {
                  setLegs(pr.legs);
                  setDteElapsed(0);
                  setIvShift(0);
                }}
                className="px-2.5 py-1 rounded-md bg-[#0f1624] hover:bg-sky-500/15 border border-slate-800 hover:border-sky-500/40 text-[11px] text-slate-200 whitespace-nowrap transition-colors cursor-pointer"
              >
                {pr.name}
              </button>
            ))}
          </div>

          {/* Interactive Sliders (DTE Decay + IV Crush + Range) */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-2 px-3 py-2 rounded-lg bg-[#0f1624] border border-slate-800/80">
            <div className="flex flex-col gap-1">
              <div className="flex justify-between text-[10.5px]">
                <span className="text-slate-400">时间流逝 (Theta 衰减)</span>
                <span className="font-mono-num text-sky-300 font-semibold">+{dteElapsed} 天</span>
              </div>
              <input
                type="range"
                min={0}
                max={Math.max(maxDte - 1, 1)}
                step={1}
                value={dteElapsed}
                onChange={(e) => setDteElapsed(Number(e.target.value))}
                className="cb-slider w-full"
              />
            </div>

            <div className="flex flex-col gap-1">
              <div className="flex justify-between text-[10.5px]">
                <span className="text-slate-400">IV 冲击 (财报 IV Crush)</span>
                <span
                  className={`font-mono-num font-semibold ${
                    ivShift < 0 ? "text-amber-300" : ivShift > 0 ? "text-indigo-300" : "text-slate-300"
                  }`}
                >
                  {ivShift >= 0 ? "+" : ""}
                  {ivShift}%
                </span>
              </div>
              <input
                type="range"
                min={-50}
                max={50}
                step={5}
                value={ivShift}
                onChange={(e) => setIvShift(Number(e.target.value))}
                className="cb-slider w-full"
              />
            </div>

            <div className="flex flex-col gap-1">
              <div className="flex justify-between text-[10.5px]">
                <span className="text-slate-400">标的价格视野</span>
                <span className="font-mono-num text-slate-300">±{spotRangePct}%</span>
              </div>
              <input
                type="range"
                min={12}
                max={45}
                step={1}
                value={spotRangePct}
                onChange={(e) => setSpotRangePct(Number(e.target.value))}
                className="cb-slider w-full"
              />
            </div>
          </div>

          {/* KPI Strip */}
          {simResult && !simResult.error && (
            <div className="grid grid-cols-3 xl:grid-cols-6 gap-1.5 font-mono-num">
              <div className="px-2 py-1.5 rounded bg-[#0d1320] border border-slate-800">
                <div className="text-[9.5px] text-slate-500">胜率 PoP</div>
                <div className="text-[12.5px] font-bold text-sky-300">{simResult.pop_pct}%</div>
              </div>
              <div className="px-2 py-1.5 rounded bg-[#0d1320] border border-slate-800">
                <div className="text-[9.5px] text-slate-500">净成本/收租</div>
                <div className="text-[12.5px] font-bold text-slate-100">
                  {simResult.net_debit_credit_usd >= 0
                    ? `付 ${fmtUsd(simResult.net_debit_credit_usd, 0)}`
                    : `收 ${fmtUsd(Math.abs(simResult.net_debit_credit_usd), 0)}`}
                </div>
              </div>
              <div className="px-2 py-1.5 rounded bg-[#0d1320] border border-slate-800">
                <div className="text-[9.5px] text-slate-500">最大盈利</div>
                <div className={`text-[12.5px] font-bold ${signColorClass(1, colorMode)}`}>
                  {fmtSignedUsd(simResult.max_profit_usd, 0)}
                </div>
              </div>
              <div className="px-2 py-1.5 rounded bg-[#0d1320] border border-slate-800">
                <div className="text-[9.5px] text-slate-500">最大亏损</div>
                <div className={`text-[12.5px] font-bold ${signColorClass(-1, colorMode)}`}>
                  {fmtSignedUsd(simResult.max_loss_usd, 0)}
                </div>
              </div>
              <div className="px-2 py-1.5 rounded bg-[#0d1320] border border-slate-800">
                <div className="text-[9.5px] text-slate-500">Delta / Theta</div>
                <div className="text-[11.5px] font-semibold text-slate-200">
                  {simResult.greeks?.delta} / {simResult.greeks?.theta}
                </div>
              </div>
              <div className="px-2 py-1.5 rounded bg-[#0d1320] border border-slate-800">
                <div className="text-[9.5px] text-slate-500">盈亏平衡点</div>
                <div className="text-[11.5px] font-semibold text-amber-300 truncate">
                  {simResult.breakevens?.length ? simResult.breakevens.map((b: number) => `$${b}`).join(", ") : "--"}
                </div>
              </div>
            </div>
          )}

          {/* Payoff Curve Chart */}
          <div className="h-[185px] shrink-0 rounded-lg bg-[#0d1320]/70 border border-slate-800/80 p-1.5">
            <div ref={payoffChartRef} className="w-full h-full" />
          </div>

          {/* Legs Editor + Action Buttons */}
          <div className="rounded-lg bg-[#0d1320]/80 border border-slate-800/80 p-2 flex flex-col gap-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold text-slate-300">策略腿配置 ({legs.length} 腿)</span>
              <div className="flex items-center gap-1.5">
                <button
                  onClick={() =>
                    setLegs((p) => [
                      ...p,
                      {
                        type: "call",
                        side: "long",
                        strike: Math.round(intel.spot),
                        dte: 30,
                        iv: Math.round(sum?.atm_iv_pct || 35),
                        qty: 1,
                      },
                    ])
                  }
                  className="flex items-center gap-1 px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700 text-[10.5px] text-slate-200 cursor-pointer"
                >
                  <Plus className="w-3 h-3" /> 加腿
                </button>
                <button
                  onClick={handleAddStrategyToPortfolio}
                  disabled={addingToPortfolio}
                  className="flex items-center gap-1 px-2 py-0.5 rounded bg-sky-500/20 hover:bg-sky-500/30 border border-sky-500/40 text-[10.5px] text-sky-200 cursor-pointer"
                >
                  <PlusCircle className="w-3 h-3" /> 模拟加入持仓
                </button>
                <button
                  onClick={() =>
                    dispatchCopilotPrompt(
                      `请结合 ${intel.symbol} 当前做市商 GEX、波动率曲面和我现有持仓，深度评审我刚在实验室搭的这套期权组合（${JSON.stringify(legs)}），如果财报/大盘出现 IV Crush -20% 是否有更好的替代腿？`,
                      "balanced",
                      "short"
                    )
                  }
                  className="flex items-center gap-1 px-2 py-0.5 rounded bg-indigo-500/20 hover:bg-indigo-500/30 border border-indigo-400/40 text-[10.5px] text-indigo-200 cursor-pointer"
                >
                  <Sparkles className="w-3 h-3" /> AI 评审
                </button>
              </div>
            </div>

            {addedToast && (
              <div className="text-[11px] text-emerald-300 bg-emerald-500/15 border border-emerald-500/30 rounded px-2 py-1">
                ✓ {addedToast}
              </div>
            )}

            <div className="space-y-1">
              {legs.map((leg, idx) => (
                <div
                  key={idx}
                  className="grid grid-cols-12 gap-1 items-center text-[11px] font-mono-num bg-[#080c14] px-2 py-1 rounded border border-slate-800/70"
                >
                  <select
                    value={leg.side}
                    onChange={(e) => updateLeg(idx, { side: e.target.value as "long" | "short" })}
                    className="col-span-2 bg-slate-900 border border-slate-700 rounded px-1 py-0.5 text-slate-200 text-[10.5px]"
                  >
                    <option value="long">买 Long</option>
                    <option value="short">卖 Short</option>
                  </select>
                  <select
                    value={leg.type}
                    onChange={(e) => updateLeg(idx, { type: e.target.value as "call" | "put" })}
                    className="col-span-2 bg-slate-900 border border-slate-700 rounded px-1 py-0.5 text-slate-200 text-[10.5px]"
                  >
                    <option value="call">CALL</option>
                    <option value="put">PUT</option>
                  </select>
                  <label className="col-span-3 flex items-center gap-1 text-slate-500">
                    K
                    <input
                      type="number"
                      step={1}
                      value={leg.strike}
                      onChange={(e) => updateLeg(idx, { strike: Number(e.target.value) })}
                      className="w-full bg-slate-900 border border-slate-700 rounded px-1.5 py-0.5 text-slate-100"
                    />
                  </label>
                  <label className="col-span-2 flex items-center gap-1 text-slate-500">
                    D
                    <input
                      type="number"
                      min={1}
                      max={730}
                      value={leg.dte}
                      onChange={(e) => updateLeg(idx, { dte: Number(e.target.value) })}
                      className="w-full bg-slate-900 border border-slate-700 rounded px-1 py-0.5 text-slate-100"
                    />
                  </label>
                  <label className="col-span-2 flex items-center gap-1 text-slate-500">
                    IV
                    <input
                      type="number"
                      min={5}
                      max={200}
                      value={leg.iv}
                      onChange={(e) => updateLeg(idx, { iv: Number(e.target.value) })}
                      className="w-full bg-slate-900 border border-slate-700 rounded px-1 py-0.5 text-slate-100"
                    />
                  </label>
                  <button
                    onClick={() => setLegs((p) => p.filter((_, i) => i !== idx))}
                    className="col-span-1 flex justify-end text-slate-500 hover:text-rose-400 cursor-pointer"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
