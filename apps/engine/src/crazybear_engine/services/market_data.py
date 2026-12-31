"""Live market data, OHLCV candles, technical indicators, and Macro Pulse feed."""
from __future__ import annotations

import math
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import yfinance as yf

_CACHE_MAX_SIZE = 512
_CACHE: OrderedDict[str, tuple[float, Any]] = OrderedDict()
_CACHE_LOCK = threading.RLock()
_FLIGHT_LOCKS_GUARD = threading.Lock()
_FLIGHT_LOCKS: dict[str, threading.Lock] = {}


def _cache_get(key: str, ttl: float) -> Any | None:
    now = time.time()
    with _CACHE_LOCK:
        entry = _CACHE.get(key)
        if entry is None:
            return None
        if (now - entry[0]) < ttl:
            _CACHE.move_to_end(key)
            return entry[1]
        _CACHE.pop(key, None)
    return None


def _cache_set(key: str, value: Any) -> Any:
    now = time.time()
    with _CACHE_LOCK:
        _CACHE[key] = (now, value)
        _CACHE.move_to_end(key)
        while len(_CACHE) > _CACHE_MAX_SIZE:
            _CACHE.popitem(last=False)
    return value


def _cache_get_or_load(key: str, ttl: float, loader: Callable[[], Any]) -> Any:
    """Thread-safe Single-Flight cache: prevents concurrent callers from stampeding Yahoo/SEC on the same key."""
    cached = _cache_get(key, ttl)
    if cached is not None:
        return cached
    with _FLIGHT_LOCKS_GUARD:
        lock = _FLIGHT_LOCKS.get(key)
        if lock is None:
            if len(_FLIGHT_LOCKS) > 512:
                _FLIGHT_LOCKS.clear()
            lock = threading.Lock()
            _FLIGHT_LOCKS[key] = lock
    with lock:
        cached = _cache_get(key, ttl)
        if cached is not None:
            return cached
        val = loader()
        return _cache_set(key, val)


def get_ticker_info(symbol: str) -> dict[str, Any]:
    """Shared 10-min Single-Flight cache for slow yf.Ticker.info (reused by quote + fundamentals)."""
    sym = symbol.upper().strip()

    def _load() -> dict[str, Any]:
        try:
            return yf.Ticker(sym).info or {}
        except Exception:
            return {}

    return _cache_get_or_load(f"yf_info:{sym}", ttl=600.0, loader=_load)


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else f
    except Exception:
        return default


MACRO_PULSE_TICKERS = [
    {"symbol": "^GSPC", "label": "SPX", "display": "SPX", "asset_type": "index"},
    {"symbol": "^NDX", "label": "NDX", "display": "NDX", "asset_type": "index"},
    {"symbol": "^VIX", "label": "VIX", "display": "VIX", "asset_type": "vol"},
    {"symbol": "^TNX", "label": "US10Y", "display": "US10Y", "asset_type": "rate"},
    {"symbol": "DX-Y.NYB", "label": "DXY", "display": "DXY", "asset_type": "fx"},
    {"symbol": "GC=F", "label": "GOLD", "display": "黄金 GC", "asset_type": "commodity"},
    {"symbol": "CL=F", "label": "WTI", "display": "原油 CL", "asset_type": "commodity"},
    {"symbol": "HG=F", "label": "COPPER", "display": "铜 HG", "asset_type": "commodity"},
    {"symbol": "BTC-USD", "label": "BTC", "display": "BTC", "asset_type": "crypto"},
]


