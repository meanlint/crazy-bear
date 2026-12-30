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
            "description": "按需动态加载专业投研战法技能 (SKILL.md)，如 dcf-valuation, earnings-options-crush, wheel-income, commodity-macro-cycle, peer-comps。每轮研究每个技能最多加载一次。",
            "parameters": {
                "type": "object",
                "properties": {
                    "skill_name": {"type": "string", "description": "技能名称，例如 dcf-valuation, earnings-options-crush, wheel-income, commodity-macro-cycle, peer-comps"},
                },
                "required": ["skill_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_financial_statements",
            "description": "获取美股多年年度（4年）或连续多季度（5季）的完整结构化三大财务报表（损益表、资产负债表、现金流量表，含毛利率/营业利润率/Capex/FCF/回购/SBC趋势），免费免 Key。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "美股代码，如 NVDA, UNH, MSFT"},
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
            "description": "解析美股高管与董事近期的 Form 4 内部人公开市场买入/减持交易明细，汇总净流入流出美元金额与情绪判断。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "美股代码"},
                    "limit": {"type": "integer", "default": 12},
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_peers",
            "description": "对 2~6 只同赛道美股或 ETF 进行机构级横向估值与盈利质量对比（市值、Fwd PE、EV/EBITDA、营收增速、毛利率、营业利润率、FCF Yield、Rule of 40、RSI14、HV20），并在前端渲染横向 Comps 对比矩阵卡。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbols": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "2~6 个对比标的代码，如 ['NVDA', 'AMD', 'AVGO', 'TSM']",
                    },
                },
                "required": ["symbols"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_webpage_content",
            "description": "打开并清洗指定 URL 网页的完整正文（用于精读 web_search_finance 搜到的财报电话会纪要、华尔街研报或突发宏观深度文章）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "以 http:// 或 https:// 开头的目标链接"},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "discover_opportunities",
            "description": "当用户想让你根据需求、周期、风险偏好或行业主动推荐美股、期权或大宗商品标的时，必须调用此实时量化扫描工具！从 40+ 高流动性美股/ETF/大宗池（以及可选 custom_symbols）中按真实行情、动量、超卖、波动率收租、大宗期限结构/COT 筛选出 Top 机会，并在前端渲染一键可点选的推荐雷达卡片。",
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
                        "description": "扫描战法视角：short_momentum(短线放量突破), short_oversold(短线超卖反弹), options_wheel_sell(期权卖Put/铁鹰收租), options_gamma_breakout(期权买方突破), commodities_macro(大宗升贴水与COT极值), long_compounders(长线复利/LEAPS)",
                    },
                    "asset_filter": {"type": "string", "enum": ["all", "stock", "etf", "commodity"], "default": "all"},
                    "sector_keyword": {"type": "string", "description": "可选板块关键词，如 AI, 半导体, 科技, 电力, 金融, 大宗, 医药", "default": ""},
                    "custom_symbols": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "可选：补充扫描的任意额外美股/ETF代码列表，例如 ['BABA', 'PDD', 'NVO']",
                    },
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
            "description": "实时联网搜索全网财经资讯、最新财报电话会纪要 (Earnings Call Transcripts)、华尔街投行评级调整、宏观政策/地缘突发事件。默认使用免 Key 的 DuckDuckGo (ddgs) + Google News 财经兜底，配置 Tavily/Exa 后自动升级。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "精准英文或中文检索词，例如 'UNH earnings guidance margin 2026' 或 'WTI crude oil OPEC inventory'"},
                    "topic": {"type": "string", "enum": ["news", "general"], "default": "news"},
                    "max_results": {"type": "integer", "default": 6},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_sec_filing_content",
            "description": "深度精读美股最新官方 SEC 10-K / 10-Q / 8-K 正文段落（例如 Item 1A 风险因素、Item 7 MD&A 管理层讨论、8-K 财报业绩公告），支持按关键词定向抽取原句，带官方文件索引溯源。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "美股代码，如 UNH, NVDA, UBER"},
                    "form": {"type": "string", "enum": ["10-K", "10-Q", "8-K"], "default": "10-K"},
                    "query": {"type": "string", "description": "可选关键词过滤（如 'medical loss ratio guidance' 或 'gross margin capex'），留空返回核心 MD&A 与风险章节", "default": ""},
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_market_technicals",
            "description": "获取美股、ETF或大宗期货的实时价格、涨跌幅、EMA20/50、VWAP、RSI14、ATR波动率、20日历史波动率与最新新闻标题。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "标的代码，如 NVDA, SPY, TSLA, GC=F, CL=F, HG=F"},
                    "timeframe": {"type": "string", "enum": ["15M", "1H", "1D", "1W"], "default": "1D"},
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_options_gex_intel",
            "description": "获取美股/ETF期权链核心做市商微结构：Call Wall、Put Wall、Zero-Gamma Flip、净 GEX 状态、Max Pain、ATM IV、期限结构、25D Skew、预期波幅与异常期权大单(UOA)。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "美股或ETF代码，如 NVDA, SPY, QQQ, GLD, USO"},
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "simulate_option_strategy",
            "description": "使用精确 Black-Scholes 量化内核模拟任意多腿期权策略（如 Bull Call Spread, Iron Condor, CSP, Straddle, PMCC），返回盈亏平衡点、胜率PoP、期望值EV、最大盈亏、Greeks及IV Crush压力表现，并可在界面生成可交互盈亏卡片。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "标的代码"},
                    "strategy_name": {"type": "string", "description": "策略中文名称"},
                    "legs": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "type": {"type": "string", "enum": ["call", "put"]},
                                "side": {"type": "string", "enum": ["long", "short"]},
                                "strike": {"type": "number"},
                                "dte": {"type": "integer", "description": "剩余到期天数"},
                                "iv": {"type": "number", "description": "隐含波动率百分比，如 45"},
                                "qty": {"type": "integer", "default": 1},
                            },
                            "required": ["type", "side", "strike", "dte"],
                        },
                    },
                    "dte_elapsed": {"type": "number", "default": 0},
                    "iv_shift_pct": {"type": "number", "default": 0, "description": "IV 变化百分比，例如 -20 表示财报后 IV Crush 20%"},
                },
                "required": ["symbol", "strategy_name", "legs"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_commodities_macro",
            "description": "获取大宗商品（CL原油/GC黄金/SI白银/HG铜/NG天然气）的期货期限结构（升水Contango/贴水Backwardation及年化展期收益）、CFTC COT 基金持仓多年百分位，以及 FRED 实际利率与信用利差。",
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
            "description": "通过 SEC EDGAR 官方源获取美股核心基本面指标、最新 10-K/10-Q/8-K/Form 4 可点击溯源索引、Reverse-DCF 市场隐含增长率以及用户记录的投资逻辑与证伪触发器。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "美股代码，如 NVDA, MSFT, AAPL"},
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_prediction_odds",
            "description": "拉取 Polymarket 实时宏观、美联储利率、CPI、衰退、地缘与大宗相关预测市场真金白银赔率。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "可选关键词过滤，如 fed, inflation, oil, recession, tariff；留空返回热门宏观盘口", "default": ""},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_portfolio_risk",
            "description": "获取用户当前真实/模拟持仓账本的 Beta-Weighted SPY Delta、每日 Theta、Net Vega、仓位结构及四大宏观/黑天鹅情景压力测试结果。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_quant_math",
            "description": "在确定性安全沙箱中执行量化数学计算（支持 math, np 计算仓位凯利公式、盈亏比、复利、波动率缩放等），绝不靠大脑心算。",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {"type": "string", "description": "单行或多行安全 Python 表达式，最终结果赋值给变量 result"},
                },
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "control_terminal_ui",
            "description": "反向操控用户的前端作战驾驶舱屏幕：切换全局焦点标的、切换短/中/长线工作台预设布局，或把指定期权组合推送到交互式 Payoff 实验室。",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["switch_symbol", "switch_preset", "focus_panel"]},
                    "symbol": {"type": "string", "description": "当 action=switch_symbol 时指定的标的代码"},
                    "preset": {"type": "string", "enum": ["short", "medium", "long"], "description": "当 action=switch_preset 时指定作战模式"},
                    "panel": {"type": "string", "enum": ["chart", "options", "commodities", "fundamentals", "portfolio", "radar"]},
                },
                "required": ["action"],
            },
        },
    },
]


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
        return res, None, None

    if name == "get_insider_trades":
        sym = str(args.get("symbol", "NVDA")).upper()
        lim = int(args.get("limit", 12))
        res = await asyncio.to_thread(get_insider_trades, sym, lim)
        return res, None, None

    if name == "compare_peers":
        syms = args.get("symbols") or []
        res = await asyncio.to_thread(compare_peers, syms)
        if res.get("ok"):
            gen_ui = {"type": "peer_comps_card", "data": res}
        return res, gen_ui, None

    if name == "fetch_webpage_content":
        url = str(args.get("url", ""))
        res = await asyncio.to_thread(fetch_webpage_content, url)
        return res, None, None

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
        return res, gen_ui, None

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
        data = await asyncio.to_thread(get_candles, sym, tf)
        news = await asyncio.to_thread(get_news_headlines, sym, 6)
        res = {
            "symbol": sym,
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
        return pf, gen_ui, None

    if name == "run_quant_math":
        res = _safe_quant_eval(str(args.get("expression", "")))
        return res, None, None

    if name == "control_terminal_ui":
        ui_action = dict(args)
        return {"ok": True, "dispatched_ui_action": ui_action}, None, ui_action

    return {"error": f"Unknown tool: {name}"}, None, None
