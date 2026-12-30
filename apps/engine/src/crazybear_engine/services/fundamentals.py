"""Long-Term Fundamentals: SEC EDGAR Filings (edgartools) with exact citations + Reverse-DCF Engine."""
from __future__ import annotations

import math
from typing import Any

import yfinance as yf
from scipy.optimize import brentq

from ..storage import get_setting, list_theses
from .market_data import _cache_get, _cache_get_or_load, _cache_set, _safe_float, get_quote_snapshot, get_ticker_info


def _sec_filings_via_edgartools(symbol: str, limit: int = 12) -> list[dict[str, Any]]:
    """Fetch official SEC EDGAR filings with exact accession numbers & clickable sec.gov URLs via edgartools (15m cached)."""
    sym = symbol.upper().strip()

    def _load() -> list[dict[str, Any]]:
        try:
            from edgar import Company, set_identity

            keys = get_setting("data_keys", {}) or {}
            identity = keys.get("edgar_identity") or "CrazyBearQuant research@crazybear.local"
            set_identity(identity)

            company = Company(sym)
            filings = company.get_filings(form=["10-K", "10-Q", "8-K", "4"]).head(limit)
            out: list[dict[str, Any]] = []
            for f in filings:
                acc = str(getattr(f, "accession_no", "") or getattr(f, "accession_number", ""))
                url = str(getattr(f, "filing_url", "") or getattr(f, "homepage_url", ""))
                form = str(getattr(f, "form", ""))
                fdate = str(getattr(f, "filing_date", ""))
                desc = str(getattr(f, "primary_doc_description", "") or form)
                out.append(
                    {
                        "form": form,
                        "filing_date": fdate,
                        "accession_no": acc,
                        "description": desc,
                        "url": url,
                        "citation": f"SEC {form} ({fdate}) #{acc[-10:] if acc else 'EDGAR'}",
                    }
                )
            return out
        except Exception:
            return []

    return _cache_get_or_load(f"sec_filings:{sym}:{limit}", ttl=900.0, loader=_load)


def compute_reverse_dcf(
    market_cap: float,
    free_cash_flow: float,
    net_debt: float = 0.0,
    wacc: float = 0.095,
    terminal_growth: float = 0.03,
    years: int = 10,
) -> dict[str, Any]:
    """Solve for the implied 10-year FCF CAGR required to justify current Enterprise Value (Reverse-DCF)."""
    ev = max(market_cap + net_debt, 1.0)
    if free_cash_flow <= 0 or wacc <= terminal_growth:
        return {
            "valid": False,
            "enterprise_value_b": round(ev / 1e9, 2),
            "fcf_b": round(free_cash_flow / 1e9, 2),
            "implied_fcf_cagr_pct": None,
            "fcf_yield_pct": round(free_cash_flow / max(market_cap, 1.0) * 100.0, 2),
            "wacc_pct": round(wacc * 100.0, 2),
            "terminal_growth_pct": round(terminal_growth * 100.0, 2),
            "note": "自由现金流为负或非股权标的，不适用标准 Reverse-DCF",
        }

    def dcf_ev(g: float) -> float:
        pv = 0.0
        cf = free_cash_flow
        for yr in range(1, years + 1):
            cf = cf * (1.0 + g)
            pv += cf / ((1.0 + wacc) ** yr)
        tv = cf * (1.0 + terminal_growth) / (wacc - terminal_growth)
        pv += tv / ((1.0 + wacc) ** years)
        return pv

    implied_g: float | None = None
    try:
        implied_g = brentq(lambda g: dcf_ev(g) - ev, -0.35, 0.85)
    except Exception:
        implied_g = None

    # Build sensitivity matrix (WACC vs Growth -> Fair EV / Current EV ratio)
    wacc_grid = [round(wacc - 0.015, 3), round(wacc, 3), round(wacc + 0.015, 3)]
    g_grid = [0.05, 0.10, 0.15, 0.20, 0.25]
    sensitivity = []
    for w in wacc_grid:
        row_vals = []
        for g in g_grid:
            pv = 0.0
            cf = free_cash_flow
            for yr in range(1, years + 1):
                cf *= 1.0 + g
                pv += cf / ((1.0 + w) ** yr)
            tv = cf * (1.0 + terminal_growth) / max(w - terminal_growth, 0.01)
            fair_ev = pv + tv / ((1.0 + w) ** years)
            upside_pct = round((fair_ev - ev) / ev * 100.0, 1)
            row_vals.append({"growth_pct": int(g * 100), "upside_pct": upside_pct})
        sensitivity.append({"wacc_pct": round(w * 100, 1), "cells": row_vals})

    implied_pct = round(implied_g * 100.0, 2) if implied_g is not None else None
    verdict = "估值合理区"
    if implied_pct is not None:
        if implied_pct > 22:
            verdict = f"高预期定价（市场隐含未来10年 FCF 年化增速 {implied_pct}%，容错空间较窄）"
        elif implied_pct < 8:
            verdict = f"低预期/价值区（市场仅隐含 {implied_pct}% FCF 年化增速，具备安全边际）"
        else:
            verdict = f"成长预期均衡（市场隐含未来10年 FCF 年化增速 {implied_pct}%）"

    return {
        "valid": True,
        "enterprise_value_b": round(ev / 1e9, 2),
        "fcf_b": round(free_cash_flow / 1e9, 2),
        "fcf_yield_pct": round(free_cash_flow / max(market_cap, 1.0) * 100.0, 2),
        "implied_fcf_cagr_pct": implied_pct,
        "wacc_pct": round(wacc * 100.0, 2),
        "terminal_growth_pct": round(terminal_growth * 100.0, 2),
        "verdict": verdict,
        "sensitivity": sensitivity,
    }


