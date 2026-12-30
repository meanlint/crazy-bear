"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  Cpu,
  ExternalLink,
  Flame,
  Gauge,
  Globe,
  MessageSquareText,
  Scale,
  ShieldAlert,
  ShieldCheck,
  Swords,
  Table2,
  Zap,
} from "lucide-react";
import { fmtPct, fmtSignedUsd, fmtUsd, signColorClass } from "@/lib/format";
import { useTerminalStore } from "@/store/terminalStore";

export interface GenUICardItem {
  type: string;
  data: any;
}

export function GenUICardRenderer({ card }: { card: GenUICardItem }) {
  const {
    colorMode,
    setActiveSymbol,
    setSyncedOptionLegs,
    setActiveOptionsTab,
    requestFocusPanel,
    dispatchCopilotPrompt,
    setRouterModalOpen,
  } = useTerminalStore();

  const [taTab, setTaTab] = useState<"analysts" | "debate" | "trader" | "risk" | "memory">("analysts");
  const d = card.data || {};

  /* ── 0. AI Opportunity Radar / Screener Recommendation Card ── */
  if (card.type === "opportunity_radar_card") {
    return (
      <div className="rounded-xl bg-gradient-to-b from-[#0f182a] to-[#090f1c] border border-sky-500/35 p-2.5 space-y-2 shadow-[0_8px_24px_rgba(0,0,0,0.4)]">
        <div className="flex items-center justify-between gap-2">
          <div>
            <div className="text-[11.5px] font-bold text-sky-300 flex items-center gap-1.5">
              <Flame className="w-3.5 h-3.5 text-amber-400" />
              <span>AI 机会雷达推荐 · {d.lens_meta?.label || d.lens}</span>
            </div>
            <div className="text-[10px] text-slate-400">
              实时扫描 {d.universe_scanned || 0} 个高流动性标的 · 点击即可一键切盘或红蓝军深研
            </div>
          </div>
          <button
            onClick={() => requestFocusPanel("radar")}
            className="text-[10px] text-sky-400 hover:underline flex items-center gap-0.5 shrink-0 cursor-pointer"
          >
            打开完整雷达 <ArrowUpRight className="w-3 h-3" />
          </button>
        </div>

        <div className="space-y-1.5">
          {(d.candidates || []).slice(0, 5).map((c: any) => (
            <div
              key={c.symbol}
              className="p-2 rounded-lg bg-[#080c15] border border-slate-800/90 hover:border-sky-500/40 transition-colors space-y-1"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className="font-mono-num text-[12px] font-bold text-white">{c.symbol}</span>
                  <span className="text-[10.5px] text-slate-300 truncate">{c.name}</span>
                  <span className="text-[9px] px-1 py-0.5 rounded bg-slate-800 text-slate-400 shrink-0">{c.sector}</span>
                </div>
                <div className="flex items-center gap-1.5 font-mono-num text-[11px] shrink-0">
                  <span className="text-slate-100 font-semibold">${c.price}</span>
                  {c.change_1d_pct !== 0 && (
                    <span className={signColorClass(c.change_1d_pct, colorMode)}>{fmtPct(c.change_1d_pct)}</span>
                  )}
                  <span className="px-1.5 py-0.2 rounded bg-sky-500/15 text-sky-300 text-[10px] font-bold">
                    {c.score}分
                  </span>
                </div>
              </div>
              <div className="text-[10px] text-slate-400">
                {(c.reasons || [])[0] || c.regime} · <span className="text-sky-300/90">{c.strategy_idea}</span>
              </div>
              <div className="flex items-center gap-1.5 pt-0.5">
                <button
                  onClick={() => {
                    setActiveSymbol(c.symbol);
                    requestFocusPanel("chart");
                  }}
                  className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700 text-[10px] text-slate-200 cursor-pointer"
                >
                  📈 切换看盘
                </button>
                <button
                  onClick={() => {
                    setActiveSymbol(c.etf_proxy || c.symbol);
                    setActiveOptionsTab("payoff");
                    requestFocusPanel("options");
                  }}
                  className="px-2 py-0.5 rounded bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/30 text-[10px] text-emerald-300 cursor-pointer"
                >
                  🎯 期权模拟
                </button>
                <button
                  onClick={() => {
                    setActiveSymbol(c.symbol);
                    dispatchCopilotPrompt(
                      `针对刚推荐的 ${c.symbol} (${c.name}) 发起旗舰红蓝军辩论，重点验证入场时机、止损位与最优期权/正股配置。`,
                      "debate",
                      "auto"
                    );
                  }}
                  className="px-2 py-0.5 rounded bg-indigo-500/20 hover:bg-indigo-500/35 border border-indigo-400/35 text-[10px] text-indigo-200 cursor-pointer"
                >
                  ⚔️ 旗舰辩论
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  /* ── 1. War Room Bull vs Bear vs Risk Officer + Pre-Mortem Card ── */
  if (card.type === "war_room_debate") {
    const bullCls = signColorClass(1, colorMode);
    const bearCls = signColorClass(-1, colorMode);
    return (
      <div className="rounded-xl bg-gradient-to-b from-[#101727] to-[#0a0f1a] border border-indigo-500/35 p-3 space-y-2.5 shadow-[0_10px_30px_rgba(0,0,0,0.45)]">
        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-[11.5px] font-bold text-indigo-300 whitespace-nowrap">
              <Swords className="w-3.5 h-3.5 shrink-0" />
              <span>红蓝军投委会裁决 · {d.symbol}</span>
            </div>
            <div className="flex items-center gap-1 font-mono-num shrink-0">
              <span className="px-1.5 py-0.5 rounded bg-indigo-500/20 border border-indigo-400/40 text-indigo-200 text-[10px] font-semibold whitespace-nowrap">
                置信 {d.confidence ?? 70}%
              </span>
              {d.risk_reward && (
                <span className="px-1.5 py-0.5 rounded bg-slate-800 border border-slate-700 text-amber-300 text-[10px] whitespace-nowrap">
                  R:R {String(d.risk_reward).replace(/\s*\(.*?\)/, "")}
                </span>
              )}
            </div>
          </div>
          <div className="text-[10px] text-slate-400">{d.horizon}</div>
        </div>

        {/* Final Verdict Banner */}
        <div className="px-2.5 py-2 rounded-lg bg-[#070b13] border border-slate-800 text-[12px] font-semibold text-white flex items-center justify-between gap-2">
          <span>🎯 {d.verdict}</span>
        </div>

        {/* Bull vs Bear Split (automatically side-by-side when Copilot is wide/maximized!) */}
        <div className="grid grid-cols-1 @[560px]:grid-cols-2 gap-2">
          <div className="p-2 rounded-lg bg-[#080d16] border border-slate-800/90 space-y-1">
            <div className={`text-[10.5px] font-bold flex items-center gap-1 ${bullCls}`}>
              <ShieldCheck className="w-3.5 h-3.5" /> 多头首席研究员 (Bull Case)
            </div>
            {(d.bull_case || []).map((pt: string, i: number) => (
              <div key={i} className="text-[11px] text-slate-300 leading-snug flex gap-1.5">
                <span className={`${bullCls} font-bold`}>+</span>
                <span>{pt}</span>
              </div>
            ))}
          </div>

          <div className="p-2 rounded-lg bg-[#080d16] border border-slate-800/90 space-y-1">
            <div className={`text-[10.5px] font-bold flex items-center gap-1 ${bearCls}`}>
              <ShieldAlert className="w-3.5 h-3.5" /> 空头杠精 / 做空视角 (Bear Case)
            </div>
            {(d.bear_case || []).map((pt: string, i: number) => (
              <div key={i} className="text-[11px] text-slate-300 leading-snug flex gap-1.5">
                <span className={`${bearCls} font-bold`}>−</span>
                <span>{pt}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Risk Officer Verdict */}
        {d.risk_verdict && (
          <div className="p-2 rounded-lg bg-sky-500/10 border border-sky-500/25 space-y-1">
            <div className="text-[10.5px] font-bold text-sky-300 flex items-center gap-1">
              <Scale className="w-3.5 h-3.5" /> 独立风控官 (组合约束)
            </div>
            <p className="text-[11px] text-slate-200 leading-relaxed">{d.risk_verdict}</p>
          </div>
        )}

        {/* Pre-Mortem */}
        {d.pre_mortem?.length > 0 && (
          <div className="p-2 rounded-lg bg-amber-500/10 border border-amber-500/30 space-y-1">
            <div className="text-[10.5px] font-bold text-amber-300 flex items-center gap-1">
              <AlertTriangle className="w-3.5 h-3.5" /> 事前验尸 (Pre-Mortem · 最可能的 3 种大亏路径)
            </div>
            {d.pre_mortem.map((pm: string, i: number) => (
              <div key={i} className="text-[10.5px] text-amber-100/90 leading-snug flex gap-1.5">
                <span className="font-mono-num text-amber-400">{i + 1}.</span>
                <span>{pm}</span>
              </div>
            ))}
          </div>
        )}

        {/* Collapsible Full TradingAgents 5-Stage Institutional Dossier Drawer */}
        {(d.analysts || d.debate_transcript || d.trader_proposal || d.risk_debate) && (
          <details className="rounded-lg bg-[#070b13] border border-slate-800/90 p-2">
            <summary className="text-[10.5px] font-semibold text-indigo-300 cursor-pointer select-none flex items-center justify-between">
              <span className="flex items-center gap-1.5">
                <MessageSquareText className="w-3.5 h-3.5" />
                展开 TradingAgents 5 阶段全案底稿（4 分析师 / 红蓝军 / 交易员 / 三方风控 / BM25 记忆）
              </span>
              <span className="text-[9.5px] font-mono-num text-slate-500">
                {d.debate_transcript?.debater_model?.split("/").pop() || "Multi-Agent"}
              </span>
            </summary>

            <div className="mt-2 pt-2 border-t border-slate-800/80 space-y-2 text-[11px] leading-relaxed">
              {/* Stage Tabs */}
              <div className="flex flex-wrap gap-1">
                {[
                  ["analysts", "1. 四大分析师"],
                  ["debate", "2. 红蓝军交锋"],
                  ["trader", "3. 交易员提案"],
                  ["risk", "4. 三方风控辩论"],
                  ["memory", `5. BM25 记忆 (${(d.recalled_memories || []).length})`],
                ].map(([k, lbl]) => (
                  <button
                    key={k}
                    type="button"
                    onClick={() => setTaTab(k as any)}
                    className={`px-2 py-0.5 rounded text-[10px] font-medium cursor-pointer transition-colors ${
                      taTab === k
                        ? "bg-indigo-500/25 text-indigo-200 border border-indigo-400/40"
                        : "bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800"
                    }`}
                  >
                    {lbl}
                  </button>
                ))}
              </div>

              {taTab === "analysts" && d.analysts && (
                <div className="grid grid-cols-1 @[560px]:grid-cols-2 gap-2">
                  {[
                    ["技术与期权微结构分析师", d.analysts.market_options, "text-sky-300"],
                    ["基本面与 SEC 三表分析师", d.analysts.fundamentals, "text-indigo-300"],
                    ["宏观大宗与新闻催化分析师", d.analysts.news_macro, "text-amber-300"],
                    ["市场情绪与筹码拥挤分析师", d.analysts.sentiment, "text-emerald-300"],
                  ].map(([title, body, cls]) =>
                    body ? (
                      <div key={title as string} className="p-2 rounded bg-[#0a101d] border border-slate-800/80">
                        <div className={`text-[10px] font-bold mb-1 ${cls}`}>{title}</div>
                        <div className="text-slate-300 whitespace-pre-wrap">{body}</div>
                      </div>
                    ) : null
                  )}
                </div>
              )}

              {taTab === "debate" && d.debate_transcript && (
                <div className="space-y-2">
                  <div className="grid grid-cols-1 @[560px]:grid-cols-2 gap-2">
                    {d.debate_transcript.bull_opening && (
                      <div className="p-2 rounded bg-[#0a101d] border border-slate-800/80">
                        <div className={`text-[10px] font-bold mb-1 ${bullCls}`}>第一轮 · 多头首席研究员立论</div>
                        <div className="text-slate-300 whitespace-pre-wrap">{d.debate_transcript.bull_opening}</div>
                      </div>
                    )}
                    {d.debate_transcript.bear_opening && (
                      <div className="p-2 rounded bg-[#0a101d] border border-slate-800/80">
                        <div className={`text-[10px] font-bold mb-1 ${bearCls}`}>第一轮 · 做空机构杠精狙击</div>
                        <div className="text-slate-300 whitespace-pre-wrap">{d.debate_transcript.bear_opening}</div>
                      </div>
                    )}
                  </div>
                  {(d.debate_transcript.bull_rebuttal || d.debate_transcript.bear_rebuttal) && (
                    <div className="grid grid-cols-1 @[560px]:grid-cols-2 gap-2">
                      {d.debate_transcript.bull_rebuttal && (
                        <div className="p-2 rounded bg-[#0a101d] border border-slate-800/80">
                          <div className={`text-[10px] font-bold mb-1 ${bullCls}`}>第二轮 · 多头反驳</div>
                          <div className="text-slate-300 whitespace-pre-wrap">{d.debate_transcript.bull_rebuttal}</div>
                        </div>
                      )}
                      {d.debate_transcript.bear_rebuttal && (
                        <div className="p-2 rounded bg-[#0a101d] border border-slate-800/80">
                          <div className={`text-[10px] font-bold mb-1 ${bearCls}`}>第二轮 · 空头反驳</div>
                          <div className="text-slate-300 whitespace-pre-wrap">{d.debate_transcript.bear_rebuttal}</div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

              {taTab === "trader" && (
                <div className="p-2.5 rounded bg-[#0a101d] border border-sky-500/25">
                  <div className="text-[10px] font-bold text-sky-300 mb-1">Stage 3 · 交易员 Agent 实盘提案</div>
                  <div className="text-slate-200 whitespace-pre-wrap">{d.trader_proposal || "无提案记录"}</div>
                </div>
              )}

              {taTab === "risk" && d.risk_debate && (
                <div className="grid grid-cols-1 @[640px]:grid-cols-3 gap-2">
                  <div className="p-2 rounded bg-[#0a101d] border border-rose-500/25">
                    <div className="text-[10px] font-bold text-rose-300 mb-1">🔥 激进派风控 (Risky)</div>
                    <div className="text-slate-300 whitespace-pre-wrap">{d.risk_debate.risky}</div>
                  </div>
                  <div className="p-2 rounded bg-[#0a101d] border border-emerald-500/25">
                    <div className="text-[10px] font-bold text-emerald-300 mb-1">🛡️ 保守派风控 (Safe)</div>
                    <div className="text-slate-300 whitespace-pre-wrap">{d.risk_debate.safe}</div>
                  </div>
                  <div className="p-2 rounded bg-[#0a101d] border border-sky-500/25">
                    <div className="text-[10px] font-bold text-sky-300 mb-1">⚖️ 中性派风控 (Neutral)</div>
                    <div className="text-slate-300 whitespace-pre-wrap">{d.risk_debate.neutral}</div>
                  </div>
                </div>
              )}

              {taTab === "memory" && (
                <div className="space-y-1.5">
                  {(d.recalled_memories || []).length === 0 ? (
                    <div className="text-slate-500 text-[10.5px] py-2">
                      本次情景已作为新记忆存入本地 BM25 情景记忆库（Memory #{d.memory_id || "-"}），后续遇到相似市场状态将自动召回。
                    </div>
                  ) : (
                    (d.recalled_memories || []).map((m: any) => (
                      <div key={m.id} className="p-2 rounded bg-[#0a101d] border border-slate-800 space-y-0.5">
                        <div className="flex items-center justify-between text-[10px] font-mono-num text-slate-400">
                          <span className="text-sky-300 font-bold">${m.symbol} · {m.created_at?.slice(0, 10)}</span>
                          <span>相似度 {m.similarity_score} · 状态: {m.outcome}</span>
                        </div>
                        <div className="text-slate-200">历史裁决：{m.decision}</div>
                        {m.lesson && <div className="text-amber-300/90">复盘教训：{m.lesson}</div>}
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </details>
        )}

        {/* Citations + Optional API Key CTA */}
        <div className="flex flex-wrap items-center justify-between gap-1.5 pt-1 border-t border-slate-800/70">
          <div className="flex flex-wrap gap-1">
            {(d.citations || []).slice(0, 4).map((c: string, i: number) => (
              <span
                key={i}
                className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-[9.5px] font-mono-num text-slate-400"
              >
                {c}
              </span>
            ))}
          </div>
          {d.needs_api_key && (
            <button
              onClick={() => setRouterModalOpen(true)}
              className="flex items-center gap-1 px-2.5 py-1 rounded bg-indigo-500 hover:bg-indigo-400 text-white text-[10.5px] font-semibold cursor-pointer"
            >
              <Cpu className="w-3 h-3" /> 配置我的旗舰 API Key
            </button>
          )}
        </div>
      </div>
    );
  }

  /* ── 2. Options GEX Dealer Map Card ── */
  if (card.type === "options_gex_card") {
    const s = d.summary || {};
    return (
      <div className="rounded-xl bg-[#0e1524] border border-sky-500/30 p-2.5 space-y-2">
        <div className="flex items-center justify-between">
          <div className="text-[11px] font-bold text-sky-300 flex items-center gap-1.5">
            <Flame className="w-3.5 h-3.5" />
            <span>{d.symbol} 期权做市商 GEX 雷达</span>
          </div>
          <button
            onClick={() => {
              setActiveSymbol(d.symbol);
              setActiveOptionsTab("gex");
              requestFocusPanel("options");
            }}
            className="text-[10px] text-sky-400 hover:underline flex items-center gap-0.5 cursor-pointer"
          >
            打开面板 <ArrowUpRight className="w-3 h-3" />
          </button>
        </div>
        <div className="grid grid-cols-4 gap-1.5 font-mono-num text-[11px]">
          <div className="p-1.5 rounded bg-[#080c14] border border-slate-800">
            <div className="text-[9px] text-slate-500">Call Wall</div>
            <div className={`font-bold ${signColorClass(1, colorMode)}`}>${s.call_wall}</div>
          </div>
          <div className="p-1.5 rounded bg-[#080c14] border border-slate-800">
            <div className="text-[9px] text-slate-500">γ Flip</div>
            <div className="font-bold text-sky-300">${s.gamma_flip}</div>
          </div>
          <div className="p-1.5 rounded bg-[#080c14] border border-slate-800">
            <div className="text-[9px] text-slate-500">Put Wall</div>
            <div className={`font-bold ${signColorClass(-1, colorMode)}`}>${s.put_wall}</div>
          </div>
          <div className="p-1.5 rounded bg-[#080c14] border border-slate-800">
            <div className="text-[9px] text-slate-500">1σ 预期波幅</div>
            <div className="font-bold text-amber-300">±{s.expected_move_pct}%</div>
          </div>
        </div>
        <div className="flex items-center justify-between text-[10px] text-slate-400 font-mono-num">
          <span>状态: {s.gex_regime}</span>
          <span>ATM IV {s.atm_iv_pct}% · 25D Skew {s.skew_25d_pct}%</span>
        </div>
      </div>
    );
  }

  /* ── 3. Interactive Multi-Leg Strategy Payoff Card ── */
  if (card.type === "strategy_payoff_card") {
    return (
      <div className="rounded-xl bg-[#0e1524] border border-emerald-500/30 p-2.5 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <div className="text-[11px] font-bold text-emerald-300">
            🎯 {d.symbol} · {d.strategy_name}
          </div>
          <button
            onClick={() => {
              setActiveSymbol(d.symbol);
              if (d.legs?.length) setSyncedOptionLegs(d.legs);
              setActiveOptionsTab("payoff");
              requestFocusPanel("options");
            }}
            className="px-2 py-0.5 rounded bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-500/40 text-emerald-200 text-[10px] font-medium cursor-pointer"
          >
            推送至 Payoff 实验室
          </button>
        </div>
        <div className="grid grid-cols-4 gap-1.5 font-mono-num text-[11px]">
          <div className="p-1.5 rounded bg-[#080c14] border border-slate-800">
            <div className="text-[9px] text-slate-500">胜率 PoP</div>
            <div className="font-bold text-sky-300">{d.pop_pct}%</div>
          </div>
          <div className="p-1.5 rounded bg-[#080c14] border border-slate-800">
            <div className="text-[9px] text-slate-500">最大盈利</div>
            <div className={`font-bold ${signColorClass(1, colorMode)}`}>{fmtSignedUsd(d.max_profit_usd, 0)}</div>
          </div>
          <div className="p-1.5 rounded bg-[#080c14] border border-slate-800">
            <div className="text-[9px] text-slate-500">最大亏损</div>
            <div className={`font-bold ${signColorClass(-1, colorMode)}`}>{fmtSignedUsd(d.max_loss_usd, 0)}</div>
          </div>
          <div className="p-1.5 rounded bg-[#080c14] border border-slate-800">
            <div className="text-[9px] text-slate-500">Δ / Θ / ν</div>
            <div className="font-semibold text-slate-200 text-[10px]">
              {d.greeks?.delta} / {d.greeks?.theta} / {d.greeks?.vega}
            </div>
          </div>
        </div>
      </div>
    );
  }

  /* ── 4. Commodities & COT Card ── */
  if (card.type === "commodities_macro_card") {
    const ts = d.term_structure || {};
    const cot = d.cot || {};
    return (
      <div className="rounded-xl bg-[#0e1524] border border-amber-500/30 p-2.5 space-y-1.5">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-bold text-amber-300 flex items-center gap-1.5">
            <Gauge className="w-3.5 h-3.5" /> {ts.name || "大宗商品"} · 期限结构与 COT
          </span>
          <span className="font-mono-num text-[11px] font-bold text-white">${ts.front_price}</span>
        </div>
        <div className="text-[10.5px] text-slate-300">
          {ts.structure_state} · 年化展期收益{" "}
          <strong className="font-mono-num text-amber-300">{ts.annualized_roll_yield_pct}%</strong>
        </div>
        {cot.available && (
          <div className="text-[10.5px] text-slate-400">
            CFTC COT 多年百分位：<strong className="font-mono-num text-sky-300">{cot.percentile_multiyear}%</strong>（{cot.regime}）
          </div>
        )}
      </div>
    );
  }

  /* ── 5. SEC Citations Card ── */
  if (card.type === "sec_citations_card") {
    return (
      <div className="rounded-xl bg-[#0e1524] border border-slate-700/80 p-2.5 space-y-1.5">
        <div className="flex items-center justify-between text-[11px] font-bold text-slate-200">
          <span>📑 {d.symbol} SEC 官方溯源 & Reverse-DCF</span>
          {d.reverse_dcf?.implied_fcf_cagr_pct !== null && d.reverse_dcf?.implied_fcf_cagr_pct !== undefined && (
            <span className="font-mono-num text-sky-300">隐含增速 {d.reverse_dcf.implied_fcf_cagr_pct}%</span>
          )}
        </div>
        <div className="flex flex-wrap gap-1">
          {(d.filings || []).slice(0, 4).map((f: any, idx: number) => (
            <a
              key={idx}
              href={f.url || "#"}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#080c14] hover:bg-slate-800 border border-slate-800 text-[10px] font-mono-num text-sky-300"
            >
              {f.form} {f.filing_date} <ExternalLink className="w-2.5 h-2.5" />
            </a>
          ))}
        </div>
      </div>
    );
  }

  /* ── 6. Portfolio Stress Card ── */
  if (card.type === "portfolio_stress_card") {
    const t = d.totals || {};
    return (
      <div className="rounded-xl bg-[#0e1524] border border-indigo-500/30 p-2.5 space-y-2">
        <div className="flex items-center justify-between text-[11px] font-bold text-indigo-300">
          <span className="flex items-center gap-1">
            <Zap className="w-3.5 h-3.5 text-amber-400" /> 组合风险体检 ({d.position_count} 仓位)
          </span>
          <span className="font-mono-num text-slate-200">
            总市值 {fmtUsd(t.market_value_usd, 0)} · βΔ {t.beta_weighted_spy_delta}
          </span>
        </div>
        <div className="grid grid-cols-2 gap-1.5 font-mono-num text-[10.5px]">
          {(d.stress_tests || []).map((st: any) => (
            <div key={st.id} className="px-2 py-1 rounded bg-[#080c14] border border-slate-800 flex justify-between gap-2">
              <span className="text-slate-400 truncate font-sans">{st.name.split(" ")[0]}</span>
              <span className={signColorClass(st.estimated_pnl_usd, colorMode)}>
                {fmtSignedUsd(st.estimated_pnl_usd, 0)} ({fmtPct(st.estimated_pnl_pct)})
              </span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  /* ── 7. Real-Time Web Research & Catalysts Card ── */
  if (card.type === "web_research_card") {
    return (
      <div className="rounded-xl bg-[#0e1524] border border-sky-500/25 p-2.5 space-y-2">
        <div className="flex items-center justify-between gap-2 text-[11px]">
          <span className="font-bold text-sky-300 flex items-center gap-1.5">
            <Globe className="w-3.5 h-3.5" /> 实时联网财经检索 · {d.query}
          </span>
          <span className="text-[9.5px] px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 font-mono-num text-slate-400 shrink-0">
            {d.engine || "DuckDuckGo"}
          </span>
        </div>
        <div className="space-y-1.5">
          {(d.results || []).slice(0, 4).map((r: any, idx: number) => (
            <a
              key={idx}
              href={r.url || "#"}
              target="_blank"
              rel="noreferrer"
              className="block p-2 rounded-lg bg-[#080c14] hover:bg-slate-900 border border-slate-800/80 hover:border-sky-500/40 transition-colors"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="text-[11px] font-semibold text-slate-200 leading-snug">{r.title}</span>
                <ExternalLink className="w-3 h-3 text-slate-500 shrink-0 mt-0.5" />
              </div>
              {r.snippet && <p className="text-[10px] text-slate-400 mt-0.5 line-clamp-2">{r.snippet}</p>}
              <div className="flex items-center gap-2 mt-1 text-[9.5px] font-mono-num text-slate-500">
                <span className="text-sky-400/80">{r.source}</span>
                {r.published_at && <span>· {r.published_at}</span>}
              </div>
            </a>
          ))}
        </div>
      </div>
    );
  }

  /* ── 8. Institutional Horizontal Peer Comps Card ── */
  if (card.type === "peer_comps_card") {
    return (
      <div className="rounded-xl bg-[#0e1524] border border-indigo-500/30 p-2.5 space-y-2">
        <div className="text-[11.5px] font-bold text-indigo-300 flex items-center gap-1.5">
          <Table2 className="w-3.5 h-3.5" />
          <span>同赛道横向估值与质量矩阵 (Peer Comps)</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-[10.5px] font-mono-num">
            <thead className="bg-[#080c14] text-slate-500 text-[9.5px] whitespace-nowrap">
              <tr>
                <th className="text-left py-1 px-1.5">标的</th>
                <th className="text-right py-1 px-1.5">现价</th>
                <th className="text-right py-1 px-1.5">市值</th>
                <th className="text-right py-1 px-1.5">Fwd PE</th>
                <th className="text-right py-1 px-1.5">营收增速</th>
                <th className="text-right py-1 px-1.5">毛利率</th>
                <th className="text-right py-1 px-1.5">FCF%</th>
                <th className="text-right py-1 px-1.5">R40</th>
              </tr>
            </thead>
            <tbody>
              {(d.peers || []).map((p: any) => (
                <tr key={p.symbol} className="border-t border-slate-800/60 hover:bg-slate-800/40">
                  <td className="py-1 px-1.5">
                    <button
                      onClick={() => {
                        setActiveSymbol(p.symbol);
                        requestFocusPanel("chart");
                      }}
                      className="font-bold text-sky-300 hover:underline cursor-pointer"
                    >
                      {p.symbol}
                    </button>
                  </td>
                  <td className="text-right py-1 px-1.5 text-slate-100">${p.price}</td>
                  <td className="text-right py-1 px-1.5 text-slate-300">${p.market_cap_b}B</td>
                  <td className="text-right py-1 px-1.5 text-slate-200">{p.forward_pe || "--"}x</td>
                  <td className={`text-right py-1 px-1.5 ${signColorClass(p.revenue_growth_pct || 0, colorMode)}`}>
                    {p.revenue_growth_pct}%
                  </td>
                  <td className="text-right py-1 px-1.5 text-slate-200">{p.gross_margin_pct}%</td>
                  <td className="text-right py-1 px-1.5 text-sky-300">{p.fcf_yield_pct}%</td>
                  <td className="text-right py-1 px-1.5 text-amber-300 font-semibold">{p.rule_of_40}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  return null;
}
