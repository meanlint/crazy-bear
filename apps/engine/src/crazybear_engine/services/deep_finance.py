"""Free Institutional-Grade Deep Finance Tools (Replaces Paid Financial Datasets API):
- Multi-period 3-Statement Financials (Annual & Quarterly Income / Balance Sheet / Cash Flow)
- Insider Trading Analysis (Form 4 buys/sells & net dollar flow)
- Multi-Stock Peer Comparison Matrix (Comps Table)
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pandas as pd
import yfinance as yf

from .market_data import _cache_get, _cache_set, _safe_float, get_candles, get_quote_snapshot


def _pick_row(df: pd.DataFrame | None, candidates: list[str]) -> pd.Series | None:
    if df is None or df.empty:
        return None
    idx_map = {str(i).lower().strip(): i for i in df.index}
    for name in candidates:
        k = name.lower().strip()
        if k in idx_map:
            return df.loc[idx_map[k]]
    for name in candidates:
        k = name.lower().strip()
        for low_i, orig_i in idx_map.items():
            if k in low_i:
                return df.loc[orig_i]
    return None


def _fmt_num_m(val: Any) -> float | None:
    v = _safe_float(val, float("nan"))
    if pd.isna(v):
        return None
    return round(v / 1e6, 1)


def get_financial_statements(symbol: str, period: str = "quarterly") -> dict[str, Any]:
    """Pull 4-year annual or 5-quarter structured Income Statement, Balance Sheet & Cash Flow Statement."""
    sym = symbol.upper().strip()
    per = "annual" if period.lower().startswith("a") else "quarterly"
    cache_key = f"fin_stmts:{sym}:{per}"
    cached = _cache_get(cache_key, ttl=900.0)
    if cached is not None:
        return cached

    try:
        t = yf.Ticker(sym)
        if per == "annual":
            inc = t.income_stmt
            bal = t.balance_sheet
            cf = t.cashflow
            n_cols = 4
        else:
            inc = t.quarterly_income_stmt
            bal = t.quarterly_balance_sheet
            cf = t.quarterly_cashflow
            n_cols = 5

        if (inc is None or inc.empty) and (bal is None or bal.empty):
            return {"ok": False, "symbol": sym, "period": per, "error": f"{sym} 暂无三张财务报表数据（可能为 ETF 或期货）"}

        def _extract_table(df: pd.DataFrame | None, fields: list[tuple[str, list[str]]]) -> list[dict[str, Any]]:
            if df is None or df.empty:
                return []
            cols = list(df.columns)[:n_cols]
            rows_out: list[dict[str, Any]] = []
            for c in cols:
                col_date = c.strftime("%Y-%m-%d") if hasattr(c, "strftime") else str(c)[:10]
                rec: dict[str, Any] = {"period_end": col_date}
                for key, aliases in fields:
                    ser = _pick_row(df, aliases)
                    if ser is not None and c in ser.index:
                        rec[key] = _fmt_num_m(ser[c])
                    else:
                        rec[key] = None
                rows_out.append(rec)
            return rows_out

        income_rows = _extract_table(
            inc,
            [
                ("revenue_m", ["Total Revenue", "Operating Revenue"]),
                ("gross_profit_m", ["Gross Profit"]),
                ("rd_expense_m", ["Research And Development"]),
                ("operating_income_m", ["Operating Income", "EBIT"]),
                ("net_income_m", ["Net Income", "Net Income Common Stockholders"]),
                ("ebitda_m", ["EBITDA", "Normalized EBITDA"]),
            ],
        )
        # Compute margin trends
        for r in income_rows:
            rev = r.get("revenue_m")
            if rev and rev > 0:
                r["gross_margin_pct"] = round((r["gross_profit_m"] or 0) / rev * 100.0, 1) if r.get("gross_profit_m") is not None else None
                r["op_margin_pct"] = round((r["operating_income_m"] or 0) / rev * 100.0, 1) if r.get("operating_income_m") is not None else None
                r["net_margin_pct"] = round((r["net_income_m"] or 0) / rev * 100.0, 1) if r.get("net_income_m") is not None else None

        balance_rows = _extract_table(
            bal,
            [
                ("cash_and_st_inv_m", ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"]),
                ("total_debt_m", ["Total Debt"]),
                ("net_debt_m", ["Net Debt"]),
                ("total_assets_m", ["Total Assets"]),
                ("stockholders_equity_m", ["Stockholders Equity", "Total Equity Gross Minority Interest"]),
                ("inventory_m", ["Inventory"]),
                ("receivables_m", ["Accounts Receivable", "Receivables"]),
            ],
        )

        cashflow_rows = _extract_table(
            cf,
            [
                ("operating_cf_m", ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"]),
                ("capex_m", ["Capital Expenditure"]),
                ("free_cash_flow_m", ["Free Cash Flow"]),
                ("stock_repurchase_m", ["Repurchase Of Capital Stock", "Common Stock Payments"]),
                ("stock_based_comp_m", ["Stock Based Compensation"]),
            ],
        )

        out = {
            "ok": True,
            "symbol": sym,
            "period": per,
            "unit": "USD Millions ($M)",
            "income_statement": income_rows,
            "balance_sheet": balance_rows,
            "cash_flow": cashflow_rows,
        }
        return _cache_set(cache_key, out)
    except Exception as exc:
        return {"ok": False, "symbol": sym, "period": per, "error": str(exc)[:250]}


def get_insider_trades(symbol: str, limit: int = 12) -> dict[str, Any]:
    """Parse recent insider Form 4 buy/sell transactions and compute net insider dollar flow."""
    sym = symbol.upper().strip()
    cache_key = f"insiders:{sym}:{limit}"
    cached = _cache_get(cache_key, ttl=900.0)
    if cached is not None:
        return cached

    try:
        t = yf.Ticker(sym)
        df = t.insider_transactions
        if df is None or df.empty:
            return {"ok": True, "symbol": sym, "count": 0, "net_flow_usd": 0.0, "summary": "近期无公开内部人买卖记录", "transactions": []}

        txs: list[dict[str, Any]] = []
        buy_usd = 0.0
        sell_usd = 0.0

        for _, row in df.head(limit * 2).iterrows():
            text = str(row.get("Text") or row.get("Transaction") or "")
            insider = str(row.get("Insider") or "")
            pos = str(row.get("Position") or "")
            shares = _safe_float(row.get("Shares"))
            val = _safe_float(row.get("Value"))
            dt_raw = row.get("Start Date")
            dt_str = dt_raw.strftime("%Y-%m-%d") if hasattr(dt_raw, "strftime") else str(dt_raw or "")[:10]

            tl = text.lower()
            if "sale" in tl or "sold" in tl:
                action = "减持卖出 (Sale)"
                sell_usd += abs(val)
            elif "purchase" in tl or "buy" in tl or "bought" in tl:
                action = "真金白银买入 (Buy)"
                buy_usd += abs(val)
            elif "gift" in tl or "award" in tl or "grant" in tl or "option" in tl:
                action = "股权激励/赠与/行权"
            else:
                action = text[:30] or "其他申报"

            txs.append(
                {
                    "date": dt_str,
                    "insider": insider,
                    "position": pos,
                    "action": action,
                    "shares": int(shares),
                    "value_usd": round(val, 0),
                }
            )
            if len(txs) >= limit:
                break

        net_usd = buy_usd - sell_usd
        if buy_usd > 0 and buy_usd >= sell_usd:
            sentiment = f"内部人净买入 +${buy_usd/1e6:.2f}M（看涨信号较强）"
        elif sell_usd > 5_000_000 and buy_usd == 0:
            sentiment = f"近期高管密集减持 -${sell_usd/1e6:.2f}M（需结合是否为 10b5-1 计划减持评估）"
        elif sell_usd > 0:
            sentiment = f"内部人净流出 -${abs(net_usd)/1e6:.2f}M（买入 ${buy_usd/1e6:.2f}M vs 卖出 ${sell_usd/1e6:.2f}M）"
        else:
            sentiment = "主要为常规股权激励/行权，无显著公开市场买卖"

        out = {
            "ok": True,
            "symbol": sym,
            "count": len(txs),
            "buy_usd": round(buy_usd, 0),
            "sell_usd": round(sell_usd, 0),
            "net_flow_usd": round(net_usd, 0),
            "summary": sentiment,
            "transactions": txs,
        }
        return _cache_set(cache_key, out)
    except Exception as exc:
        return {"ok": False, "symbol": sym, "error": str(exc)[:250]}


def compare_peers(symbols: list[str]) -> dict[str, Any]:
    """Institutional horizontal Peer Comps Table comparing valuation, growth, margins, FCF & momentum."""
    clean = []
    for s in symbols:
        su = str(s).upper().strip().lstrip("$")
        if su and su not in clean:
            clean.append(su)
    clean = clean[:6]
    if len(clean) < 2:
        return {"ok": False, "error": "请至少提供 2 个标的进行同行横向对比"}

    cache_key = f"comps:{','.join(clean)}"
    cached = _cache_get(cache_key, ttl=300.0)
    if cached is not None:
        return cached

    def _fetch_one(sym: str) -> dict[str, Any]:
        q = get_quote_snapshot(sym)
        c = get_candles(sym, "1D")
        info: dict[str, Any] = {}
        try:
            info = yf.Ticker(sym).info or {}
        except Exception:
            info = {}
        mcap = _safe_float(info.get("marketCap"))
        fcf = _safe_float(info.get("freeCashflow"))
        rev_g = _safe_float(info.get("revenueGrowth")) * 100.0
        op_m = _safe_float(info.get("operatingMargins")) * 100.0
        return {
            "symbol": sym,
            "name": q.get("name", sym),
            "price": q.get("price", 0.0),
            "change_1d_pct": q.get("change_pct", 0.0),
            "market_cap_b": round(mcap / 1e9, 1) if mcap else 0.0,
            "forward_pe": round(_safe_float(info.get("forwardPE")), 1),
            "ev_to_ebitda": round(_safe_float(info.get("enterpriseToEbitda")), 1),
            "revenue_growth_pct": round(rev_g, 1),
            "gross_margin_pct": round(_safe_float(info.get("grossMargins")) * 100.0, 1),
            "operating_margin_pct": round(op_m, 1),
            "fcf_b": round(fcf / 1e9, 2) if fcf else 0.0,
            "fcf_yield_pct": round(fcf / mcap * 100.0, 2) if mcap and fcf else 0.0,
            "rule_of_40": round(rev_g + op_m, 1),
            "rsi14": (c.get("indicators") or {}).get("rsi14", 50.0),
            "hv20_pct": q.get("hv20_pct", 0.0),
        }

    with ThreadPoolExecutor(max_workers=min(len(clean), 6)) as pool:
        rows = list(pool.map(_fetch_one, clean))

    out = {"ok": True, "symbols": clean, "peers": rows}
    return _cache_set(cache_key, out)