def get_fundamentals_dossier(symbol: str, wacc_pct: float = 9.5, terminal_growth_pct: float = 3.0) -> dict[str, Any]:
    sym = symbol.upper().strip()
    cache_key = f"fundamentals:{sym}:{wacc_pct}:{terminal_growth_pct}"
    cached = _cache_get(cache_key, ttl=300.0)
    if cached is not None:
        # Always attach fresh theses from SQLite
        cached["theses"] = list_theses(sym)
        return cached

    quote = get_quote_snapshot(sym)
    info = get_ticker_info(sym)

    is_equity = quote.get("quote_type") == "EQUITY" and "=F" not in sym and not sym.startswith("^")
    market_cap = _safe_float(info.get("marketCap"))
    total_debt = _safe_float(info.get("totalDebt"))
    total_cash = _safe_float(info.get("totalCash"))
    net_debt = total_debt - total_cash
    fcf = _safe_float(info.get("freeCashflow"))
    revenue = _safe_float(info.get("totalRevenue"))
    ebitda = _safe_float(info.get("ebitda"))

    metrics = {
        "market_cap_b": round(market_cap / 1e9, 2) if market_cap else 0.0,
        "enterprise_value_b": round((market_cap + net_debt) / 1e9, 2) if market_cap else 0.0,
        "revenue_b": round(revenue / 1e9, 2) if revenue else 0.0,
        "revenue_growth_pct": round(_safe_float(info.get("revenueGrowth")) * 100.0, 2),
        "earnings_growth_pct": round(_safe_float(info.get("earningsGrowth")) * 100.0, 2),
        "gross_margin_pct": round(_safe_float(info.get("grossMargins")) * 100.0, 2),
        "operating_margin_pct": round(_safe_float(info.get("operatingMargins")) * 100.0, 2),
        "profit_margin_pct": round(_safe_float(info.get("profitMargins")) * 100.0, 2),
        "roe_pct": round(_safe_float(info.get("returnOnEquity")) * 100.0, 2),
        "fcf_b": round(fcf / 1e9, 2) if fcf else 0.0,
        "ebitda_b": round(ebitda / 1e9, 2) if ebitda else 0.0,
        "trailing_pe": round(_safe_float(info.get("trailingPE")), 2),
        "forward_pe": round(_safe_float(info.get("forwardPE")), 2),
        "ev_to_ebitda": round(_safe_float(info.get("enterpriseToEbitda")), 2),
        "price_to_sales": round(_safe_float(info.get("priceToSalesTrailing12Months")), 2),
        "debt_to_equity": round(_safe_float(info.get("debtToEquity")), 2),
        "cash_b": round(total_cash / 1e9, 2) if total_cash else 0.0,
        "debt_b": round(total_debt / 1e9, 2) if total_debt else 0.0,
        "target_mean_price": round(_safe_float(info.get("targetMeanPrice")), 2),
        "analyst_recommendation": str(info.get("recommendationKey") or "N/A").upper(),
        "short_percent_of_float": round(_safe_float(info.get("shortPercentOfFloat")) * 100.0, 2),
    }

    reverse_dcf = compute_reverse_dcf(
        market_cap=market_cap,
        free_cash_flow=fcf,
        net_debt=net_debt,
        wacc=wacc_pct / 100.0,
        terminal_growth=terminal_growth_pct / 100.0,
    )

    filings = _sec_filings_via_edgartools(sym, limit=10) if is_equity else []

    out = {
        "symbol": sym,
        "name": quote["name"],
        "sector": quote["sector"],
        "industry": quote["industry"],
        "is_equity": is_equity,
        "price": quote["price"],
        "metrics": metrics,
        "reverse_dcf": reverse_dcf,
        "filings": filings,
        "theses": list_theses(sym),
    }
    return _cache_set(cache_key, out)
