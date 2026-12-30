"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  Cpu,
  Database,
  KeyRound,
  Loader2,
  Plug,
  Receipt,
  Save,
  Sparkles,
  X,
  XCircle,
} from "lucide-react";
import { api } from "@/lib/api";
import { useTerminalStore } from "@/store/terminalStore";

const PROVIDER_PRESETS: Record<string, { label: string; models: string[]; basePlaceholder: string }> = {
  gemini: {
    label: "Google Gemini",
    models: ["gemini/gemini-2.5-pro", "gemini/gemini-2.5-flash", "gemini/gemini-2.5-flash-lite"],
    basePlaceholder: "默认官方直连（可留空）",
  },
  anthropic: {
    label: "Anthropic Claude",
    models: ["anthropic/claude-opus-4-6", "anthropic/claude-sonnet-4-6", "anthropic/claude-haiku-4-5"],
    basePlaceholder: "默认官方直连（可留空）",
  },
  openai: {
    label: "OpenAI",
    models: ["openai/o3", "openai/gpt-4o", "openai/gpt-4o-mini"],
    basePlaceholder: "默认官方直连（可留空）",
  },
  deepseek: {
    label: "DeepSeek",
    models: ["deepseek/deepseek-reasoner", "deepseek/deepseek-chat"],
    basePlaceholder: "默认官方直连（可留空）",
  },
  openrouter: {
    label: "OpenRouter (聚合多家)",
    models: [
      "openrouter/google/gemini-2.5-pro",
      "openrouter/anthropic/claude-sonnet-4",
      "openrouter/deepseek/deepseek-r1",
      "openrouter/deepseek/deepseek-chat-v3-0324",
    ],
    basePlaceholder: "https://openrouter.ai/api/v1",
  },
  custom: {
    label: "自定义 OpenAI 兼容中转",
    models: ["openai/your-model-id"],
    basePlaceholder: "https://your-api-proxy.com/v1",
  },
  ollama: {
    label: "本地 Ollama (零费用)",
    models: ["ollama/qwen2.5:14b", "ollama/deepseek-r1:14b"],
    basePlaceholder: "http://127.0.0.1:11434",
  },
};

const TIER_META: Record<string, { title: string; badge: string; accent: string }> = {
  flagship: {
    title: "Tier 1 · 旗舰重推理档",
    badge: "红蓝军辩论 / 10-K 深研 / 哨兵升级终审",
    accent: "border-indigo-500/40 bg-indigo-500/5",
  },
  balanced: {
    title: "Tier 2 · 高速均衡档",
    badge: "日常对话 / MCP 工具调度 / 操控屏幕 UI",
    accent: "border-sky-500/40 bg-sky-500/5",
  },
  sentinel: {
    title: "Tier 3 · 极致性价比哨兵档",
    badge: "7×24 自选股巡检 / 新闻初筛 / 每日简报",
    accent: "border-amber-500/40 bg-amber-500/5",
  },
};

