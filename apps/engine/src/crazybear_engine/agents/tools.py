"""Deterministic Quant, Market, Options, Commodities, SEC, Prediction Market & UI Control Tools for LLM Agents."""
from __future__ import annotations

import asyncio
import json
import math
from typing import Any

import numpy as np

from ..services.commodities import get_commodities_dashboard, get_cot_positioning, get_term_structure
from ..services.deep_finance import compare_peers, get_financial_statements, get_insider_trades
from ..services.fundamentals import get_fundamentals_dossier
from ..services.market_data import get_candles, get_macro_pulse, get_news_headlines, get_quote_snapshot
from ..services.options_quant import get_options_intelligence, simulate_options_strategy
from ..services.portfolio import get_portfolio_risk_summary
from ..services.prediction_markets import get_prediction_market_signals
from ..services.screener import scan_market_opportunities
from ..services.web_research import fetch_webpage_content, read_sec_filing_content, web_search_finance
from .dexter_core.skills import load_skill_by_name

AGENT_TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "load_skill",
            "description": "加载专业投研 SOP 技能(SKILL.md)，如 dcf-valuation / earnings-options-crush / wheel-income / commodity-macro-cycle / peer-comps。",
            "parameters": {
                "type": "object",
                "properties": {"skill_name": {"type": "string"}},
                "required": ["skill_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_financial_statements",
            "description": "获取美股 4年/5季完整三大财务报表（损益/资产负债/现金流，含毛利率、FCF、Capex、回购、SBC）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string"},
                    "period": {"type": "string", "enum": ["quarterly", "annual"], "default": "quarterly"},
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_insider_trades",
            "description": "获取美股高管/董事近期 Form 4 内部人公开买卖明细与净流入金额。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string"},
                    "limit": {"type": "integer", "default": 10},
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_peers",
            "description": "2~6 只同赛道标的横向 Comps 估值与盈利质量对比（Fwd PE/EV-EBITDA/增速/毛利率/FCF Yield/Rule of 40/RSI/HV20）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbols": {"type": "array", "items": {"type": "string"}, "description": "如 ['NVDA','AMD','AVGO']"},
                },
                "required": ["symbols"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_webpage_content",
            "description": "抓取并清洗指定 URL 网页正文（用于精读财报电话会纪要/研报/新闻全文）。",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string"}},
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "discover_opportunities",
            "description": "全市场 42+ 标的实时量化扫描选标（美股/期权/大宗），按战法视角筛选 Top 机会并渲染推荐雷达卡。",
            "parameters": {
                "type": "object",
                "properties": {
                    "lens": {
                        "type": "string",
                        "enum": [
                            "short_momentum",
                            "short_oversold",
                            "options_wheel_sell",
                            "options_gamma_breakout",
                            "commodities_macro",
                            "long_compounders",
                        ],
                    },
                    "asset_filter": {"type": "string", "enum": ["all", "stock", "etf", "commodity"], "default": "all"},
                    "sector_keyword": {"type": "string", "default": ""},
                    "custom_symbols": {"type": "array", "items": {"type": "string"}},
                    "limit": {"type": "integer", "default": 6},
                },
                "required": ["lens"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search_finance",
            "description": "实时联网搜财经新闻、财报电话会纪要、评级调整与宏观突发事件。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "精准中英文检索词"},
                    "topic": {"type": "string", "enum": ["news", "general"], "default": "news"},
                    "max_results": {"type": "integer", "default": 5},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_sec_filing_content",
            "description": "精读最新 SEC 10-K/10-Q/8-K 正文段落（MD&A/风险因素/业绩公告），支持关键词定向抽取。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string"},
                    "form": {"type": "string", "enum": ["10-K", "10-Q", "8-K"], "default": "10-K"},
                    "query": {"type": "string", "default": ""},
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_market_technicals",
            "description": "获取实时价格（含盘前/盘后报价与市场状态）、涨跌幅、EMA20/50、VWAP、RSI14、ATR、HV20 与最新新闻。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string"},
                    "timeframe": {"type": "string", "enum": ["5M", "15M", "1H", "1D", "1W"], "default": "1D"},
                    "include_prepost": {"type": "boolean", "default": True, "description": "分时周期是否包含盘前/盘后 K 线，默认开启"},
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_options_gex_intel",
            "description": "获取期权做市商 GEX、Call/Put Wall、Zero-Gamma Flip、Max Pain、ATM IV、期限结构、25D Skew 与 UOA 扫单。",
            "parameters": {
                "type": "object",
                "properties": {"symbol": {"type": "string"}},
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "simulate_option_strategy",
            "description": "Black-Scholes 多腿期权策略模拟（胜率PoP/EV/最大盈亏/Greeks/IV Crush），推送盈亏图到 Payoff 实验室。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string"},
                    "strategy_name": {"type": "string"},
                    "legs": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "type": {"type": "string", "enum": ["call", "put"]},
                                "side": {"type": "string", "enum": ["long", "short"]},
                                "strike": {"type": "number"},
                                "dte": {"type": "integer"},
                                "iv": {"type": "number", "description": "IV百分比，如45"},
                                "qty": {"type": "integer", "default": 1},
                            },
                            "required": ["type", "side", "strike", "dte"],
                        },
                    },
                    "dte_elapsed": {"type": "number", "default": 0},
                    "iv_shift_pct": {"type": "number", "default": 0},
                },
                "required": ["symbol", "strategy_name", "legs"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_commodities_macro",
            "description": "获取大宗商品(CL/GC/SI/HG/NG)期货升贴水/年化展期收益、CFTC COT 百分位与 FRED 实际利率。",
            "parameters": {
                "type": "object",
                "properties": {
                    "commodity": {"type": "string", "enum": ["CL", "GC", "SI", "HG", "NG"], "default": "CL"},
                },
                "required": ["commodity"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_sec_fundamentals",
            "description": "获取基本面核心指标、SEC 10-K/10-Q/8-K/Form4 溯源索引、Reverse-DCF 隐含增速与用户投资逻辑。",
            "parameters": {
                "type": "object",
                "properties": {"symbol": {"type": "string"}},
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_prediction_odds",
            "description": "获取 Polymarket 美联储利率、CPI、衰退、地缘与大宗实时预测市场赔率。",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "default": ""}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_portfolio_risk",
            "description": "获取用户持仓账本的 SPY Beta-Weighted Delta、日 Theta、Net Vega 与四大黑天鹅压力测试。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_quant_math",
            "description": "安全 Python 沙箱计算数学/仓位/凯利公式/复利（结果赋值给 result）。",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string"}},
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "control_terminal_ui",
            "description": "反向控屏：切换终端焦点标的、工作台布局预设或聚焦指定面板。",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["switch_symbol", "switch_preset", "focus_panel"]},
                    "symbol": {"type": "string"},
                    "preset": {"type": "string", "enum": ["short", "medium", "long"]},
                    "panel": {"type": "string", "enum": ["chart", "options", "commodities", "fundamentals", "portfolio", "radar"]},
                },
                "required": ["action"],
            },
        },
    },
]

