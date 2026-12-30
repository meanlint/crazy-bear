"""
TradingAgents Full 5-Stage Institutional Trading Firm Pipeline (Python Port of TauricResearch/TradingAgents):
  Stage 0: Multi-Asset Live Dossier + BM25 Episodic Memory Recall
  Stage 1: 4 Parallel Specialized Analysts (Market/Options GEX, Fundamentals/3-Stmt, News/Macro/COT, Sentiment/Flow)
  Stage 2: Bull vs Bear Adversarial Debate (Opening -> Cross-Rebuttal -> Research Manager Plan)
  Stage 3: Trader Agent Concrete Proposal (Entry / Sizing / Options Legs / Stop)
  Stage 4: 3-Way Risk Management Debate (Aggressive vs Conservative vs Neutral against REAL Portfolio Greeks)
  Stage 5: Tier 1 Flagship Portfolio Manager Final Judgment (True Streaming + Memory Persistence)
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any, AsyncGenerator

from ...services.commodities import COMMODITY_SPECS, get_commodities_dashboard
from ...services.deep_finance import get_financial_statements, get_insider_trades
from ...services.fundamentals import get_fundamentals_dossier
from ...services.market_data import get_candles, get_news_headlines
from ...services.options_quant import get_options_intelligence
from ...services.portfolio import get_portfolio_risk_summary
from ...services.prediction_markets import get_prediction_market_signals
from ...services.web_research import read_sec_filing_content, web_search_finance
from ..dexter_core.scratchpad import DexterScratchpad
from ..router import call_tier_llm, get_tier_config, is_tier_configured, stream_tier_llm
from .memory import recall_similar_situations, record_memory


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _extract_json(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    raw = m.group(1) if m else text.strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(raw[start : end + 1])
        except Exception:
            return None
    return None


def _detect_commodity_key(symbol: str, message: str) -> str | None:
    s = symbol.upper().replace("=F", "")
    if s in COMMODITY_SPECS:
        return s
    proxy_rev = {"USO": "CL", "GLD": "GC", "SLV": "SI", "COPX": "HG", "UNG": "NG"}
    if s in proxy_rev:
        return proxy_rev[s]
    m = message.lower()
    if any(k in m for k in ("原油", "crude", "wti", "oil", "uso")):
        return "CL"
    if any(k in m for k in ("黄金", "gold", "gld", "xau")):
        return "GC"
    if any(k in m for k in ("白银", "silver", "slv")):
        return "SI"
    if any(k in m for k in ("铜", "copper", "copx")):
        return "HG"
    if any(k in m for k in ("天然气", "natgas", "ung")):
        return "NG"
    return None


def _pick_quick_tier(primary_tier: str) -> str:
    for cand in ("balanced", "sentinel", primary_tier):
        if is_tier_configured(cand):
            return cand
    return primary_tier


def _pick_extract_tier(primary_tier: str) -> str:
    """Use ultra-cheap Tier-3 Sentinel for Stage-1 data extraction & Stage-4 concise risk angles when available."""
    for cand in ("sentinel", "balanced", primary_tier):
        if is_tier_configured(cand):
            return cand
    return primary_tier


async def _await_with_heartbeats(
    coro: Any,
    agent: str,
    tool: str,
    base_detail: str,
    interval: float = 2.0,
) -> AsyncGenerator[tuple[str, Any], None]:
    task = asyncio.create_task(coro)
    t0 = time.monotonic()
    try:
        while not task.done():
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=interval)
            except asyncio.TimeoutError:
                elapsed = int(time.monotonic() - t0)
                yield (
                    "heartbeat",
                    _sse(
                        "status",
                        {
                            "agent": agent,
                            "tool": tool,
                            "status": "running",
                            "detail": f"{base_detail} · 已耗时 {elapsed}s",
                        },
                    ),
                )
        yield ("result", task.result())
    except BaseException:
        task.cancel()
        raise


async def _gather_institutional_dossier(symbol: str, message: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    comm_key = _detect_commodity_key(symbol, message)
    is_equity = "=F" not in symbol and not symbol.startswith("^")
    web_query = (
        f"{symbol} stock earnings guidance analyst upgrade downgrade catalyst"
        if is_equity
        else f"{symbol} commodity futures supply inventory macro outlook"
    )

    tasks: dict[str, Any] = {
        "tech": asyncio.to_thread(get_candles, symbol, "1D"),
        "news": asyncio.to_thread(get_news_headlines, symbol, 6),
        "web_search": asyncio.to_thread(web_search_finance, web_query, "news", 6),
        "options": asyncio.to_thread(get_options_intelligence, symbol),
        "fundamentals": asyncio.to_thread(get_fundamentals_dossier, symbol),
        "portfolio": asyncio.to_thread(get_portfolio_risk_summary),
        "polymarket": asyncio.to_thread(get_prediction_market_signals, "", 5),
    }
    if is_equity:
        tasks["fin_stmts"] = asyncio.to_thread(get_financial_statements, symbol, "quarterly")
        tasks["insiders"] = asyncio.to_thread(get_insider_trades, symbol, 8)
        tasks["sec_excerpt"] = asyncio.to_thread(read_sec_filing_content, symbol, "10-Q", "revenue margin risk guidance", 2000)
    if comm_key:
        tasks["commodities"] = asyncio.to_thread(get_commodities_dashboard, comm_key)

    keys = list(tasks.keys())
    values = await asyncio.gather(*tasks.values(), return_exceptions=True)
    dossier = {k: (v if not isinstance(v, Exception) else {"error": str(v)}) for k, v in zip(keys, values)}

    cards: list[dict[str, Any]] = []
    opt = dossier.get("options") or {}
    if isinstance(opt, dict) and not opt.get("error") and opt.get("summary"):
        cards.append(
            {
                "type": "options_gex_card",
                "data": {
                    "symbol": opt.get("symbol"),
                    "proxy_note": opt.get("proxy_note"),
                    "spot": opt.get("spot"),
                    "hv20_pct": opt.get("hv20_pct"),
                    "summary": opt.get("summary"),
                    "term_structure": opt.get("term_structure"),
                    "top_uoa": (opt.get("uoa") or [])[:4],
                },
            }
        )
    if comm_key and isinstance(dossier.get("commodities"), dict):
        cd = dossier["commodities"]
        cards.append(
            {
                "type": "commodities_macro_card",
                "data": {
                    "term_structure": cd.get("term_structure"),
                    "cot": {k: v for k, v in (cd.get("cot") or {}).items() if k != "series"},
                    "fred_macro": cd.get("fred_macro"),
                    "eia_crude": cd.get("eia_crude"),
                },
            }
        )
    ws = dossier.get("web_search") or {}
    if isinstance(ws, dict) and ws.get("results"):
        cards.append({"type": "web_research_card", "data": ws})
    return dossier, cards


def _build_offline_war_room(symbol: str, dossier: dict[str, Any], tier_label: str) -> tuple[dict[str, Any], str]:
    tech = dossier.get("tech") or {}
    quote = tech.get("quote") or {}
    ind = tech.get("indicators") or {}
    opt = dossier.get("options") or {}
    opt_sum = opt.get("summary") or {}
    fund = dossier.get("fundamentals") or {}
    pf = dossier.get("portfolio") or {}
    pf_tot = pf.get("totals") or {}

    war_card = {
        "symbol": symbol,
        "horizon": "TradingAgents 离线量化基线 (尚未配置 LLM Key)",
        "verdict": "量化基线就绪 · 请配置 API Key 解锁 5 阶段多智能体战情室",
        "confidence": 65,
        "risk_reward": "1 : 2.0",
        "bull_case": [
            f"{symbol} 最新价 ${quote.get('price', 0)} ({quote.get('change_pct', 0):+.2f}%)，{ind.get('trend_bias', '')}，RSI14={ind.get('rsi14', 50)}。",
            f"期权做市商 Call Wall ${opt_sum.get('call_wall')} / Put Wall ${opt_sum.get('put_wall')} / γFlip ${opt_sum.get('gamma_flip')}。",
        ],
        "bear_case": [
            f"ATM IV {opt_sum.get('atm_iv_pct', '--')}% vs HV20 {opt.get('hv20_pct', '--')}%，1σ 预期波幅 ±{opt_sum.get('expected_move_pct', '--')}%。",
            f"Reverse-DCF：{fund.get('reverse_dcf', {}).get('verdict', '未适用')}。",
        ],
        "risk_verdict": f"当前组合 βΔ={pf_tot.get('beta_weighted_spy_delta', 0):+.1f}，日 Theta=${pf_tot.get('daily_theta_usd', 0):+.1f}。",
        "pre_mortem": ["跌破 Put Wall 切入负 Gamma 踩踏。", "财报/宏观事件遭遇 IV Crush 双杀。", "组合同向集中度过高。"],
        "citations": [f["citation"] for f in (fund.get("filings") or [])[:3]],
        "needs_api_key": True,
    }
    return war_card, f"### ⚡ TradingAgents 量化基线已就绪（{symbol}）\n\n配置右上角 **模型路由 API Key** 即可启动完整 5 阶段华尔街交易公司流水线（4 分析师 → 多空辩论 → 交易员 → 激进/保守/中性三方风控 → 旗舰基金经理终审）。"


async def run_tradingagents_war_room(
    message: str,
    symbol: str,
    tier: str,
    horizon: str,
    has_key: bool,
) -> AsyncGenerator[str, None]:
    """Full 5-stage TradingAgents institutional workflow with BM25 memory recall & reflection logging."""
    tier_cfg = get_tier_config(tier)
    model_name = tier_cfg.get("model", "")
    scratchpad = DexterScratchpad(query=message, symbol=symbol, mode="tradingagents_debate")

    if not has_key:
        yield _sse("status", {"agent": "数据情报阵列", "tool": "ta_gather", "status": "running", "detail": f"拉取 {symbol} 全维度数据..."})
        dossier, cards = await _gather_institutional_dossier(symbol, message)
        yield _sse("status", {"agent": "数据情报阵列", "tool": "ta_gather", "status": "done", "detail": "实盘数据就绪"})
        for c in cards:
            yield _sse("gen_ui", c)
        war_card, md = _build_offline_war_room(symbol, dossier, tier_cfg.get("label", tier))
        yield _sse("gen_ui", {"type": "war_room_debate", "data": war_card})
        yield _sse("token", {"delta": md})
        yield _sse("done", {"tier": tier, "model": "deterministic-fallback"})
        return

    plan = [
        {"id": "s1", "title": f"Stage 1 · 四大专家分析师并发研报 ({symbol})", "status": "running"},
        {"id": "s2", "title": "Stage 2 · 多头 vs 空头杠精两轮辩论 & 研究总监", "status": "pending"},
        {"id": "s3", "title": "Stage 3 · 交易员 Agent 拟定实盘提案 (召回 BM25 记忆)", "status": "pending"},
        {"id": "s4", "title": "Stage 4 · 激进 / 保守 / 中性 三方风控辩论", "status": "pending"},
        {"id": "s5", "title": f"Stage 5 · Tier 1 旗舰基金经理终审 & 记忆入库", "status": "pending"},
    ]
    plan_title = f"TradingAgents 5 阶段机构战情室 ({symbol})"
    yield _sse("plan", {"title": plan_title, "steps": plan})

    # ── Stage 0: Gather Full Institutional Data + BM25 Past Memory Recall ──
    yield _sse("status", {"agent": "情报数据阵列", "tool": "ta_gather", "status": "running", "detail": f"并发拉取 {symbol} K线/GEX/三表/Form4/SEC正文/联网新闻/COT/持仓..."})
    dossier: dict[str, Any] = {}
    cards: list[dict[str, Any]] = []
    async for kind, payload in _await_with_heartbeats(
        _gather_institutional_dossier(symbol, message),
        agent="情报数据阵列",
        tool="ta_gather",
        base_detail=f"并发拉取 {symbol} 机构级全维度情报",
    ):
        if kind == "heartbeat":
            yield payload
        else:
            dossier, cards = payload

    yield _sse("status", {"agent": "情报数据阵列", "tool": "ta_gather", "status": "done", "detail": f"全维度数据就绪（含三表、GEX、联网催化与持仓 Greeks）"})
    for c in cards:
        yield _sse("gen_ui", c)

    tech = dossier.get("tech") or {}
    opt = dossier.get("options") or {}
    fund = dossier.get("fundamentals") or {}
    stmts = dossier.get("fin_stmts") or {}
    insiders = dossier.get("insiders") or {}
    sec_ex = dossier.get("sec_excerpt") or {}
    ws = dossier.get("web_search") or {}
    comm = dossier.get("commodities") or {}
    poly = dossier.get("polymarket") or {}
    pf = dossier.get("portfolio") or {}

    # Recall similar past situations via BM25 FinancialSituationMemory
    situation_sig = (
        f"{symbol} price={tech.get('quote', {}).get('price')} chg={tech.get('quote', {}).get('change_pct')}% "
        f"rsi={tech.get('indicators', {}).get('rsi14')} gex={opt.get('summary', {}).get('gex_regime')} "
        f"iv={opt.get('summary', {}).get('atm_iv_pct')}% {message}"
    )
    recalled_memories = recall_similar_situations(situation_sig, symbol=symbol, top_k=3)
    memories_text = (
        "\n".join(
            f"- [{m['created_at'][:10]} · {m['symbol']} · 结果:{m['outcome']}] 决策: {m['decision']} | 复盘教训: {m['lesson'] or '待复盘'}"
            for m in recalled_memories
        )
        if recalled_memories
        else "（当前为该情景首次记录，暂无历史复盘记忆）"
    )

    quick_tier = _pick_quick_tier(tier)
    extract_tier = _pick_extract_tier(tier)
    quick_model = get_tier_config(quick_tier).get("model", "")
    extract_model = get_tier_config(extract_tier).get("model", "")
    tot_pt, tot_ct, tot_cost = 0, 0, 0.0

    def _acc_usage(r: dict[str, Any]) -> None:
        nonlocal tot_pt, tot_ct, tot_cost
        tot_pt += r["usage"]["prompt_tokens"]
        tot_ct += r["usage"]["completion_tokens"]
        tot_cost += r["usage"]["cost_usd"]

    # ── Stage 1: Parallel Specialized Analysts (skip empty fundamentals for futures/indices!) ──
    is_equity = "=F" not in symbol and not symbol.startswith("^")
    yield _sse("status", {"agent": "Stage 1 · 专家分析师阵列", "tool": "ta_analysts", "status": "running", "detail": f"使用 {extract_model} 并发生成多维专报..."})

    market_pkt = json.dumps({"quote": tech.get("quote"), "indicators": tech.get("indicators"), "options_gex": {"summary": opt.get("summary"), "term_structure": opt.get("term_structure"), "uoa": (opt.get("uoa") or [])[:4]}}, ensure_ascii=False, separators=(",", ":"))
    fund_pkt = json.dumps({"metrics": fund.get("metrics"), "reverse_dcf": {k: v for k, v in (fund.get("reverse_dcf") or {}).items() if k != "sensitivity"}, "quarterly_3stmt": stmts if stmts.get("ok") else None, "insiders": insiders if insiders.get("ok") else None, "sec_excerpt": sec_ex if sec_ex.get("ok") else None}, ensure_ascii=False, separators=(",", ":"))[:4500]
    news_pkt = json.dumps({"web_news": (ws.get("results") or [])[:5], "headlines": (dossier.get("news") or [])[:5], "polymarket": (poly.get("signals") or [])[:5], "commodities": {"term_structure": comm.get("term_structure"), "cot": {k: v for k, v in (comm.get("cot") or {}).items() if k != "series"}, "fred": comm.get("fred_macro")} if comm else None}, ensure_ascii=False, separators=(",", ":"))[:3800]
    sent_pkt = json.dumps({"pc_oi": opt.get("summary", {}).get("pc_oi_ratio"), "pc_vol": opt.get("summary", {}).get("pc_vol_ratio"), "skew_25d": opt.get("summary", {}).get("skew_25d_pct"), "uoa": (opt.get("uoa") or [])[:5], "short_float_pct": fund.get("metrics", {}).get("short_percent_of_float"), "insiders_summary": insiders.get("summary"), "cot_regime": (comm.get("cot") or {}).get("regime") if comm else None}, ensure_ascii=False, separators=(",", ":"))

    async def _run_analysts():
        coros = [
            call_tier_llm(extract_tier, [{"role": "system", "content": "你是技术与期权微结构分析师。紧扣价格趋势、RSI/ATR 与做市商 Call/Put Wall、γFlip、IV 结构，给出 200 字以内硬核研报。"}, {"role": "user", "content": f"标的 {symbol}：\n{market_pkt}"}], "ta_analyst_market", max_tokens=450),
            call_tier_llm(extract_tier, [{"role": "system", "content": "你是新闻、宏观与大宗分析师。紧扣最新联网催化、Polymarket 宏观赔率与大宗/利率联动，给出 200 字以内硬核研报。"}, {"role": "user", "content": f"标的 {symbol}：\n{news_pkt}"}], "ta_analyst_news", max_tokens=450),
            call_tier_llm(extract_tier, [{"role": "system", "content": "你是市场情绪与筹码拥挤分析师。紧扣 P/C 比、25D Skew、UOA 扫单方向、做空比例与高管增减持情绪，给出 160 字以内研报。"}, {"role": "user", "content": f"标的 {symbol}：\n{sent_pkt}"}], "ta_analyst_sentiment", max_tokens=360),
        ]
        if is_equity:
            coros.append(
                call_tier_llm(extract_tier, [{"role": "system", "content": "你是基本面与 SEC 财报分析师。紧扣多季度三表趋势（毛利/FCF/Capex）、Reverse-DCF 隐含增速、SEC 原文与内部人 Form 4，给出 200 字以内硬核研报。"}, {"role": "user", "content": f"标的 {symbol}：\n{fund_pkt}"}], "ta_analyst_fund", max_tokens=450)
            )
        return await asyncio.gather(*coros)

    analyst_reports = {"market_options": "", "fundamentals": "（非股票标的，跳过股权财报维度）", "news_macro": "", "sentiment": ""}
    async for kind, payload in _await_with_heartbeats(_run_analysts(), "Stage 1 · 专家分析师阵列", "ta_analysts", "专业分析师并发撰写独立研报中"):
        if kind == "heartbeat":
            yield payload
        else:
            for r in payload:
                _acc_usage(r)
            analyst_reports["market_options"] = payload[0]["content"].strip()
            analyst_reports["news_macro"] = payload[1]["content"].strip()
            analyst_reports["sentiment"] = payload[2]["content"].strip()
            if is_equity and len(payload) >= 4:
                analyst_reports["fundamentals"] = payload[3]["content"].strip()
    scratchpad.append("ta_analysts", analyst_reports)
    yield _sse("status", {"agent": "Stage 1 · 专家分析师阵列", "tool": "ta_analysts", "status": "done", "detail": f"{'4' if is_equity else '3'} 份独立分析师专报已生成并送交研究部"})

    all_reports_txt = (
        f"【1. 技术与期权】{analyst_reports['market_options']}\n\n"
        + (f"【2. 基本面三表】{analyst_reports['fundamentals']}\n\n" if is_equity else "")
        + f"【3. 宏观大宗催化】{analyst_reports['news_macro']}\n\n"
        + f"【4. 情绪与筹码】{analyst_reports['sentiment']}"
    )

    # ── Stage 2: Bull vs Bear 2-Round Debate + Research Manager ──
    plan[0]["status"] = "done"
    plan[1]["status"] = "running"
    yield _sse("plan", {"title": plan_title, "steps": plan})
    yield _sse("status", {"agent": "Stage 2 · 研究部红蓝军", "tool": "ta_research_debate", "status": "running", "detail": "多头 vs 空头杠精正在进行两轮独立对抗与交叉反驳..."})

    async def _run_r1():
        return await asyncio.gather(
            call_tier_llm(quick_tier, [{"role": "system", "content": "你是多头首席研究员 (Bull)。基于分析师专报提炼最具爆发力的看涨立论（带数字，220字内）。"}, {"role": "user", "content": f"需求：{message}\n\n{all_reports_txt}"}], "ta_bull_open", max_tokens=420),
            call_tier_llm(quick_tier, [{"role": "system", "content": "你是做空机构空头杠精 (Bear)。基于分析师专报无情撕碎看涨逻辑，指出估值/GEX/IV/基本面致命风险（带数字，220字内）。"}, {"role": "user", "content": f"需求：{message}\n\n{all_reports_txt}"}], "ta_bear_open", max_tokens=420),
        )

    bull_open, bear_open = "", ""
    async for kind, payload in _await_with_heartbeats(_run_r1(), "Stage 2 · 研究部红蓝军", "ta_research_debate", "第一轮：多头 vs 空头独立并发立论中"):
        if kind == "heartbeat":
            yield payload
        else:
            rb, rs = payload
            _acc_usage(rb)
            _acc_usage(rs)
            bull_open, bear_open = rb["content"].strip(), rs["content"].strip()

    async def _run_r2():
        return await asyncio.gather(
            call_tier_llm(quick_tier, [{"role": "system", "content": "你是多头研究员，针锋相对反驳空头的攻击并诚实指出1个真实风险（180字内）。"}, {"role": "user", "content": f"【多头立论】{bull_open}\n\n【空头攻击】{bear_open}"}], "ta_bull_rebut", max_tokens=340),
            call_tier_llm(quick_tier, [{"role": "system", "content": "你是空头杠精，戳破多头立论中最脆弱的2个假设并说明爆仓条件（180字内）。"}, {"role": "user", "content": f"【空头攻击】{bear_open}\n\n【多头立论】{bull_open}"}], "ta_bear_rebut", max_tokens=340),
        )

    bull_rebut, bear_rebut = "", ""
    async for kind, payload in _await_with_heartbeats(_run_r2(), "Stage 2 · 研究部红蓝军", "ta_research_debate", "第二轮：红蓝军交叉质询反驳中"):
        if kind == "heartbeat":
            yield payload
        else:
            rbr, rsr = payload
            _acc_usage(rbr)
            _acc_usage(rsr)
            bull_rebut, bear_rebut = rbr["content"].strip(), rsr["content"].strip()

    yield _sse("status", {"agent": "Stage 2 · 研究部红蓝军", "tool": "ta_research_debate", "status": "done", "detail": "红蓝军两轮交锋完成，已移交交易员拟定可执行提案"})

    # ── Stage 3: Trader Agent Concrete Proposal (with BM25 Past Memory!) ──
    plan[1]["status"] = "done"
    plan[2]["status"] = "running"
    yield _sse("plan", {"title": plan_title, "steps": plan})
    yield _sse("status", {"agent": "Stage 3 · 交易员 Agent", "tool": "ta_trader", "status": "running", "detail": f"结合 {len(recalled_memories)} 条 BM25 历史情景记忆拟定具体交易提案（入场/期权腿/止损）..."})

    trader_prompt = (
        f"标的：{symbol} | 提问：{message} | 周期：{horizon}\n"
        f"【BM25 历史教训】\n{memories_text}\n\n"
        f"【红蓝军核心交锋】\n多头立论：{bull_open}\n空头攻击：{bear_open}\n多头反驳：{bull_rebut}\n空头反驳：{bear_rebut}\n\n"
        "请作为执行交易员 (Trader)，输出 260 字以内可立即落地的交易提案：方向、具体载体（正股分批 / 期权行权价与到期结构 / 大宗ETF）、建议仓位%、入场区间、止盈与硬止损位。"
    )
    trader_proposal = ""
    async for kind, payload in _await_with_heartbeats(
        call_tier_llm(quick_tier, [{"role": "system", "content": "你是华尔街实盘交易员 (TradingAgents Trader)，将研究结论转化为具体、可执行、风控清晰的交易提案。"}, {"role": "user", "content": trader_prompt}], "ta_trader", max_tokens=520),
        "Stage 3 · 交易员 Agent",
        "ta_trader",
        "交易员正在拟定具体实盘提案",
    ):
        if kind == "heartbeat":
            yield payload
        else:
            _acc_usage(payload)
            trader_proposal = payload["content"].strip()

    yield _sse("status", {"agent": "Stage 3 · 交易员 Agent", "tool": "ta_trader", "status": "done", "detail": "实盘交易提案已送交风控委员会三方辩论"})

    # ── Stage 4: 3-Way Risk Management Debate (Risky / Safe / Neutral vs REAL Portfolio Greeks!) ──
    plan[2]["status"] = "done"
    plan[3]["status"] = "running"
    yield _sse("plan", {"title": plan_title, "steps": plan})
    yield _sse("status", {"agent": "Stage 4 · 三方风控委员会", "tool": "ta_risk_debate", "status": "running", "detail": f"使用 {extract_model} 并发审理激进/保守/中性三方风控意见..."})

    pf_ctx = json.dumps({"totals": pf.get("totals"), "stress_tests": [{"name": s.get("name"), "pnl_usd": s.get("pnl_usd"), "pnl_pct": s.get("pnl_pct")} for s in (pf.get("stress_tests") or [])], "positions_count": len(pf.get("positions") or [])}, ensure_ascii=False, separators=(",", ":"))
    risk_input = f"【交易员提案】\n{trader_proposal}\n\n【用户持仓与压力测试】\n{pf_ctx}\n\n【期权 GEX】\n{json.dumps(opt.get('summary') or {}, ensure_ascii=False, separators=(',', ':'))}"

    async def _run_risk_3way():
        return await asyncio.gather(
            call_tier_llm(extract_tier, [{"role": "system", "content": "你是激进派风控官 (Risky)。评估高赔率与不对称机会，指出如何高效利用杠杆/期权（150字内）。"}, {"role": "user", "content": risk_input}], "ta_risk_risky", max_tokens=320),
            call_tier_llm(extract_tier, [{"role": "system", "content": "你是保守派风控官 (Safe)。紧盯用户组合 βΔ、黑天鹅亏损与 IV Crush/负 Gamma，提出减仓/否决/强制对冲要求（150字内）。"}, {"role": "user", "content": risk_input}], "ta_risk_safe", max_tokens=320),
            call_tier_llm(extract_tier, [{"role": "system", "content": "你是中性风控官 (Neutral)。在激进与保守间找最优风险收益平衡，给折中仓位上限与动态对冲方案（150字内）。"}, {"role": "user", "content": risk_input}], "ta_risk_neutral", max_tokens=320),
        )

    risk_debate = {"risky": "", "safe": "", "neutral": ""}
    async for kind, payload in _await_with_heartbeats(_run_risk_3way(), "Stage 4 · 三方风控委员会", "ta_risk_debate", "激进/保守/中性三方风控官并发辩论中"):
        if kind == "heartbeat":
            yield payload
        else:
            rr, rs, rn = payload
            for r in (rr, rs, rn):
                _acc_usage(r)
            risk_debate = {
                "risky": rr["content"].strip(),
                "safe": rs["content"].strip(),
                "neutral": rn["content"].strip(),
            }
    yield _sse("status", {"agent": "Stage 4 · 三方风控委员会", "tool": "ta_risk_debate", "status": "done", "detail": "三方风控辩论结束，全案提交 Tier 1 旗舰基金经理终审"})

    # ── Stage 5: Tier 1 Flagship Portfolio Manager Final Judgment (TRUE STREAMING!) ──
    plan[3]["status"] = "done"
    plan[4]["status"] = "running"
    yield _sse("plan", {"title": plan_title, "steps": plan})
    pm_agent = f"Stage 5 · 旗舰基金经理终审 ({tier.upper()})"
    yield _sse("status", {"agent": pm_agent, "tool": "ta_pm_verdict", "status": "running", "detail": f"连接 {model_name} 审理 4 分析师 + 红蓝军 + 交易员 + 三方风控全案..."})

    full_ta_packet = {
        "analysts": analyst_reports,
        "debate_transcript": {
            "bull_opening": bull_open,
            "bear_opening": bear_open,
            "bull_rebuttal": bull_rebut,
            "bear_rebuttal": bear_rebut,
            "debater_model": quick_model,
        },
        "trader_proposal": trader_proposal,
        "risk_debate": risk_debate,
        "recalled_memories": recalled_memories,
    }

    pm_prompt = f"""你是 CrazyBear 个人对冲基金【旗舰投资组合经理 / 终审法官 (Portfolio Manager & Risk Judge)】。