def _fetch_single_quote(meta: dict[str, str]) -> dict[str, Any]:
    sym = meta["symbol"]
    try:
        t = yf.Ticker(sym)
        hist = t.history(period="1mo", interval="1d", auto_adjust=False)
        if hist is None or hist.empty:
            raise ValueError("empty history")
        closes = hist["Close"].dropna()
        price = _safe_float(closes.iloc[-1])
        prev = _safe_float(closes.iloc[-2] if len(closes) >= 2 else price)
        change = price - prev
        change_pct = (change / prev * 100.0) if prev else 0.0
        return {
            **meta,
            "price": round(price, 2 if price >= 10 else 4),
            "prev_close": round(prev, 2 if prev >= 10 else 4),
            "change": round(change, 2 if abs(change) >= 0.1 else 4),
            "change_pct": round(change_pct, 2),
            "ok": True,
        }
    except Exception as exc:
        return {
            **meta,
            "price": 0.0,
            "prev_close": 0.0,
            "change": 0.0,
            "change_pct": 0.0,
            "ok": False,
            "error": str(exc),
        }


def get_macro_pulse() -> list[dict[str, Any]]:
    def _load() -> list[dict[str, Any]]:
        symbols = [m["symbol"] for m in MACRO_PULSE_TICKERS]
        raw = None
        try:
            raw = yf.download(
                tickers=symbols,
                period="1mo",
                interval="1d",
                group_by="ticker",
                auto_adjust=False,
                progress=False,
                threads=True,
            )
        except Exception:
            raw = None

        multi = raw is not None and isinstance(raw.columns, pd.MultiIndex)
        results: list[dict[str, Any] | None] = [None] * len(MACRO_PULSE_TICKERS)
        missing_idxs: list[int] = []

        for idx, meta in enumerate(MACRO_PULSE_TICKERS):
            sym = meta["symbol"]
            try:
                if raw is None or raw.empty:
                    raise ValueError("empty batch")
                df = raw[sym] if multi else raw
                closes = df["Close"].dropna()
                if closes.empty:
                    raise ValueError("empty closes")
                price = _safe_float(closes.iloc[-1])
                prev = _safe_float(closes.iloc[-2] if len(closes) >= 2 else price)
                if price <= 0:
                    raise ValueError("invalid price")
                change = price - prev
                change_pct = (change / prev * 100.0) if prev else 0.0
                results[idx] = {
                    **meta,
                    "price": round(price, 2 if price >= 10 else 4),
                    "prev_close": round(prev, 2 if prev >= 10 else 4),
                    "change": round(change, 2 if abs(change) >= 0.1 else 4),
                    "change_pct": round(change_pct, 2),
                    "ok": True,
                }
            except Exception:
                missing_idxs.append(idx)

        if missing_idxs:
            with ThreadPoolExecutor(max_workers=min(6, len(missing_idxs))) as pool:
                fallbacks = list(pool.map(_fetch_single_quote, [MACRO_PULSE_TICKERS[i] for i in missing_idxs]))
            for idx, fb in zip(missing_idxs, fallbacks):
                results[idx] = fb

        return [r for r in results if r is not None]

    return _cache_get_or_load("macro_pulse", ttl=45.0, loader=_load)


def _to_epoch(val: Any) -> float | None:
    if val is None:
        return None
    try:
        if hasattr(val, "timestamp"):
            return float(val.timestamp())
        return float(val)
    except Exception:
        return None


