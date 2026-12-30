"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  Bell,
  Check,
  Command,
  Compass,
  Cpu,
  Flame,
  Layers,
  Moon,
  Mountain,
  Palette,
  PanelRightClose,
  PanelRightOpen,
  SlidersHorizontal,
  Sun,
  Waves,
} from "lucide-react";
import { api } from "@/lib/api";
import { fmtPct, fmtSignedUsd, signColorClass } from "@/lib/format";
import { isLightTheme, THEMES } from "@/lib/theme";
import { useTerminalStore, type WorkspacePreset } from "@/store/terminalStore";

interface MacroItem {
  symbol: string;
  label: string;
  display: string;
  price: number;
  change_pct: number;
  ok: boolean;
}

const PRESETS: { id: WorkspacePreset; label: string; icon: React.ReactNode; desc: string }[] = [
  { id: "short", label: "短线微结构", icon: <Flame className="w-3.5 h-3.5" />, desc: "K线+GEX墙+期权流" },
  { id: "medium", label: "中线宏观大宗", icon: <Waves className="w-3.5 h-3.5" />, desc: "期限结构+COT+3D曲面" },
  { id: "long", label: "长线SEC深研", icon: <Mountain className="w-3.5 h-3.5" />, desc: "财报溯源+Reverse-DCF" },
];