你旗下的 **TradingAgents 完整 5 阶段机构投研团队** 刚刚完成了针对 **{symbol}** 的全套作业。请你做最终权威裁决（严格反迎合、数学自洽、风控至上）。

请严格按两段输出：
第一段：先输出严格 JSON 代码块（用 ```json ... ``` 包裹）：
{{
  "symbol": "{symbol}",
  "horizon": "核心周期定位（短线/中线/长线）",
  "verdict": "一句话终审裁决（明确动作：做多/分批建仓/期权收租/轻仓对冲/否决观望 + 核心结构）",
  "confidence": 76,
  "risk_reward": "例如 1 : 2.6",
  "bull_case": ["终审采信的多头硬核论据1", "论据2", "论据3"],
  "bear_case": ["终审采信的空头致命风险1", "风险2", "风险3"],
  "risk_verdict": "综合三方风控辩论与用户真实组合 βΔ/Θ/ν 后的最终仓位上限、止损铁律与对冲要求",
  "pre_mortem": ["事前验尸：假设1个月后大亏50%，最可能的死因1", "死因2", "死因3"],
  "memory_lesson": "一句话提炼供 BM25 记忆库沉淀的关键市场规律/纪律",
  "citations": ["引用的 SEC / GEX / 联网信源1", "溯源2"]
}}

