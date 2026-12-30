"""Cross-Asset Quantitative Opportunity Screener (US Equities, Options Strategies & Commodities)."""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

from .commodities import COMMODITY_SPECS, get_cot_positioning, get_term_structure
from .market_data import _cache_get, _cache_set, _safe_float
from .options_quant import get_options_intelligence

UNIVERSE: list[dict[str, str]] = [
    # AI & Semiconductors
    {"symbol": "NVDA", "name": "英伟达", "sector": "AI/半导体", "asset_type": "stock"},
    {"symbol": "AMD", "name": "AMD", "sector": "AI/半导体", "asset_type": "stock"},
    {"symbol": "AVGO", "name": "博通", "sector": "AI/半导体", "asset_type": "stock"},
    {"symbol": "TSM", "name": "台积电", "sector": "AI/半导体", "asset_type": "stock"},
    {"symbol": "MU", "name": "美光", "sector": "AI/半导体", "asset_type": "stock"},
    {"symbol": "ARM", "name": "ARM", "sector": "AI/半导体", "asset_type": "stock"},
    {"symbol": "MRVL", "name": "迈威尔", "sector": "AI/半导体", "asset_type": "stock"},
    {"symbol": "SMH", "name": "半导体 ETF", "sector": "AI/半导体", "asset_type": "etf"},
    # Big Tech / Cloud / Software
    {"symbol": "MSFT", "name": "微软", "sector": "科技巨头", "asset_type": "stock"},
    {"symbol": "AAPL", "name": "苹果", "sector": "科技巨头", "asset_type": "stock"},
    {"symbol": "GOOGL", "name": "谷歌", "sector": "科技巨头", "asset_type": "stock"},
    {"symbol": "AMZN", "name": "亚马逊", "sector": "科技巨头", "asset_type": "stock"},
    {"symbol": "META", "name": "Meta", "sector": "科技巨头", "asset_type": "stock"},
    {"symbol": "ORCL", "name": "甲骨文", "sector": "云与AI软件", "asset_type": "stock"},
    {"symbol": "PLTR", "name": "Palantir", "sector": "云与AI软件", "asset_type": "stock"},
    {"symbol": "CRWD", "name": "CrowdStrike", "sector": "网络安全", "asset_type": "stock"},
    {"symbol": "VGT", "name": "Vanguard 科技 ETF", "sector": "科技ETF", "asset_type": "etf"},
    {"symbol": "QQQ", "name": "纳指 100 ETF", "sector": "大盘指数", "asset_type": "etf"},
    # High Beta / Momentum / Fintech / Crypto-beta
    {"symbol": "TSLA", "name": "特斯拉", "sector": "高波动成长", "asset_type": "stock"},
    {"symbol": "NFLX", "name": "奈飞", "sector": "消费科技", "asset_type": "stock"},
    {"symbol": "UBER", "name": "优步", "sector": "消费科技", "asset_type": "stock"},
    {"symbol": "COIN", "name": "Coinbase", "sector": "加密金融", "asset_type": "stock"},
    {"symbol": "MSTR", "name": "Strategy", "sector": "加密金融", "asset_type": "stock"},
    {"symbol": "HOOD", "name": "Robinhood", "sector": "金融科技", "asset_type": "stock"},
    # Index / Blue Chips / Healthcare / Financials / Energy
    {"symbol": "SPY", "name": "标普 500 ETF", "sector": "大盘指数", "asset_type": "etf"},
    {"symbol": "IWM", "name": "罗素 2000 ETF", "sector": "小盘指数", "asset_type": "etf"},
    {"symbol": "JPM", "name": "摩根大通", "sector": "金融", "asset_type": "stock"},
    {"symbol": "GS", "name": "高盛", "sector": "金融", "asset_type": "stock"},
    {"symbol": "LLY", "name": "礼来", "sector": "医药创新", "asset_type": "stock"},
    {"symbol": "UNH", "name": "联合健康", "sector": "医疗防御", "asset_type": "stock"},
    {"symbol": "COST", "name": "开市客", "sector": "必选消费", "asset_type": "stock"},
    {"symbol": "XOM", "name": "埃克森美孚", "sector": "传统能源", "asset_type": "stock"},
    {"symbol": "VST", "name": "Vistra 电力", "sector": "AI电力/能源", "asset_type": "stock"},
    {"symbol": "CEG", "name": "Constellation 核电", "sector": "AI电力/能源", "asset_type": "stock"},
    # Commodities & Resource Proxies
    {"symbol": "GLD", "name": "黄金 ETF (GLD)", "sector": "大宗-贵金属", "asset_type": "commodity"},
    {"symbol": "GDX", "name": "金矿 ETF (GDX)", "sector": "大宗-贵金属", "asset_type": "commodity"},
    {"symbol": "SLV", "name": "白银 ETF (SLV)", "sector": "大宗-贵金属", "asset_type": "commodity"},
    {"symbol": "USO", "name": "原油 ETF (USO)", "sector": "大宗-能源", "asset_type": "commodity"},
    {"symbol": "COPX", "name": "铜矿 ETF (COPX)", "sector": "大宗-工业金属", "asset_type": "commodity"},
    {"symbol": "FCX", "name": "自由港铜金矿", "sector": "大宗-工业金属", "asset_type": "commodity"},
    {"symbol": "URA", "name": "铀矿核能 ETF", "sector": "大宗-核电铀", "asset_type": "commodity"},
    {"symbol": "UNG", "name": "天然气 ETF (UNG)", "sector": "大宗-能源", "asset_type": "commodity"},
]

