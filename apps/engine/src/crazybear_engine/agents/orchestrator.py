"""
Pure Dual-Core Agentic Router for CrazyBear Terminal:
- Auto-detects target tickers in natural language and syncs the left terminal screen
- Routes `debate` -> TradingAgents 5-Stage Institutional Firm Pipeline (`tradingagents_core/`)
- Routes `flagship` / `balanced` / `sentinel` -> Dexter Autonomous Skill & Scratchpad Engine (`dexter_core/`)
"""
from __future__ import annotations

import json
import re
from typing import Any, AsyncGenerator

from .dexter_core.agent import run_dexter_research_stream, triage_user_query
from .router import get_tier_config, is_tier_configured
from .tradingagents_core.graph import run_tradingagents_war_room


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


_FINANCE_STOPWORDS = {
    "AI", "US", "UK", "CN", "EU", "JP", "HK", "IV", "HV", "PE", "PB", "PS", "EV", "MA",
    "EMA", "SMA", "RSI", "ATR", "GEX", "DEX", "COT", "DCF", "SEC", "ETF", "OTC", "IPO",
    "FED", "CPI", "PCE", "PPI", "GDP", "PMI", "NFP", "FOMC", "EIA", "API", "LLM", "MCP",
    "UI", "UX", "USD", "CNY", "RMB", "JPY", "EUR", "DTE", "ATM", "OTM", "ITM", "UOA",
    "CSP", "PMCC", "LEAP", "LEAPS", "CALL", "PUT", "LONG", "SHORT", "BUY", "SELL", "HOLD",
    "VWAP", "MACD", "BOLL", "KDJ", "ROE", "ROA", "ROIC", "FCF", "WACC", "CAGR", "EPS",
    "EBITDA", "YOY", "QOQ", "MOM", "WOW", "POP", "PNL", "VAR", "CIO", "JSON", "CSV",
    "SQL", "SSE", "HTTP", "HTTPS", "OK", "VS", "OR", "AND", "THE", "FOR", "WITH", "FROM",
    "TO", "IN", "ON", "AT", "BY", "OF", "AS", "IS", "IT", "BE", "NO", "YES", "NEW", "TOP",
    "MAX", "MIN", "AVG", "VOL", "OI", "SKEW", "FLIP", "WALL", "PAIN", "TIER", "PRO", "HIGH",
    "LOW", "AUTO", "MODE", "BETA", "DELTA", "GAMMA", "THETA", "VEGA", "VANNA", "CHARM",
    "CFTC", "FRED", "XBRL", "NYSE", "NASDAQ", "CBOE", "CME", "NYMEX", "COMEX", "OPEC",
    "PRE", "POST", "BULL", "BEAR", "RISK", "TERM", "ROLL", "YIELD", "SWAP", "CASH", "DEBT",
    "NET", "GROSS", "FREE", "CAPEX", "OPEX", "GAAP", "NON", "STD", "PCT", "BPS", "MOVE",
    "SPREAD", "IRON", "CONDOR", "WHEEL", "COLLAR", "STRADDLE", "STRANGLE", "RATIO",
    "FORM", "ITEM", "FILING", "REPORT", "MACRO", "MICRO", "TECH", "QUANT", "ALPHA",
    "DDG", "EXA", "RSS", "WEB", "NEWS", "SOP", "SKILL", "BM25", "COMPS",
}

_CN_TICKER_ALIASES: dict[str, str] = {
    "英伟达": "NVDA", "特斯拉": "TSLA", "微软": "MSFT", "苹果": "AAPL",
    "谷歌": "GOOGL", "亚马逊": "AMZN", "博通": "AVGO", "台积电": "TSM",
    "美光": "MU", "甲骨文": "ORCL", "奈飞": "NFLX", "优步": "UBER",
    "联合健康": "UNH", "礼来": "LLY", "摩根大通": "JPM", "高盛": "GS",
    "埃克森美孚": "XOM", "开市客": "COST", "标普": "SPY", "纳指": "QQQ",
    "比特币": "BTC-USD", "黄金": "GC=F", "白银": "SI=F", "原油": "CL=F",
    "天然气": "NG=F", "铜": "HG=F",
}


def _extract_mentioned_symbol(message: str, current_symbol: str) -> str | None:
    cur = (current_symbol or "").upper().strip()

    for hit in re.findall(r"\$([A-Za-z]{1,6}(?:=[Ff]|-[A-Za-z]{1,4})?)\b", message):
        cand = hit.upper()
        if cand not in _FINANCE_STOPWORDS and cand != cur:
            return cand

    for hit in re.findall(r"\b([A-Za-z]{2}=F)\b", message, re.I):
        cand = hit.upper()
        if cand != cur:
            return cand

    for tok in re.findall(r"(?<![A-Za-z0-9_])([A-Za-z]{2,5})(?![A-Za-z0-9_])", message):
        cand = tok.upper()
        if cand in _FINANCE_STOPWORDS or cand == cur:
            continue
        if tok.islower() and cand in {
            "HOW", "WHAT", "WHY", "WHEN", "WHERE", "WHO", "CAN", "WILL", "DOES", "ARE",
            "WAS", "WERE", "HAVE", "HAS", "HAD", "NOT", "BUT", "YOU", "YOUR", "THIS",
            "THAT", "WITH", "ABOUT", "INTO", "OVER", "UNDER", "MORE", "LESS", "BEST",
            "GOOD", "BAD", "OPEN", "CLOSE", "PRICE", "STOCK", "SHARE", "OPTION", "TRADE",
            "SHORT", "LONG", "WEEK", "MONTH", "YEAR", "TODAY", "NOW", "NEXT", "LAST",
            "PLAN", "HELP", "SHOW", "GIVE", "FIND", "PICK", "CHECK", "LOOK", "ANALYZE",
            "DEBATE", "SCAN", "CHART", "DATA", "NEWS", "RISK", "HEDGE", "LOSS", "GAIN",
            "PROFIT", "ENTRY", "EXIT", "STOP", "LIMIT", "ORDER", "FUND", "BOND", "RATE",
            "GOLD", "OIL", "GAS", "USD", "TECH", "AUTO", "CHAT", "TEST", "PLUS", "ONLY",
        }:
            continue
        return cand

    for cn_name, ticker in _CN_TICKER_ALIASES.items():
        if cn_name in message and ticker != cur:
            return ticker

    return None


