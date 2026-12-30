"""Deterministic Options Quant Kernel: Black-Scholes Greeks, Dealer GEX/DEX, 3D IV Surface, UOA & Multi-Leg Simulator."""
from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf
from scipy.stats import norm

from .market_data import _cache_get, _cache_get_or_load, _cache_set, _safe_float, get_quote_snapshot

RISK_FREE_DEFAULT = 0.043


def bs_price_and_greeks(
    spot: np.ndarray | float,
    strike: np.ndarray | float,
    t_years: np.ndarray | float,
    sigma: np.ndarray | float,
    opt_type: str = "call",
    r: float = RISK_FREE_DEFAULT,
) -> dict[str, Any]:
    """Vectorized Black-Scholes pricing + 1st & 2nd order Greeks (Delta, Gamma, Theta/day, Vega/1%, Vanna)."""
    S = np.asarray(spot, dtype=float)
    K = np.maximum(np.asarray(strike, dtype=float), 1e-6)
    T = np.maximum(np.asarray(t_years, dtype=float), 1e-6)
    v = np.maximum(np.asarray(sigma, dtype=float), 0.01)
    is_call = opt_type.lower().startswith("c")

    sqrt_t = np.sqrt(T)
    d1 = (np.log(np.maximum(S, 1e-6) / K) + (r + 0.5 * v * v) * T) / (v * sqrt_t)
    d2 = d1 - v * sqrt_t

    pdf_d1 = norm.pdf(d1)
    cdf_d1 = norm.cdf(d1)
    cdf_d2 = norm.cdf(d2)
    disc = np.exp(-r * T)

    if is_call:
        price = S * cdf_d1 - K * disc * cdf_d2
        delta = cdf_d1
        theta_annual = -(S * pdf_d1 * v) / (2 * sqrt_t) - r * K * disc * cdf_d2
    else:
        price = K * disc * norm.cdf(-d2) - S * norm.cdf(-d1)
        delta = cdf_d1 - 1.0
        theta_annual = -(S * pdf_d1 * v) / (2 * sqrt_t) + r * K * disc * norm.cdf(-d2)

    gamma = pdf_d1 / (np.maximum(S, 1e-6) * v * sqrt_t)
    vega = S * pdf_d1 * sqrt_t / 100.0  # per 1% IV change
    theta = theta_annual / 365.0  # per calendar day
    vanna = -pdf_d1 * d2 / v

    return {
        "price": price,
        "delta": delta,
        "gamma": gamma,
        "theta": theta,
        "vega": vega,
        "vanna": vanna,
    }


def _dte_from_str(exp_str: str) -> int:
    try:
        dt = datetime.strptime(exp_str, "%Y-%m-%d").date()
        return max((dt - date.today()).days, 1)
    except Exception:
        return 30


def _resolve_options_symbol(symbol: str) -> tuple[str, str | None]:
    """Map futures/indices without Yahoo options to their liquid US ETF proxy for options analytics."""
    sym = symbol.upper().strip()
    proxy_map = {
        "^GSPC": "SPY",
        "^NDX": "QQQ",
        "GC=F": "GLD",
        "SI=F": "SLV",
        "CL=F": "USO",
        "NG=F": "UNG",
        "HG=F": "COPX",
        "BTC-USD": "IBIT",
    }
    if sym in proxy_map:
        return proxy_map[sym], f"标的 {sym} 自动映射至高流动性期权代理 ETF: {proxy_map[sym]}"
    return sym, None