STRATEGY_LENSES: dict[str, dict[str, str]] = {
    "short_momentum": {
        "label": "短线放量突破",
        "horizon": "短线 (1天~2周)",
        "desc": "筛选站稳均线、量比放大、动量强劲且期权流动性充沛的强势突破标的",
    },
    "short_oversold": {
        "label": "短线超卖/错杀反弹",
        "horizon": "短线 (3天~3周)",
        "desc": "筛选 RSI 偏低、远离均线超跌、具备均值回归或卖 Put 抄底价值的标的",
    },
    "options_wheel_sell": {
        "label": "期权卖方收租 (CSP/铁鹰)",
        "horizon": "短/中线 (2~6周)",
        "desc": "筛选高波动溢价 (HV20/IV 较高)、趋势未破且期权活跃的收租黄金标的",
    },
    "options_gamma_breakout": {
        "label": "期权买方/波动率博弈",
        "horizon": "短线 (1~3周)",
        "desc": "筛选波动弹性大、放量异动、适合做方向性 Call/Put Spread 或事件突破的标的",
    },
    "commodities_macro": {
        "label": "大宗期限结构 / COT 错配",
        "horizon": "中/长线大宗",
        "desc": "直接扫描原油/黄金/白银/铜/天然气期货升贴水与 CFTC COT 多年极值机会",
    },
    "long_compounders": {
        "label": "长线复利 / LEAPS 优选",
        "horizon": "长线 (6个月~3年)",
        "desc": "筛选长期趋势稳健、回调性价比高、适合正股定投或深度实值 LEAPS/PMCC 替代的龙头",
    },
}


def _calc_rsi_last(close: pd.Series, period: int = 14) -> float:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, min_periods=period).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return _safe_float(rsi.iloc[-1], 50.0)


