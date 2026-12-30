"""Commodities & Macro Intelligence: Futures Term Structure, CFTC COT Percentiles, FRED Macro & EIA Energy."""
from __future__ import annotations

import io
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pandas as pd
import yfinance as yf

from ..storage import DATA_DIR, get_setting
from .market_data import _cache_get, _cache_get_or_load, _cache_set, _safe_float

MONTH_CODES = {
    1: "F", 2: "G", 3: "H", 4: "J", 5: "K", 6: "M",
    7: "N", 8: "Q", 9: "U", 10: "V", 11: "X", 12: "Z",
}

COMMODITY_SPECS: dict[str, dict[str, Any]] = {
    "CL": {
        "name": "WTI 原油 (Crude Oil)",
        "front_symbol": "CL=F",
        "root": "CL",
        "exchange_suffix": ".NYM",
        "active_months": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
        "etf_proxy": "USO",
        "cot_keywords": ["CRUDE OIL, LIGHT SWEET", "WTI-PHYSICAL"],
        "unit": "USD/bbl",
        "macro_drivers": "EIA 周度库存、OPEC+ 产能、地缘溢价、全球制造业 PMI",
    },
    "GC": {
        "name": "COMEX 黄金 (Gold)",
        "front_symbol": "GC=F",
        "root": "GC",
        "exchange_suffix": ".CMX",
        "active_months": [2, 4, 6, 8, 10, 12],
        "etf_proxy": "GLD",
        "cot_keywords": ["GOLD - COMMODITY EXCHANGE"],
        "unit": "USD/oz",
        "macro_drivers": "美国 10Y 实际利率 (DFII10)、DXY 美元指数、全球央行购金、地缘避险",
    },
    "SI": {
        "name": "COMEX 白银 (Silver)",
        "front_symbol": "SI=F",
        "root": "SI",
        "exchange_suffix": ".CMX",
        "active_months": [3, 5, 7, 9, 12],
        "etf_proxy": "SLV",
        "cot_keywords": ["SILVER - COMMODITY EXCHANGE"],
        "unit": "USD/oz",
        "macro_drivers": "金银比、光伏与AI硬件工业需求、实际利率与投机逼空",
    },
    "HG": {
        "name": "COMEX 铜 (Copper)",
        "front_symbol": "HG=F",
        "root": "HG",
        "exchange_suffix": ".CMX",
        "active_months": [3, 5, 7, 9, 12],
        "etf_proxy": "COPX",
        "cot_keywords": ["COPPER- #1", "COPPER-GRADE #1"],
        "unit": "USD/lb",
        "macro_drivers": "AI 算力电网资本开支、中美制造业 PMI、铜矿供给资本开支周期",
    },
    "NG": {
        "name": "Henry Hub 天然气 (NatGas)",
        "front_symbol": "NG=F",
        "root": "NG",
        "exchange_suffix": ".NYM",
        "active_months": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
        "etf_proxy": "UNG",
        "cot_keywords": ["NAT GAS NYME", "NATURAL GAS - NEW YORK"],
        "unit": "USD/MMBtu",
        "macro_drivers": "EIA 周四库存、北美气温异常 (HDD/CDD)、LNG 出口与数据中心燃气发电",
    },
}