export function TopPulseBar() {
  const {
    activeSymbol,
    setActiveSymbol,
    colorMode,
    toggleColorMode,
    theme,
    setTheme,
    activePreset,
    setActivePreset,
    portfolioTotals,
    setCommandPaletteOpen,
    setRouterModalOpen,
    setSentinelModalOpen,
    requestFocusPanel,
    copilotCollapsed,
    setCopilotCollapsed,
    unreadAlertsCount,
  } = useTerminalStore();

  const [pulse, setPulse] = useState<MacroItem[]>([]);
  const [themeOpen, setThemeOpen] = useState(false);
  const themeRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (themeRef.current && !themeRef.current.contains(e.target as Node)) {
        setThemeOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      try {
        const res = await api.getMacroPulse();
        if (mounted && res.items) setPulse(res.items);
      } catch {
        // silent retry on interval
      }
    };
    load();
    const timer = setInterval(load, 60_000);
    return () => {
      mounted = false;
      clearInterval(timer);
    };
  }, []);

  return (
    <header className="h-11 shrink-0 w-full bg-[#080c14]/95 border-b border-slate-800/80 px-3 flex items-center justify-between gap-2 select-none backdrop-blur-md z-30">
      {/* Left: Brand + Active Ticker + Presets */}
      <div className="flex items-center gap-2.5 shrink-0">
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded-md bg-gradient-to-br from-sky-400 via-indigo-500 to-rose-500 p-[1px] shadow-[0_0_16px_rgba(56,189,248,0.35)]">
            <div className="w-full h-full rounded-[5px] bg-[#080c14] flex items-center justify-center">
              <Activity className="w-3.5 h-3.5 text-sky-400" />
            </div>
          </div>
          <div className="flex flex-col leading-none">
            <span className="text-[12px] font-bold tracking-wider text-slate-100">
              CRAZYBEAR
            </span>
            <span className="text-[9px] font-mono-num tracking-widest text-sky-400/80">
              AI QUANT OS
            </span>
          </div>
        </div>

        <div className="h-4 w-[1px] bg-slate-800" />

        {/* Active symbol pill -> opens Cmd+K */}
        <button
          onClick={() => setCommandPaletteOpen(true)}
          className="group flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-900/90 hover:bg-slate-800/90 border border-slate-700/70 hover:border-sky-500/50 transition-all cursor-pointer"
          title="切换标的或输入指令 (Cmd/Ctrl + K)"
        >
          <span className="w-1.5 h-1.5 rounded-full bg-sky-400 animate-pulse" />
          <span className="font-mono-num text-[12px] font-semibold text-white">
            {activeSymbol}
          </span>
          <span className="ml-1 flex items-center gap-0.5 text-[10px] text-slate-400 bg-slate-800/90 px-1 py-0.5 rounded border border-slate-700/80">
            <Command className="w-2.5 h-2.5" />K
          </span>
        </button>

        {/* Tactical Layout Preset Switcher */}
        <div className="hidden xl:flex items-center bg-[#0d1320] p-0.5 rounded-md border border-slate-800/90">
          {PRESETS.map((p) => {
            const active = activePreset === p.id;
            return (
              <button
                key={p.id}
                onClick={() => setActivePreset(p.id)}
                title={p.desc}
                className={`flex items-center gap-1 px-2 py-1 rounded text-[11px] font-medium transition-all cursor-pointer ${
                  active
                    ? "bg-sky-500/20 text-sky-300 border border-sky-500/40 shadow-[0_0_12px_rgba(56,189,248,0.18)]"
                    : "text-slate-400 hover:text-slate-200 border border-transparent"
                }`}
              >
                {p.icon}
                <span>{p.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Center: Live Macro Pulse Tape */}
      <div className="flex-1 min-w-0 overflow-x-auto no-scrollbar mx-1">
        <div className="flex items-center gap-1.5 w-max">
          {pulse.length === 0 ? (
            <div className="flex items-center gap-2 text-[11px] text-slate-500 px-2">
              <Layers className="w-3.5 h-3.5 animate-spin text-sky-500/60" />
              <span>连接全球跨资产脉搏...</span>
            </div>
          ) : (
            pulse.map((m) => (
              <button
                key={m.symbol}
                onClick={() => setActiveSymbol(m.symbol)}
                className={`flex items-center gap-1.5 px-2 py-1 rounded border text-[11px] transition-all cursor-pointer ${
                  activeSymbol === m.symbol
                    ? "bg-sky-500/15 border-sky-500/45 text-white"
                    : "bg-slate-900/50 border-slate-800/80 hover:border-slate-700 text-slate-300"
                }`}
              >
                <span className="text-[10px] font-medium text-slate-400">{m.display}</span>
                <span className="font-mono-num font-semibold text-slate-100">
                  {m.ok ? m.price.toLocaleString("en-US", { maximumFractionDigits: 2 }) : "--"}
                </span>
                {m.ok && (
                  <span className={`font-mono-num text-[10px] font-medium ${signColorClass(m.change_pct, colorMode)}`}>
                    {fmtPct(m.change_pct)}
                  </span>
                )}
              </button>
            ))
          )}
        </div>
      </div>

      {/* Right: Portfolio HUD + Color Toggle + Sentinel + Model Router + Copilot Toggle */}
      <div className="flex items-center gap-1.5 shrink-0">
        {portfolioTotals && (
          <div
            className="hidden 2xl:flex items-center gap-2 px-2.5 py-1 rounded-md bg-slate-900/80 border border-slate-800 text-[11px] font-mono-num"
            title="持仓组合实时 SPY Beta-Weighted Delta 与每日 Theta 衰减"
          >
            <span className="text-slate-500">组合</span>
            <span className="text-slate-300">
              βΔ{" "}
              <strong className={signColorClass(portfolioTotals.beta_weighted_spy_delta, colorMode)}>
                {portfolioTotals.beta_weighted_spy_delta >= 0 ? "+" : ""}
                {portfolioTotals.beta_weighted_spy_delta.toFixed(1)}
              </strong>
            </span>
            <span className="text-slate-700">|</span>
            <span className="text-slate-300">
              Θ/d{" "}
              <strong className={signColorClass(portfolioTotals.daily_theta_usd, colorMode)}>
                {fmtSignedUsd(portfolioTotals.daily_theta_usd, 0)}
              </strong>
            </span>
          </div>
        )}

        {/* Color Mode Toggle: 红涨绿跌 vs 绿涨红跌 */}
        <button
          onClick={toggleColorMode}
          className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-slate-900/80 hover:bg-slate-800 border border-slate-800 hover:border-slate-700 text-[11px] text-slate-300 transition-colors cursor-pointer"
          title="一键切换 红涨绿跌 / 美股绿涨红跌"
        >
          <span
            className={`w-2 h-2 rounded-full ${
              colorMode === "cn" ? "bg-rose-500 shadow-[0_0_8px_#f43f5e]" : "bg-emerald-500 shadow-[0_0_8px_#10b981]"
            }`}
          />
          <span className="font-medium">{colorMode === "cn" ? "红涨绿跌" : "绿涨红跌"}</span>
        </button>

        {/* Multi-Theme Switcher (Obsidian / Carbon Gold / Daylight / FT Paper) */}
        <div ref={themeRef} className="relative">
          <button
            onClick={() => setThemeOpen((v) => !v)}
            className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-slate-900/80 hover:bg-slate-800 border border-slate-800 hover:border-slate-700 text-[11px] text-slate-300 transition-colors cursor-pointer"
            title="切换多套暗色 / 亮色主题"
          >
            {isLightTheme(theme) ? (
              <Sun className="w-3.5 h-3.5 text-amber-400" />
            ) : (
              <Moon className="w-3.5 h-3.5 text-sky-400" />
            )}
            <span className="hidden xl:inline font-medium">
              {THEMES.find((t) => t.id === theme)?.label || "主题"}
            </span>
          </button>

          {themeOpen && (
            <div className="absolute right-0 top-9 w-64 rounded-xl bg-[#0b101b] border border-slate-700/90 shadow-2xl p-2 z-50 space-y-1">
              <div className="px-2 py-1 flex items-center justify-between text-[10.5px] text-slate-400 border-b border-slate-800/80">
                <span className="flex items-center gap-1.5 font-semibold text-slate-200">
                  <Palette className="w-3 h-3 text-sky-400" /> 终端外观主题
                </span>
                <span>暗色 / 亮色</span>
              </div>
              {THEMES.map((t) => {
                const active = theme === t.id;
                return (
                  <button
                    key={t.id}
                    onClick={() => {
                      setTheme(t.id);
                      setThemeOpen(false);
                    }}
                    className={`w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-left transition-colors cursor-pointer ${
                      active
                        ? "bg-sky-500/15 border border-sky-500/40"
                        : "hover:bg-slate-800/70 border border-transparent"
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <div className="flex items-center -space-x-1 shrink-0">
                        {t.swatches.map((hex, i) => (
                          <span
                            key={i}
                            className="w-3.5 h-3.5 rounded-full border border-slate-500/40"
                            style={{ backgroundColor: hex }}
                          />
                        ))}
                      </div>
                      <div className="min-w-0">
                        <div className="text-[11.5px] font-semibold text-slate-100 flex items-center gap-1.5">
                          <span>{t.label}</span>
                          <span className="text-[9px] px-1 rounded bg-slate-800 text-slate-400 uppercase">
                            {t.mode === "light" ? "亮" : "暗"}
                          </span>
                        </div>
                        <div className="text-[10px] text-slate-400 truncate">{t.desc}</div>
                      </div>
                    </div>
                    {active && <Check className="w-3.5 h-3.5 text-sky-400 shrink-0" />}
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* AI Radar Opportunity Discovery Shortcut */}
        <button
          onClick={() => requestFocusPanel("radar")}
          className="flex items-center gap-1 px-2 py-1 rounded-md bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/40 text-sky-300 text-[11px] font-medium transition-all cursor-pointer"
          title="打开 AI 机会雷达：按需求与战法主动推荐美股/期权/大宗标的"
        >
          <Compass className="w-3.5 h-3.5" />
          <span className="hidden lg:inline">AI 选标雷达</span>
        </button>

        {/* Proactive Sentinel Button */}
        <button
          onClick={() => setSentinelModalOpen(true)}
          className="relative flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-amber-500/10 hover:bg-amber-500/20 border border-amber-500/30 text-amber-300 text-[11px] font-medium transition-all cursor-pointer"
          title="Tier-3 哨兵监控 & 盘前作战简报"
        >
          <Bell className="w-3.5 h-3.5" />
          <span className="hidden md:inline">哨兵简报</span>
          {unreadAlertsCount > 0 && (
            <span className="px-1 min-w-[16px] h-4 rounded-full bg-amber-500 text-[#06090f] text-[10px] font-bold flex items-center justify-center">
              {unreadAlertsCount}
            </span>
          )}
        </button>

        {/* 3-Tier Model Router Config Button */}
        <button
          onClick={() => setRouterModalOpen(true)}
          className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-indigo-500/15 hover:bg-indigo-500/25 border border-indigo-500/35 text-indigo-300 text-[11px] font-medium transition-all cursor-pointer"
          title="配置三级大模型路由 (旗舰/均衡/哨兵) 与自有 API Key"
        >
          <Cpu className="w-3.5 h-3.5" />
          <span className="hidden md:inline">模型路由</span>
          <SlidersHorizontal className="w-3 h-3 opacity-75" />
        </button>

        {/* Collapse/Expand AI CIO Dock */}
        <button
          onClick={() => setCopilotCollapsed(!copilotCollapsed)}
          className="p-1.5 rounded-md bg-slate-900/80 hover:bg-slate-800 border border-slate-800 text-slate-300 hover:text-sky-300 transition-colors cursor-pointer"
          title={copilotCollapsed ? "展开 AI CIO 副驾驶" : "收起 AI CIO 副驾驶"}
        >
          {copilotCollapsed ? <PanelRightOpen className="w-3.5 h-3.5" /> : <PanelRightClose className="w-3.5 h-3.5" />}
        </button>
      </div>
    </header>
  );
}