def _batch_compute_universe_metrics(extra_symbols: list[str] | None = None) -> list[dict[str, Any]]:
    """Fast single-call batch download via yfinance for all universe tickers + optional custom tickers."""
    extra_clean = sorted({s.upper().strip() for s in (extra_symbols or []) if s and s.strip()})
    cache_key = f"screener_batch:{','.join(extra_clean)}"
    cached = _cache_get(cache_key, ttl=180.0)
    if cached is not None:
        return cached

    meta_map = {u["symbol"]: u for u in UNIVERSE}
    for s in extra_clean:
        if s not in meta_map:
            meta_map[s] = {"symbol": s, "name": s, "sector": "自定义扫描", "asset_type": "commodity" if "=F" in s else "stock"}

    symbols = list(meta_map.keys())
    try:
        raw = yf.download(
            tickers=symbols,
            period="6mo",
            interval="1d",
            group_by="ticker",
            auto_adjust=False,
            progress=False,
            threads=True,
        )
    except Exception:
        return []

    rows: list[dict[str, Any]] = []
    multi = isinstance(raw.columns, pd.MultiIndex)

    for sym in symbols:
        try:
            df = raw[sym].dropna(subset=["Close"]) if multi else raw.dropna(subset=["Close"])
            if df is None or len(df) < 25:
                continue
            close = df["Close"]
            high = df["High"]
            low = df["Low"]
            vol = df["Volume"].fillna(0)

            px = _safe_float(close.iloc[-1])
            prev1 = _safe_float(close.iloc[-2], px)
            prev5 = _safe_float(close.iloc[-6], px) if len(close) >= 6 else prev1
            prev20 = _safe_float(close.iloc[-21], px) if len(close) >= 21 else prev5
            prev60 = _safe_float(close.iloc[-61], px) if len(close) >= 61 else prev20
            if px <= 0:
                continue

            chg1 = (px / prev1 - 1.0) * 100.0
            ret5 = (px / prev5 - 1.0) * 100.0
            ret20 = (px / prev20 - 1.0) * 100.0
            ret60 = (px / prev60 - 1.0) * 100.0

            ema20 = _safe_float(close.ewm(span=20, adjust=False).mean().iloc[-1], px)
            ema50 = _safe_float(close.ewm(span=50, adjust=False).mean().iloc[-1], px)
            dist_ema20 = (px / max(ema20, 1e-6) - 1.0) * 100.0
            dist_ema50 = (px / max(ema50, 1e-6) - 1.0) * 100.0
            rsi14 = _calc_rsi_last(close, 14)

            # HV20 & ATR14%
            log_r = np.log(close / close.shift(1)).dropna()
            hv20 = _safe_float(log_r.tail(20).std() * math.sqrt(252) * 100.0, 25.0)
            tr = pd.concat([(high - low), (high - close.shift(1)).abs(), (low - close.shift(1)).abs()], axis=1).max(axis=1)
            atr14 = _safe_float(tr.tail(14).mean())
            atr_pct = atr14 / px * 100.0

            avg_vol20 = _safe_float(vol.tail(20).mean(), 1.0)
            vol_ratio = _safe_float(vol.iloc[-1]) / max(avg_vol20, 1.0)

            hi6m = _safe_float(high.max(), px)
            lo6m = _safe_float(low.min(), px)
            pos_6m = (px - lo6m) / max(hi6m - lo6m, 1e-6) * 100.0

            # Structural tag
            if ema20 > ema50 and dist_ema20 > 1.5 and rsi14 < 74:
                regime = "多头趋势突破"
            elif ema20 > ema50 and -3.5 <= dist_ema20 <= 2.0:
                regime = "上升趋势回踩 EMA20"
            elif rsi14 <= 36:
                regime = "超卖均值回归区"
            elif rsi14 >= 72:
                regime = "高位情绪过热"
            else:
                regime = "区间震荡整理"

            m = meta_map[sym]
            rows.append(
                {
                    "symbol": sym,
                    "name": m["name"],
                    "sector": m["sector"],
                    "asset_type": m["asset_type"],
                    "price": round(px, 2),
                    "change_1d_pct": round(chg1, 2),
                    "return_5d_pct": round(ret5, 2),
                    "return_20d_pct": round(ret20, 2),
                    "return_60d_pct": round(ret60, 2),
                    "rsi14": round(rsi14, 1),
                    "hv20_pct": round(hv20, 1),
                    "atr_pct": round(atr_pct, 2),
                    "vol_ratio": round(vol_ratio, 2),
                    "dist_ema20_pct": round(dist_ema20, 2),
                    "dist_ema50_pct": round(dist_ema50, 2),
                    "pos_6m_pct": round(pos_6m, 1),
                    "ema_bullish": ema20 > ema50,
                    "regime": regime,
                }
            )
        except Exception:
            continue

    return _cache_set(cache_key, rows)


def _scan_commodities_opportunities() -> list[dict[str, Any]]:
    """Score major futures commodities by Term Structure (Backwardation/Contango) + CFTC COT Extremes."""
    cached = _cache_get("screener_commodities", ttl=300.0)
    if cached is not None:
        return cached

    keys = list(COMMODITY_SPECS.keys())

    def _eval_one(k: str) -> dict[str, Any]:
        ts = get_term_structure(k)
        cot = get_cot_positioning(k)
        roll = float(ts.get("annualized_roll_yield_pct") or 0.0)
        cot_pct = float(cot.get("percentile_multiyear") if cot.get("available") else 50.0)

        # Opportunity score: strong backwardation OR extreme COT dislocation (either <20% contrarian long or >85% crowded short alert)
        score = 50.0
        reasons: list[str] = []
        idea = "中性观察"

        if roll > 3.0:
            score += min(roll * 2.0, 26.0)
            reasons.append(f"现货贴水 Backwardation，年化正向展期收益 +{roll:.1f}%")
            idea = "顺势偏多 / 期货或 ETF 多头"
        elif roll < -5.0:
            score += min(abs(roll) * 1.2, 16.0)
            reasons.append(f"深度升水 Contango ({roll:.1f}%/年)，警惕展期 ETF 损耗")

        if cot.get("available"):
            if cot_pct <= 22.0:
                score += (25.0 - cot_pct) * 1.2
                reasons.append(f"CFTC COT 处于 {cot_pct:.1f}% 低位极值（空头拥挤，潜伏回补大反弹）")
                idea = "逆向偏多 / 买 Call Spread 博空头回补"
            elif cot_pct >= 82.0:
                score += (cot_pct - 75.0) * 1.1
                reasons.append(f"CFTC COT 高达 {cot_pct:.1f}% 极度拥挤（谨防多杀多回调）")
                idea = "逢高保护 / 备兑或熊市价差"
            else:
                reasons.append(f"CFTC COT 百分位 {cot_pct:.1f}%（{cot.get('regime')}）")

        return {
            "symbol": ts.get("front_symbol", f"{k}=F"),
            "commodity_key": k,
            "etf_proxy": ts.get("etf_proxy"),
            "name": ts.get("name", k),
            "sector": "大宗商品期货",
            "asset_type": "commodity",
            "price": ts.get("front_price", 0.0),
            "change_1d_pct": 0.0,
            "return_5d_pct": 0.0,
            "return_20d_pct": 0.0,
            "rsi14": 50.0,
            "hv20_pct": 0.0,
            "vol_ratio": 1.0,
            "regime": ts.get("structure_state", ""),
            "score": round(min(max(score, 10.0), 99.0), 1),
            "roll_yield_pct": roll,
            "cot_percentile": cot_pct if cot.get("available") else None,
            "strategy_idea": idea,
            "reasons": reasons or ["跟踪宏观利率与库存周期"],
        }

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(_eval_one, keys))

    results.sort(key=lambda x: x["score"], reverse=True)
    return _cache_set("screener_commodities", results)


