"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  CandlestickSeries,
  ColorType,
  createChart,
  HistogramSeries,
  LineSeries,
  LineStyle,
  type IChartApi,
  type ISeriesApi,
} from "lightweight-charts";
import { Layers, Loader2, ShieldAlert, Swords, TrendingUp } from "lucide-react";
import { api } from "@/lib/api";
import { fmtCompact, fmtPct, getPalette, signBadgeClass, signColorClass } from "@/lib/format";
import { getChartThemeTokens } from "@/lib/theme";
import { useTerminalStore } from "@/store/terminalStore";

const TIMEFRAMES = ["15M", "1H", "1D", "1W"] as const;

export function ChartPanel() {
  const {
    activeSymbol,
    colorMode,
    theme,
    showGexOnChart,
    setShowGexOnChart,
    gexLevels,
    dispatchCopilotPrompt,
  } = useTerminalStore();

  const [timeframe, setTimeframe] = useState<(typeof TIMEFRAMES)[number]>("1D");
  const [showEma, setShowEma] = useState(true);
  const [showVwap, setShowVwap] = useState(true);
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getCandles(activeSymbol, timeframe)
      .then((res) => {
        if (!active) return;
        setData(res);
      })
      .catch((e) => {
        if (!active) return;
        setError(String(e.message || e));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [activeSymbol, timeframe]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || !data || !data.candles?.length) return;

    const pal = getPalette(colorMode);
    const ct = getChartThemeTokens(theme);
    const chart = createChart(el, {
      width: el.clientWidth || 600,
      height: el.clientHeight || 360,
      layout: {
        background: { type: ColorType.Solid, color: ct.canvasBg },
        textColor: ct.textColor,
        fontFamily: "'JetBrains Mono', monospace",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: ct.gridLine },
        horzLines: { color: ct.gridLine },
      },
      crosshair: {
        vertLine: { color: "rgba(56, 189, 248, 0.45)", labelBackgroundColor: ct.crosshairLabelBg },
        horzLine: { color: "rgba(56, 189, 248, 0.45)", labelBackgroundColor: ct.crosshairLabelBg },
      },
      rightPriceScale: {
        borderColor: ct.axisLine,
        scaleMargins: { top: 0.08, bottom: 0.22 },
      },
      timeScale: {
        borderColor: ct.axisLine,
        timeVisible: data.is_intraday,
        secondsVisible: false,
      },
    });
    chartRef.current = chart;

    const candleSeries: ISeriesApi<"Candlestick"> = chart.addSeries(CandlestickSeries, {
      upColor: pal.upHex,
      downColor: pal.downHex,
      borderVisible: false,
      wickUpColor: pal.upHex,
      wickDownColor: pal.downHex,
    });
    candleSeries.setData(data.candles);

    // Volume histogram at bottom
    const volSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: "volume" },
      priceScaleId: "",
    });
    volSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.82, bottom: 0 },
    });
    volSeries.setData(
      (data.volume || []).map((v: any) => ({
        time: v.time,
        value: v.value,
        color: v.isUp ? pal.upSoft : pal.downSoft,
      }))
    );

    if (showEma && data.ema20?.length) {
      const ema20 = chart.addSeries(LineSeries, {
        color: "#38bdf8",
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      ema20.setData(data.ema20);
    }
    if (showEma && data.ema50?.length) {
      const ema50 = chart.addSeries(LineSeries, {
        color: "#a78bfa",
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      ema50.setData(data.ema50);
    }
    if (showVwap && data.vwap?.length) {
      const vwap = chart.addSeries(LineSeries, {
        color: "#f59e0b",
        lineWidth: 1,
        lineStyle: LineStyle.Dotted,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      vwap.setData(data.vwap);
    }

    // Overlay Dealer GEX Walls & Zero-Gamma Flip directly on the price canvas!
    if (showGexOnChart && gexLevels && (gexLevels.symbol === activeSymbol || activeSymbol.includes("=F") || activeSymbol.startsWith("^"))) {
      const lastPrice = data.quote?.price || data.candles[data.candles.length - 1]?.close || 0;
      const inRange = (p: number) => lastPrice > 0 && Math.abs(p - lastPrice) / lastPrice < 0.35;

      if (inRange(gexLevels.call_wall)) {
        candleSeries.createPriceLine({
          price: gexLevels.call_wall,
          color: pal.upHex,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: `CALL WALL $${gexLevels.call_wall}`,
        });
      }
      if (inRange(gexLevels.put_wall)) {
        candleSeries.createPriceLine({
          price: gexLevels.put_wall,
          color: pal.downHex,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: `PUT WALL $${gexLevels.put_wall}`,
        });
      }
      if (inRange(gexLevels.gamma_flip)) {
        candleSeries.createPriceLine({
          price: gexLevels.gamma_flip,
          color: "#38bdf8",
          lineWidth: 2,
          lineStyle: LineStyle.SparseDotted,
          axisLabelVisible: true,
          title: `γ FLIP $${gexLevels.gamma_flip}`,
        });
      }
    }

    chart.timeScale().fitContent();

    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const { width, height } = entry.contentRect;
        if (width > 10 && height > 10) {
          chart.applyOptions({ width, height });
        }
      }
    });
    ro.observe(el);

    return () => {
      ro.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, [data, colorMode, theme, showEma, showVwap, showGexOnChart, gexLevels, activeSymbol]);

  const quote = data?.quote;
  const ind = data?.indicators;

  return (
    <div className="h-full w-full flex flex-col bg-[#0b1019] overflow-hidden">
      {/* Precision Chart Toolbar */}
      <div className="px-3 py-2 border-b border-slate-800/80 flex flex-wrap items-center justify-between gap-2 bg-[#0d1320]/70">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex items-baseline gap-2">
            <span className="font-mono-num text-[15px] font-bold text-white tracking-tight">
              {activeSymbol}
            </span>
            <span className="text-[11px] text-slate-400 truncate max-w-[160px]">
              {quote?.name || ""}
            </span>
          </div>

          {quote && (
            <div className="flex items-baseline gap-2">
              <span className="font-mono-num text-[16px] font-bold text-slate-100">
                ${quote.price?.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </span>
              <span
                className={`font-mono-num text-[11px] font-semibold px-1.5 py-0.5 rounded border ${signBadgeClass(
                  quote.change_pct,
                  colorMode
                )}`}
              >
                {quote.change >= 0 ? "+" : ""}
                {quote.change?.toFixed(2)} ({fmtPct(quote.change_pct)})
              </span>
            </div>
          )}
        </div>

        <div className="flex items-center gap-1.5 flex-wrap">
          {/* Timeframes */}
          <div className="flex items-center bg-[#070a10] p-0.5 rounded border border-slate-800">
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf}
                onClick={() => setTimeframe(tf)}
                className={`px-2 py-0.5 rounded text-[10.5px] font-mono-num font-medium transition-colors cursor-pointer ${
                  timeframe === tf
                    ? "bg-sky-500/20 text-sky-300"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {tf}
              </button>
            ))}
          </div>

          {/* Indicator Toggles */}
          <button
            onClick={() => setShowEma(!showEma)}
            className={`px-2 py-0.5 rounded text-[10.5px] border transition-colors cursor-pointer ${
              showEma
                ? "bg-sky-500/15 border-sky-500/40 text-sky-300"
                : "bg-slate-900 border-slate-800 text-slate-500"
            }`}
          >
            EMA20/50
          </button>
          <button
            onClick={() => setShowVwap(!showVwap)}
            className={`px-2 py-0.5 rounded text-[10.5px] border transition-colors cursor-pointer ${
              showVwap
                ? "bg-amber-500/15 border-amber-500/40 text-amber-300"
                : "bg-slate-900 border-slate-800 text-slate-500"
            }`}
          >
            VWAP
          </button>
          <button
            onClick={() => setShowGexOnChart(!showGexOnChart)}
            className={`flex items-center gap-1 px-2 py-0.5 rounded text-[10.5px] border transition-colors cursor-pointer ${
              showGexOnChart
                ? "bg-indigo-500/20 border-indigo-400/50 text-indigo-200"
                : "bg-slate-900 border-slate-800 text-slate-500"
            }`}
            title="在 K 线主图上叠加做市商 Call Wall / Put Wall / Gamma Flip 关键位"
          >
            <Layers className="w-3 h-3" />
            GEX 墙
          </button>

          {/* 1-Click Flagship War Room Debate */}
          <button
            onClick={() =>
              dispatchCopilotPrompt(
                `对 ${activeSymbol} 发起旗舰级红蓝军深度辩论，兼顾短线 GEX 博弈、中线波段与长线基本面估值，并结合我的持仓给出可执行剧本。`,
                "debate",
                "auto"
              )
            }
            className="flex items-center gap-1 px-2.5 py-1 rounded bg-gradient-to-r from-indigo-500/25 to-rose-500/25 hover:from-indigo-500/35 hover:to-rose-500/35 border border-indigo-400/40 text-slate-100 text-[11px] font-medium transition-all cursor-pointer shadow-[0_0_12px_rgba(129,140,248,0.2)]"
          >
            <Swords className="w-3 h-3 text-indigo-300" />
            <span>旗舰辩论</span>
          </button>
        </div>
      </div>

      {/* Main Canvas Area */}
      <div className="flex-1 min-h-0 relative">
        {loading && (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-[#0b1019]/80 backdrop-blur-[2px]">
            <div className="flex items-center gap-2 text-xs text-sky-300 font-mono-num">
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>加载 {activeSymbol} {timeframe} 行情与技术结构...</span>
            </div>
          </div>
        )}
        {error && !loading && (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-xs text-slate-400 gap-2">
            <ShieldAlert className="w-5 h-5 text-amber-400" />
            <span>行情拉取异常：{error}</span>
          </div>
        )}
        <div ref={containerRef} className="w-full h-full" />
      </div>

      {/* Bottom Technical Telemetry Strip */}
      <div className="px-3 py-1.5 border-t border-slate-800/80 bg-[#080c14] flex items-center justify-between gap-3 text-[11px] font-mono-num overflow-x-auto no-scrollbar">
        <div className="flex items-center gap-3 shrink-0">
          <span className="text-slate-500 flex items-center gap-1">
            <TrendingUp className="w-3 h-3 text-sky-400" />
            {ind?.trend_bias || "分析中"}
          </span>
          <span className="text-slate-500">
            RSI14{" "}
            <strong
              className={
                (ind?.rsi14 || 50) >= 70
                  ? signColorClass(1, colorMode)
                  : (ind?.rsi14 || 50) <= 30
                    ? signColorClass(-1, colorMode)
                    : "text-slate-200"
              }
            >
              {ind?.rsi14 ?? "--"}
            </strong>
          </span>
          <span className="text-slate-500">
            ATR14 <strong className="text-slate-200">${ind?.atr14 ?? "--"}</strong>
            <span className="text-slate-500 ml-1">({ind?.atr_pct ?? "--"}%)</span>
          </span>
          <span className="text-slate-500">
            HV20 <strong className="text-amber-300">{quote?.hv20_pct ?? "--"}%</strong>
          </span>
          <span className="text-slate-500">
            Vol <strong className="text-slate-200">{fmtCompact(quote?.volume)}</strong>
          </span>
        </div>

        {gexLevels && showGexOnChart && (
          <div className="flex items-center gap-2.5 text-[10.5px] shrink-0">
            <span className="text-slate-500">GEX 映射 ({gexLevels.symbol}):</span>
            <span className={signColorClass(1, colorMode)}>CallWall ${gexLevels.call_wall}</span>
            <span className="text-sky-400">γFlip ${gexLevels.gamma_flip}</span>
            <span className={signColorClass(-1, colorMode)}>PutWall ${gexLevels.put_wall}</span>
          </div>
        )}
      </div>
    </div>
  );
}