def _parse_trading_periods(
    meta: dict[str, Any], info: dict[str, Any]
) -> tuple[str, tuple[int, int], tuple[int, int], str]:
    """
    Determine live market_state ("PRE" | "REGULAR" | "POST" | "CLOSED")
    and regular session (open_hm, close_hm) in exchange timezone.
    """
    tz_name = str(meta.get("exchangeTimezoneName") or "America/New_York")
    reg_open_hm = (9, 30)
    reg_close_hm = (16, 0)
    ctp = meta.get("currentTradingPeriod")
    market_state = ""

    if isinstance(ctp, dict):
        now_ts = time.time()
        pre = ctp.get("pre") if isinstance(ctp.get("pre"), dict) else {}
        reg = ctp.get("regular") if isinstance(ctp.get("regular"), dict) else {}
        post = ctp.get("post") if isinstance(ctp.get("post"), dict) else {}

        pre_s, pre_e = _to_epoch(pre.get("start")), _to_epoch(pre.get("end"))
        reg_s, reg_e = _to_epoch(reg.get("start")), _to_epoch(reg.get("end"))
        post_s, post_e = _to_epoch(post.get("start")), _to_epoch(post.get("end"))

        # Extract regular session local HH:MM for intraday candle session tagging
        if reg_s is not None and reg_e is not None:
            try:
                tz = ZoneInfo(tz_name)
                dt_s = datetime.fromtimestamp(reg_s, tz=tz)
                dt_e = datetime.fromtimestamp(reg_e, tz=tz)
                if (dt_s.hour, dt_s.minute) != (dt_e.hour, dt_e.minute):
                    reg_open_hm = (dt_s.hour, dt_s.minute)
                    reg_close_hm = (dt_e.hour, dt_e.minute)
            except Exception:
                pass

        if pre_s is not None and pre_e is not None and pre_s < pre_e and pre_s <= now_ts < pre_e:
            market_state = "PRE"
        elif reg_s is not None and reg_e is not None and reg_s < reg_e and reg_s <= now_ts < reg_e:
            market_state = "REGULAR"
        elif post_s is not None and post_e is not None and post_s < post_e and post_s <= now_ts < post_e:
            market_state = "POST"
        elif reg_s is not None and reg_e is not None:
            market_state = "CLOSED"

    if not market_state:
        raw_state = str(info.get("marketState") or "").upper()
        if raw_state in ("PRE", "PREPRE"):
            market_state = "PRE"
        elif raw_state == "REGULAR":
            market_state = "REGULAR"
        elif raw_state in ("POST", "POSTPOST"):
            market_state = "POST"
        else:
            market_state = "CLOSED"

    return market_state, reg_open_hm, reg_close_hm, tz_name


def _build_extended_hours(
    meta: dict[str, Any],
    info: dict[str, Any],
    regular_price: float,
    market_state: str,
) -> tuple[bool, dict[str, Any] | None]:
    """Extract live or latest pre-market / after-hours price & delta relative to regular price."""
    has_prepost = bool(
        meta.get("hasPrePostMarketData")
        or _safe_float(info.get("preMarketPrice")) > 0
        or _safe_float(info.get("postMarketPrice")) > 0
    )
    if not has_prepost or regular_price <= 0:
        return has_prepost, None

    if market_state == "REGULAR":
        return has_prepost, None

    last_trade = meta.get("lastTrade") if isinstance(meta.get("lastTrade"), dict) else {}
    last_trade_price = _safe_float(last_trade.get("Price"))
    fullday_price = _safe_float(meta.get("fulldayPrice"))
    pre_info_price = _safe_float(info.get("preMarketPrice"))
    post_info_price = _safe_float(info.get("postMarketPrice"))

    session = ""
    label = ""
    ext_price = 0.0
    active = False

    if market_state == "PRE":
        session = "pre"
        label = "盘前"
        active = True
        ext_price = last_trade_price or fullday_price or pre_info_price
    elif market_state == "POST":
        session = "post"
        label = "盘后"
        active = True
        ext_price = last_trade_price or fullday_price or post_info_price
    else:  # CLOSED (overnight / weekend)
        if fullday_price > 0 and abs(fullday_price - regular_price) > 1e-6:
            if post_info_price > 0 or pre_info_price <= 0:
                session, label = "post", "盘后"
            else:
                session, label = "pre", "盘前"
            ext_price = fullday_price
        elif post_info_price > 0:
            session, label = "post", "盘后"
            ext_price = post_info_price
        elif pre_info_price > 0:
            session, label = "pre", "盘前"
            ext_price = pre_info_price

    if ext_price <= 0:
        return has_prepost, None

    ext_change = ext_price - regular_price
    ext_change_pct = (ext_change / regular_price * 100.0) if regular_price else 0.0
    return has_prepost, {
        "session": session,
        "label": label,
        "price": round(ext_price, 4 if ext_price < 5 else 2),
        "change": round(ext_change, 4 if abs(ext_change) < 0.2 else 2),
        "change_pct": round(ext_change_pct, 2),
        "active": active,
    }


