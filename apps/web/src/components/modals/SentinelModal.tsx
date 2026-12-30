"use client";

import React, { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  AlertTriangle,
  Bell,
  Loader2,
  Plus,
  Radar,
  Sparkles,
  Sunrise,
  Trash2,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { useTerminalStore } from "@/store/terminalStore";

export function SentinelModal() {
  const { isSentinelModalOpen, setSentinelModalOpen, setActiveSymbol, setUnreadAlertsCount } = useTerminalStore();

  const [tab, setTab] = useState<"sentinel" | "briefing">("sentinel");
  const [alerts, setAlerts] = useState<any[]>([]);
  const [watchlist, setWatchlist] = useState<any[]>([]);
  const [newSym, setNewSym] = useState("");
  const [newHorizon, setNewHorizon] = useState("short");
  const [scanning, setScanning] = useState(false);
  const [scanSummary, setScanSummary] = useState<string | null>(null);

  const [briefingMd, setBriefingMd] = useState<string>("");
  const [briefingMeta, setBriefingMeta] = useState<string>("");
  const [loadingBriefing, setLoadingBriefing] = useState(false);

  const loadAlerts = () => {
    api.getSentinelAlerts().then((res) => {
      setAlerts(res.alerts || []);
      setWatchlist(res.watchlist || []);
    });
  };

  useEffect(() => {
    if (!isSentinelModalOpen) return;
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSentinelModalOpen(false);
    };
    window.addEventListener("keydown", onEsc);
    loadAlerts();
    setUnreadAlertsCount(0);
    return () => window.removeEventListener("keydown", onEsc);
  }, [isSentinelModalOpen, setUnreadAlertsCount, setSentinelModalOpen]);

  if (!isSentinelModalOpen) return null;

  const handleRunScan = async () => {
    setScanning(true);
    setScanSummary(null);
    try {
      const res = await api.runSentinelScan();
      setScanSummary(
        `已完成 ${res.scanned_count} 个观察标的巡检 · 生成 ${res.alerts_created} 条有效告警（Tier 3 哨兵：${
          res.tier3_used ? "已启用" : "规则内核"
        } · Tier 1 升级通道：${res.tier1_available ? "就绪" : "待配置 Key"}）`
      );
      loadAlerts();
    } finally {
      setScanning(false);
    }
  };

  const handleAddWatch = async (e: React.FormEvent) => {
    e.preventDefault();
    const sym = newSym.trim().toUpperCase();
    if (!sym) return;
    const next = [...watchlist, { symbol: sym, asset_type: sym.includes("=F") ? "commodity" : "stock", horizon: newHorizon, note: "自定义哨兵盯盘" }];
    setWatchlist(next);
    setNewSym("");
    await api.updateWatchlist(next);
  };

  const handleRemoveWatch = async (sym: string) => {
    const next = watchlist.filter((w) => w.symbol !== sym);
    setWatchlist(next);
    await api.updateWatchlist(next);
  };

  const handleGenerateBriefing = async () => {
    setLoadingBriefing(true);
    try {
      const res = await api.generateMorningBriefing();
      setBriefingMd(res.briefing_md || "");
      setBriefingMeta(`生成引擎: ${res.tier} · ${res.model}`);
    } finally {
      setLoadingBriefing(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4"
      onClick={() => setSentinelModalOpen(false)}
    >
      <div
        className="w-full max-w-4xl max-h-[88vh] rounded-2xl bg-[#0b101b] border border-slate-700/80 shadow-[0_24px_90px_rgba(0,0,0,0.85)] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between bg-[#080c14]">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-amber-500/20 border border-amber-400/40 flex items-center justify-center">
              <Bell className="w-4 h-4 text-amber-300" />
            </div>
            <div>
              <h2 className="text-[14px] font-bold text-white">主动哨兵巡检 & 每日盘前作战简报</h2>
              <p className="text-[11px] text-slate-400">
                Tier 3 极低成本持续盯盘 → 捕获剧烈异动/负 Gamma/触及 Thesis 红线时自动唤醒 Tier 1 旗舰模型深度研判
              </p>
            </div>
          </div>
          <button
            onClick={() => setSentinelModalOpen(false)}
            className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-white cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Tabs */}
        <div className="px-5 pt-2 border-b border-slate-800 flex items-center justify-between bg-[#090e18]">
          <div className="flex gap-1">
            <button
              onClick={() => setTab("sentinel")}
              className={`flex items-center gap-1.5 px-3 py-2 text-[12px] font-medium border-b-2 cursor-pointer ${
                tab === "sentinel" ? "border-amber-400 text-amber-300" : "border-transparent text-slate-400"
              }`}
            >
              <Radar className="w-3.5 h-3.5" /> 哨兵巡检与告警流
            </button>
            <button
              onClick={() => setTab("briefing")}
              className={`flex items-center gap-1.5 px-3 py-2 text-[12px] font-medium border-b-2 cursor-pointer ${
                tab === "briefing" ? "border-sky-400 text-sky-300" : "border-transparent text-slate-400"
              }`}
            >
              <Sunrise className="w-3.5 h-3.5" /> 今日盘前作战简报
            </button>
          </div>

          {tab === "sentinel" ? (
            <button
              onClick={handleRunScan}
              disabled={scanning}
              className="mb-1.5 flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 text-[11.5px] font-bold cursor-pointer"
            >
              {scanning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Radar className="w-3.5 h-3.5" />}
              立即巡检观察池
            </button>
          ) : (
            <button
              onClick={handleGenerateBriefing}
              disabled={loadingBriefing}
              className="mb-1.5 flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 text-[11.5px] font-bold cursor-pointer"
            >
              {loadingBriefing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
              生成今日作战简报
            </button>
          )}
        </div>

        {/* Content */}
        <div className="flex-1 min-h-0 overflow-y-auto p-5">
          {tab === "sentinel" ? (
            <div className="space-y-4">
              {scanSummary && (
                <div className="px-3 py-2 rounded-lg bg-sky-500/15 border border-sky-500/35 text-[11.5px] text-sky-200">
                  ✓ {scanSummary}
                </div>
              )}

              {/* Watchlist Editor */}
              <div className="p-3 rounded-xl bg-[#080c14] border border-slate-800 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[12px] font-semibold text-slate-200">哨兵观察池 ({watchlist.length})</span>
                  <form onSubmit={handleAddWatch} className="flex items-center gap-1.5 text-[11px]">
                    <input
                      value={newSym}
                      onChange={(e) => setNewSym(e.target.value)}
                      placeholder="添加代码如 AMD / GLD"
                      className="bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono-num text-white w-36 uppercase"
                    />
                    <select
                      value={newHorizon}
                      onChange={(e) => setNewHorizon(e.target.value)}
                      className="bg-slate-900 border border-slate-700 rounded px-2 py-1 text-slate-200"
                    >
                      <option value="short">短线</option>
                      <option value="medium">中线</option>
                      <option value="long">长线</option>
                    </select>
                    <button type="submit" className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-100 flex items-center gap-1 cursor-pointer">
                      <Plus className="w-3 h-3" /> 添加
                    </button>
                  </form>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {watchlist.map((w) => (
                    <div
                      key={w.symbol}
                      className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-900 border border-slate-800 text-[11px]"
                    >
                      <button
                        onClick={() => {
                          setActiveSymbol(w.symbol);
                          setSentinelModalOpen(false);
                        }}
                        className="font-mono-num font-semibold text-sky-300 hover:underline cursor-pointer"
                      >
                        {w.symbol}
                      </button>
                      <span className="text-[9.5px] text-slate-500">{w.horizon}</span>
                      <button
                        onClick={() => handleRemoveWatch(w.symbol)}
                        className="text-slate-600 hover:text-rose-400 cursor-pointer"
                      >
                        <Trash2 className="w-3 h-3" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              {/* Alerts Feed */}
              <div className="space-y-2">
                <div className="text-[12px] font-semibold text-slate-200">历史哨兵告警 & 旗舰升级研判</div>
                {alerts.length === 0 ? (
                  <div className="py-10 text-center text-[12px] text-slate-500 rounded-xl bg-[#080c14] border border-slate-800">
                    尚未触发哨兵巡检，点击右上角「立即巡检观察池」立刻体验 Tier 3 → Tier 1 联动扫雷！
                  </div>
                ) : (
                  alerts.map((a) => (
                    <div
                      key={a.id}
                      className={`p-3 rounded-xl border space-y-1.5 ${
                        a.escalated
                          ? "bg-indigo-500/10 border-indigo-400/40"
                          : "bg-[#080c14] border-slate-800"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <AlertTriangle
                            className={`w-3.5 h-3.5 ${
                              a.severity === "critical" ? "text-rose-400" : "text-amber-400"
                            }`}
                          />
                          <button
                            onClick={() => {
                              setActiveSymbol(a.symbol);
                              setSentinelModalOpen(false);
                            }}
                            className="text-[12px] font-bold text-white hover:text-sky-300 cursor-pointer"
                          >
                            {a.title}
                          </button>
                          <span className="font-mono-num text-[10px] px-1.5 py-0.5 rounded bg-slate-900 text-amber-300">
                            Score {a.score}
                          </span>
                          {a.escalated === 1 && (
                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/25 border border-indigo-400/40 text-indigo-200 font-semibold">
                              ↑ 已升级 Tier 1 旗舰
                            </span>
                          )}
                        </div>
                        <span className="text-[10px] font-mono-num text-slate-500">
                          {a.created_at?.slice(5, 16).replace("T", " ")}
                        </span>
                      </div>
                      <p className="text-[11.5px] text-slate-300">{a.summary}</p>
                      {a.flagship_analysis && (
                        <div className="mt-1.5 p-2.5 rounded-lg bg-[#070b13] border border-indigo-500/30 cb-prose">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>{a.flagship_analysis}</ReactMarkdown>
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              {briefingMeta && (
                <div className="text-[11px] font-mono-num text-sky-400">{briefingMeta}</div>
              )}
              {loadingBriefing ? (
                <div className="py-16 flex flex-col items-center justify-center gap-2 text-xs text-sky-300">
                  <Loader2 className="w-5 h-5 animate-spin" />
                  <span>正在汇总全球股指、美债利率、原油/黄金期限结构、CFTC COT、Polymarket 宏观概率与你的持仓风险...</span>
                </div>
              ) : briefingMd ? (
                <div className="p-4 rounded-xl bg-[#080c14] border border-slate-800 cb-prose">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{briefingMd}</ReactMarkdown>
                </div>
              ) : (
                <div className="py-16 text-center space-y-3 rounded-xl bg-[#080c14] border border-slate-800">
                  <Sunrise className="w-8 h-8 text-amber-400 mx-auto opacity-80" />
                  <div className="text-[13px] font-semibold text-slate-200">每日美股 / 期权 / 大宗盘前作战简报</div>
                  <p className="text-[11.5px] text-slate-400 max-w-md mx-auto">
                    一键汇聚隔夜股指、VIX、10Y 实际利率、原油/黄金期限结构、COT 拥挤度、Polymarket 赔率与你当前持仓的 Greeks 风控体检。
                  </p>
                  <button
                    onClick={handleGenerateBriefing}
                    className="px-4 py-2 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-[12px] cursor-pointer"
                  >
                    立即生成今日简报
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