第二段：紧接 JSON 后，输出精炼的中文 Markdown【终审执行剧本（短/中/长线差异化行动清单、具体期权腿或正股价位、仓位与证伪红线）】。

=== 用户提问 ===
{message}

=== 交易员实盘提案 ===
{trader_proposal}

=== 三方风控委员会辩论 ===
🔥 激进派：{risk_debate['risky']}
🛡️ 保守派：{risk_debate['safe']}
⚖️ 中性派：{risk_debate['neutral']}

=== 红蓝军交锋摘要 ===
多头反驳：{bull_rebut}
空头反驳：{bear_rebut}

=== 历史 BM25 记忆 ===
{memories_text}

=== 真实持仓 Greeks & 压力测试 ===
{pf_ctx}
"""

    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()
    t0 = time.monotonic()
    stats = {"reasoning_chars": 0, "content_chars": 0, "phase": "旗舰基金经理终审思考中"}

    async def _producer() -> None:
        try:
            async for item in stream_tier_llm(
                tier=tier,
                messages=[
                    {"role": "system", "content": "你是顶级对冲基金旗舰投资组合经理 (Portfolio Manager)，整合全团队情报做冷静、精确、可执行的最终裁决。"},
                    {"role": "user", "content": pm_prompt},
                ],
                task_type="ta_pm_verdict",
                cache_system=True,
            ):
                await queue.put(("chunk", item))
        except Exception as exc:
            await queue.put(("error", str(exc)))
        finally:
            await queue.put(("eof", None))

    prod_task = asyncio.create_task(_producer())
    raw_acc = ""
    card_emitted = False
    saved_memory_id: int | None = None
    last_hb = 0.0

    def _attach_and_record(parsed: dict[str, Any]) -> dict[str, Any]:
        nonlocal saved_memory_id
        if saved_memory_id is None:
            rec = record_memory(
                symbol=symbol,
                situation=situation_sig,
                decision=str(parsed.get("verdict") or ""),
                lesson=str(parsed.get("memory_lesson") or ""),
            )
            saved_memory_id = rec.get("id")
        return {**parsed, **full_ta_packet, "memory_id": saved_memory_id}

    try:
        while True:
            try:
                kind, payload = await asyncio.wait_for(queue.get(), timeout=2.0)
            except asyncio.TimeoutError:
                elapsed = int(time.monotonic() - t0)
                yield _sse("status", {"agent": pm_agent, "tool": "ta_pm_verdict", "status": "running", "detail": f"{model_name} · {stats['phase']} · {elapsed}s (思考 {stats['reasoning_chars']}字 / 输出 {stats['content_chars']}字)"})
                continue

            if kind == "eof":
                break
            if kind == "error":
                yield _sse("status", {"agent": pm_agent, "tool": "ta_pm_verdict", "status": "error", "detail": str(payload)[:180]})
                yield _sse("token", {"delta": f"⚠️ 旗舰终审调用 `{model_name}` 失败：`{payload}`"})
                break

            ctype = payload.get("type")
            now = time.monotonic()
            if ctype == "reasoning":
                r_delta = payload.get("delta", "")
                stats["reasoning_chars"] += len(r_delta)
                stats["phase"] = "旗舰思维链终审中"
                yield _sse("reasoning", {"delta": r_delta})
                if now - last_hb >= 1.8:
                    last_hb = now
                    yield _sse("status", {"agent": pm_agent, "tool": "ta_pm_verdict", "status": "running", "detail": f"{model_name} · 思维链终审中 · {int(now - t0)}s ({stats['reasoning_chars']}字)"})
            elif ctype == "content":
                c_delta = payload.get("delta", "")
                raw_acc += c_delta
                stats["content_chars"] += len(c_delta)
                stats["phase"] = "输出终审裁决与剧本中"

                if not card_emitted:
                    m_json = re.search(r"```json\s*(\{.*?\})\s*```", raw_acc, re.S)
                    if m_json:
                        parsed = _extract_json(m_json.group(0))
                        if parsed:
                            enriched = _attach_and_record(parsed)
                            yield _sse("gen_ui", {"type": "war_room_debate", "data": enriched})
                            card_emitted = True
                            after_json = raw_acc[m_json.end() :].lstrip()
                            if after_json:
                                yield _sse("token", {"delta": after_json})
                    elif len(raw_acc) > 260 and "```json" not in raw_acc and not raw_acc.lstrip().startswith("{"):
                        card_emitted = True
                        yield _sse("token", {"delta": raw_acc})
                else:
                    yield _sse("token", {"delta": c_delta})

                if now - last_hb >= 1.8:
                    last_hb = now
                    yield _sse("status", {"agent": pm_agent, "tool": "ta_pm_verdict", "status": "running", "detail": f"{model_name} · {stats['phase']} · {int(now - t0)}s ({stats['content_chars']}字)"})
            elif ctype == "done":
                elapsed = int(time.monotonic() - t0)
                u = payload.get("usage", {})
                tot_pt += u.get("prompt_tokens", 0)
                tot_ct += u.get("completion_tokens", 0)
                tot_cost += u.get("cost_usd", 0.0)

                if not card_emitted:
                    parsed = _extract_json(raw_acc)
                    if parsed:
                        yield _sse("gen_ui", {"type": "war_room_debate", "data": _attach_and_record(parsed)})
                        prose = re.sub(r"```json\s*\{.*?\}\s*```", "", raw_acc, flags=re.S).strip()
                        if prose and not prose.startswith("{"):
                            yield _sse("token", {"delta": prose})
                    elif raw_acc:
                        yield _sse("token", {"delta": raw_acc})

                plan[4]["status"] = "done"
                yield _sse("plan", {"title": plan_title, "steps": plan})
                scratchpad.append("final", {"memory_id": saved_memory_id, "cost_usd": round(tot_cost, 6)})
                yield _sse("status", {"agent": pm_agent, "tool": "ta_pm_verdict", "status": "done", "detail": f"5 阶段 TradingAgents 全案终审完成 ({elapsed}s) · 已写入 BM25 记忆库 #{saved_memory_id or '-'}"})
                yield _sse("usage", {"tier": tier, "model": payload.get("model", model_name), "prompt_tokens": tot_pt, "completion_tokens": tot_ct, "cost_usd": round(tot_cost, 6)})
    finally:
        if not prod_task.done():
            prod_task.cancel()

    yield _sse("done", {"tier": tier, "model": model_name, "scratchpad_id": scratchpad.run_id})