def _generate_future_contracts(spec: dict[str, Any], count: int = 8) -> list[dict[str, Any]]:
    today = date.today()
    y, m = today.year, today.month
    contracts = []
    # Start from next month to avoid expired front contracts
    for step in range(1, 26):
        mm = ((m - 1 + step) % 12) + 1
        yy = y + ((m - 1 + step) // 12)
        if mm in spec["active_months"]:
            code = MONTH_CODES[mm]
            yy_short = str(yy)[-2:]
            ticker = f"{spec['root']}{code}{yy_short}{spec['exchange_suffix']}"
            contracts.append(
                {
                    "ticker": ticker,
                    "label": f"{yy}-{mm:02d}",
                    "months_out": step,
                }
            )
            if len(contracts) >= count:
                break
    return contracts


def _fetch_contract_price(item: dict[str, Any]) -> dict[str, Any] | None:
    try:
        hist = yf.Ticker(item["ticker"]).history(period="1mo", interval="1d")
        if hist is None or hist.empty:
            return None
        px = _safe_float(hist["Close"].dropna().iloc[-1])
        if px <= 0:
            return None
        return {**item, "price": round(px, 3)}
    except Exception:
        return None


def get_term_structure(commodity_key: str = "CL") -> dict[str, Any]:
    key = commodity_key.upper().replace("=F", "")
    spec = COMMODITY_SPECS.get(key, COMMODITY_SPECS["CL"])
    cache_key = f"term_struct:{key}"
    cached = _cache_get(cache_key, ttl=300.0)
    if cached is not None:
        return cached

    contracts = _generate_future_contracts(spec, count=8)
    batch_tickers = [c["ticker"] for c in contracts] + [spec["front_symbol"]]
    fetched: list[dict[str, Any]] = []
    front_px = 0.0

    try:
        raw = yf.download(
            tickers=batch_tickers,
            period="1mo",
            interval="1d",
            group_by="ticker",
            auto_adjust=False,
            progress=False,
            threads=True,
        )
        multi = raw is not None and isinstance(raw.columns, pd.MultiIndex)
        if raw is not None and not raw.empty:
            for item in contracts:
                try:
                    df = raw[item["ticker"]] if multi else raw
                    closes = df["Close"].dropna()
                    if not closes.empty:
                        px = _safe_float(closes.iloc[-1])
                        if px > 0:
                            fetched.append({**item, "price": round(px, 3)})
                except Exception:
                    continue
            try:
                fdf = raw[spec["front_symbol"]] if multi else raw
                fcloses = fdf["Close"].dropna()
                if not fcloses.empty:
                    front_px = round(_safe_float(fcloses.iloc[-1]), 3)
            except Exception:
                pass
    except Exception:
        pass

    if not fetched:
        with ThreadPoolExecutor(max_workers=6) as pool:
            fetched = [r for r in pool.map(_fetch_contract_price, contracts) if r is not None]
    if front_px <= 0:
        try:
            fh = yf.Ticker(spec["front_symbol"]).history(period="5d", interval="1d")
            if fh is not None and not fh.empty:
                front_px = round(_safe_float(fh["Close"].dropna().iloc[-1]), 3)
        except Exception:
            pass

    if not fetched and front_px > 0:
        fetched = [{"ticker": spec["front_symbol"], "label": "Front", "months_out": 1, "price": front_px}]

    structure_state = "数据不足"
    spread_val = 0.0
    spread_pct = 0.0
    ann_roll_yield_pct = 0.0
    etf_drag_warning = ""

    if len(fetched) >= 2:
        p_near = fetched[0]["price"]
        p_far = fetched[-1]["price"]
        m_diff = max(fetched[-1]["months_out"] - fetched[0]["months_out"], 1)
        spread_val = round(p_near - p_far, 3)
        spread_pct = round((p_near - p_far) / max(p_far, 1e-6) * 100.0, 2)
        # Positive roll yield when backwardation (near > far)
        ann_roll_yield_pct = round(spread_pct * (12.0 / m_diff), 2)
        if p_near > p_far * 1.003:
            structure_state = "现货溢价 / 贴水 (Backwardation · 现货紧缺偏多)"
        elif p_far > p_near * 1.003:
            structure_state = "期货升水 (Contango · 供应充裕/持仓成本)"
            if key in ("CL", "NG") and abs(ann_roll_yield_pct) >= 4.0:
                etf_drag_warning = (
                    f"注意：{spec['etf_proxy']} 等展期 ETF 当前面临约 {ann_roll_yield_pct:.1f}%/年 的 Contango 移仓损耗，长持需谨慎。"
                )
        else:
            structure_state = "平水 (Flat)"

    out = {
        "commodity": key,
        "name": spec["name"],
        "front_symbol": spec["front_symbol"],
        "etf_proxy": spec["etf_proxy"],
        "unit": spec["unit"],
        "macro_drivers": spec["macro_drivers"],
        "front_price": front_px or (fetched[0]["price"] if fetched else 0.0),
        "structure_state": structure_state,
        "near_far_spread": spread_val,
        "near_far_spread_pct": spread_pct,
        "annualized_roll_yield_pct": ann_roll_yield_pct,
        "etf_drag_warning": etf_drag_warning,
        "curve": fetched,
    }
    return _cache_set(cache_key, out)


def _load_cot_dataframe() -> pd.DataFrame:
    """Download and cache CFTC Disaggregated Futures-only COT reports for recent 3 years."""
    cache_path = DATA_DIR / "cot_disagg_cache.parquet"
    if cache_path.exists():
        age_hours = (datetime.now().timestamp() - cache_path.stat().st_mtime) / 3600.0
        if age_hours < 24.0:
            try:
                return pd.read_parquet(cache_path)
            except Exception:
                pass

    import cot_reports as cot

    cur_year = date.today().year
    frames: list[pd.DataFrame] = []
    # Fetch up to 4 years (handles early-year / pre-release current year cleanly)
    for yr in range(cur_year - 3, cur_year + 1):
        try:
            df_y = cot.cot_year(year=yr, cot_report_type="disaggregated_fut", store_txt=False, verbose=False)
            if df_y is not None and not df_y.empty:
                frames.append(df_y)
        except Exception:
            continue

    if not frames:
        return pd.DataFrame()

    df = pd.concat(frames, ignore_index=True)
    try:
        df.to_parquet(cache_path, index=False)
    except Exception:
        pass
    return df


def get_cot_positioning(commodity_key: str = "CL") -> dict[str, Any]:
    key = commodity_key.upper().replace("=F", "")
    spec = COMMODITY_SPECS.get(key, COMMODITY_SPECS["CL"])
    cache_key = f"cot:{key}"
    cached = _cache_get(cache_key, ttl=1800.0)
    if cached is not None:
        return cached

    try:
        df = _load_cot_dataframe()
        if df.empty:
            return {"commodity": key, "available": False, "error": "CFTC COT 历史数据拉取暂不可用"}

        name_col = next((c for c in df.columns if "Market_and_Exchange_Names" in c or "Market" in c), None)
        date_col = next((c for c in df.columns if "Report_Date_as_YYYY-MM-DD" in c or "YYYY-MM-DD" in c), None)
        mm_long_col = next((c for c in df.columns if "M_Money_Positions_Long_All" in c), None)
        mm_short_col = next((c for c in df.columns if "M_Money_Positions_Short_All" in c), None)
        prod_long_col = next((c for c in df.columns if "Prod_Merc_Positions_Long_All" in c), None)
        prod_short_col = next((c for c in df.columns if "Prod_Merc_Positions_Short_All" in c), None)
        oi_col = next((c for c in df.columns if "Open_Interest_All" in c), None)

        if not all([name_col, date_col, mm_long_col, mm_short_col]):
            return {"commodity": key, "available": False, "error": "CFTC COT 字段格式变更"}

        mask = pd.Series(False, index=df.index)
        for kw in spec["cot_keywords"]:
            mask |= df[name_col].astype(str).str.upper().str.contains(kw, regex=False, na=False)
        sub = df[mask].copy()
        if sub.empty:
            return {"commodity": key, "available": False, "error": f"未匹配到 {key} 的 CFTC 合约"}

        sub[date_col] = pd.to_datetime(sub[date_col], errors="coerce")
        sub = sub.dropna(subset=[date_col]).sort_values(date_col)
        # Deduplicate by report date keeping largest OI contract
        if oi_col:
            sub = sub.sort_values([date_col, oi_col], ascending=[True, False]).drop_duplicates(subset=[date_col])
        else:
            sub = sub.drop_duplicates(subset=[date_col])

        sub["mm_net"] = pd.to_numeric(sub[mm_long_col], errors="coerce") - pd.to_numeric(sub[mm_short_col], errors="coerce")
        if prod_long_col and prod_short_col:
            sub["prod_net"] = pd.to_numeric(sub[prod_long_col], errors="coerce") - pd.to_numeric(sub[prod_short_col], errors="coerce")
        else:
            sub["prod_net"] = 0.0

        sub = sub.dropna(subset=["mm_net"])
        if sub.empty:
            return {"commodity": key, "available": False, "error": "COT 净仓位数据为空"}

        latest = sub.iloc[-1]
        prev = sub.iloc[-2] if len(sub) >= 2 else latest
        mm_net_now = float(latest["mm_net"])
        mm_net_chg = mm_net_now - float(prev["mm_net"])
        prod_net_now = float(latest["prod_net"])

        # Percentile over available multi-year history
        mn, mx = float(sub["mm_net"].min()), float(sub["mm_net"].max())
        percentile = round((mm_net_now - mn) / max(mx - mn, 1.0) * 100.0, 1)

        if percentile >= 85:
            regime = "极度拥挤做多 (谨防多杀多踩踏)"
        elif percentile >= 65:
            regime = "基金偏多顺势区"
        elif percentile <= 15:
            regime = "极度拥挤做空 (潜伏空头回补大反弹)"
        elif percentile <= 35:
            regime = "基金偏空低配区"
        else:
            regime = "中性均衡仓位"

        history_tail = sub.tail(52)
        series = [
            {
                "date": r[date_col].strftime("%Y-%m-%d"),
                "mm_net": int(r["mm_net"]),
                "prod_net": int(r["prod_net"]),
            }
            for _, r in history_tail.iterrows()
        ]

        out = {
            "commodity": key,
            "available": True,
            "contract_name": str(latest[name_col]),
            "report_date": latest[date_col].strftime("%Y-%m-%d"),
            "managed_money_net": int(mm_net_now),
            "managed_money_wow": int(mm_net_chg),
            "commercial_net": int(prod_net_now),
            "percentile_multiyear": percentile,
            "regime": regime,
            "series": series,
        }
        return _cache_set(cache_key, out)
    except Exception as exc:
        return {"commodity": key, "available": False, "error": str(exc)}


FRED_SERIES = [
    {"id": "DFII10", "name": "美国 10Y 实际利率", "unit": "%", "desc": "黄金与高估值科技股核心宏观锚"},
    {"id": "T10Y2Y", "name": "10Y-2Y 美债利差", "unit": "%", "desc": "宏观经济周期与衰退预警曲线"},
    {"id": "BAMLH0A0HYM2", "name": "高收益债信用利差 (HY OAS)", "unit": "%", "desc": "华尔街流动性与风险偏好晴雨表"},
    {"id": "DGS10", "name": "10年期美债名义收益率", "unit": "%", "desc": "全球资产定价无风险锚"},
]


def _fetch_fred_public(meta: dict[str, str]) -> dict[str, Any]:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={meta['id']}"
    try:
        resp = httpx.get(url, timeout=8.0, follow_redirects=True)
        resp.raise_for_status()
        df = pd.read_csv(io.StringIO(resp.text))
        col_val = df.columns[1]
        df[col_val] = pd.to_numeric(df[col_val], errors="coerce")
        df = df.dropna(subset=[col_val])
        if df.empty:
            raise ValueError("empty series")
        latest = float(df[col_val].iloc[-1])
        prev = float(df[col_val].iloc[-2] if len(df) >= 2 else latest)
        prev_1m = float(df[col_val].iloc[-22] if len(df) >= 22 else prev)
        return {
            **meta,
            "value": round(latest, 2),
            "change_1d": round(latest - prev, 2),
            "change_1m": round(latest - prev_1m, 2),
            "date": str(df.iloc[-1, 0]),
            "ok": True,
        }
    except Exception as exc:
        return {**meta, "value": None, "change_1d": 0.0, "change_1m": 0.0, "date": "", "ok": False, "error": str(exc)}


def get_fred_macro_snapshot() -> list[dict[str, Any]]:
    cached = _cache_get("fred_macro", ttl=900.0)
    if cached is not None:
        return cached
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_fetch_fred_public, FRED_SERIES))
    return _cache_set("fred_macro", results)