def scan_market_opportunities(
    lens: str = "short_momentum",
    asset_filter: str = "all",  # all | stock | etf | commodity
    sector_keyword: str = "",
    custom_symbols: list[str] | None = None,
    limit: int = 8,
    enrich_options: bool = False,
) -> dict[str, Any]:
    """Screen liquid US equities, options plays, and commodities based on user's strategy lens & criteria."""
    lens_key = lens if lens in STRATEGY_LENSES else "short_momentum"
    lens_meta = STRATEGY_LENSES[lens_key]

    if lens_key == "commodities_macro" and not custom_symbols:
        comm_picks = _scan_commodities_opportunities()
        # Also append top commodity ETFs with price/RSI telemetry
        etf_rows = [r for r in _batch_compute_universe_metrics() if r["asset_type"] == "commodity"]
        etf_map = {r["symbol"]: r for r in etf_rows}
        for c in comm_picks:
            proxy = etf_map.get(c.get("etf_proxy", ""))
            if proxy:
                c["change_1d_pct"] = proxy["change_1d_pct"]
                c["return_20d_pct"] = proxy["return_20d_pct"]
                c["rsi14"] = proxy["rsi14"]
                c["hv20_pct"] = proxy["hv20_pct"]
        return {
            "lens": lens_key,
            "lens_meta": lens_meta,
            "universe_scanned": len(comm_picks),
            "candidates": comm_picks[:limit],
            "lenses": STRATEGY_LENSES,
        }

    rows = _batch_compute_universe_metrics(custom_symbols)
    filtered = rows
    if asset_filter in ("stock", "etf", "commodity"):
        filtered = [r for r in filtered if r["asset_type"] == asset_filter]
    if sector_keyword.strip():
        kw = sector_keyword.strip().lower()
        sub = [
            r
            for r in filtered
            if kw in r["sector"].lower() or kw in r["name"].lower() or kw in r["symbol"].lower()
        ]
        if sub:
            filtered = sub

    scored: list[dict[str, Any]] = []
    for r in filtered:
        score = 50.0
        reasons: list[str] = []
        idea = ""

        if lens_key == "short_momentum":
            score = (
                45.0
                + (14.0 if r["ema_bullish"] else -8.0)
                + np.clip(r["return_5d_pct"] * 2.2, -15, 22)
                + np.clip((r["vol_ratio"] - 1.0) * 18.0, -5, 18)
                + (8.0 if 52 <= r["rsi14"] <= 70 else (-10.0 if r["rsi14"] > 78 else 0.0))
            )
            if r["ema_bullish"]:
                reasons.append(f"多头排列（距 EMA20 {r['dist_ema20_pct']:+.1f}%）")
            if r["return_5d_pct"] > 0:
                reasons.append(f"近 5 日动量 {r['return_5d_pct']:+.1f}%，20 日 {r['return_20d_pct']:+.1f}%")
            if r["vol_ratio"] >= 1.15:
                reasons.append(f"成交量放大至 20 日均量 {r['vol_ratio']:.2f}x")
            idea = "顺势做多正股 / 牛市看涨价差 (Bull Call Spread)"

        elif lens_key == "short_oversold":
            score = (
                55.0
                + np.clip((48.0 - r["rsi14"]) * 1.6, -20, 32)
                + np.clip(-r["dist_ema20_pct"] * 2.0, -10, 18)
                + (6.0 if r["return_60d_pct"] > 0 else 0.0)
            )
            reasons.append(f"RSI14 = {r['rsi14']}，距 EMA20 偏离 {r['dist_ema20_pct']:+.1f}%")
            if r["return_20d_pct"] < 0:
                reasons.append(f"近 20 日回撤 {r['return_20d_pct']:.1f}%，位于半年区间 {r['pos_6m_pct']:.0f}% 分位")
            idea = "分批低吸 / 支撑位卖 Put (CSP) 或反弹 Call Spread"

        elif lens_key == "options_wheel_sell":
            # Ideal Wheel/CSP/Iron Condor: rich volatility (HV20 30-75%), not crashing blindly, strong brand/ETF
            hv_bonus = 24.0 if 30 <= r["hv20_pct"] <= 75 else (14.0 if r["hv20_pct"] > 75 else r["hv20_pct"] * 0.5)
            trend_bonus = 14.0 if (r["ema_bullish"] or 38 <= r["rsi14"] <= 58) else -4.0
            score = 40.0 + hv_bonus + trend_bonus + (6.0 if r["dist_ema20_pct"] < 3.0 else -4.0)
            reasons.append(f"20日历史波动率 HV20 = {r['hv20_pct']}%（权利金溢价丰厚）")
            reasons.append(f"当前形态：{r['regime']} · RSI14 = {r['rsi14']}")
            idea = "Put Wall 下方卖 Cash-Secured Put / 铁鹰收租"

        elif lens_key == "options_gamma_breakout":
            score = (
                42.0
                + np.clip(r["atr_pct"] * 6.5, 0, 26)
                + np.clip((r["vol_ratio"] - 0.9) * 16.0, 0, 18)
                + np.clip(abs(r["change_1d_pct"]) * 3.0, 0, 14)
            )
            reasons.append(f"日均波幅 ATR = {r['atr_pct']}% · HV20 = {r['hv20_pct']}%")
            reasons.append(f"今日波动 {r['change_1d_pct']:+.2f}% · 量比 {r['vol_ratio']:.2f}x")
            idea = "重点盯防 Gamma Flip 突破 · 风险封顶 Debit Spread"

        elif lens_key == "long_compounders":
            # Strong 60D upward structural trend + reasonable pullback (not super overbought)
            pullback_sweet = 18.0 if -4.0 <= r["dist_ema20_pct"] <= 3.5 else (6.0 if r["dist_ema20_pct"] < -4.0 else -6.0)
            score = (
                44.0
                + (15.0 if r["ema_bullish"] else 0.0)
                + np.clip(r["return_60d_pct"] * 0.6, -12, 22)
                + pullback_sweet
                + (8.0 if r["hv20_pct"] < 42 else 0.0)
            )
            reasons.append(f"中长期趋势：{r['regime']}（60日收益 {r['return_60d_pct']:+.1f}%）")
            reasons.append(f"距 EMA20 {r['dist_ema20_pct']:+.1f}% · 波动率 HV20 {r['hv20_pct']}%（适合长持/LEAPS）")
            idea = "长线正股底仓 / 深度实值 LEAPS + PMCC 收租"

        scored.append(
            {
                **r,
                "score": round(float(np.clip(score, 10.0, 99.0)), 1),
                "strategy_idea": idea,
                "reasons": reasons,
            }
        )

    scored.sort(key=lambda x: x["score"], reverse=True)
    top = scored[:limit]

    # Optional live GEX & ATM IV enrichment for top 3 options candidates
    if enrich_options and lens_key in ("options_wheel_sell", "options_gamma_breakout"):
        def _enrich(item: dict[str, Any]) -> dict[str, Any]:
            try:
                opt = get_options_intelligence(item["symbol"], max_expiries=3)
                s = opt.get("summary") or {}
                if s:
                    item["atm_iv_pct"] = s.get("atm_iv_pct")
                    item["call_wall"] = s.get("call_wall")
                    item["put_wall"] = s.get("put_wall")
                    item["gamma_flip"] = s.get("gamma_flip")
                    item["gex_regime"] = s.get("gex_regime")
                    item["expected_move_pct"] = s.get("expected_move_pct")
            except Exception:
                pass
            return item

        with ThreadPoolExecutor(max_workers=3) as pool:
            top[:3] = list(pool.map(_enrich, top[:3]))

    return {
        "lens": lens_key,
        "lens_meta": lens_meta,
        "universe_scanned": len(filtered),
        "candidates": top,
        "lenses": STRATEGY_LENSES,
    }
