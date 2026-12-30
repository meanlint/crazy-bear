"""Live market data, OHLCV candles, technical indicators, and Macro Pulse feed."""
from __future__ import annotations

import math
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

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


def get_quote_snapshot(symbol: str) -> dict[str, Any]:
    sym = symbol.upper().strip()
    key = f"quote:{sym}"

    def _load() -> dict[str, Any]:
        # Run history and cached info concurrently to cut latency in half
        def _fetch_hist():
            try:
                return yf.Ticker(sym).history(period="1mo", interval="1d", auto_adjust=False)
            except Exception:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_hist = pool.submit(_fetch_hist)
            f_info = pool.submit(get_ticker_info, sym)
            hist = f_hist.result()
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

        if price == 0.0:
            price = _safe_float(info.get("regularMarketPrice") or info.get("currentPrice"))
        if prev_close == 0.0:
            prev_close = _safe_float(info.get("previousClose"), price)

        change = price - prev_close
        change_pct = (change / prev_close * 100.0) if prev_close else 0.0

        return {
            "symbol": sym,
            "name": info.get("shortName") or info.get("longName") or sym,
            "sector": info.get("sector") or ("Commodity/Futures" if "=F" in sym else "ETF / Index"),
            "industry": info.get("industry") or "",
            "currency": info.get("currency") or "USD",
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


def get_candles(symbol: str, timeframe: str = "1D") -> dict[str, Any]:
    """Fetch OHLCV candles + EMA20, EMA50, VWAP/ATR14, RSI14 for Lightweight Charts v5."""
    sym = symbol.upper().strip()
    tf = timeframe.upper().strip()
    tf_map = {
        "15M": ("5d", "15m", True),
        "1H": ("1mo", "60m", True),
        "1D": ("1y", "1d", False),
        "1W": ("5y", "1wk", False),
    }
    period, interval, is_intraday = tf_map.get(tf, ("1y", "1d", False))
    cache_key = f"candles:{sym}:{tf}"
    cached = _cache_get(cache_key, ttl=45.0 if is_intraday else 180.0)
    if cached is not None:
        return cached

    t = yf.Ticker(sym)
    df = t.history(period=period, interval=interval, auto_adjust=False)
    if df is None or df.empty:
        return {"symbol": sym, "timeframe": tf, "candles": [], "ema20": [], "ema50": [], "volume": [], "indicators": {}}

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

    # Rolling 20-bar VWAP proxy
    typical = (df["High"] + df["Low"] + df["Close"]) / 3.0
    vol = df["Volume"].replace(0, np.nan)
    df["VWAP"] = (typical * vol).rolling(20, min_periods=1).sum() / vol.rolling(20, min_periods=1).sum()

    candles = []
    ema20 = []
    ema50 = []
    vwap = []
    volume = []

    seen_times: set[Any] = set()
    for idx, row in df.iterrows():
        if is_intraday:
            ts: Any = int(idx.timestamp())
        else:
            ts = idx.strftime("%Y-%m-%d")
        if ts in seen_times:
            continue
        seen_times.add(ts)

        o = round(_safe_float(row["Open"]), 4)
        h = round(_safe_float(row["High"]), 4)
        l = round(_safe_float(row["Low"]), 4)
        c = round(_safe_float(row["Close"]), 4)
        v = int(_safe_float(row["Volume"]))

        candles.append({"time": ts, "open": o, "high": h, "low": l, "close": c})
        if not math.isnan(row["EMA20"]):
            ema20.append({"time": ts, "value": round(float(row["EMA20"]), 4)})
        if not math.isnan(row["EMA50"]):
            ema50.append({"time": ts, "value": round(float(row["EMA50"]), 4)})
        if not math.isnan(row["VWAP"]):
            vwap.append({"time": ts, "value": round(float(row["VWAP"]), 4)})
        volume.append({"time": ts, "value": v, "isUp": c >= o})

    last = df.iloc[-1]
    quote = get_quote_snapshot(sym)

    payload = {
        "symbol": sym,
        "timeframe": tf,
        "is_intraday": is_intraday,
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