_TOOL_BY_NAME: dict[str, dict[str, Any]] = {t["function"]["name"]: t for t in AGENT_TOOL_SCHEMAS}

TOOL_GROUPS: dict[str, list[str]] = {
    "none": [],
    "market": ["get_market_technicals", "control_terminal_ui", "run_quant_math"],
    "options": ["get_options_gex_intel", "simulate_option_strategy", "get_market_technicals", "get_portfolio_risk", "load_skill", "control_terminal_ui"],
    "fundamentals": ["get_sec_fundamentals", "get_financial_statements", "get_insider_trades", "read_sec_filing_content", "compare_peers", "load_skill", "run_quant_math"],
    "commodities": ["get_commodities_macro", "get_prediction_odds", "get_market_technicals", "load_skill", "control_terminal_ui"],
    "web": ["web_search_finance", "fetch_webpage_content", "get_prediction_odds"],
    "portfolio": ["get_portfolio_risk", "simulate_option_strategy", "get_market_technicals", "run_quant_math"],
    "screener": ["discover_opportunities", "compare_peers", "get_portfolio_risk", "control_terminal_ui"],
}


def select_tools_for_groups(groups: list[str] | None, include_skill: bool = False) -> list[dict[str, Any]]:
    """Dynamically subset tool schemas per query to save 40%–85% input schema tokens per iteration."""
    if not groups:
        return AGENT_TOOL_SCHEMAS
    clean = [g.strip().lower() for g in groups if g and str(g).strip()]
    if not clean:
        return AGENT_TOOL_SCHEMAS
    if clean == ["none"]:
        return []
    if "all" in clean:
        return AGENT_TOOL_SCHEMAS

    chosen_names: list[str] = []
    seen: set[str] = set()
    if include_skill:
        chosen_names.append("load_skill")
        seen.add("load_skill")
    for g in clean:
        for name in TOOL_GROUPS.get(g, []):
            if name not in seen and name in _TOOL_BY_NAME:
                seen.add(name)
                chosen_names.append(name)
    # Always allow UI sync if any tool is active
    if chosen_names and "control_terminal_ui" not in seen:
        chosen_names.append("control_terminal_ui")
    return [_TOOL_BY_NAME[n] for n in chosen_names] if chosen_names else AGENT_TOOL_SCHEMAS


