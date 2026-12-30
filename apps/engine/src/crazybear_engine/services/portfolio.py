"""Portfolio-Aware Risk Ledger: Live Mark-to-Market, Beta-Weighted Delta, Greeks & Multi-Scenario Stress Test."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from typing import Any

from ..storage import list_positions
from .market_data import get_quote_snapshot
from .options_quant import bs_price_and_greeks


def _dte_days(expiry: str | None) -> int:
    if not expiry:
        return 30
    try:
        d = datetime.strptime(expiry, "%Y-%m-%d").date()
        return max((d - date.today()).days, 1)
    except Exception:
        return 30


def get_portfolio_risk_summary() -> dict[str, Any]:
    """Evaluate all user positions with live quotes, Black-Scholes option Greeks, Beta-Weighted Delta & Stress Tests."""
    positions = list_positions()
    if not positions:
        return {
            "positions": [],
            "totals": {
                "market_value_usd": 0.0,
                "cost_basis_usd": 0.0,
                "unrealized_pnl_usd": 0.0,
                "unrealized_pnl_pct": 0.0,
                "beta_weighted_spy_delta": 0.0,
                "net_delta_dollars": 0.0,
                "daily_theta_usd": 0.0,
                "net_vega_usd": 0.0,
                "net_gamma_dollars": 0.0,
            },
            "allocation": [],
            "stress_tests": [],
            "has_sample": False,
        }

    unique_syms = sorted(set([p["symbol"].upper() for p in positions] + ["SPY"]))
    with ThreadPoolExecutor(max_workers=6) as pool:
        quotes = {s: q for s, q in zip(unique_syms, pool.map(get_quote_snapshot, unique_syms))}

    spy_price = max(quotes.get("SPY", {}).get("price", 580.0), 1.0)

    enriched: list[dict[str, Any]] = []
    tot_mv = 0.0
    tot_cost = 0.0
    tot_pnl = 0.0
    tot_bw_delta = 0.0
    tot_delta_usd = 0.0
    tot_theta = 0.0
    tot_vega = 0.0
    tot_gamma_usd = 0.0
    alloc_map: dict[str, float] = {"stock": 0.0, "option": 0.0, "commodity": 0.0}

    for p in positions:
        sym = p["symbol"].upper()
        q = quotes.get(sym, {"price": p["avg_cost"], "beta": 1.0, "hv20_pct": 30.0, "change_pct": 0.0})
        spot = q["price"] if q["price"] > 0 else p["avg_cost"]
        beta = q.get("beta", 1.0) or 1.0
        if p["asset_type"] == "commodity" or sym in ("GLD", "SLV", "USO", "UNG", "GC=F", "CL=F"):
            beta = 0.25 if sym in ("GLD", "GC=F") else 0.65

        qty = float(p["quantity"])
        avg_cost = float(p["avg_cost"])

        if p["asset_type"] == "option" and p.get("strike") and p.get("option_type"):
            dte = _dte_days(p.get("expiry"))
            iv = max(q.get("hv20_pct", 32.0) / 100.0 * 1.15, 0.20)
            gr = bs_price_and_greeks(spot, float(p["strike"]), dte / 365.0, iv, str(p["option_type"]))
            mark = float(gr["price"])
            mv = mark * qty * 100.0
            cost = avg_cost * qty * 100.0
            pnl = (mark - avg_cost) * qty * 100.0
            delta_shares = float(gr["delta"]) * qty * 100.0
            delta_usd = delta_shares * spot
            gamma_usd = float(gr["gamma"]) * qty * 100.0 * spot * spot * 0.01
            theta_usd = float(gr["theta"]) * qty * 100.0
            vega_usd = float(gr["vega"]) * qty * 100.0
            bw_delta = (delta_usd * beta) / spy_price
            label = f"{sym} {p.get('expiry', '')} {p['strike']}{'C' if str(p['option_type']).lower().startswith('c') else 'P'}"
        else:
            mark = spot
            mv = mark * qty
            cost = avg_cost * qty
            pnl = (mark - avg_cost) * qty
            delta_shares = qty
            delta_usd = mv
            gamma_usd = 0.0
            theta_usd = 0.0
            vega_usd = 0.0
            bw_delta = (delta_usd * beta) / spy_price
            label = sym

        pnl_pct = (pnl / abs(cost) * 100.0) if abs(cost) > 1e-6 else 0.0
        tot_mv += mv
        tot_cost += cost
        tot_pnl += pnl
        tot_bw_delta += bw_delta
        tot_delta_usd += delta_usd
        tot_theta += theta_usd
        tot_vega += vega_usd
        tot_gamma_usd += gamma_usd
        alloc_map[p["asset_type"]] = alloc_map.get(p["asset_type"], 0.0) + abs(mv)

        enriched.append(
            {
                **p,
                "display_label": label,
                "spot_price": round(spot, 2),
                "mark_price": round(mark, 2),
                "day_change_pct": q.get("change_pct", 0.0),
                "market_value_usd": round(mv, 2),
                "unrealized_pnl_usd": round(pnl, 2),
                "unrealized_pnl_pct": round(pnl_pct, 2),
                "beta": round(beta, 2),
                "beta_weighted_delta": round(bw_delta, 2),
                "delta_usd": round(delta_usd, 2),
                "theta_usd": round(theta_usd, 2),
                "vega_usd": round(vega_usd, 2),
            }
        )

    # Multi-scenario stress tests using full revaluation for options!
    scenarios = [
        {"id": "crash_5", "name": "大盘急跌 -5% + 波动率飙升 (+30% IV)", "spy_shock": -0.05, "iv_shock": 0.30, "comm_shock": 0.015},
        {"id": "crash_10", "name": "宏观黑天鹅 -10% + VIX 暴涨 (+60% IV)", "spy_shock": -0.10, "iv_shock": 0.60, "comm_shock": 0.04},
        {"id": "rally_5", "name": "逼空大涨 +5% + IV 收缩 (-15% IV)", "spy_shock": 0.05, "iv_shock": -0.15, "comm_shock": -0.01},
        {"id": "stagflation", "name": "滞胀/地缘冲突 (股 -4% · 大宗 +8%)", "spy_shock": -0.04, "iv_shock": 0.25, "comm_shock": 0.08},
    ]

    stress_results = []
    for sc in scenarios:
        sc_pnl = 0.0
        for p in enriched:
            sym = p["symbol"].upper()
            q = quotes.get(sym, {"price": p["spot_price"], "hv20_pct": 30.0})
            spot = p["spot_price"]
            is_comm = p["asset_type"] == "commodity" or sym in ("GLD", "SLV", "USO", "UNG", "GC=F", "CL=F")
            asset_shock = sc["comm_shock"] if is_comm else sc["spy_shock"] * p["beta"]
            new_spot = max(spot * (1.0 + asset_shock), 0.01)

            if p["asset_type"] == "option" and p.get("strike") and p.get("option_type"):
                dte = _dte_days(p.get("expiry"))
                iv_old = max(q.get("hv20_pct", 32.0) / 100.0 * 1.15, 0.20)
                iv_new = max(iv_old * (1.0 + sc["iv_shock"]), 0.05)
                new_mark = float(bs_price_and_greeks(new_spot, float(p["strike"]), dte / 365.0, iv_new, str(p["option_type"]))["price"])
                sc_pnl += (new_mark - p["mark_price"]) * float(p["quantity"]) * 100.0
            else:
                sc_pnl += (new_spot - spot) * float(p["quantity"])

        stress_results.append(
            {
                "id": sc["id"],
                "name": sc["name"],
                "estimated_pnl_usd": round(sc_pnl, 2),
                "estimated_pnl_pct": round(sc_pnl / max(abs(tot_mv), 1.0) * 100.0, 2),
            }
        )

    tot_alloc = sum(alloc_map.values()) or 1.0
    allocation = [
        {"type": "stock", "label": "美股正股", "value_usd": round(alloc_map["stock"], 2), "pct": round(alloc_map["stock"] / tot_alloc * 100, 1)},
        {"type": "option", "label": "美股期权", "value_usd": round(alloc_map["option"], 2), "pct": round(alloc_map["option"] / tot_alloc * 100, 1)},
        {"type": "commodity", "label": "大宗商品", "value_usd": round(alloc_map["commodity"], 2), "pct": round(alloc_map["commodity"] / tot_alloc * 100, 1)},
    ]

    return {
        "positions": enriched,
        "spy_price": round(spy_price, 2),
        "has_sample": any(p.get("is_sample") == 1 for p in positions),
        "totals": {
            "market_value_usd": round(tot_mv, 2),
            "cost_basis_usd": round(tot_cost, 2),
            "unrealized_pnl_usd": round(tot_pnl, 2),
            "unrealized_pnl_pct": round(tot_pnl / max(abs(tot_cost), 1.0) * 100.0, 2),
            "beta_weighted_spy_delta": round(tot_bw_delta, 2),
            "net_delta_dollars": round(tot_delta_usd, 2),
            "daily_theta_usd": round(tot_theta, 2),
            "net_vega_usd": round(tot_vega, 2),
            "net_gamma_dollars": round(tot_gamma_usd, 2),
        },
        "allocation": allocation,
        "stress_tests": stress_results,
    }
