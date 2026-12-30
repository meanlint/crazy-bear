"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Bot,
  Brain,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Circle,
  Code2,
  Columns2,
  Cpu,
  Download,
  Eye,
  History,
  ListChecks,
  Loader2,
  Maximize2,
  MessageSquarePlus,
  Minimize2,
  Radar,
  Send,
  Sparkles,
  Square,
  Swords,
  Trash2,
  XCircle,
  Zap,
} from "lucide-react";
import { streamCopilot } from "@/lib/api";
import { GenUICardRenderer, type GenUICardItem } from "@/components/copilot/GenUICards";
import {
  useTerminalStore,
  type CopilotMode,
  type HorizonMode,
} from "@/store/terminalStore";

interface StatusStep {
  agent: string;
  tool: string;
  status: "running" | "done" | "error";
  detail: string;
  tool_args?: Record<string, any>;
  tool_result?: string;
}

interface PlanState {
  title: string;
  steps: { id: string; title: string; status: "pending" | "running" | "done" }[];
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  reasoning?: string;
  plan?: PlanState;
  mode?: CopilotMode;
  steps?: StatusStep[];
  cards?: GenUICardItem[];
  usage?: { tier: string; model: string; prompt_tokens: number; completion_tokens: number; cost_usd: number };
}

interface ChatSession {
  id: string;
  title: string;
  symbol: string;
  createdAt: number;
  updatedAt: number;
  messages: ChatMessage[];
  sessionCost: number;
  sessionTokens: number;
}

const STORAGE_KEY = "crazybear_copilot_sessions_v1";
const ACTIVE_SESSION_KEY = "crazybear_copilot_active_session_v1";
const MAX_SESSIONS = 30;

function createEmptySession(symbol: string): ChatSession {
  const now = Date.now();
  return {
    id: `sess-${now}-${Math.random().toString(36).slice(2, 6)}`,
    title: "新投研对话",
    symbol,
    createdAt: now,
    updatedAt: now,
    messages: [],
    sessionCost: 0,
    sessionTokens: 0,
  };
}