def _strip_empty(obj: Any) -> Any:
    """Remove null / empty-string values recursively to save LLM context tokens without losing signal."""
    if isinstance(obj, dict):
        return {k: _strip_empty(v) for k, v in obj.items() if v is not None and v != ""}
    if isinstance(obj, list):
        return [_strip_empty(x) for x in obj]
    return obj


def _safe_quant_eval(code: str) -> dict[str, Any]:
    """Restricted deterministic math sandbox (no imports, no file/network/builtins abuse)."""
    safe_builtins = {
        "abs": abs, "min": min, "max": max, "sum": sum, "round": round,
        "len": len, "range": range, "float": float, "int": int, "pow": pow,
    }
    env: dict[str, Any] = {"__builtins__": safe_builtins, "math": math, "np": np, "result": None}
    try:
        compiled = compile(code, "<quant_sandbox>", "exec")
        exec(compiled, env, env)
        val = env.get("result")
        if isinstance(val, np.ndarray):
            val = val.tolist()
        elif isinstance(val, (np.floating, np.integer)):
            val = val.item()
        return {"ok": True, "result": val}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


async def execute_tool(name: str, args: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None]:
    """
    Execute a quant/market tool asynchronously.
    Returns: (tool_result_for_llm, optional_gen_ui_card, optional_ui_action)
    """
    gen_ui: dict[str, Any] | None = None
    ui_action: dict[str, Any] | None = None

    if name == "load_skill":
        res = load_skill_by_name(str(args.get("skill_name", "")))
        return res, None, None

    if name == "get_financial_statements":
        sym = str(args.get("symbol", "NVDA")).upper()
        per = str(args.get("period", "quarterly"))
        res = await asyncio.to_thread(get_financial_statements, sym, per)
        return _strip_empty(res), None, None

    if name == "get_insider_trades":
        sym = str(args.get("symbol", "NVDA")).upper()
        lim = int(args.get("limit", 10))
        res = await asyncio.to_thread(get_insider_trades, sym, lim)
        return _strip_empty(res), None, None

    if name == "compare_peers":
        syms = args.get("symbols") or []
        res = await asyncio.to_thread(compare_peers, syms)
        if res.get("ok"):
            gen_ui = {"type": "peer_comps_card", "data": res}
        return _strip_empty(res), gen_ui, None

    if name == "fetch_webpage_content":
        url = str(args.get("url", ""))
        res = await asyncio.to_thread(fetch_webpage_content, url)
        return _strip_empty(res), None, None

    if name == "discover_opportunities":
        lens = str(args.get("lens", "short_momentum"))
        asset_filter = str(args.get("asset_filter", "all"))
        sector_kw = str(args.get("sector_keyword", ""))
        custom_syms = args.get("custom_symbols") or None
        limit = int(args.get("limit", 6))
        enrich = lens in ("options_wheel_sell", "options_gamma_breakout")
        res = await asyncio.to_thread(
            scan_market_opportunities,
            lens=lens,
            asset_filter=asset_filter,
            sector_keyword=sector_kw,
            custom_symbols=custom_syms,
            limit=limit,
            enrich_options=enrich,
        )
        gen_ui = {
            "type": "opportunity_radar_card",
            "data": {
                "lens": res["lens"],
                "lens_meta": res["lens_meta"],
                "universe_scanned": res["universe_scanned"],
                "candidates": res["candidates"],
            },
        }
        # Slimmed payload for LLM context (~60% smaller than full UI card payload)
        llm_res = {
            "lens": res["lens"],
            "universe_scanned": res["universe_scanned"],
            "candidates": [
                _strip_empty(
                    {
                        "symbol": c.get("symbol"),
                        "sector": c.get("sector"),
                        "price": c.get("price"),
                        "score": c.get("score"),
                        "chg1d": c.get("change_1d_pct"),
                        "ret5d": c.get("return_5d_pct"),
                        "ret20d": c.get("return_20d_pct"),
                        "rsi14": c.get("rsi14"),
                        "hv20": c.get("hv20_pct"),
                        "atm_iv": c.get("atm_iv_pct"),
                        "put_wall": c.get("put_wall"),
                        "roll_yield": c.get("roll_yield_pct"),
                        "cot_pct": c.get("cot_percentile"),
                        "regime": c.get("regime"),
                        "reasons": (c.get("reasons") or [])[:2],
                    }
                )
                for c in (res.get("candidates") or [])[:limit]
            ],
        }
        return llm_res, gen_ui, None

    if name == "web_search_finance":
        q = str(args.get("query", "")).strip()
        topic = str(args.get("topic", "news"))
        max_res = int(args.get("max_results", 6))
        res = await asyncio.to_thread(web_search_finance, q, topic, max_res)
        if res.get("results"):
            gen_ui = {"type": "web_research_card", "data": res}
        return res, gen_ui, None

    if name == "read_sec_filing_content":
        sym = str(args.get("symbol", "NVDA")).upper()
        frm = str(args.get("form", "10-K")).upper()
        q = str(args.get("query", ""))
        res = await asyncio.to_thread(read_sec_filing_content, sym, frm, q)
        return res, None, None

    if name == "get_market_technicals":
        sym = args.get("symbol", "NVDA").upper()
        tf = args.get("timeframe", "1D")
        include_prepost = bool(args.get("include_prepost", True))
        data = await asyncio.to_thread(get_candles, sym, tf, include_prepost)
        news = await asyncio.to_thread(get_news_headlines, sym, 6)
        res = {
            "symbol": sym,
            "timeframe": tf,
            "include_prepost": include_prepost,
            "has_extended_bars": data.get("has_extended_bars", False),
            "quote": data.get("quote"),
            "indicators": data.get("indicators"),
            "recent_news": news,
        }
        return res, None, None

    if name == "get_options_gex_intel":
        sym = args.get("symbol", "NVDA").upper()
        intel = await asyncio.to_thread(get_options_intelligence, sym)
        compact = {
            "symbol": intel.get("symbol"),
            "proxy_note": intel.get("proxy_note"),
            "spot": intel.get("spot"),
            "hv20_pct": intel.get("hv20_pct"),
            "summary": intel.get("summary"),
            "term_structure": intel.get("term_structure"),
            "top_uoa": (intel.get("uoa") or [])[:5],
            "error": intel.get("error"),
        }
        if not intel.get("error"):
            gen_ui = {"type": "options_gex_card", "data": compact}
        return compact, gen_ui, None

    if name == "simulate_option_strategy":
        sym = args.get("symbol", "NVDA").upper()
        q = await asyncio.to_thread(get_quote_snapshot, sym)
        spot = q["price"] if q["price"] > 0 else 100.0
        legs = args.get("legs") or []
        sim = await asyncio.to_thread(
            simulate_options_strategy,
            spot,
            legs,
            float(args.get("dte_elapsed", 0)),
            float(args.get("iv_shift_pct", 0)),
        )
        card_data = {
            "symbol": sym,
            "strategy_name": args.get("strategy_name", "自定义期权策略"),
            "spot": sim.get("spot"),
            "net_debit_credit_usd": sim.get("net_debit_credit_usd"),
            "max_profit_usd": sim.get("max_profit_usd"),
            "max_loss_usd": sim.get("max_loss_usd"),
            "pop_pct": sim.get("pop_pct"),
            "expected_value_usd": sim.get("expected_value_usd"),
            "breakevens": sim.get("breakevens"),
            "greeks": sim.get("greeks"),
            "legs": sim.get("legs"),
            "dte_elapsed": sim.get("dte_elapsed"),
            "iv_shift_pct": sim.get("iv_shift_pct"),
        }
        gen_ui = {"type": "strategy_payoff_card", "data": card_data}
        ui_action = {"action": "load_option_strategy", "symbol": sym, "legs": sim.get("legs", [])}
        return card_data, gen_ui, ui_action

    if name == "get_commodities_macro":
        comm = args.get("commodity", "CL").upper()
        dash = await asyncio.to_thread(get_commodities_dashboard, comm)
        compact = {
            "term_structure": dash["term_structure"],
            "cot": {k: v for k, v in dash["cot"].items() if k != "series"},
            "fred_macro": dash["fred_macro"],
            "eia_crude": dash["eia_crude"],
        }
        gen_ui = {"type": "commodities_macro_card", "data": compact}
        return compact, gen_ui, None

    if name == "get_sec_fundamentals":
        sym = args.get("symbol", "NVDA").upper()
        dossier = await asyncio.to_thread(get_fundamentals_dossier, sym)
        compact = {
            "symbol": dossier["symbol"],
            "name": dossier["name"],
            "sector": dossier["sector"],
            "price": dossier["price"],
            "metrics": dossier["metrics"],
            "reverse_dcf": {k: v for k, v in dossier["reverse_dcf"].items() if k != "sensitivity"},
            "filings": dossier["filings"][:6],
            "theses": dossier["theses"],
        }
        gen_ui = {"type": "sec_citations_card", "data": compact}
        return compact, gen_ui, None

    if name == "get_prediction_odds":
        q = args.get("query", "")
        odds = await asyncio.to_thread(get_prediction_market_signals, q, 8)
        return odds, None, None

    if name == "get_portfolio_risk":
        pf = await asyncio.to_thread(get_portfolio_risk_summary)
        gen_ui = {
            "type": "portfolio_stress_card",
            "data": {
                "totals": pf["totals"],
                "stress_tests": pf["stress_tests"],
                "position_count": len(pf["positions"]),
            },
        }
        llm_pf = {
            "totals": pf["totals"],
            "stress_tests": [
                {"name": s.get("name"), "pnl_usd": s.get("pnl_usd"), "pnl_pct": s.get("pnl_pct")}
                for s in (pf.get("stress_tests") or [])
            ],
            "positions": [
                _strip_empty(
                    {
                        "label": p.get("display_label"),
                        "type": p.get("asset_type"),
                        "qty": p.get("quantity"),
                        "spot": p.get("spot_price"),
                        "mv_usd": p.get("market_value_usd"),
                        "pnl_usd": p.get("unrealized_pnl_usd"),
                        "bw_delta": p.get("beta_weighted_delta"),
                        "theta": p.get("theta_usd"),
                        "vega": p.get("vega_usd"),
                    }
                )
                for p in (pf.get("positions") or [])
            ],
        }
        return llm_pf, gen_ui, None

    if name == "run_quant_math":
        res = _safe_quant_eval(str(args.get("expression", "")))
        return res, None, None

    if name == "control_terminal_ui":
        ui_action = dict(args)
        return {"ok": True, "dispatched_ui_action": ui_action}, None, ui_action

    return {"error": f"Unknown tool: {name}"}, None, None