def get_quote_snapshot(symbol: str) -> dict[str, Any]:
    sym = symbol.upper().strip()
    key = f"quote:{sym}"

    def _load() -> dict[str, Any]:
        # Run history (+ fresh history_metadata) and cached info concurrently to cut latency in half
        def _fetch_hist_and_meta():
            try:
                t = yf.Ticker(sym)
                hist_df = t.history(period="1mo", interval="1d", prepost=True, auto_adjust=False)
                meta = t.history_metadata or {}
                return hist_df, meta
            except Exception:
                return None, {}

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_hist = pool.submit(_fetch_hist_and_meta)
            f_info = pool.submit(get_ticker_info, sym)
            hist, meta = f_hist.result()
            info = f_info.result()

        price = 0.0
        prev_close = 0.0
        high_day = 0.0
        low_day = 0.0
        volume = 0
        hv20 = 0.0

        if hist is not None and not hist.empty:
            closes = hist["Close"].dropna()
            price = _safe_float(closes.iloc[-1])
            prev_close = _safe_float(closes.iloc[-2] if len(closes) >= 2 else price)
            high_day = _safe_float(hist["High"].iloc[-1])
            low_day = _safe_float(hist["Low"].iloc[-1])
            volume = int(_safe_float(hist["Volume"].iloc[-1]))
            if len(closes) >= 10:
                log_ret = np.log(closes / closes.shift(1)).dropna()
                hv20 = _safe_float(log_ret.tail(20).std() * math.sqrt(252) * 100.0)

        meta_reg_price = _safe_float(meta.get("regularMarketPrice"))
        if meta_reg_price > 0:
            price = meta_reg_price
        if price == 0.0:
            price = _safe_float(info.get("regularMarketPrice") or info.get("currentPrice"))
        if prev_close == 0.0:
            prev_close = _safe_float(meta.get("previousClose") or info.get("previousClose"), price)

        change = price - prev_close
        change_pct = (change / prev_close * 100.0) if prev_close else 0.0

        market_state, _, _, _ = _parse_trading_periods(meta, info)
        has_prepost, extended_hours = _build_extended_hours(meta, info, price, market_state)

        return {
            "symbol": sym,
            "name": info.get("shortName") or info.get("longName") or meta.get("shortName") or sym,
            "sector": info.get("sector") or ("Commodity/Futures" if "=F" in sym else "ETF / Index"),
            "industry": info.get("industry") or "",
            "currency": info.get("currency") or meta.get("currency") or "USD",
            "price": round(price, 4 if price < 5 else 2),
            "prev_close": round(prev_close, 4 if prev_close < 5 else 2),
            "change": round(change, 4 if abs(change) < 0.2 else 2),
            "change_pct": round(change_pct, 2),
            "day_high": round(high_day, 2),
            "day_low": round(low_day, 2),
            "volume": volume,
            "market_cap": _safe_float(info.get("marketCap")),
            "pe_ratio": _safe_float(info.get("trailingPE")),
            "forward_pe": _safe_float(info.get("forwardPE")),
            "beta": _safe_float(info.get("beta"), 1.0),
            "week52_high": _safe_float(info.get("fiftyTwoWeekHigh")),
            "week52_low": _safe_float(info.get("fiftyTwoWeekLow")),
            "hv20_pct": round(hv20, 2),
            "dividend_yield_pct": round(_safe_float(info.get("dividendYield")) * 100.0, 2)
            if _safe_float(info.get("dividendYield")) < 0.5
            else round(_safe_float(info.get("dividendYield")), 2),
            "quote_type": info.get("quoteType") or ("FUTURE" if "=F" in sym else "EQUITY"),
            "market_state": market_state,
            "has_prepost": has_prepost,
            "extended_hours": extended_hours,
        }

    return _cache_get_or_load(key, ttl=30.0, loader=_load)