function formatRelTime(ts: number): string {
  const diff = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  if (diff < 60) return "刚刚";
  if (diff < 3600) return `${Math.floor(diff / 60)}m前`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h前`;
  const d = new Date(ts);
  return `${d.getMonth() + 1}/${d.getDate()}`;
}

const STARTER_PROMPTS: { label: string; prompt: string; mode: CopilotMode; horizon: HorizonMode }[] = [
  {
    label: "🔎 按需求全市场选标推荐",
    prompt: "帮我扫描美股、期权和大宗商品市场：分别推荐 1 个短线高胜率期权机会（优先卖 Put 收租或突破）、1 个中线大宗错配机会、1 个长线复利标的，并避开我已有持仓的同质化集中风险。",
    mode: "flagship",
    horizon: "auto",
  },
  {
    label: "⚔️ 旗舰红蓝军辩论",
    prompt: "对当前标的发起旗舰级红蓝军辩论（多头 vs 空头杠精 vs 风控官 + Pre-Mortem 验尸），并给出短/中/长线差异化剧本。",
    mode: "debate",
    horizon: "auto",
  },
  {
    label: "🎯 最优期权策略推演",
    prompt: "拉取当前标的 GEX 做市商分布和波动率结构，帮我设计并模拟一套高胜率且风险封顶的多腿期权策略，直接推到 Payoff 实验室。",
    mode: "flagship",
    horizon: "short",
  },
  {
    label: "🛡️ 我的持仓压力体检",
    prompt: "检查我当前的持仓账本和 Beta-Weighted Delta / Theta / Vega，指出最大风险敞口并给出具体的期权对冲腿建议。",
    mode: "balanced",
    horizon: "medium",
  },
];

export function CopilotDock() {
  const {
    activeSymbol,
    activeCommodity,
    activePreset,
    gexLevels,
    portfolioTotals,
    setActiveSymbol,
    setActivePreset,
    setSyncedOptionLegs,
    setActiveOptionsTab,
    requestFocusPanel,
    pendingPrompt,
    clearPendingPrompt,
    setRouterModalOpen,
    copilotSizeMode,
    setCopilotSizeMode,
  } = useTerminalStore();

  const [mode, setMode] = useState<CopilotMode>("flagship");
  const [horizon, setHorizon] = useState<HorizonMode>("auto");
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);

  // Persistent multi-session state
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string>("");
  const [hydrated, setHydrated] = useState(false);
  const [showSessionsMenu, setShowSessionsMenu] = useState(false);
  const [expandedToolKey, setExpandedToolKey] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  // Hydrate sessions from localStorage on mount
  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      const savedActive = localStorage.getItem(ACTIVE_SESSION_KEY);
      if (raw) {
        const parsed: ChatSession[] = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length > 0) {
          setSessions(parsed);
          const match = parsed.find((s) => s.id === savedActive);
          setActiveSessionId(match ? match.id : parsed[0].id);
          setHydrated(true);
          return;
        }
      }
    } catch {
      // ignore corrupt storage
    }
    const initial = createEmptySession(activeSymbol);
    setSessions([initial]);
    setActiveSessionId(initial.id);
    setHydrated(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Persist sessions to localStorage (skip during active token streaming to prevent main-thread JSON.stringify jank!)
  useEffect(() => {
    if (!hydrated || sessions.length === 0 || streaming) return;
    const timer = window.setTimeout(() => {
      try {
        const trimmed = sessions.slice(0, MAX_SESSIONS);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(trimmed));
        if (activeSessionId) {
          localStorage.setItem(ACTIVE_SESSION_KEY, activeSessionId);
        }
      } catch {
        // quota fallback: trim older sessions
        try {
          localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions.slice(0, 10)));
        } catch {
          // ignore
        }
      }
    }, 300);
    return () => window.clearTimeout(timer);
  }, [sessions, activeSessionId, hydrated, streaming]);

  const activeSession = useMemo(
    () => sessions.find((s) => s.id === activeSessionId) || sessions[0] || null,
    [sessions, activeSessionId]
  );

  const messages = activeSession?.messages || [];
  const sessionCost = activeSession?.sessionCost || 0;
  const sessionTokens = activeSession?.sessionTokens || 0;

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    if (streaming) {
      el.scrollTop = el.scrollHeight;
    } else {
      el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
    }
  }, [streaming, messages.length, messages[messages.length - 1]?.content, messages[messages.length - 1]?.steps?.length]);

  const updateActiveSession = useCallback(
    (sessionId: string, updater: (s: ChatSession) => ChatSession) => {
      setSessions((prev) =>
        prev.map((s) => (s.id === sessionId ? updater({ ...s, updatedAt: Date.now() }) : s))
      );
    },
    []
  );

  const handleNewSession = useCallback(() => {
    if (streaming) {
      abortRef.current?.abort();
      setStreaming(false);
    }
    const fresh = createEmptySession(activeSymbol);
    setSessions((prev) => [fresh, ...prev].slice(0, MAX_SESSIONS));
    setActiveSessionId(fresh.id);
    setShowSessionsMenu(false);
  }, [activeSymbol, streaming]);

  const handleSelectSession = useCallback(
    (id: string) => {
      if (streaming) {
        abortRef.current?.abort();
        setStreaming(false);
      }
      setActiveSessionId(id);
      setShowSessionsMenu(false);
    },
    [streaming]
  );

  const handleDeleteSession = useCallback(
    (id: string, e: React.MouseEvent) => {
      e.stopPropagation();
      setSessions((prev) => {
        const next = prev.filter((s) => s.id !== id);
        if (next.length === 0) {
          const fresh = createEmptySession(activeSymbol);
          setActiveSessionId(fresh.id);
          return [fresh];
        }
        if (id === activeSessionId) {
          setActiveSessionId(next[0].id);
        }
        return next;
      });
    },
    [activeSessionId, activeSymbol]
  );

  const handleUiAction = useCallback(
    (act: any) => {
      if (!act?.action) return;
      if (act.action === "switch_symbol" && act.symbol) {
        setActiveSymbol(act.symbol);
      } else if (act.action === "switch_preset" && act.preset) {
        setActivePreset(act.preset);
      } else if (act.action === "focus_panel" && act.panel) {
        requestFocusPanel(act.panel);
      } else if (act.action === "load_option_strategy") {
        if (act.symbol) setActiveSymbol(act.symbol);
        if (act.legs?.length) setSyncedOptionLegs(act.legs);
        setActiveOptionsTab("payoff");
        requestFocusPanel("options");
      }
    },
    [setActiveSymbol, setActivePreset, requestFocusPanel, setSyncedOptionLegs, setActiveOptionsTab]
  );

  const sendMessage = useCallback(
    async (text: string, overrideMode?: CopilotMode, overrideHorizon?: HorizonMode) => {
      const clean = text.trim();
      if (!clean || streaming || !activeSession) return;

      const targetSessionId = activeSession.id;
      const useMode = overrideMode || mode;
      const useHorizon = overrideHorizon || horizon;
      if (overrideMode) setMode(overrideMode);
      if (overrideHorizon) setHorizon(overrideHorizon);

      const userMsg: ChatMessage = { id: `u-${Date.now()}`, role: "user", content: clean, mode: useMode };
      const assistantId = `a-${Date.now() + 1}`;
      const assistantMsg: ChatMessage = {
        id: assistantId,
        role: "assistant",
        content: "",
        reasoning: "",
        mode: useMode,
        steps: [],
        cards: [],
      };

      const recentMsgs = activeSession.messages.slice(-6);
      const historyPayload = recentMsgs.map((m, i) => {
        const cap = i >= recentMsgs.length - 2 ? 1800 : 600;
        return { role: m.role, content: m.content.slice(0, cap) };
      });

      updateActiveSession(targetSessionId, (s) => ({
        ...s,
        title: s.messages.length === 0 ? clean.slice(0, 26) : s.title,
        symbol: activeSymbol,
        messages: [...s.messages, userMsg, assistantMsg],
      }));
      setInput("");
      setStreaming(true);

      const controller = new AbortController();
      abortRef.current = controller;
      let prevCostForTurn = 0;
      let prevTokForTurn = 0;

      // Batch high-frequency SSE token & reasoning chunks per animation frame to keep UI 60fps
      let pendingToken = "";
      let pendingReasoning = "";
      let rafId: number | null = null;

      const flushStreamBuffers = () => {
        rafId = null;
        if (!pendingToken && !pendingReasoning) return;
        const tChunk = pendingToken;
        const rChunk = pendingReasoning;
        pendingToken = "";
        pendingReasoning = "";
        updateActiveSession(targetSessionId, (s) => ({
          ...s,
          messages: s.messages.map((m) =>
            m.id === assistantId
              ? {
                  ...m,
                  content: tChunk ? m.content + tChunk : m.content,
                  reasoning: rChunk ? (m.reasoning || "") + rChunk : m.reasoning,
                }
              : m
          ),
        }));
      };

      const scheduleFlush = () => {
        if (rafId === null) {
          rafId = window.requestAnimationFrame(flushStreamBuffers);
        }
      };

      try {
        await streamCopilot(
          {
            message: clean,
            history: historyPayload,
            active_symbol: activeSymbol,
            mode: useMode,
            horizon: useHorizon,
            ui_context: {
              preset: activePreset,
              active_commodity: activeCommodity,
              gex_levels: gexLevels,
              portfolio_totals: portfolioTotals,
            },
          },
          {
            onStatus: (st) => {
              updateActiveSession(targetSessionId, (s) => ({
                ...s,
                messages: s.messages.map((m) => {
                  if (m.id !== assistantId) return m;
                  const steps = [...(m.steps || [])];
                  const idx = steps.findIndex((x) => x.tool === st.tool && x.agent === st.agent);
                  if (idx >= 0) steps[idx] = { ...steps[idx], ...st };
                  else steps.push(st);
                  return { ...m, steps };
                }),
              }));
            },
            onPlan: (pl) => {
              updateActiveSession(targetSessionId, (s) => ({
                ...s,
                messages: s.messages.map((m) => (m.id === assistantId ? { ...m, plan: pl } : m)),
              }));
            },
            onReasoning: (rDelta) => {
              pendingReasoning += rDelta;
              scheduleFlush();
            },
            onUiAction: handleUiAction,
            onGenUi: (card) => {
              flushStreamBuffers();
              updateActiveSession(targetSessionId, (s) => ({
                ...s,
                messages: s.messages.map((m) =>
                  m.id === assistantId ? { ...m, cards: [...(m.cards || []), card] } : m
                ),
              }));
            },
            onToken: (delta) => {
              pendingToken += delta;
              scheduleFlush();
            },
            onUsage: (u) => {
              const newCost = Number(u.cost_usd || 0);
              const newTok = Number(u.prompt_tokens || 0) + Number(u.completion_tokens || 0);
              const dCost = Math.max(0, newCost - prevCostForTurn);
              const dTok = Math.max(0, newTok - prevTokForTurn);
              prevCostForTurn = newCost;
              prevTokForTurn = newTok;
              updateActiveSession(targetSessionId, (s) => ({
                ...s,
                sessionCost: s.sessionCost + dCost,
                sessionTokens: s.sessionTokens + dTok,
                messages: s.messages.map((m) => (m.id === assistantId ? { ...m, usage: u } : m)),
              }));
            },
            onError: (err) => {
              flushStreamBuffers();
              updateActiveSession(targetSessionId, (s) => ({
                ...s,
                messages: s.messages.map((m) =>
                  m.id === assistantId ? { ...m, content: m.content + `\n⚠️ ${err}` } : m
                ),
              }));
            },
          },
          controller.signal
        );
      } catch (e: any) {
        if (e?.name !== "AbortError") {
          flushStreamBuffers();
          updateActiveSession(targetSessionId, (s) => ({
            ...s,
            messages: s.messages.map((m) =>
              m.id === assistantId
                ? { ...m, content: m.content + `\n⚠️ 请求中断：${e?.message || e}` }
                : m
            ),
          }));
        }
      } finally {
        if (rafId !== null) window.cancelAnimationFrame(rafId);
        flushStreamBuffers();
        setStreaming(false);
        abortRef.current = null;
      }
    },
    [
      streaming,
      activeSession,
      mode,
      horizon,
      activeSymbol,
      activePreset,
      activeCommodity,
      gexLevels,
      portfolioTotals,
      handleUiAction,
      updateActiveSession,
    ]
  );

  useEffect(() => {
    if (pendingPrompt && !streaming && activeSession) {
      const { prompt, mode: pm, horizon: ph } = pendingPrompt;
      clearPendingPrompt();
      sendMessage(prompt, pm, ph);
    }
  }, [pendingPrompt, streaming, activeSession, clearPendingPrompt, sendMessage]);

  useEffect(() => {
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape" && copilotSizeMode === "maximized") {
        setCopilotSizeMode("normal");
      }
    };
    window.addEventListener("keydown", onEsc);
    return () => window.removeEventListener("keydown", onEsc);
  }, [copilotSizeMode, setCopilotSizeMode]);

  const stopStreaming = () => {
    abortRef.current?.abort();
    setStreaming(false);
  };

  const handleExportMarkdown = (m: ChatMessage) => {
    const sections: string[] = [
      `# CrazyBear 投研备忘录 (${activeSymbol})`,
      `> 生成时间：${new Date().toLocaleString("zh-CN")}`,
      "",
    ];
    for (const c of m.cards || []) {
      if (c.type === "war_room_debate" && c.data) {
        const wd = c.data;
        sections.push(`## TradingAgents 5 阶段终审裁决：${wd.verdict || ""}`);
        sections.push(`- 周期：${wd.horizon || ""} | 置信度：${wd.confidence ?? ""}% | R:R：${wd.risk_reward || ""}`);
        if (wd.bull_case?.length) sections.push("\n### 多头核心论据\n" + wd.bull_case.map((x: string) => `- ${x}`).join("\n"));
        if (wd.bear_case?.length) sections.push("\n### 空头致命风险\n" + wd.bear_case.map((x: string) => `- ${x}`).join("\n"));
        if (wd.risk_verdict) sections.push(`\n### 独立风控约束\n${wd.risk_verdict}`);
        if (wd.pre_mortem?.length) sections.push("\n### Pre-Mortem 事前验尸\n" + wd.pre_mortem.map((x: string, i: number) => `${i + 1}. ${x}`).join("\n"));
        sections.push("");
      }
    }
    if (m.content) {
      sections.push("## 完整研究与交易剧本\n");
      sections.push(m.content);
    }
    const blob = new Blob([sections.join("\n")], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `CrazyBear_${activeSymbol}_${new Date().toISOString().slice(0, 10)}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const userTurns = messages.filter((m) => m.role === "user").length;

  return (
    <aside className="h-full w-full flex flex-col bg-[#080c14] border-l border-slate-800/90 overflow-hidden relative">
      {/* Copilot Header + Session Switcher + New Chat */}
      <div className="px-3 py-2 border-b border-slate-800/80 bg-[#0b101b] flex items-center justify-between gap-1.5">
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-6 h-6 rounded-md bg-gradient-to-br from-sky-500/30 to-indigo-500/30 border border-sky-400/40 flex items-center justify-center shrink-0">
            <Bot className="w-3.5 h-3.5 text-sky-300" />
          </div>
          <div className="min-w-0">
            <div className="text-[12px] font-bold text-slate-100 leading-none truncate">
              AI CIO 投资副驾驶
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5 flex items-center gap-1.5 font-mono-num">
              <span className="flex items-center gap-0.5">
                <Eye className="w-2.5 h-2.5 text-sky-400" /> {activeSymbol}
              </span>
              <span className="text-slate-700">·</span>
              <span title="每次请求自动带最近 8 条消息，可随时新建对话保持清爽上下文">
                {userTurns} 轮
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          {/* History Session Switcher */}
          <button
            onClick={() => setShowSessionsMenu((v) => !v)}
            className={`flex items-center gap-1 px-2 py-1 rounded-md border text-[10.5px] transition-colors cursor-pointer ${
              showSessionsMenu
                ? "bg-sky-500/20 border-sky-500/45 text-sky-200"
                : "bg-slate-900 hover:bg-slate-800 border-slate-800 text-slate-300"
            }`}
            title="查看/切换本地保存的历史对话"
          >
            <History className="w-3 h-3" />
            <span className="font-mono-num">{sessions.length}</span>
            <ChevronDown className="w-2.5 h-2.5 opacity-70" />
          </button>

          {/* New Session Button */}
          <button
            onClick={handleNewSession}
            className="flex items-center gap-1 px-2 py-1 rounded-md bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/35 text-sky-300 text-[10.5px] font-medium transition-colors cursor-pointer"
            title="开启新对话（旧对话自动保存在本地，防上下文臃肿）"
          >
            <MessageSquarePlus className="w-3 h-3" />
            <span>新对话</span>
          </button>

          {/* Cost Badge */}
          <button
            onClick={() => setRouterModalOpen(true)}
            className="px-1.5 py-1 rounded bg-slate-900 border border-slate-800 hover:border-indigo-500/40 text-[10px] font-mono-num text-slate-400 hover:text-indigo-300 transition-colors cursor-pointer"
            title="当前会话累计花费 / 点击配置三级模型路由"
          >
            ${sessionCost.toFixed(3)}
          </button>

          {/* Wide Split Toggle (58%) */}
          <button
            onClick={() => setCopilotSizeMode(copilotSizeMode === "wide" ? "normal" : "wide")}
            className={`p-1 rounded-md border transition-colors cursor-pointer ${
              copilotSizeMode === "wide"
                ? "bg-sky-500/20 border-sky-500/45 text-sky-300"
                : "bg-slate-900 hover:bg-slate-800 border-slate-800 text-slate-400 hover:text-slate-200"
            }`}
            title={copilotSizeMode === "wide" ? "还原标准侧栏宽度" : "宽屏阅读模式 (58%)"}
          >
            <Columns2 className="w-3.5 h-3.5" />
          </button>

          {/* Fullscreen Maximize / Restore Toggle (100%) */}
          <button
            onClick={() => setCopilotSizeMode(copilotSizeMode === "maximized" ? "normal" : "maximized")}
            className={`p-1 rounded-md border transition-colors cursor-pointer ${
              copilotSizeMode === "maximized"
                ? "bg-indigo-500/25 border-indigo-400/50 text-indigo-200"
                : "bg-slate-900 hover:bg-slate-800 border-slate-800 text-slate-400 hover:text-sky-300"
            }`}
            title={copilotSizeMode === "maximized" ? "退出全屏放大 (ESC)" : "全屏放大 AI 副驾驶 (100%)"}
          >
            {copilotSizeMode === "maximized" ? (
              <Minimize2 className="w-3.5 h-3.5" />
            ) : (
              <Maximize2 className="w-3.5 h-3.5" />
            )}
          </button>
        </div>
      </div>

      {/* Collapsible Persistent Sessions Drawer */}
      {showSessionsMenu && (
        <div className="border-b border-slate-700/80 bg-[#0a101d] max-h-[260px] overflow-y-auto p-2 space-y-1 shadow-xl z-20">
          <div className="flex items-center justify-between px-1.5 py-1 text-[10.5px] text-slate-400">
            <span>本地持久化会话（已保存 {sessions.length} 个）</span>
            <button
              onClick={handleNewSession}
              className="text-sky-400 hover:underline flex items-center gap-0.5 cursor-pointer"
            >
              <MessageSquarePlus className="w-3 h-3" /> 新建空白会话
            </button>
          </div>
          {sessions.map((s) => {
            const isActive = s.id === activeSession?.id;
            const turns = s.messages.filter((m) => m.role === "user").length;
            return (
              <div
                key={s.id}
                onClick={() => handleSelectSession(s.id)}
                className={`group flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg border cursor-pointer transition-colors ${
                  isActive
                    ? "bg-sky-500/15 border-sky-500/40 text-white"
                    : "bg-[#070b13] hover:bg-slate-800/70 border-slate-800/80 text-slate-300"
                }`}
              >
                <div className="min-w-0 flex-1">
                  <div className="text-[11.5px] font-medium truncate">{s.title}</div>
                  <div className="text-[9.5px] font-mono-num text-slate-500 flex items-center gap-2 mt-0.5">
                    <span className="text-sky-400/90">${s.symbol}</span>
                    <span>{turns} 轮</span>
                    <span>${s.sessionCost.toFixed(4)}</span>
                    <span>{formatRelTime(s.updatedAt)}</span>
                  </div>
                </div>
                <button
                  onClick={(e) => handleDeleteSession(s.id, e)}
                  className="p-1 text-slate-600 hover:text-rose-400 opacity-70 group-hover:opacity-100 cursor-pointer"
                  title="删除该会话"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            );
          })}
        </div>
      )}

      {/* Model Tier & Mode Control Strip (Decoupled Flagship Chat vs Debate vs Balanced vs Sentinel!) */}
      <div className="px-2.5 py-1.5 border-b border-slate-800/70 bg-[#090e17] flex items-center justify-between gap-1.5 flex-wrap">
        <div className="flex items-center bg-[#06090f] p-0.5 rounded border border-slate-800 gap-0.5">
          <button
            onClick={() => setMode("flagship")}
            className={`flex items-center gap-1 px-2 py-0.5 rounded text-[10.5px] font-medium transition-colors cursor-pointer ${
              mode === "flagship"
                ? "bg-indigo-500/25 text-indigo-200 border border-indigo-400/45 shadow-[0_0_10px_rgba(129,140,248,0.2)]"
                : "text-slate-500 hover:text-slate-300 border border-transparent"
            }`}
            title="Tier 1 旗舰模型自由对话：调用全套 10 个量化/选标/期权/SEC 工具"
          >
            <Brain className="w-3 h-3" /> 旗舰
          </button>
          <button
            onClick={() => setMode("debate")}
            className={`flex items-center gap-1 px-2 py-0.5 rounded text-[10.5px] font-medium transition-colors cursor-pointer ${
              mode === "debate"
                ? "bg-gradient-to-r from-indigo-500/30 to-rose-500/25 text-rose-200 border border-rose-400/35"
                : "text-slate-500 hover:text-slate-300 border border-transparent"
            }`}
            title="Tier 1 旗舰模型红蓝军辩论：针对当前焦点标的执行 多头 vs 空头 vs 风控官 + Pre-Mortem"
          >
            <Swords className="w-3 h-3" /> 辩论
          </button>
          <button
            onClick={() => setMode("balanced")}
            className={`flex items-center gap-1 px-2 py-0.5 rounded text-[10.5px] font-medium transition-colors cursor-pointer ${
              mode === "balanced"
                ? "bg-sky-500/20 text-sky-300 border border-sky-500/35"
                : "text-slate-500 hover:text-slate-300 border border-transparent"
            }`}
            title="Tier 2 高速均衡模型：全套量化工具 + 更低延迟与成本"
          >
            <Zap className="w-3 h-3" /> 均衡
          </button>
          <button
            onClick={() => setMode("sentinel")}
            className={`flex items-center gap-1 px-1.5 py-0.5 rounded text-[10.5px] font-medium transition-colors cursor-pointer ${
              mode === "sentinel"
                ? "bg-amber-500/20 text-amber-300 border border-amber-500/35"
                : "text-slate-500 hover:text-slate-300 border border-transparent"
            }`}
            title="Tier 3 极速高性价比模型：轻量快查"
          >
            <Radar className="w-3 h-3" /> 极速
          </button>
        </div>

        {/* Horizon Pills */}
        <div className="flex items-center gap-0.5 text-[10px]">
          {(
            [
              ["auto", "全"],
              ["short", "短"],
              ["medium", "中"],
              ["long", "长"],
            ] as const
          ).map(([h, lbl]) => (
            <button
              key={h}
              onClick={() => setHorizon(h)}
              className={`px-1.5 py-0.5 rounded cursor-pointer transition-colors ${
                horizon === h ? "bg-slate-800 text-sky-300 font-semibold" : "text-slate-500 hover:text-slate-300"
              }`}
              title={`周期偏好: ${lbl}`}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      {/* Messages Stream */}
      <div ref={scrollRef} className="flex-1 min-h-0 overflow-y-auto p-3 bg-precision-grid @container">
        <div className={`space-y-3 ${copilotSizeMode === "maximized" ? "max-w-5xl mx-auto" : "w-full"}`}>
        {messages.length === 0 ? (
          <div className="h-full flex flex-col justify-between py-2">
            <div className="space-y-3">
              <div className="p-3 rounded-xl bg-gradient-to-br from-[#0e1627] to-[#0a101c] border border-slate-800/90 space-y-1.5">
                <div className="flex items-center gap-1.5 text-[12px] font-semibold text-white">
                  <Sparkles className="w-3.5 h-3.5 text-sky-400" />
                  <span>大模型主导 · 实盘量化驱动</span>
                </div>
                <p className="text-[11.5px] text-slate-400 leading-relaxed">
                  当前处于 <strong className="text-indigo-300">{mode === "flagship" ? "🧠 Tier 1 旗舰自由对话" : mode === "debate" ? "⚔️ Tier 1 旗舰红蓝军辩论" : mode === "balanced" ? "⚡ Tier 2 高速均衡" : "🛰️ Tier 3 极速"}</strong> 模式。已实时同步焦点标的 <strong className="font-mono-num text-sky-300">{activeSymbol}</strong>、全市场选标雷达、GEX 量化内核、SEC EDGAR、COT 与持仓账本。
                </p>
                <div className="flex items-center gap-2 pt-1">
                  <button
                    onClick={() => setRouterModalOpen(true)}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded bg-indigo-500/15 hover:bg-indigo-500/25 border border-indigo-500/35 text-indigo-300 text-[10.5px] font-medium cursor-pointer"
                  >
                    <Cpu className="w-3 h-3" /> 模型路由与 API 配置
                  </button>
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="text-[10.5px] font-medium text-slate-500 px-0.5">一键实战指令</div>
                {STARTER_PROMPTS.map((sp, i) => (
                  <button
                    key={i}
                    onClick={() => sendMessage(sp.prompt, sp.mode, sp.horizon)}
                    className="w-full text-left p-2.5 rounded-lg bg-[#0d1320]/90 hover:bg-slate-800/80 border border-slate-800 hover:border-sky-500/40 transition-all cursor-pointer group"
                  >
                    <div className="text-[11.5px] font-semibold text-slate-200 group-hover:text-sky-300">
                      {sp.label}
                    </div>
                    <div className="text-[10.5px] text-slate-500 mt-0.5 line-clamp-2">{sp.prompt}</div>
                  </button>
                ))}
              </div>
            </div>

            <div className="text-[10px] text-slate-600 text-center pt-2">
              会话自动持久化至本机浏览器 · 点击右上角「新对话」随时清空上下文重开
            </div>
          </div>
        ) : (
          messages.map((m) => (
            <div key={m.id} className={`flex flex-col gap-2 ${m.role === "user" ? "items-end" : "items-start"}`}>
              {m.role === "user" ? (
                <div className="max-w-[92%] px-3 py-2 rounded-xl rounded-tr-sm bg-sky-500/15 border border-sky-500/30 text-[12px] text-slate-100 leading-relaxed">
                  {m.content}
                </div>
              ) : (
                <div className="w-full space-y-2">
                  {/* Dexter / War Room Explicit Research Checklist */}
                  {m.plan && m.plan.steps?.length > 0 && (
                    <div className="rounded-lg bg-gradient-to-r from-[#0c1425] to-[#0a101d] border border-sky-500/25 p-2.5 space-y-1.5">
                      <div className="text-[10.5px] font-semibold text-sky-300 flex items-center justify-between">
                        <span className="flex items-center gap-1.5">
                          <ListChecks className="w-3.5 h-3.5" />
                          {m.plan.title}
                        </span>
                        <span className="font-mono-num text-[9.5px] text-slate-400">
                          {m.plan.steps.filter((s) => s.status === "done").length}/{m.plan.steps.length} 完成
                        </span>
                      </div>
                      <div className="space-y-1">
                        {m.plan.steps.map((ps) => (
                          <div key={ps.id} className="flex items-center gap-1.5 text-[11px]">
                            {ps.status === "done" ? (
                              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                            ) : ps.status === "running" ? (
                              <Loader2 className="w-3.5 h-3.5 text-sky-400 animate-spin shrink-0" />
                            ) : (
                              <Circle className="w-3.5 h-3.5 text-slate-600 shrink-0" />
                            )}
                            <span
                              className={
                                ps.status === "done"
                                  ? "text-slate-400 line-through decoration-slate-600"
                                  : ps.status === "running"
                                    ? "text-slate-100 font-medium"
                                    : "text-slate-500"
                              }
                            >
                              {ps.title}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Live Mission Control Trace + Clickable Tool Audit Inspector */}
                  {m.steps && m.steps.length > 0 && (
                    <div className="rounded-lg bg-[#0b111e] border border-slate-800/90 p-2 space-y-1">
                      <div className="text-[9.5px] font-mono-num uppercase tracking-wider text-slate-500 flex items-center justify-between">
                        <span>Mission Control · 智能体作业链路</span>
                        {m.usage && (
                          <span className="text-indigo-300">
                            {m.usage.tier.toUpperCase()} · {m.usage.model.split("/").pop()} · ${m.usage.cost_usd.toFixed(4)}
                          </span>
                        )}
                      </div>
                      {m.steps.map((st, idx) => {
                        const auditKey = `${m.id}-${idx}`;
                        const hasAudit = Boolean(st.tool_args || st.tool_result);
                        const isOpen = expandedToolKey === auditKey;
                        return (
                          <div key={idx} className="space-y-1">
                            <div className="flex items-center justify-between gap-1.5 text-[10.5px] font-mono-num">
                              <div className="flex items-center gap-1.5 min-w-0">
                                {st.status === "running" ? (
                                  <Loader2 className="w-3 h-3 text-sky-400 animate-spin shrink-0" />
                                ) : st.status === "error" ? (
                                  <XCircle className="w-3 h-3 text-rose-400 shrink-0" />
                                ) : (
                                  <CheckCircle2 className="w-3 h-3 text-emerald-400 shrink-0" />
                                )}
                                <span className="text-sky-300/90 shrink-0">[{st.agent}]</span>
                                <span className="text-slate-400 truncate">{st.detail}</span>
                              </div>
                              {hasAudit && (
                                <button
                                  onClick={() => setExpandedToolKey(isOpen ? null : auditKey)}
                                  className="flex items-center gap-0.5 text-[9.5px] text-indigo-300 hover:text-indigo-200 shrink-0 cursor-pointer"
                                >
                                  <Code2 className="w-2.5 h-2.5" />
                                  <span>{isOpen ? "收起" : "数据"}</span>
                                  {isOpen ? <ChevronDown className="w-2.5 h-2.5" /> : <ChevronRight className="w-2.5 h-2.5" />}
                                </button>
                              )}
                            </div>

                            {hasAudit && isOpen && (
                              <div className="ml-4 p-2 rounded bg-[#06090f] border border-slate-800 text-[10px] font-mono-num space-y-1.5 max-h-[200px] overflow-auto">
                                {st.tool_args && (
                                  <div>
                                    <div className="text-sky-400 mb-0.5">入参 (Args):</div>
                                    <pre className="text-slate-300 whitespace-pre-wrap break-all">
                                      {JSON.stringify(st.tool_args, null, 2)}
                                    </pre>
                                  </div>
                                )}
                                {st.tool_result && (
                                  <div>
                                    <div className="text-emerald-400 mb-0.5">量化内核真实返回 (Output):</div>
                                    <pre className="text-slate-400 whitespace-pre-wrap break-all">
                                      {st.tool_result}
                                    </pre>
                                  </div>
                                )}
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {/* Live Collapsible Flagship Reasoning Stream */}
                  {m.reasoning && (
                    <details open={!m.content} className="rounded-lg bg-[#090f1d] border border-indigo-500/25 p-2">
                      <summary className="text-[10.5px] font-mono-num text-indigo-300 cursor-pointer select-none flex items-center justify-between">
                        <span>🧠 旗舰深度思维链 (Live Thinking · {m.reasoning.length} 字)</span>
                        <span className="text-[9.5px] text-slate-500">点击展开/收起</span>
                      </summary>
                      <div className="mt-1.5 max-h-[140px] overflow-y-auto text-[10.5px] font-mono-num text-slate-400 whitespace-pre-wrap leading-relaxed border-t border-slate-800/70 pt-1.5">
                        {m.reasoning}
                      </div>
                    </details>
                  )}

                  {/* Inline Generative UI Cards */}
                  {m.cards?.map((card, idx) => (
                    <GenUICardRenderer key={idx} card={card} />
                  ))}

                  {/* Streaming Markdown Answer + 1-Click Export Memo */}
                  {m.content && (
                    <div className="rounded-xl bg-[#0c1220] border border-slate-800/80 px-3 py-2.5 cb-prose relative">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown>
                      {!streaming && (
                        <div className="mt-2 pt-1.5 border-t border-slate-800/70 flex justify-end">
                          <button
                            onClick={() => handleExportMarkdown(m)}
                            className="flex items-center gap-1 px-2 py-0.5 rounded bg-slate-900 hover:bg-slate-800 border border-slate-800 text-[10px] text-slate-400 hover:text-sky-300 cursor-pointer"
                            title="导出本次完整研判与红蓝军裁决为 Markdown 文件"
                          >
                            <Download className="w-3 h-3" /> 导出 Markdown 研报
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))
        )}
        </div>
      </div>

      {/* Input Composer */}
      <div className="p-2.5 border-t border-slate-800/90 bg-[#0b101b]">
        <div className={`relative rounded-xl bg-[#06090f] border border-slate-700/80 focus-within:border-sky-500/60 transition-colors p-2 ${copilotSizeMode === "maximized" ? "max-w-5xl mx-auto" : ""}`}>
          <textarea
            rows={2}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                sendMessage(input);
              }
            }}
            placeholder={
              mode === "flagship"
                ? `正在与 Tier 1 旗舰模型对话（全套量化/选标工具就绪，随时提需求）...`
                : mode === "debate"
                  ? `向 Tier 1 旗舰投委会发起 ${activeSymbol} 红蓝军辩论...`
                  : `问任何美股/期权/大宗策略，或让 AI 选标推荐...`
            }
            className="w-full bg-transparent text-[12px] text-slate-100 placeholder-slate-500 outline-none resize-none leading-relaxed pr-8"
          />
          <div className="flex items-center justify-between pt-1">
            <span className="text-[10px] text-slate-500 font-mono-num">
              Enter 发送 · Shift+Enter 换行 · {(sessionTokens / 1000).toFixed(1)}k tok
            </span>
            {streaming ? (
              <button
                onClick={stopStreaming}
                className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/40 text-rose-300 text-[11px] font-medium cursor-pointer"
              >
                <Square className="w-3 h-3 fill-current" /> 停止
              </button>
            ) : (
              <button
                onClick={() => sendMessage(input)}
                disabled={!input.trim()}
                className="flex items-center gap-1 px-3 py-1 rounded-lg bg-sky-500 hover:bg-sky-400 disabled:bg-slate-800 disabled:text-slate-600 text-white text-[11px] font-bold transition-colors cursor-pointer"
              >
                <Send className="w-3 h-3" /> 发送
              </button>
            )}
          </div>
        </div>
      </div>
    </aside>
  );
}