def get_options_intelligence(symbol: str, max_expiries: int = 5) -> dict[str, Any]:
    """Pull live option chains -> compute Dealer GEX, DEX, Zero-Gamma Flip, Walls, 3D IV Surface & UOA."""
    opt_sym, proxy_note = _resolve_options_symbol(symbol)
    cache_key = f"options_intel:{opt_sym}:{max_expiries}"
    cached = _cache_get(cache_key, ttl=120.0)
    if cached is not None:
        return cached

    quote = get_quote_snapshot(opt_sym)
    spot = quote["price"]
    if spot <= 0:
        return {"symbol": opt_sym, "proxy_note": proxy_note, "error": "无法获取有效标的价格"}

    ticker = yf.Ticker(opt_sym)
    try:
        expiries = list(ticker.options or [])
    except Exception as exc:
        return {"symbol": opt_sym, "proxy_note": proxy_note, "spot": spot, "error": f"暂无期权链数据: {exc}"}

    if not expiries:
        return {"symbol": opt_sym, "proxy_note": proxy_note, "spot": spot, "error": f"{opt_sym} 暂无可用期权链"}

    # Pick diverse expiries spanning short (weekly) to medium-term (monthly/quarterly)
    if len(expiries) <= max_expiries:
        selected_exps = expiries
    else:
        idxs = sorted(set([0, 1, min(2, len(expiries) - 1), min(4, len(expiries) - 1), min(7, len(expiries) - 1)]))
        selected_exps = [expiries[i] for i in idxs[:max_expiries]]

    all_rows: list[dict[str, Any]] = []
    term_structure: list[dict[str, Any]] = []
    uoa_candidates: list[dict[str, Any]] = []
    nearest_expected_move_pct = 0.0

    low_bound = spot * 0.78
    high_bound = spot * 1.22
    fallback_iv = max(quote.get("hv20_pct", 30.0) / 100.0, 0.25)

    # Fetch all selected expiry option chains in parallel instead of serial HTTP round-trips!
    def _fetch_exp_chain(exp_str: str):
        try:
            return exp_str, yf.Ticker(opt_sym).option_chain(exp_str)
        except Exception:
            return exp_str, None

    with ThreadPoolExecutor(max_workers=min(5, len(selected_exps))) as pool:
        chains_by_exp = list(pool.map(_fetch_exp_chain, selected_exps))

    for exp_idx, (exp, chain) in enumerate(chains_by_exp):
        if chain is None:
            continue
        dte = _dte_from_str(exp)
        t_years = max(dte / 365.0, 1 / 365.0)

        exp_atm_ivs: list[float] = []
        atm_call_mid = 0.0
        atm_put_mid = 0.0
        min_call_dist = 1e9
        min_put_dist = 1e9

        for opt_type, df in (("call", chain.calls), ("put", chain.puts)):
            if df is None or df.empty:
                continue
            strikes_raw = pd.to_numeric(df["strike"], errors="coerce")
            mask = (strikes_raw >= low_bound) & (strikes_raw <= high_bound)
            sub = df.loc[mask]
            if sub.empty:
                continue

            strikes = pd.to_numeric(sub["strike"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
            ois = pd.to_numeric(sub["openInterest"], errors="coerce").fillna(0).to_numpy(dtype=int)
            vols = pd.to_numeric(sub["volume"], errors="coerce").fillna(0).to_numpy(dtype=int)
            ivs = pd.to_numeric(sub["impliedVolatility"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
            ivs = np.where((ivs <= 0.01) | (ivs > 4.0), fallback_iv, ivs)

            bids = pd.to_numeric(sub["bid"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
            asks = pd.to_numeric(sub["ask"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
            lasts = pd.to_numeric(sub["lastPrice"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
            mids = np.where((bids > 0) & (asks > 0), (bids + asks) * 0.5, lasts)

            # Single vectorized Black-Scholes pass over all strikes in this expiry!
            greeks = bs_price_and_greeks(spot, strikes, t_years, ivs, opt_type)
            gammas = np.asarray(greeks["gamma"], dtype=float)
            deltas = np.asarray(greeks["delta"], dtype=float)
            vannas = np.asarray(greeks["vanna"], dtype=float)

            sign = 1.0 if opt_type == "call" else -1.0
            gex_ms = (sign * gammas * ois * 100.0 * spot * spot * 0.01) / 1e6
            dex_ms = (sign * np.abs(deltas) * ois * 100.0 * spot) / 1e6
            dists = np.abs(strikes - spot)
            notionals = vols * mids * 100.0
            opt_upper = opt_type.upper()
            sent_label = "看涨扫单" if opt_type == "call" else "看跌保护/押注"

            for i in range(len(strikes)):
                st = float(strikes[i])
                oi = int(ois[i])
                vol = int(vols[i])
                iv = float(ivs[i])
                mid = float(mids[i])
                dist = float(dists[i])
                notional = float(notionals[i])

                all_rows.append(
                    {
                        "expiry": exp,
                        "dte": dte,
                        "type": opt_type,
                        "strike": round(st, 2),
                        "oi": oi,
                        "volume": vol,
                        "iv": iv,
                        "mid": round(mid, 2),
                        "delta": round(float(deltas[i]), 3),
                        "gamma": float(gammas[i]),
                        "vanna": float(vannas[i]),
                        "gex_m": float(gex_ms[i]),
                        "dex_m": float(dex_ms[i]),
                    }
                )

                if dist / spot < 0.035 and (oi > 10 or vol > 10):
                    exp_atm_ivs.append(iv * 100.0)
                if opt_type == "call" and dist < min_call_dist and mid > 0:
                    min_call_dist = dist
                    atm_call_mid = mid
                if opt_type == "put" and dist < min_put_dist and mid > 0:
                    min_put_dist = dist
                    atm_put_mid = mid

                if vol >= 150 and notional >= 50_000 and (oi == 0 or vol / max(oi, 1) >= 1.2):
                    uoa_candidates.append(
                        {
                            "symbol": opt_sym,
                            "expiry": exp,
                            "dte": dte,
                            "type": opt_upper,
                            "strike": round(st, 2),
                            "volume": vol,
                            "oi": oi,
                            "vol_oi_ratio": round(vol / max(oi, 1), 2),
                            "iv_pct": round(iv * 100.0, 1),
                            "mid": round(mid, 2),
                            "notional_usd": round(notional, 0),
                            "sentiment": sent_label,
                        }
                    )

        atm_iv_pct = float(np.median(exp_atm_ivs)) if exp_atm_ivs else quote.get("hv20_pct", 25.0)
        if exp_idx == 0 and spot > 0:
            straddle = atm_call_mid + atm_put_mid
            nearest_expected_move_pct = round((straddle * 0.85 / spot) * 100.0, 2) if straddle > 0 else round(
                atm_iv_pct * math.sqrt(dte / 365.0), 2
            )

        term_structure.append(
            {
                "expiry": exp,
                "dte": dte,
                "atm_iv_pct": round(atm_iv_pct, 2),
            }
        )

    if not all_rows:
        return {"symbol": opt_sym, "proxy_note": proxy_note, "spot": spot, "error": "未能解析到期权合约数据"}

    df_all = pd.DataFrame(all_rows)

    # Aggregate GEX by strike
    strike_grp = (
        df_all.groupby("strike")
        .apply(
            lambda g: pd.Series(
                {
                    "call_gex_m": g.loc[g["type"] == "call", "gex_m"].sum(),
                    "put_gex_m": g.loc[g["type"] == "put", "gex_m"].sum(),
                    "net_gex_m": g["gex_m"].sum(),
                    "call_oi": int(g.loc[g["type"] == "call", "oi"].sum()),
                    "put_oi": int(g.loc[g["type"] == "put", "oi"].sum()),
                    "call_vol": int(g.loc[g["type"] == "call", "volume"].sum()),
                    "put_vol": int(g.loc[g["type"] == "put", "volume"].sum()),
                }
            ),
            include_groups=False,
        )
        .reset_index()
        .sort_values("strike")
    )

    # Keep focused ±14% around spot for sharp visual clarity (max ~36 strikes)
    focused = strike_grp[(strike_grp["strike"] >= spot * 0.86) & (strike_grp["strike"] <= spot * 1.14)]
    if len(focused) < 10:
        focused = strike_grp

    call_wall_row = strike_grp.loc[strike_grp["call_gex_m"].idxmax()]
    put_wall_row = strike_grp.loc[strike_grp["put_gex_m"].idxmin()]
    call_wall = float(call_wall_row["strike"])
    put_wall = float(put_wall_row["strike"])
    net_gex_total = float(strike_grp["net_gex_m"].sum())

    # Calculate Zero-Gamma Flip level across a spot grid
    spot_grid = np.linspace(spot * 0.88, spot * 1.12, 41)
    net_gex_curve = []
    # Use top 120 OI contracts for fast exact gamma flip computation
    top_oi = df_all.nlargest(min(150, len(df_all)), "oi")
    for s_test in spot_grid:
        g_sum = 0.0
        for _, r_c in top_oi.iterrows():
            gr = bs_price_and_greeks(float(s_test), float(r_c["strike"]), max(r_c["dte"] / 365.0, 1 / 365.0), float(r_c["iv"]), r_c["type"])
            sgn = 1.0 if r_c["type"] == "call" else -1.0
            g_sum += sgn * float(gr["gamma"]) * float(r_c["oi"]) * 100.0 * s_test * s_test * 0.01 / 1e6
        net_gex_curve.append((float(s_test), g_sum))

    gamma_flip = spot
    for i in range(len(net_gex_curve) - 1):
        s0, g0 = net_gex_curve[i]
        s1, g1 = net_gex_curve[i + 1]
        if (g0 <= 0 <= g1) or (g0 >= 0 >= g1):
            frac = abs(g0) / max(abs(g0) + abs(g1), 1e-9)
            gamma_flip = s0 + frac * (s1 - s0)
            break

    # Max Pain for nearest expiry
    nearest_df = df_all[df_all["expiry"] == selected_exps[0]]
    unique_strikes = sorted(nearest_df["strike"].unique())
    max_pain = spot
    min_pain_val = float("inf")
    for k_test in unique_strikes:
        c_df = nearest_df[nearest_df["type"] == "call"]
        p_df = nearest_df[nearest_df["type"] == "put"]
        pain = float(np.sum(np.maximum(k_test - c_df["strike"], 0) * c_df["oi"])) + float(
            np.sum(np.maximum(p_df["strike"] - k_test, 0) * p_df["oi"])
        )
        if pain < min_pain_val:
            min_pain_val = pain
            max_pain = float(k_test)

    # Ratios & 25-delta Skew
    total_call_oi = int(df_all.loc[df_all["type"] == "call", "oi"].sum())
    total_put_oi = int(df_all.loc[df_all["type"] == "put", "oi"].sum())
    total_call_vol = int(df_all.loc[df_all["type"] == "call", "volume"].sum())
    total_put_vol = int(df_all.loc[df_all["type"] == "put", "volume"].sum())
    pc_oi_ratio = round(total_put_oi / max(total_call_oi, 1), 2)
    pc_vol_ratio = round(total_put_vol / max(total_call_vol, 1), 2)

    # 25-delta skew on nearest expiry with >=7 DTE
    skew_df = df_all[df_all["dte"] >= 7]
    if skew_df.empty:
        skew_df = df_all
    skew_exp = skew_df["expiry"].iloc[0]
    sk = skew_df[skew_df["expiry"] == skew_exp]
    put_25 = sk[(sk["type"] == "put")].assign(dd=(sk["delta"] + 0.25).abs()).nsmallest(1, "dd")
    call_25 = sk[(sk["type"] == "call")].assign(dd=(sk["delta"] - 0.25).abs()).nsmallest(1, "dd")
    skew_25d = 0.0
    if not put_25.empty and not call_25.empty:
        skew_25d = round((float(put_25["iv"].iloc[0]) - float(call_25["iv"].iloc[0])) * 100.0, 2)

    # Build 3D IV Surface grid for WebGL ECharts-GL
    moneyness_grid = np.linspace(0.88, 1.12, 13)
    strike_labels = [round(spot * m, 1) for m in moneyness_grid]
    exp_labels = [f"{ts['expiry'][5:]} ({ts['dte']}d)" for ts in term_structure]
    surface_points: list[list[float]] = []

    for e_idx, exp in enumerate(selected_exps):
        sub = df_all[df_all["expiry"] == exp].copy()
        # Use OTM options (puts below spot, calls above spot) for clean volatility smile
        otm = sub[((sub["type"] == "put") & (sub["strike"] <= spot)) | ((sub["type"] == "call") & (sub["strike"] >= spot))]
        if len(otm) < 4:
            otm = sub
        otm_grp = otm.groupby("strike")["iv"].median().sort_index()
        atm_fallback = term_structure[e_idx]["atm_iv_pct"] if e_idx < len(term_structure) else 30.0
        for s_idx, st_val in enumerate(strike_labels):
            if len(otm_grp) >= 2:
                iv_interp = float(np.interp(st_val, otm_grp.index.values, otm_grp.values * 100.0))
            else:
                iv_interp = atm_fallback
            iv_interp = float(np.clip(iv_interp, 5.0, 200.0))
            surface_points.append([e_idx, s_idx, round(iv_interp, 2)])

    # Regime assessment
    gex_regime = "正 Gamma 稳定/均值回归区" if spot >= gamma_flip else "负 Gamma 放大波动/单边加速区"
    atm_iv_front = term_structure[0]["atm_iv_pct"] if term_structure else 25.0
    atm_iv_back = term_structure[-1]["atm_iv_pct"] if len(term_structure) > 1 else atm_iv_front
    iv_term_state = "倒挂 (Backwardation · 近期事件高溢价)" if atm_iv_front > atm_iv_back + 2.0 else "正常升水 (Contango)"

    uoa_sorted = sorted(uoa_candidates, key=lambda x: x["notional_usd"], reverse=True)[:12]

    gex_profile = [
        {
            "strike": round(float(r["strike"]), 2),
            "call_gex_m": round(float(r["call_gex_m"]), 3),
            "put_gex_m": round(float(r["put_gex_m"]), 3),
            "net_gex_m": round(float(r["net_gex_m"]), 3),
            "call_oi": int(r["call_oi"]),
            "put_oi": int(r["put_oi"]),
        }
        for _, r in focused.iterrows()
    ]

    result = {
        "symbol": opt_sym,
        "requested_symbol": symbol.upper(),
        "proxy_note": proxy_note,
        "spot": round(float(spot), 2),
        "hv20_pct": round(float(quote.get("hv20_pct", 0.0)), 2),
        "expiries": selected_exps,
        "summary": {
            "call_wall": round(float(call_wall), 2),
            "put_wall": round(float(put_wall), 2),
            "gamma_flip": round(float(gamma_flip), 2),
            "max_pain": round(float(max_pain), 2),
            "net_gex_m": round(float(net_gex_total), 2),
            "gex_regime": gex_regime,
            "atm_iv_pct": round(float(atm_iv_front), 2),
            "iv_hv_spread": round(float(atm_iv_front - quote.get("hv20_pct", 0.0)), 2),
            "iv_term_state": iv_term_state,
            "skew_25d_pct": round(float(skew_25d), 2),
            "expected_move_pct": round(float(nearest_expected_move_pct), 2),
            "expected_move_usd": round(float(spot * nearest_expected_move_pct / 100.0), 2),
            "pc_oi_ratio": float(pc_oi_ratio),
            "pc_vol_ratio": float(pc_vol_ratio),
        },
        "gex_profile": gex_profile,
        "term_structure": term_structure,
        "iv_surface": {
            "expiries": exp_labels,
            "strikes": strike_labels,
            "points": surface_points,
        },
        "uoa": uoa_sorted,
        "presets": _build_strategy_presets(spot, atm_iv_front / 100.0, call_wall, put_wall),
    }
    return _cache_set(cache_key, result)


def _round_strike(val: float, spot: float) -> float:
    step = 0.5 if spot < 25 else (1.0 if spot < 100 else (2.5 if spot < 250 else 5.0))
    return round(round(val / step) * step, 2)


def _build_strategy_presets(spot: float, atm_iv: float, call_wall: float, put_wall: float) -> list[dict[str, Any]]:
    k_atm = _round_strike(spot, spot)
    k_up = _round_strike(max(spot * 1.05, call_wall), spot)
    k_dn = _round_strike(min(spot * 0.95, put_wall), spot)
    k_up2 = _round_strike(k_up * 1.04, spot)
    k_dn2 = _round_strike(k_dn * 0.96, spot)
    k_deep = _round_strike(spot * 0.80, spot)

    def _px(k: float, dte: int, typ: str) -> float:
        return round(float(bs_price_and_greeks(spot, k, dte / 365.0, atm_iv, typ)["price"]), 2)

    return [
        {
            "id": "bull_call_spread",
            "name": "牛市看涨价差 (Bull Call Spread)",
            "horizon": "短/中线看涨",
            "legs": [
                {"type": "call", "side": "long", "strike": k_atm, "dte": 30, "iv": round(atm_iv * 100, 1), "qty": 1, "premium": _px(k_atm, 30, "call")},
                {"type": "call", "side": "short", "strike": k_up, "dte": 30, "iv": round(atm_iv * 100, 1), "qty": 1, "premium": _px(k_up, 30, "call")},
            ],
        },
        {
            "id": "iron_condor",
            "name": "铁鹰收租 (Iron Condor · 夹在 GEX 墙内)",
            "horizon": "短线正 Gamma 震荡",
            "legs": [
                {"type": "put", "side": "short", "strike": k_dn, "dte": 21, "iv": round(atm_iv * 100, 1), "qty": 1, "premium": _px(k_dn, 21, "put")},
                {"type": "put", "side": "long", "strike": k_dn2, "dte": 21, "iv": round(atm_iv * 100, 1), "qty": 1, "premium": _px(k_dn2, 21, "put")},
                {"type": "call", "side": "short", "strike": k_up, "dte": 21, "iv": round(atm_iv * 100, 1), "qty": 1, "premium": _px(k_up, 21, "call")},
                {"type": "call", "side": "long", "strike": k_up2, "dte": 21, "iv": round(atm_iv * 100, 1), "qty": 1, "premium": _px(k_up2, 21, "call")},
            ],
        },
        {
            "id": "cash_secured_put",
            "name": "Put Wall 卖 Put 低吸 (CSP)",
            "horizon": "中线接货收租",
            "legs": [
                {"type": "put", "side": "short", "strike": k_dn, "dte": 35, "iv": round(atm_iv * 100, 1), "qty": 1, "premium": _px(k_dn, 35, "put")},
            ],
        },
        {
            "id": "long_straddle",
            "name": "事件突破双买 (Long Straddle)",
            "horizon": "负 Gamma / 财报博弈",
            "legs": [
                {"type": "call", "side": "long", "strike": k_atm, "dte": 14, "iv": round(atm_iv * 100, 1), "qty": 1, "premium": _px(k_atm, 14, "call")},
                {"type": "put", "side": "long", "strike": k_atm, "dte": 14, "iv": round(atm_iv * 100, 1), "qty": 1, "premium": _px(k_atm, 14, "put")},
            ],
        },
        {
            "id": "pmcc_leaps",
            "name": "长线 LEAPS 穷人备兑 (PMCC)",
            "horizon": "长线资金效率替代",
            "legs": [
                {"type": "call", "side": "long", "strike": k_deep, "dte": 240, "iv": round(atm_iv * 95, 1), "qty": 1, "premium": _px(k_deep, 240, "call")},
                {"type": "call", "side": "short", "strike": k_up, "dte": 30, "iv": round(atm_iv * 100, 1), "qty": 1, "premium": _px(k_up, 30, "call")},
            ],
        },
    ]


def simulate_options_strategy(
    spot: float,
    legs: list[dict[str, Any]],
    dte_elapsed: float = 0.0,
    iv_shift_pct: float = 0.0,
    spot_range_pct: float = 0.25,
) -> dict[str, Any]:
    """Exact multi-leg options PnL simulator with T+N curve, Expiry curve, Greeks, Breakevens & PoP."""
    if spot <= 0 or not legs:
        return {"error": "请提供有效的标的价格与期权腿配置"}

    prices = np.linspace(spot * (1.0 - spot_range_pct), spot * (1.0 + spot_range_pct), 121)
    expiry_pnl = np.zeros_like(prices)
    dynamic_pnl = np.zeros_like(prices)

    net_cost_usd = 0.0
    agg_delta = 0.0
    agg_gamma = 0.0
    agg_theta = 0.0
    agg_vega = 0.0
    min_dte = min(max(float(l.get("dte", 30)), 1.0) for l in legs)
    avg_iv = float(np.mean([max(float(l.get("iv", 30.0)), 5.0) / 100.0 for l in legs]))

    enriched_legs = []
    for leg in legs:
        opt_type = str(leg.get("type", "call")).lower()
        side = str(leg.get("side", "long")).lower()
        mult = 1.0 if side == "long" else -1.0
        strike = float(leg["strike"])
        dte = max(float(leg.get("dte", 30)), 1.0)
        iv_init = max(float(leg.get("iv", 30.0)) / 100.0, 0.05)
        qty = int(leg.get("qty", 1))

        # Auto-price premium if missing or zero
        entry_premium = float(leg.get("premium") or 0.0)
        if entry_premium <= 0:
            entry_premium = float(bs_price_and_greeks(spot, strike, dte / 365.0, iv_init, opt_type)["price"])

        net_cost_usd += mult * entry_premium * qty * 100.0

        # Current/shifted Greeks at current spot with iv_shift & dte_elapsed
        rem_dte_now = max(dte - dte_elapsed, 0.05)
        iv_now = max(iv_init * (1.0 + iv_shift_pct / 100.0), 0.03)
        g_now = bs_price_and_greeks(spot, strike, rem_dte_now / 365.0, iv_now, opt_type)
        agg_delta += mult * float(g_now["delta"]) * qty * 100.0
        agg_gamma += mult * float(g_now["gamma"]) * qty * 100.0
        agg_theta += mult * float(g_now["theta"]) * qty * 100.0
        agg_vega += mult * float(g_now["vega"]) * qty * 100.0

        # Dynamic T+N curve across spot grid
        g_grid = bs_price_and_greeks(prices, strike, rem_dte_now / 365.0, iv_now, opt_type)
        dynamic_pnl += mult * (g_grid["price"] - entry_premium) * qty * 100.0

        # At nearest leg expiration (handles calendar/diagonal accurately using remaining time!)
        rem_at_min_exp = max(dte - min_dte, 0.0)
        if rem_at_min_exp <= 0.05:
            intrinsic = np.maximum(prices - strike, 0.0) if opt_type == "call" else np.maximum(strike - prices, 0.0)
            expiry_pnl += mult * (intrinsic - entry_premium) * qty * 100.0
        else:
            g_exp = bs_price_and_greeks(prices, strike, rem_at_min_exp / 365.0, iv_now, opt_type)
            expiry_pnl += mult * (g_exp["price"] - entry_premium) * qty * 100.0

        enriched_legs.append(
            {
                **leg,
                "premium": round(entry_premium, 2),
                "current_value": round(float(g_now["price"]), 2),
                "delta": round(mult * float(g_now["delta"]) * qty * 100.0, 2),
                "theta": round(mult * float(g_now["theta"]) * qty * 100.0, 2),
                "vega": round(mult * float(g_now["vega"]) * qty * 100.0, 2),
            }
        )

    # Breakevens on expiry curve
    breakevens: list[float] = []
    for i in range(len(prices) - 1):
        y0, y1 = float(expiry_pnl[i]), float(expiry_pnl[i + 1])
        if (y0 <= 0 < y1) or (y0 >= 0 > y1):
            frac = abs(y0) / max(abs(y0) + abs(y1), 1e-9)
            breakevens.append(round(float(prices[i] + frac * (prices[i + 1] - prices[i])), 2))

    # Probability of Profit & Expected Value using Log-Normal terminal distribution at min_dte
    t_eval = min_dte / 365.0
    rng = np.random.default_rng(42)
    z = rng.standard_normal(8000)
    st_samples = spot * np.exp((RISK_FREE_DEFAULT - 0.5 * avg_iv * avg_iv) * t_eval + avg_iv * math.sqrt(t_eval) * z)
    mc_pnl = np.zeros_like(st_samples)
    for leg in enriched_legs:
        opt_type = str(leg["type"]).lower()
        mult = 1.0 if str(leg["side"]).lower() == "long" else -1.0
        strike = float(leg["strike"])
        rem = max(float(leg.get("dte", 30)) - min_dte, 0.0)
        entry_p = float(leg["premium"])
        qty = int(leg.get("qty", 1))
        if rem <= 0.05:
            val = np.maximum(st_samples - strike, 0.0) if opt_type == "call" else np.maximum(strike - st_samples, 0.0)
        else:
            iv_leg = max(float(leg.get("iv", 30.0)) / 100.0, 0.05)
            val = bs_price_and_greeks(st_samples, strike, rem / 365.0, iv_leg, opt_type)["price"]
        mc_pnl += mult * (val - entry_p) * qty * 100.0

    pop_pct = round(float(np.mean(mc_pnl > 0) * 100.0), 1)
    ev_usd = round(float(np.mean(mc_pnl)), 2)

    # Check if PnL at spot right now under dte_elapsed & iv_shift
    idx_spot = int(np.argmin(np.abs(prices - spot)))
    pnl_at_spot_now = round(float(dynamic_pnl[idx_spot]), 2)

    return {
        "spot": round(spot, 2),
        "dte_elapsed": dte_elapsed,
        "iv_shift_pct": iv_shift_pct,
        "net_debit_credit_usd": round(net_cost_usd, 2),
        "max_profit_usd": round(float(np.max(expiry_pnl)), 2),
        "max_loss_usd": round(float(np.min(expiry_pnl)), 2),
        "pnl_at_spot_now_usd": pnl_at_spot_now,
        "breakevens": breakevens,
        "pop_pct": pop_pct,
        "expected_value_usd": ev_usd,
        "greeks": {
            "delta": round(agg_delta, 2),
            "gamma": round(agg_gamma, 3),
            "theta": round(agg_theta, 2),
            "vega": round(agg_vega, 2),
        },
        "legs": enriched_legs,
        "curve": {
            "prices": [round(float(p), 2) for p in prices],
            "expiry_pnl": [round(float(y), 2) for y in expiry_pnl],
            "dynamic_pnl": [round(float(y), 2) for y in dynamic_pnl],
        },
    }