export function ModelRouterModal() {
  const { isRouterModalOpen, setRouterModalOpen } = useTerminalStore();

  const [tab, setTab] = useState<"router" | "data" | "usage">("router");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const [routerCfg, setRouterCfg] = useState<any>(null);
  const [dataKeys, setDataKeys] = useState<Record<string, string>>({});
  const [mcpServers, setMcpServers] = useState<any[]>([]);
  const [usage, setUsage] = useState<any>(null);
  const [testStatus, setTestStatus] = useState<Record<string, { state: "idle" | "testing" | "ok" | "err"; msg?: string }>>({});

  useEffect(() => {
    if (!isRouterModalOpen) return;
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setRouterModalOpen(false);
    };
    window.addEventListener("keydown", onEsc);
    setLoading(true);
    api
      .getRouterSettings()
      .then((res) => {
        setRouterCfg(res.router);
        setDataKeys(res.data_keys || {});
        setMcpServers(res.mcp_servers || []);
        setUsage(res.usage || null);
      })
      .finally(() => setLoading(false));
    return () => window.removeEventListener("keydown", onEsc);
  }, [isRouterModalOpen, setRouterModalOpen]);

  if (!isRouterModalOpen) return null;

  const updateTier = (tierKey: string, patch: Record<string, any>) => {
    setRouterCfg((prev: any) => ({
      ...prev,
      tiers: {
        ...prev.tiers,
        [tierKey]: {
          ...prev.tiers[tierKey],
          ...patch,
        },
      },
    }));
  };

  const handleSaveRouter = async () => {
    if (!routerCfg) return;
    setSaving(true);
    try {
      const res = await api.updateRouterSettings({
        tiers: routerCfg.tiers,
        auto_escalate: routerCfg.auto_escalate,
        escalation_score_threshold: Number(routerCfg.escalation_score_threshold || 75),
      });
      setRouterCfg(res.router);
      setToast("三级大模型路由配置已保存至本机 SQLite（密钥仅留存在本地）");
      setTimeout(() => setToast(null), 3500);
    } finally {
      setSaving(false);
    }
  };

  const handleTestTier = async (tierKey: string) => {
    const t = routerCfg?.tiers?.[tierKey];
    if (!t) return;
    setTestStatus((p) => ({ ...p, [tierKey]: { state: "testing" } }));
    const res = await api.testModelTier({
      tier: tierKey,
      provider: t.provider,
      model: t.model,
      api_key: t.api_key || "",
      base_url: t.base_url || "",
    });
    if (res.ok) {
      setTestStatus((p) => ({ ...p, [tierKey]: { state: "ok", msg: `连通成功 (${res.reply})` } }));
    } else {
      setTestStatus((p) => ({ ...p, [tierKey]: { state: "err", msg: res.error || "连接失败" } }));
    }
  };

  const handleSaveDataAndMcp = async () => {
    setSaving(true);
    try {
      await Promise.all([api.updateDataKeys(dataKeys), api.updateMcpServers(mcpServers)]);
      setToast("数据源密钥与 MCP 服务器列表已保存");
      setTimeout(() => setToast(null), 3000);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4"
      onClick={() => setRouterModalOpen(false)}
    >
      <div
        className="w-full max-w-4xl max-h-[88vh] rounded-2xl bg-[#0b101b] border border-slate-700/80 shadow-[0_24px_90px_rgba(0,0,0,0.85)] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between bg-[#080c14]">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-indigo-500/20 border border-indigo-400/40 flex items-center justify-center">
              <Cpu className="w-4 h-4 text-indigo-300" />
            </div>
            <div>
              <h2 className="text-[14px] font-bold text-white">三级模型动态路由 & 外部数据源 / MCP 中心</h2>
              <p className="text-[11px] text-slate-400">
                重推理用旗舰模型 · 日常调度用均衡模型 · 后台监控用极致性价比模型 · 全程直连你自己的 API Key
              </p>
            </div>
          </div>
          <button
            onClick={() => setRouterModalOpen(false)}
            className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-white cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Tabs */}
        <div className="px-5 pt-2.5 border-b border-slate-800 flex items-center justify-between bg-[#090e18]">
          <div className="flex items-center gap-1">
            {[
              { id: "router", label: "三级大模型路由 (BYOK)", icon: <KeyRound className="w-3.5 h-3.5" /> },
              { id: "data", label: "数据源 Key & MCP 插拔", icon: <Plug className="w-3.5 h-3.5" /> },
              { id: "usage", label: "Token 与成本账单", icon: <Receipt className="w-3.5 h-3.5" /> },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id as any)}
                className={`flex items-center gap-1.5 px-3 py-2 text-[12px] font-medium border-b-2 transition-colors cursor-pointer ${
                  tab === t.id
                    ? "border-sky-400 text-sky-300"
                    : "border-transparent text-slate-400 hover:text-slate-200"
                }`}
              >
                {t.icon}
                <span>{t.label}</span>
              </button>
            ))}
          </div>

          {toast && (
            <span className="text-[11px] text-emerald-300 bg-emerald-500/15 border border-emerald-500/30 px-2.5 py-1 rounded-md mb-1">
              ✓ {toast}
            </span>
          )}
        </div>

        {/* Body */}
        <div className="flex-1 min-h-0 overflow-y-auto p-5">
          {loading ? (
            <div className="py-16 flex items-center justify-center gap-2 text-xs text-sky-300">
              <Loader2 className="w-4 h-4 animate-spin" /> 加载本地配置...
            </div>
          ) : tab === "router" && routerCfg ? (
            <div className="space-y-4">
              {/* Auto-escalation rule banner */}
              <div className="p-3 rounded-xl bg-[#0f1625] border border-slate-800 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <Sparkles className="w-4 h-4 text-amber-400 shrink-0" />
                  <div>
                    <div className="text-[12px] font-semibold text-slate-100">
                      廉价哨兵初筛 → 重大异动自动升级旗舰 (Auto-Escalation)
                    </div>
                    <div className="text-[10.5px] text-slate-400">
                      平时全由 Tier 3 低成本巡检，仅当异常分值达到阈值时自动唤醒 Tier 1 旗舰模型输出对冲剧本
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-3 text-[11px]">
                  <label className="flex items-center gap-1.5 text-slate-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={!!routerCfg.auto_escalate}
                      onChange={(e) => setRouterCfg({ ...routerCfg, auto_escalate: e.target.checked })}
                      className="accent-sky-400"
                    />
                    启用自动升级
                  </label>
                  <label className="flex items-center gap-1.5 text-slate-400 font-mono-num">
                    阈值 ≥
                    <input
                      type="number"
                      min={50}
                      max={95}
                      value={routerCfg.escalation_score_threshold ?? 75}
                      onChange={(e) =>
                        setRouterCfg({ ...routerCfg, escalation_score_threshold: Number(e.target.value) })
                      }
                      className="w-14 bg-slate-900 border border-slate-700 rounded px-2 py-0.5 text-amber-300"
                    />
                  </label>
                </div>
              </div>

              {/* 3 Tiers Configuration Cards */}
              <div className="space-y-3">
                {(["flagship", "balanced", "sentinel"] as const).map((tierKey) => {
                  const t = routerCfg.tiers?.[tierKey] || {};
                  const meta = TIER_META[tierKey];
                  const prov = PROVIDER_PRESETS[t.provider] || PROVIDER_PRESETS.custom;
                  const ts = testStatus[tierKey] || { state: "idle" };

                  return (
                    <div key={tierKey} className={`rounded-xl border p-3.5 space-y-3 ${meta.accent}`}>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-[13px] font-bold text-white">{meta.title}</span>
                            <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-900/90 border border-slate-700 text-slate-300">
                              {meta.badge}
                            </span>
                            {t.has_key ? (
                              <span className="text-[10px] text-emerald-400 flex items-center gap-0.5">
                                <CheckCircle2 className="w-3 h-3" /> 已配置 Key ({t.api_key_masked || "ENV"})
                              </span>
                            ) : (
                              <span className="text-[10px] text-slate-500">未配置 Key</span>
                            )}
                          </div>
                        </div>

                        <button
                          onClick={() => handleTestTier(tierKey)}
                          disabled={ts.state === "testing"}
                          className="flex items-center gap-1 px-2.5 py-1 rounded-md bg-slate-900 hover:bg-slate-800 border border-slate-700 text-[11px] text-sky-300 cursor-pointer"
                        >
                          {ts.state === "testing" ? (
                            <Loader2 className="w-3 h-3 animate-spin" />
                          ) : ts.state === "ok" ? (
                            <CheckCircle2 className="w-3 h-3 text-emerald-400" />
                          ) : ts.state === "err" ? (
                            <XCircle className="w-3 h-3 text-rose-400" />
                          ) : null}
                          <span>测试连通</span>
                        </button>
                      </div>

                      {ts.msg && (
                        <div
                          className={`text-[11px] px-2.5 py-1 rounded font-mono-num ${
                            ts.state === "ok"
                              ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                              : "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                          }`}
                        >
                          {ts.msg}
                        </div>
                      )}

                      <div className="grid grid-cols-1 md:grid-cols-4 gap-2.5 text-[11px]">
                        <label className="space-y-1">
                          <span className="text-slate-400">服务商 Provider</span>
                          <select
                            value={t.provider || "gemini"}
                            onChange={(e) => {
                              const np = e.target.value;
                              const firstModel = PROVIDER_PRESETS[np]?.models[0] || "";
                              updateTier(tierKey, { provider: np, model: firstModel });
                            }}
                            className="w-full bg-[#070b13] border border-slate-700 rounded-md px-2 py-1.5 text-slate-100"
                          >
                            {Object.entries(PROVIDER_PRESETS).map(([k, v]) => (
                              <option key={k} value={k}>
                                {v.label}
                              </option>
                            ))}
                          </select>
                        </label>

                        <label className="space-y-1">
                          <span className="text-slate-400">模型 ID（支持自由输入）</span>
                          <input
                            list={`models-${tierKey}`}
                            value={t.model || ""}
                            onChange={(e) => updateTier(tierKey, { model: e.target.value })}
                            placeholder="例如 gemini/gemini-2.5-pro"
                            className="w-full bg-[#070b13] border border-slate-700 rounded-md px-2 py-1.5 font-mono-num text-slate-100"
                          />
                          <datalist id={`models-${tierKey}`}>
                            {prov.models.map((m) => (
                              <option key={m} value={m} />
                            ))}
                          </datalist>
                        </label>

                        <label className="space-y-1">
                          <span className="text-slate-400">API Key（留空保留已存密钥）</span>
                          <input
                            type="password"
                            value={t.api_key || ""}
                            onChange={(e) => updateTier(tierKey, { api_key: e.target.value })}
                            placeholder={t.api_key_masked ? `已保存: ${t.api_key_masked}` : "粘贴你的 API Key"}
                            className="w-full bg-[#070b13] border border-slate-700 rounded-md px-2 py-1.5 font-mono-num text-slate-100"
                          />
                        </label>

                        <label className="space-y-1">
                          <span className="text-slate-400">自定义 Base URL (可选)</span>
                          <input
                            value={t.base_url || ""}
                            onChange={(e) => updateTier(tierKey, { base_url: e.target.value })}
                            placeholder={prov.basePlaceholder}
                            className="w-full bg-[#070b13] border border-slate-700 rounded-md px-2 py-1.5 font-mono-num text-slate-100"
                          />
                        </label>
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="flex justify-end pt-1">
                <button
                  onClick={handleSaveRouter}
                  disabled={saving}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-[12px] cursor-pointer"
                >
                  {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
                  保存三级模型路由配置
                </button>
              </div>
            </div>
          ) : tab === "data" ? (
            <div className="space-y-5">
              {/* Optional Data Provider Keys */}
              <div className="space-y-2.5">
                <div className="text-[12.5px] font-bold text-slate-100 flex items-center gap-1.5">
                  <Database className="w-4 h-4 text-sky-400" />
                  外部数据源密钥（核心功能已内置免费源，以下为可选专业增强）
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-[11px]">
                  {[
                    ["edgar_identity", "SEC EDGAR Identity (官方要求姓名+邮箱)"],
                    ["tavily_api_key", "Tavily AI Search Key (可选，留空默认免费 DuckDuckGo + Google News)"],
                    ["exa_api_key", "Exa Neural Search Key (可选，留空默认免费 DuckDuckGo)"],
                    ["eia_api_key", "EIA API v2 Key (免费注册，解锁周度原油/天然气库存)"],
                    ["fred_api_key", "FRED API Key (可选，默认已免 Key 拉取核心宏观)"],
                    ["unusual_whales_api_key", "Unusual Whales API Key (进阶期权扫单与暗池)"],
                    ["polygon_api_key", "Massive / Polygon API Key (进阶实时分钟与期权流)"],
                    ["tradier_api_key", "Tradier API Key (进阶实时券商期权链)"],
                  ].map(([k, label]) => (
                    <label key={k} className="space-y-1">
                      <span className="text-slate-400">{label}</span>
                      <input
                        type={k === "edgar_identity" ? "text" : "password"}
                        value={dataKeys[k] || ""}
                        onChange={(e) => setDataKeys({ ...dataKeys, [k]: e.target.value })}
                        className="w-full bg-[#070b13] border border-slate-700 rounded-md px-2.5 py-1.5 font-mono-num text-slate-100"
                      />
                    </label>
                  ))}
                </div>
              </div>

              {/* MCP Servers Registry */}
              <div className="space-y-2">
                <div className="text-[12.5px] font-bold text-slate-100 flex items-center gap-1.5">
                  <Plug className="w-4 h-4 text-indigo-400" />
                  MCP 金融工具协议注册表（内置 + 开源热插拔）
                </div>
                <div className="space-y-1.5">
                  {mcpServers.map((s, idx) => (
                    <div
                      key={s.id}
                      className="p-2.5 rounded-lg bg-[#080c14] border border-slate-800 flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="text-[12px] font-semibold text-slate-100">{s.name}</span>
                          <span
                            className={`text-[9.5px] px-1.5 py-0.5 rounded font-mono-num ${
                              s.transport === "builtin"
                                ? "bg-emerald-500/15 text-emerald-300"
                                : "bg-slate-800 text-slate-400"
                            }`}
                          >
                            {s.transport}
                          </span>
                        </div>
                        <div className="text-[10.5px] text-slate-400 mt-0.5">{s.description}</div>
                        <div className="text-[10px] text-slate-500 font-mono-num mt-0.5 truncate">{s.command}</div>
                      </div>
                      <input
                        type="checkbox"
                        checked={!!s.enabled}
                        onChange={(e) =>
                          setMcpServers((prev) =>
                            prev.map((item, i) => (i === idx ? { ...item, enabled: e.target.checked } : item))
                          )
                        }
                        className="accent-sky-400 w-4 h-4 shrink-0 cursor-pointer"
                      />
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex justify-end">
                <button
                  onClick={handleSaveDataAndMcp}
                  disabled={saving}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-[12px] cursor-pointer"
                >
                  <Save className="w-3.5 h-3.5" /> 保存数据源与 MCP 设置
                </button>
              </div>
            </div>
          ) : (
            /* Usage & Cost Ledger Tab */
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-4 gap-3 font-mono-num">
                <div className="p-3 rounded-xl bg-[#080c14] border border-slate-800">
                  <div className="text-[10.5px] text-slate-400 font-sans">累计估算 API 花费</div>
                  <div className="text-[20px] font-bold text-sky-300 mt-1">
                    ${(usage?.total_cost_usd || 0).toFixed(4)}
                  </div>
                </div>
                {(["flagship", "balanced", "sentinel"] as const).map((tk) => {
                  const row = usage?.by_tier?.[tk];
                  return (
                    <div key={tk} className="p-3 rounded-xl bg-[#080c14] border border-slate-800">
                      <div className="text-[10.5px] text-slate-400 uppercase">{tk} 档位</div>
                      <div className="text-[16px] font-bold text-slate-100 mt-1">
                        ${(row?.cost_usd || 0).toFixed(4)}
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5">
                        {row?.calls || 0} 次调用 · {(((row?.prompt_tokens || 0) + (row?.completion_tokens || 0)) / 1000).toFixed(1)}k tok
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="rounded-xl bg-[#080c14] border border-slate-800 overflow-hidden">
                <table className="w-full text-[11px] font-mono-num">
                  <thead className="bg-slate-900/80 text-slate-500 text-[10px]">
                    <tr>
                      <th className="text-left py-2 px-3">时间</th>
                      <th className="text-left py-2 px-3">档位</th>
                      <th className="text-left py-2 px-3">模型</th>
                      <th className="text-left py-2 px-3">任务</th>
                      <th className="text-right py-2 px-3">Tokens (In/Out)</th>
                      <th className="text-right py-2 px-3">估算花费</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(usage?.recent || []).length === 0 ? (
                      <tr>
                        <td colSpan={6} className="text-center py-8 text-slate-500 font-sans">
                          尚无 API 调用记录
                        </td>
                      </tr>
                    ) : (
                      (usage.recent || []).map((r: any) => (
                        <tr key={r.id} className="border-t border-slate-800/60">
                          <td className="py-1.5 px-3 text-slate-500">{r.created_at?.slice(5, 19).replace("T", " ")}</td>
                          <td className="py-1.5 px-3 uppercase text-indigo-300">{r.tier}</td>
                          <td className="py-1.5 px-3 text-slate-200">{r.model}</td>
                          <td className="py-1.5 px-3 text-slate-400">{r.task_type}</td>
                          <td className="py-1.5 px-3 text-right text-slate-300">
                            {r.prompt_tokens} / {r.completion_tokens}
                          </td>
                          <td className="py-1.5 px-3 text-right text-sky-300">${Number(r.cost_usd).toFixed(5)}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