def get_eia_crude_inventory() -> dict[str, Any] | None:
    keys = get_setting("data_keys", {}) or {}
    eia_key = keys.get("eia_api_key", "").strip()
    if not eia_key:
        return None
    cached = _cache_get("eia_crude", ttl=1800.0)
    if cached is not None:
        return cached
    try:
        url = "https://api.eia.gov/v2/petroleum/stoc/wstk/data/"
        params = {
            "api_key": eia_key,
            "frequency": "weekly",
            "data[0]": "value",
            "facets[product][]": "EPC0",
            "sort[0][column]": "period",
            "sort[0][direction]": "desc",
            "length": 6,
        }
        resp = httpx.get(url, params=params, timeout=10.0)
        resp.raise_for_status()
        rows = resp.json().get("response", {}).get("data", [])
        if len(rows) >= 2:
            cur = float(rows[0]["value"])
            prev = float(rows[1]["value"])
            return _cache_set(
                "eia_crude",
                {
                    "period": rows[0]["period"],
                    "stocks_mbbl": round(cur / 1000.0, 2),
                    "wow_change_mbbl": round((cur - prev) / 1000.0, 2),
                    "unit": "百万桶",
                },
            )
    except Exception:
        return None
    return None


def get_commodities_dashboard(commodity_key: str = "CL") -> dict[str, Any]:
    with ThreadPoolExecutor(max_workers=4) as pool:
        f_term = pool.submit(get_term_structure, commodity_key)
        f_cot = pool.submit(get_cot_positioning, commodity_key)
        f_fred = pool.submit(get_fred_macro_snapshot)
        f_eia = pool.submit(get_eia_crude_inventory)
        return {
            "available_commodities": [
                {"key": k, "name": v["name"], "front_symbol": v["front_symbol"], "etf_proxy": v["etf_proxy"]}
                for k, v in COMMODITY_SPECS.items()
            ],
            "term_structure": f_term.result(),
            "cot": f_cot.result(),
            "fred_macro": f_fred.result(),
            "eia_crude": f_eia.result(),
        }
