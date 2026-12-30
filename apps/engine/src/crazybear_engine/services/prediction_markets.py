"""Prediction Markets Macro Signal Layer: Live Polymarket Gamma API macro/policy/commodity odds."""
from __future__ import annotations

import json
from typing import Any

import httpx

from .market_data import _cache_get, _cache_set

MACRO_KEYWORDS = [
    "fed", "fomc", "rate", "cut", "hike", "inflation", "cpi", "recession", "gdp",
    "tariff", "china", "oil", "gold", "bitcoin", "s&p", "nasdaq", "treasury",
    "powell", "war", "iran", "israel", "russia", "ukraine", "nvidia", "ai ", "ecb",
]


def _classify_category(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("fed", "fomc", "rate", "powell", "ecb", "inflation", "cpi")):
        return "货币/通胀"
    if any(k in t for k in ("recession", "gdp", "tariff", "economy", "unemployment")):
        return "宏观/关税"
    if any(k in t for k in ("oil", "gold", "copper", "energy", "opec", "iran", "israel", "russia", "war")):
        return "大宗/地缘"
    if any(k in t for k in ("s&p", "nasdaq", "nvidia", "apple", "tesla", "ai ", "stock", "bitcoin")):
        return "市场/科技"
    return "事件赔率"


def get_prediction_market_signals(query: str = "", limit: int = 12) -> dict[str, Any]:
    """Fetch live active macro/market probabilities from Polymarket public Gamma API (no key needed)."""
    q = query.strip().lower()
    cache_key = f"polymarket:{q}:{limit}"
    cached = _cache_get(cache_key, ttl=180.0)
    if cached is not None:
        return cached

    signals: list[dict[str, Any]] = []
    try:
        url = "https://gamma-api.polymarket.com/events"
        params = {
            "active": "true",
            "closed": "false",
            "limit": 80,
            "order": "volume24hr",
            "ascending": "false",
        }
        resp = httpx.get(url, params=params, timeout=10.0)
        resp.raise_for_status()
        events = resp.json()

        for ev in events:
            title = str(ev.get("title") or "")
            tl = title.lower()
            if q:
                if q not in tl:
                    continue
            else:
                if not any(kw in tl for kw in MACRO_KEYWORDS):
                    continue

            markets = ev.get("markets") or []
            if not markets:
                continue

            # Extract top outcome probability from most liquid active market inside the event
            best_mkt = max(markets, key=lambda m: float(m.get("volumeNum") or m.get("volume") or 0.0))
            outcomes = best_mkt.get("outcomes")
            prices = best_mkt.get("outcomePrices")
            if isinstance(outcomes, str):
                outcomes = json.loads(outcomes)
            if isinstance(prices, str):
                prices = json.loads(prices)

            top_outcome = "Yes"
            prob_pct = 50.0
            if outcomes and prices and len(outcomes) == len(prices):
                try:
                    p_floats = [float(p) for p in prices]
                    # Prefer "Yes" probability if binary, else highest probability outcome
                    if len(outcomes) == 2 and str(outcomes[0]).lower() == "yes":
                        top_outcome = str(best_mkt.get("groupItemTitle") or outcomes[0])
                        prob_pct = round(p_floats[0] * 100.0, 1)
                    else:
                        idx = max(range(len(p_floats)), key=lambda i: p_floats[i])
                        top_outcome = str(outcomes[idx])
                        prob_pct = round(p_floats[idx] * 100.0, 1)
                except Exception:
                    pass

            vol24 = float(ev.get("volume24hr") or 0.0)
            slug = ev.get("slug") or ""
            signals.append(
                {
                    "source": "Polymarket",
                    "category": _classify_category(title),
                    "title": title,
                    "top_outcome": top_outcome,
                    "probability_pct": prob_pct,
                    "volume_24h_usd": round(vol24, 0),
                    "url": f"https://polymarket.com/event/{slug}" if slug else "https://polymarket.com",
                }
            )
            if len(signals) >= limit:
                break

        return _cache_set(
            cache_key,
            {
                "available": True,
                "count": len(signals),
                "signals": signals,
            },
        )
    except Exception as exc:
        return {"available": False, "count": 0, "signals": [], "error": str(exc)}