async def stream_copilot_response(
    message: str,
    history: list[dict[str, str]],
    active_symbol: str,
    ui_context: dict[str, Any],
    mode: str = "flagship",  # flagship | balanced | debate | sentinel
    horizon: str = "auto",
) -> AsyncGenerator[str, None]:
    """Thin dual-core router dispatching to TradingAgents (War Room) or Dexter (Autonomous Research)."""
    sym = (active_symbol or "NVDA").upper().strip()
    auto_switched_from: str | None = None

    tier = "flagship" if mode in ("debate", "flagship") else ("sentinel" if mode == "sentinel" else "balanced")
    tier_cfg = get_tier_config(tier)
    has_key = is_tier_configured(tier)

    if not has_key:
        for fallback_tier in ("flagship", "balanced", "sentinel"):
            if is_tier_configured(fallback_tier):
                tier = fallback_tier
                tier_cfg = get_tier_config(tier)
                has_key = True
                break

    precomputed_triage: dict[str, Any] | None = None
    target_symbol: str | None = sym
    msg_strip = message.strip()
    if msg_strip.lower().startswith("/debate"):
        mode = "debate"
        parts = msg_strip.split()
        if len(parts) >= 2 and not parts[1].startswith("/"):
            new_sym = parts[1].upper().lstrip("$")
            if new_sym != sym:
                auto_switched_from = sym
                sym = new_sym
                target_symbol = new_sym
    elif has_key and mode in ("flagship", "balanced", "debate", "sentinel"):
        # Let Tier-3 lightweight model semantically judge scope (active_symbol vs new_symbol vs general!) + complexity + UI layout + skill
        precomputed_triage = await triage_user_query(msg_strip, history, sym, horizon, tier)
        scope = precomputed_triage.get("scope", "general")
        if scope == "new_symbol" and precomputed_triage.get("switch_symbol"):
            auto_switched_from = sym
            sym = precomputed_triage["switch_symbol"]
            target_symbol = sym
        elif scope == "general":
            # Decouple completely from unrelated active chart ticker!
            target_symbol = None
        else:
            target_symbol = sym

        if precomputed_triage.get("switch_preset"):
            yield _sse("ui_action", {"action": "switch_preset", "preset": precomputed_triage["switch_preset"]})
        if precomputed_triage.get("focus_panel"):
            yield _sse("ui_action", {"action": "focus_panel", "panel": precomputed_triage["focus_panel"]})
        if precomputed_triage.get("escalate_to_war_room") and mode != "debate" and target_symbol:
            mode = "debate"
            tier = "flagship" if is_tier_configured("flagship") else tier
            tier_cfg = get_tier_config(tier)
        if precomputed_triage.get("horizon") and horizon == "auto":
            horizon = precomputed_triage["horizon"]
    else:
        is_broad_discovery = any(
            kw in msg_strip for kw in ("选标", "扫描", "推荐标的", "全市场", "持仓体检", "压力体检", "压力测试", "对比")
        )
        if is_broad_discovery:
            target_symbol = None
        else:
            mentioned = _extract_mentioned_symbol(msg_strip, sym)
            if mentioned:
                auto_switched_from = sym
                sym = mentioned
                target_symbol = sym

    if auto_switched_from and target_symbol:
        yield _sse("ui_action", {"action": "switch_symbol", "symbol": target_symbol})
        yield _sse(
            "status",
            {
                "agent": "终端联动",
                "tool": "auto_switch_symbol",
                "status": "done",
                "detail": f"语义识别目标标的 {target_symbol}，已自动将终端从 {auto_switched_from} 切换至 {target_symbol}",
            },
        )

    # Note: TradingAgents 5-stage war room requires a concrete target asset; if user asked a general question even in debate tab, route cleanly to Dexter general research
    use_war_room = (mode == "debate" and target_symbol is not None) or not has_key
    engine_tag = "TradingAgents 5阶段机构战情室" if use_war_room else "Dexter 自主技能研究引擎"
    focus_disp = target_symbol if target_symbol else "独立通用模式（未绑定主屏标的）"
    yield _sse(
        "status",
        {
            "agent": "CIO 双核路由器",
            "tool": "route_tier",
            "status": "done",
            "detail": f"[{engine_tag}] → [{tier.upper()}] {tier_cfg.get('model')} · {focus_disp}",
        },
    )

    if use_war_room:
        async for chunk in run_tradingagents_war_room(
            message=message,
            symbol=target_symbol or sym,
            tier=tier,
            horizon=horizon,
            has_key=has_key,
        ):
            yield chunk
        return

    async for chunk in run_dexter_research_stream(
        message=message,
        history=history,
        symbol=target_symbol,
        ui_context=ui_context,
        tier=tier,
        mode=mode,
        horizon=horizon,
        precomputed_triage=precomputed_triage,
    ):
        yield chunk
