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
import { Clock, Layers, Loader2, ShieldAlert, Swords, TrendingUp } from "lucide-react";
import { api } from "@/lib/api";
import { fmtCompact, fmtPct, getPalette, signBadgeClass, signColorClass } from "@/lib/format";
import { getChartThemeTokens } from "@/lib/theme";
import { useTerminalStore } from "@/store/terminalStore";

const TIMEFRAMES = ["5M", "15M", "1H", "1D", "1W"] as const;

function hexToRgba(hex: string, alpha: number): string {
  const clean = hex.replace("#", "");
  if (clean.length !== 6) return hex;
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function getMarketStateBadge(state?: string) {
  switch (state) {
    case "PRE":
      return {
        label: "盘前",
        dot: "bg-amber-400 animate-pulse",
        cls: "bg-amber-500/15 text-amber-300 border-amber-500/35",
      };
    case "REGULAR":
      return {
        label: "盘中",
        dot: "bg-emerald-400 animate-pulse",
        cls: "bg-emerald-500/15 text-emerald-300 border-emerald-500/35",
      };
    case "POST":
      return {
        label: "盘后",
        dot: "bg-violet-400 animate-pulse",
        cls: "bg-violet-500/15 text-violet-300 border-violet-500/35",
      };
    default:
      return {
        label: "休市",
        dot: "bg-slate-400",
        cls: "bg-slate-800/70 text-slate-400 border-slate-700/80",
      };
  }
}

export function ChartPanel() {
  const {
    activeSymbol,
    colorMode,
    theme,
    showGexOnChart,
    setShowGexOnChart,
    showExtendedHours,
    setShowExtendedHours,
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
      .getCandles(activeSymbol, timeframe, showExtendedHours)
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
  }, [activeSymbol, timeframe, showExtendedHours]);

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
    const extUpBody = hexToRgba(pal.upHex, 0.42);
    const extDownBody = hexToRgba(pal.downHex, 0.42);
    const extUpWick = hexToRgba(pal.upHex, 0.72);
    const extDownWick = hexToRgba(pal.downHex, 0.72);
    candleSeries.setData(
      data.candles.map((c: any) => {
        const isExt = c.session === "pre" || c.session === "post";
        if (!isExt) {
          return { time: c.time, open: c.open, high: c.high, low: c.low, close: c.close };
        }
        const isUp = c.close >= c.open;
        return {
          time: c.time,
          open: c.open,
          high: c.high,
          low: c.low,
          close: c.close,
          color: isUp ? extUpBody : extDownBody,
          wickColor: isUp ? extUpWick : extDownWick,
        };
      })
    );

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
        color:
          v.session === "pre" || v.session === "post"
            ? "rgba(245, 158, 11, 0.22)"
            : v.isUp
              ? pal.upSoft
              : pal.downSoft,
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

    // Overlay live Pre/Post-Market price line on daily/weekly charts when extended hours is enabled
    const ext = data.quote?.extended_hours;
    if (showExtendedHours && !data.is_intraday && ext && ext.price > 0) {
      candleSeries.createPriceLine({
        price: ext.price,
        color: "#f59e0b",
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: `${ext.label} $${Number(ext.price).toFixed(2)} (${fmtPct(ext.change_pct)})`,
      });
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
  }, [data, colorMode, theme, showEma, showVwap, showGexOnChart, showExtendedHours, gexLevels, activeSymbol]);

  const quote = data?.quote;
  const ind = data?.indicators;
  const extQuote = showExtendedHours ? quote?.extended_hours : null;
  const marketBadge = quote?.market_state ? getMarketStateBadge(quote.market_state) : null;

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
            <div className="flex items-center flex-wrap gap-2">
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

              {marketBadge && (
                <span
                  className={`inline-flex items-center gap-1 text-[10px] font-medium px-1.5 py-0.5 rounded border ${marketBadge.cls}`}
                >
                  <span className={`w-1.5 h-1.5 rounded-full ${marketBadge.dot}`} />
                  {marketBadge.label}
                </span>
              )}

              {extQuote && (
                <div
                  className="inline-flex items-baseline gap-1.5 px-2 py-0.5 rounded border border-amber-500/35 bg-amber-500/10 font-mono-num text-[11px]"
                  title="盘前/盘后最新成交价及相对常规收盘价涨跌幅"
                >
                  <span className="text-[10px] font-sans font-semibold text-amber-300">
                    {extQuote.label}
                  </span>
                  <span className="font-bold text-slate-100">
                    ${Number(extQuote.price).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </span>
                  <span className={`font-semibold ${signColorClass(extQuote.change_pct, colorMode)}`}>
                    {extQuote.change >= 0 ? "+" : ""}
                    {Number(extQuote.change).toFixed(2)} ({fmtPct(extQuote.change_pct)})
                  </span>
                </div>
              )}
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
            onClick={() => setShowExtendedHours(!showExtendedHours)}
            className={`flex items-center gap-1 px-2 py-0.5 rounded text-[10.5px] border transition-colors cursor-pointer ${
              showExtendedHours
                ? "bg-amber-500/15 border-amber-500/45 text-amber-300"
                : "bg-slate-900 border-slate-800 text-slate-500"
            }`}
            title="默认开启：显示盘前/盘后实时报价；5M/15M/1H 分时图加载盘前盘后 K 线（半透明区分），日线/周线叠加盘前盘后现价线"
          >
            <Clock className="w-3 h-3" />
            盘前盘后
          </button>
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
          {showExtendedHours && data?.has_extended_bars && (
            <span className="text-amber-300/90 flex items-center gap-1">
              <Clock className="w-3 h-3" />
              ETH 盘前盘后 ({data.extended_bar_count}根)
            </span>
          )}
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
