"use client";

import React, { useEffect, useRef, useState } from "react";
import * as echarts from "echarts";
import {
  AlertTriangle,
  ExternalLink,
  Flame,
  Gauge,
  Globe,
  Loader2,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { api } from "@/lib/api";
import { fmtCompact, signColorClass } from "@/lib/format";
import { getChartThemeTokens } from "@/lib/theme";
import { useTerminalStore } from "@/store/terminalStore";

const COMMODITY_TABS = [
  { key: "CL", label: "WTI 原油", sym: "CL=F" },
  { key: "GC", label: "COMEX 黄金", sym: "GC=F" },
  { key: "SI", label: "白银", sym: "SI=F" },
  { key: "HG", label: "COMEX 铜", sym: "HG=F" },
  { key: "NG", label: "天然气", sym: "NG=F" },
];

export function CommoditiesMacroPanel({ isVisible = true }: { isVisible?: boolean }) {
  const { activeCommodity, setActiveCommodity, setActiveSymbol, colorMode, theme, dispatchCopilotPrompt } =
    useTerminalStore();

  const [dash, setDash] = useState<any>(null);
  const [poly, setPoly] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const lastCommodityRef = useRef<string>("");

  const curveRef = useRef<HTMLDivElement>(null);
  const cotRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isVisible) return;
    if (lastCommodityRef.current === activeCommodity && dash) return;
    lastCommodityRef.current = activeCommodity;
    let mounted = true;
    setLoading(true);
    Promise.all([
      api.getCommoditiesDashboard(activeCommodity),
      poly ? Promise.resolve(poly) : api.getPredictionMarkets("", 8),
    ])
      .then(([d, p]) => {
        if (!mounted) return;
        setDash(d);
        setPoly(p);
      })
      .catch(() => {})
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeCommodity, isVisible]);

  // Render Futures Term Structure Curve
  useEffect(() => {
    if (!curveRef.current || !dash?.term_structure?.curve?.length) return;
    const ct = getChartThemeTokens(theme);
    const chart = echarts.init(curveRef.current);
    const pts = dash.term_structure.curve;
    const isBack = dash.term_structure.annualized_roll_yield_pct > 0;
    const lineColor = isBack ? ct.accentAmber : ct.accentPrimary;

    chart.setOption({
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText, fontSize: 11, fontFamily: "JetBrains Mono, monospace" },
      },
      grid: { top: 20, left: 48, right: 16, bottom: 24 },
      xAxis: {
        type: "category",
        data: pts.map((p: any) => p.label),
        axisLine: { lineStyle: { color: ct.axisLine } },
        axisLabel: { color: ct.textColor, fontSize: 10, fontFamily: "JetBrains Mono, monospace" },
      },
      yAxis: {
        type: "value",
        scale: true,
        splitLine: { lineStyle: { color: ct.gridLine } },
        axisLabel: { color: ct.textColor, fontSize: 10, fontFamily: "JetBrains Mono, monospace" },
      },
      series: [
        {
          name: "期货合约价",
          type: "line",
          smooth: true,
          symbolSize: 6,
          data: pts.map((p: any) => p.price),
          lineStyle: { color: lineColor, width: 2.5 },
          itemStyle: { color: lineColor },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: isBack ? "rgba(245,158,11,0.22)" : "rgba(2,132,199,0.2)" },
              { offset: 1, color: "rgba(0,0,0,0)" },
            ]),
          },
        },
      ],
    });
    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(curveRef.current);
    return () => {
      ro.disconnect();
      chart.dispose();
    };
  }, [dash, loading, theme]);

  // Render CFTC COT 52W Positioning History
  useEffect(() => {
    if (loading || !cotRef.current || !dash?.cot?.series?.length) return;
    const ct = getChartThemeTokens(theme);
    const chart = echarts.init(cotRef.current);
    const s = dash.cot.series;

    chart.setOption({
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText, fontSize: 11, fontFamily: "JetBrains Mono, monospace" },
      },
      legend: { top: 0, left: 0, textStyle: { color: ct.textColor, fontSize: 10 }, itemWidth: 12, itemGap: 10 },
      grid: { top: 34, left: 50, right: 12, bottom: 22 },
      xAxis: {
        type: "category",
        data: s.map((x: any) => x.date.slice(2)),
        axisLine: { lineStyle: { color: ct.axisLine } },
        axisLabel: { color: ct.textColor, fontSize: 9.5, fontFamily: "JetBrains Mono, monospace" },
      },
      yAxis: {
        type: "value",
        splitLine: { lineStyle: { color: ct.gridLine } },
        axisLabel: {
          color: ct.textColor,
          fontSize: 9.5,
          fontFamily: "JetBrains Mono, monospace",
          formatter: (v: number) => `${(v / 1000).toFixed(0)}k`,
        },
      },
      series: [
        {
          name: "对冲基金 (MM)",
          type: "line",
          smooth: true,
          showSymbol: false,
          data: s.map((x: any) => x.mm_net),
          lineStyle: { color: ct.accentAmber, width: 2 },
        },
        {
          name: "商业套保 (Comm)",
          type: "line",
          smooth: true,
          showSymbol: false,
          data: s.map((x: any) => x.prod_net),
          lineStyle: { color: ct.accentSecondary, width: 1.5, type: "dashed" },
        },
      ],
    });
    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(cotRef.current);
    return () => {
      ro.disconnect();
      chart.dispose();
    };
  }, [dash, loading, theme]);

  const ts = dash?.term_structure;
  const cot = dash?.cot;
  const fred = dash?.fred_macro || [];

  return (
    <div className="h-full w-full flex flex-col bg-[#0b1019] overflow-hidden @container">
      {/* Header commodity selector */}
      <div className="px-3 py-1.5 border-b border-slate-800/80 bg-[#0d1320]/70 flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-1 bg-[#070a10] p-0.5 rounded border border-slate-800">
          {COMMODITY_TABS.map((c) => (
            <button
              key={c.key}
              onClick={() => {
                setActiveCommodity(c.key);
                setActiveSymbol(c.sym);
              }}
              className={`px-2 py-0.5 rounded text-[11px] font-medium transition-colors cursor-pointer ${
                activeCommodity === c.key
                  ? "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                  : "text-slate-400 hover:text-slate-200 border border-transparent"
              }`}
            >
              {c.label}
            </button>
          ))}
        </div>

        <button
          onClick={() =>
            dispatchCopilotPrompt(
              `结合当前 ${ts?.name || activeCommodity} 的期货期限结构、CFTC COT 基金拥挤度百分位、FRED 实际利率与 Polymarket 宏观地缘赔率，给我一套中线+短线大宗交易与 ETF/期权配置方案。`,
              "balanced",
              "medium"
            )
          }
          className="flex items-center gap-1 px-2 py-1 rounded bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/35 text-amber-200 text-[10.5px] font-medium cursor-pointer"
        >
          <Sparkles className="w-3 h-3" />
          AI 宏观大宗推演
        </button>
      </div>

      {loading ? (
        <div className="flex-1 flex items-center justify-center gap-2 text-xs text-amber-300 font-mono-num">
          <Loader2 className="w-4 h-4 animate-spin" />
          <span>拉取期货期限结构、CFTC COT 持仓报告、FRED 宏观与 Polymarket 概率...</span>
        </div>
      ) : (
        <div className="flex-1 min-h-0 overflow-y-auto p-2.5 space-y-2.5">
          {/* Row 1: Futures Term Structure + CFTC COT */}
          <div className="grid grid-cols-1 @[660px]:grid-cols-2 gap-2.5">
            {/* Term Structure Card */}
            <div className="rounded-lg bg-[#0d1320]/80 border border-slate-800/80 p-2.5 flex flex-col gap-2">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-[12px] font-semibold text-slate-100 flex items-center gap-1.5">
                    <TrendingUp className="w-3.5 h-3.5 text-amber-400" />
                    {ts?.name} 期限结构
                  </div>
                  <div className="text-[10.5px] text-slate-400 mt-0.5">{ts?.structure_state}</div>
                </div>
                <div className="text-right font-mono-num">
                  <div className="text-[13px] font-bold text-slate-100">
                    ${ts?.front_price} <span className="text-[10px] text-slate-500">{ts?.unit}</span>
                  </div>
                  <div
                    className={`text-[10.5px] font-semibold ${
                      (ts?.annualized_roll_yield_pct || 0) >= 0 ? "text-amber-300" : "text-sky-300"
                    }`}
                  >
                    年化展期收益: {(ts?.annualized_roll_yield_pct || 0) >= 0 ? "+" : ""}
                    {ts?.annualized_roll_yield_pct}%
                  </div>
                </div>
              </div>

              {ts?.etf_drag_warning && (
                <div className="flex items-start gap-1.5 px-2 py-1.5 rounded bg-amber-500/10 border border-amber-500/30 text-[10.5px] text-amber-200">
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5 text-amber-400" />
                  <span>{ts.etf_drag_warning}</span>
                </div>
              )}

              <div className="h-[145px] w-full">
                <div ref={curveRef} className="w-full h-full" />
              </div>

              <div className="text-[10px] text-slate-500 border-t border-slate-800/70 pt-1.5">
                核心驱动：{ts?.macro_drivers} · 美股代理 ETF:{" "}
                <button
                  onClick={() => setActiveSymbol(ts?.etf_proxy || "USO")}
                  className="text-sky-400 hover:underline font-mono-num cursor-pointer"
                >
                  ${ts?.etf_proxy}
                </button>
              </div>
            </div>

            {/* CFTC COT Positioning Thermometer Card */}
            <div className="rounded-lg bg-[#0d1320]/80 border border-slate-800/80 p-2.5 flex flex-col gap-2">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-[12px] font-semibold text-slate-100 flex items-center gap-1.5">
                    <Gauge className="w-3.5 h-3.5 text-indigo-400" />
                    CFTC COT 持仓拥挤度温度计
                  </div>
                  <div className="text-[10.5px] text-slate-400 mt-0.5">
                    {cot?.available ? `${cot.regime} · 报告日 ${cot.report_date}` : cot?.error || "暂无 COT 数据"}
                  </div>
                </div>
                {cot?.available && (
                  <div className="text-right font-mono-num">
                    <div className="text-[14px] font-bold text-amber-300">{cot.percentile_multiyear}%</div>
                    <div className="text-[10px] text-slate-500">多年百分位</div>
                  </div>
                )}
              </div>

              {cot?.available && (
                <>
                  {/* Percentile thermometer gauge */}
                  <div className="space-y-1">
                    <div className="h-2.5 w-full rounded-full bg-gradient-to-r from-emerald-500/70 via-slate-700 to-rose-500/80 relative overflow-visible">
                      <div
                        className="absolute top-1/2 -translate-y-1/2 w-3.5 h-3.5 rounded-full bg-white border-2 border-amber-400 shadow-[0_0_10px_#f59e0b]"
                        style={{ left: `calc(${Math.min(Math.max(cot.percentile_multiyear, 2), 98)}% - 7px)` }}
                      />
                    </div>
                    <div className="flex items-center justify-between gap-2 text-[9.5px] text-slate-500 font-mono-num">
                      <span className="shrink-0">0% 空头极值</span>
                      <span className="text-slate-300 truncate">基金净仓: {fmtCompact(cot.managed_money_net)} ({cot.managed_money_wow >= 0 ? "+" : ""}{fmtCompact(cot.managed_money_wow)} WoW)</span>
                      <span className="shrink-0">100% 多头极值</span>
                    </div>
                  </div>

                  <div className="h-[135px] w-full">
                    <div ref={cotRef} className="w-full h-full" />
                  </div>
                </>
              )}
            </div>
          </div>

          {/* Row 2: FRED Macro Anchors */}
          <div className="grid grid-cols-2 @[660px]:grid-cols-4 gap-2">
            {fred.map((f: any) => (
              <div key={f.id} className="px-2.5 py-2 rounded-lg bg-[#0d1320]/80 border border-slate-800/80 min-w-0">
                <div className="flex items-center justify-between gap-1.5 text-[10px] text-slate-400">
                  <span className="truncate font-medium">{f.name}</span>
                  <span className="font-mono-num text-[9px] text-slate-500 shrink-0">{f.id}</span>
                </div>
                <div className="flex items-baseline justify-between gap-2 mt-1 font-mono-num">
                  <span className="text-[14px] font-bold text-slate-100 shrink-0">
                    {f.ok ? `${f.value}${f.unit}` : "--"}
                  </span>
                  {f.ok && (
                    <span className={`text-[10px] shrink-0 ${signColorClass(f.change_1m, colorMode)}`}>
                      1M {f.change_1m >= 0 ? "+" : ""}
                      {f.change_1m}
                    </span>
                  )}
                </div>
                <div className="text-[9.5px] text-slate-500 mt-0.5 truncate">{f.desc}</div>
              </div>
            ))}
          </div>

          {/* Row 3: Live Polymarket Macro & Geopolitics Odds */}
          <div className="rounded-lg bg-[#0d1320]/80 border border-slate-800/80 p-2.5">
            <div className="flex items-center justify-between mb-2">
              <div className="text-[12px] font-semibold text-slate-100 flex items-center gap-1.5">
                <Globe className="w-3.5 h-3.5 text-sky-400" />
                Polymarket 实时真金白银宏观 / 地缘赔率
              </div>
              <span className="text-[10px] text-slate-500 font-mono-num">
                LIVE GAMMA API · 免 Key
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-1.5">
              {(poly?.signals || []).map((s: any, idx: number) => (
                <a
                  key={idx}
                  href={s.url}
                  target="_blank"
                  rel="noreferrer"
                  className="group p-2 rounded-md bg-[#080c14] hover:bg-slate-900 border border-slate-800/80 hover:border-sky-500/40 transition-all flex flex-col gap-1.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-[11px] text-slate-200 group-hover:text-white leading-snug line-clamp-2">
                      {s.title}
                    </span>
                    <ExternalLink className="w-3 h-3 text-slate-600 group-hover:text-sky-400 shrink-0 mt-0.5" />
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-[9.5px] px-1.5 py-0.5 rounded bg-slate-800/90 text-sky-300 shrink-0">
                      {s.category}
                    </span>
                    <div className="flex-1 h-1.5 rounded-full bg-slate-800 overflow-hidden">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-sky-500 to-indigo-400"
                        style={{ width: `${Math.min(Math.max(s.probability_pct, 2), 100)}%` }}
                      />
                    </div>
                    <span className="font-mono-num text-[11.5px] font-bold text-sky-300 shrink-0">
                      {s.probability_pct}%
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[9.5px] text-slate-500 font-mono-num">
                    <span className="truncate">焦点项: {s.top_outcome}</span>
                    <span className="flex items-center gap-1 shrink-0">
                      <Flame className="w-2.5 h-2.5 text-amber-400" />
                      24h ${fmtCompact(s.volume_24h_usd)}
                    </span>
                  </div>
                </a>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