def _compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def get_candles(symbol: str, timeframe: str = "1D", include_prepost: bool = True) -> dict[str, Any]:
    """Fetch OHLCV candles (with optional pre/post extended-hours) + EMA20, EMA50, VWAP/ATR14, RSI14."""
    sym = symbol.upper().strip()
    tf = timeframe.upper().strip()
    tf_map = {
        "5M": ("5d", "5m", True),
        "15M": ("5d", "15m", True),
        "1H": ("1mo", "60m", True),
        "1D": ("1y", "1d", False),
        "1W": ("5y", "1wk", False),
    }
    period, interval, is_intraday = tf_map.get(tf, ("1y", "1d", False))
    use_prepost = bool(is_intraday and include_prepost)
    cache_key = f"candles:{sym}:{tf}:{'pp' if use_prepost else 'reg'}"
    cached = _cache_get(cache_key, ttl=30.0 if is_intraday else 180.0)
    if cached is not None:
        return cached

    t = yf.Ticker(sym)
    df = t.history(period=period, interval=interval, prepost=use_prepost, auto_adjust=False)
    if (df is None or df.empty) and use_prepost:
        # Fallback for assets (e.g. some futures/indices) that reject prepost intraday requests
        df = t.history(period=period, interval=interval, prepost=False, auto_adjust=False)
    if df is None or df.empty:
        return {
            "symbol": sym,
            "timeframe": tf,
            "is_intraday": is_intraday,
            "include_prepost": include_prepost,
            "has_extended_bars": False,
            "extended_bar_count": 0,
            "quote": get_quote_snapshot(sym),
            "candles": [],
            "ema20": [],
            "ema50": [],
            "vwap": [],
            "volume": [],
            "indicators": {},
        }

    meta = t.history_metadata or {}
    has_prepost_meta = bool(meta.get("hasPrePostMarketData"))
    _, reg_open_hm, reg_close_hm, tz_name = _parse_trading_periods(meta, {})
    try:
        exch_tz = ZoneInfo(tz_name)
    except Exception:
        exch_tz = ZoneInfo("America/New_York")

    df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
    df["EMA20"] = df["Close"].ewm(span=20, adjust=False).mean()
    df["EMA50"] = df["Close"].ewm(span=50, adjust=False).mean()
    df["RSI14"] = _compute_rsi(df["Close"], 14)

    # ATR14
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [
            df["High"] - df["Low"],
            (df["High"] - prev_close).abs(),
            (df["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    df["ATR14"] = tr.rolling(14).mean()

    # Rolling 20-bar VWAP proxy (ffill across zero-volume extended-hours bars)
    typical = (df["High"] + df["Low"] + df["Close"]) / 3.0
    vol = df["Volume"].replace(0, np.nan)
    vol_sum = vol.rolling(20, min_periods=1).sum()
    df["VWAP"] = ((typical * vol).rolling(20, min_periods=1).sum() / vol_sum).ffill()

    candles = []
    ema20 = []
    ema50 = []
    vwap = []
    volume = []
    ext_bar_count = 0
    last_bar_session = "regular"

    seen_times: set[Any] = set()
    for idx, row in df.iterrows():
        session = "regular"
        if is_intraday:
            ts: Any = int(idx.timestamp())
            if use_prepost and has_prepost_meta:
                try:
                    dt_local = idx.tz_convert(exch_tz) if getattr(idx, "tzinfo", None) else datetime.fromtimestamp(ts, tz=exch_tz)
                    hm = (dt_local.hour, dt_local.minute)
                    if hm < reg_open_hm:
                        session = "pre"
                    elif hm >= reg_close_hm:
                        session = "post"
                except Exception:
                    session = "regular"
        else:
            ts = idx.strftime("%Y-%m-%d")
        if ts in seen_times:
            continue
        seen_times.add(ts)

        if session != "regular":
            ext_bar_count += 1
        last_bar_session = session

        o = round(_safe_float(row["Open"]), 4)
        h = round(_safe_float(row["High"]), 4)
        l = round(_safe_float(row["Low"]), 4)
        c = round(_safe_float(row["Close"]), 4)
        v = int(_safe_float(row["Volume"]))

        candles.append({"time": ts, "open": o, "high": h, "low": l, "close": c, "session": session})
        if not math.isnan(row["EMA20"]):
            ema20.append({"time": ts, "value": round(float(row["EMA20"]), 4)})
        if not math.isnan(row["EMA50"]):
            ema50.append({"time": ts, "value": round(float(row["EMA50"]), 4)})
        if not math.isnan(row["VWAP"]):
            vwap.append({"time": ts, "value": round(float(row["VWAP"]), 4)})
        volume.append({"time": ts, "value": v, "isUp": c >= o, "session": session})

    last = df.iloc[-1]
    quote = dict(get_quote_snapshot(sym))

    # Sync live intraday extended-hours bar price with quote.extended_hours so header & rightmost bar match
    if is_intraday and use_prepost and last_bar_session in ("pre", "post") and quote.get("price", 0) > 0:
        last_c = _safe_float(last["Close"])
        if last_c > 0:
            reg_p = _safe_float(quote["price"])
            ext_chg = last_c - reg_p
            ext_pct = (ext_chg / reg_p * 100.0) if reg_p else 0.0
            prev_ext = quote.get("extended_hours") or {}
            quote["extended_hours"] = {
                "session": last_bar_session,
                "label": "盘前" if last_bar_session == "pre" else "盘后",
                "price": round(last_c, 4 if last_c < 5 else 2),
                "change": round(ext_chg, 4 if abs(ext_chg) < 0.2 else 2),
                "change_pct": round(ext_pct, 2),
                "active": bool(prev_ext.get("active", quote.get("market_state") in ("PRE", "POST"))),
            }

    payload = {
        "symbol": sym,
        "timeframe": tf,
        "is_intraday": is_intraday,
        "include_prepost": include_prepost,
        "has_extended_bars": ext_bar_count > 0,
        "extended_bar_count": ext_bar_count,
        "quote": quote,
        "candles": candles,
        "ema20": ema20,
        "ema50": ema50,
        "vwap": vwap,
        "volume": volume,
        "indicators": {
            "ema20": round(_safe_float(last["EMA20"]), 2),
            "ema50": round(_safe_float(last["EMA50"]), 2),
            "vwap": round(_safe_float(last["VWAP"]), 2),
            "rsi14": round(_safe_float(last["RSI14"], 50.0), 2),
            "atr14": round(_safe_float(last["ATR14"]), 2),
            "atr_pct": round(_safe_float(last["ATR14"]) / max(_safe_float(last["Close"]), 1e-6) * 100.0, 2),
            "trend_bias": (
                "多头排列 (EMA20 > EMA50)"
                if _safe_float(last["EMA20"]) > _safe_float(last["EMA50"])
                else "空头排列 (EMA20 < EMA50)"
            ),
        },
    }
    return _cache_set(cache_key, payload)


def get_news_headlines(symbol: str, limit: int = 8) -> list[dict[str, Any]]:
    sym = symbol.upper().strip()
    cache_key = f"news:{sym}"
    cached = _cache_get(cache_key, ttl=180.0)
    if cached is not None:
        return cached

    items: list[dict[str, Any]] = []
    try:
        raw = yf.Ticker(sym).news or []
        for entry in raw[:limit]:
            content = entry.get("content") if isinstance(entry.get("content"), dict) else entry
            title = content.get("title") or entry.get("title") or ""
            publisher = (
                (content.get("provider") or {}).get("displayName")
                if isinstance(content.get("provider"), dict)
                else entry.get("publisher", "")
            )
            url = (
                (content.get("canonicalUrl") or {}).get("url")
                if isinstance(content.get("canonicalUrl"), dict)
                else entry.get("link", "")
            )
            pub_time = content.get("pubDate") or entry.get("providerPublishTime") or ""
            if title:
                items.append(
                    {
                        "title": title,
                        "publisher": publisher or "MarketWire",
                        "url": url or "",
                        "published_at": str(pub_time),
                    }
                )
    except Exception:
        pass
    return _cache_set(cache_key, items)
