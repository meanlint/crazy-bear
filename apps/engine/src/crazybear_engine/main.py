"""FastAPI entrypoint for CrazyBear Terminal Engine."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .agents.dexter_core.skills import discover_skills
from .agents.orchestrator import stream_copilot_response
from .agents.router import get_router_config, mask_router_for_ui, test_tier_connection
from .agents.sentinel import generate_morning_briefing, run_sentinel_scan
from .agents.tradingagents_core.memory import list_memories, update_memory_reflection
from .services.commodities import get_commodities_dashboard
from .services.fundamentals import get_fundamentals_dossier
from .services.market_data import get_candles, get_macro_pulse, get_news_headlines, get_quote_snapshot
from .services.options_quant import get_options_intelligence, simulate_options_strategy
from .services.portfolio import get_portfolio_risk_summary
from .services.prediction_markets import get_prediction_market_signals
from .services.screener import STRATEGY_LENSES, scan_market_opportunities
from .storage import (
    add_position,
    clear_sample_positions,
    delete_position,
    delete_thesis,
    get_setting,
    get_usage_summary,
    init_db,
    list_sentinel_alerts,
    set_setting,
    upsert_thesis,
)

load_dotenv()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="CrazyBear Quant & AI Engine", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "crazybear-engine", "version": "0.1.0"}


# ── Market Data ──
@app.get("/api/market/macro-pulse")
def api_macro_pulse() -> dict[str, Any]:
    return {"items": get_macro_pulse()}


@app.get("/api/market/quote/{symbol}")
def api_quote(symbol: str) -> dict[str, Any]:
    return get_quote_snapshot(symbol)


@app.get("/api/market/candles/{symbol}")
def api_candles(symbol: str, timeframe: str = "1D", include_prepost: bool = True) -> dict[str, Any]:
    return get_candles(symbol, timeframe, include_prepost=include_prepost)


@app.get("/api/market/news/{symbol}")
def api_news(symbol: str) -> dict[str, Any]:
    return {"symbol": symbol.upper(), "items": get_news_headlines(symbol)}


# ── Cross-Asset Opportunity Screener (AI Radar) ──
@app.get("/api/screener/opportunities")
def api_screener_opportunities(
    lens: str = "short_momentum",
    asset_filter: str = "all",
    sector_keyword: str = "",
    limit: int = 8,
    enrich_options: bool = False,
) -> dict[str, Any]:
    return scan_market_opportunities(
        lens=lens,
        asset_filter=asset_filter,
        sector_keyword=sector_keyword,
        limit=limit,
        enrich_options=enrich_options,
    )


@app.get("/api/screener/lenses")
def api_screener_lenses() -> dict[str, Any]:
    return {"lenses": STRATEGY_LENSES}


# ── Options Quant & Payoff Lab ──
@app.get("/api/options/intel/{symbol}")
def api_options_intel(symbol: str, max_expiries: int = 5) -> dict[str, Any]:
    return get_options_intelligence(symbol, max_expiries=max_expiries)


class SimulateStrategyRequest(BaseModel):
    spot: float
    legs: list[dict[str, Any]]
    dte_elapsed: float = 0.0
    iv_shift_pct: float = 0.0
    spot_range_pct: float = 0.25


@app.post("/api/options/simulate")
def api_options_simulate(req: SimulateStrategyRequest) -> dict[str, Any]:
    return simulate_options_strategy(
        spot=req.spot,
        legs=req.legs,
        dte_elapsed=req.dte_elapsed,
        iv_shift_pct=req.iv_shift_pct,
        spot_range_pct=req.spot_range_pct,
    )


# ── Commodities & Macro & Prediction Markets ──
@app.get("/api/commodities/dashboard")
def api_commodities_dashboard(commodity: str = "CL") -> dict[str, Any]:
    return get_commodities_dashboard(commodity)


@app.get("/api/prediction-markets")
def api_prediction_markets(query: str = "", limit: int = 12) -> dict[str, Any]:
    return get_prediction_market_signals(query=query, limit=limit)


# ── Fundamentals, SEC EDGAR & Thesis Tracker ──
@app.get("/api/fundamentals/{symbol}")
def api_fundamentals(symbol: str, wacc_pct: float = 9.5, terminal_growth_pct: float = 3.0) -> dict[str, Any]:
    return get_fundamentals_dossier(symbol, wacc_pct=wacc_pct, terminal_growth_pct=terminal_growth_pct)


class ThesisCreateRequest(BaseModel):
    symbol: str
    horizon: str = "long"
    stance: str = "bullish"
    thesis: str
    breakers: list[str] | str = []
    target_price: float | None = None
    stop_price: float | None = None


@app.post("/api/theses")
def api_create_thesis(req: ThesisCreateRequest) -> dict[str, Any]:
    return upsert_thesis(req.model_dump())


@app.delete("/api/theses/{thesis_id}")
def api_delete_thesis(thesis_id: int) -> dict[str, Any]:
    ok = delete_thesis(thesis_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Thesis not found")
    return {"ok": True}


# ── Portfolio Risk Ledger ──
@app.get("/api/portfolio")
def api_portfolio() -> dict[str, Any]:
    return get_portfolio_risk_summary()


class PositionCreateRequest(BaseModel):
    symbol: str
    asset_type: str = "stock"
    quantity: float
    avg_cost: float
    option_type: str | None = None
    strike: float | None = None
    expiry: str | None = None
    notes: str = ""


@app.post("/api/portfolio/positions")
def api_add_position(req: PositionCreateRequest) -> dict[str, Any]:
    return add_position(req.model_dump())


@app.delete("/api/portfolio/positions/{pos_id}")
def api_delete_position(pos_id: int) -> dict[str, Any]:
    ok = delete_position(pos_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Position not found")
    return {"ok": True}


@app.post("/api/portfolio/clear-samples")
def api_clear_samples() -> dict[str, Any]:
    removed = clear_sample_positions()
    return {"ok": True, "removed": removed}


# ── Model Router, Data Keys, MCP Servers & Usage ──
@app.get("/api/settings/router")
def api_get_router() -> dict[str, Any]:
    return {
        "router": mask_router_for_ui(get_router_config()),
        "data_keys": get_setting("data_keys", {}),
        "mcp_servers": get_setting("mcp_servers", []),
        "watchlist": get_setting("watchlist", []),
        "usage": get_usage_summary(),
    }


class UpdateRouterRequest(BaseModel):
    tiers: dict[str, dict[str, Any]]
    auto_escalate: bool = True
    escalation_score_threshold: int = 75


@app.put("/api/settings/router")
def api_update_router(req: UpdateRouterRequest) -> dict[str, Any]:
    existing = get_router_config()
    existing_tiers = existing.get("tiers", {})
    merged_tiers: dict[str, Any] = {}
    for tier_name, incoming in req.tiers.items():
        prev = existing_tiers.get(tier_name, {})
        # Keep previous api_key if user left input blank in UI
        new_key = str(incoming.get("api_key", "")).strip()
        merged_tiers[tier_name] = {
            **prev,
            **incoming,
            "api_key": new_key if new_key else prev.get("api_key", ""),
        }
    updated = {
        "tiers": merged_tiers,
        "auto_escalate": req.auto_escalate,
        "escalation_score_threshold": req.escalation_score_threshold,
    }
    set_setting("model_router", updated)
    return {"ok": True, "router": mask_router_for_ui(updated)}


class TestModelRequest(BaseModel):
    tier: str
    provider: str
    model: str
    api_key: str = ""
    base_url: str = ""


@app.post("/api/settings/router/test")
async def api_test_model(req: TestModelRequest) -> dict[str, Any]:
    cfg = req.model_dump()
    if not cfg["api_key"]:
        prev = get_router_config().get("tiers", {}).get(req.tier, {})
        cfg["api_key"] = prev.get("api_key", "")
    return await test_tier_connection(cfg)


@app.put("/api/settings/data-keys")
def api_update_data_keys(payload: dict[str, str]) -> dict[str, Any]:
    cur = get_setting("data_keys", {}) or {}
    cur.update(payload)
    set_setting("data_keys", cur)
    return {"ok": True, "data_keys": cur}


@app.put("/api/settings/mcp-servers")
def api_update_mcp(servers: list[dict[str, Any]]) -> dict[str, Any]:
    set_setting("mcp_servers", servers)
    return {"ok": True, "mcp_servers": servers}


@app.put("/api/settings/watchlist")
def api_update_watchlist(watchlist: list[dict[str, Any]]) -> dict[str, Any]:
    set_setting("watchlist", watchlist)
    return {"ok": True, "watchlist": watchlist}


# ── AI CIO Copilot SSE Streaming ──
class CopilotChatRequest(BaseModel):
    message: str
    history: list[dict[str, str]] = []
    active_symbol: str = "NVDA"
    ui_context: dict[str, Any] = {}
    mode: str = "balanced"  # flagship | balanced | debate | sentinel
    horizon: str = "auto"   # auto | short | medium | long


@app.post("/api/copilot/stream")
async def api_copilot_stream(req: CopilotChatRequest) -> StreamingResponse:
    return StreamingResponse(
        stream_copilot_response(
            message=req.message,
            history=req.history,
            active_symbol=req.active_symbol,
            ui_context=req.ui_context,
            mode=req.mode,
            horizon=req.horizon,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ── Proactive Sentinel & Morning Briefing ──
@app.get("/api/sentinel/alerts")
def api_sentinel_alerts() -> dict[str, Any]:
    return {"alerts": list_sentinel_alerts(30), "watchlist": get_setting("watchlist", [])}


@app.post("/api/sentinel/scan")
async def api_sentinel_scan() -> dict[str, Any]:
    return await run_sentinel_scan()


@app.post("/api/sentinel/morning-briefing")
async def api_morning_briefing() -> dict[str, Any]:
    return await generate_morning_briefing()


# ── Dexter Skills Registry & TradingAgents BM25 Episodic Memory ──
@app.get("/api/skills")
def api_list_skills() -> dict[str, Any]:
    return {"skills": [{k: v for k, v in s.items() if k != "instructions"} for s in discover_skills()]}


@app.get("/api/memories")
def api_list_memories(limit: int = 25) -> dict[str, Any]:
    return {"memories": list_memories(limit=limit)}


class ReflectMemoryRequest(BaseModel):
    outcome: str = "win"  # win | loss | neutral
    lesson: str


@app.post("/api/memories/{mem_id}/reflect")
def api_reflect_memory(mem_id: int, req: ReflectMemoryRequest) -> dict[str, Any]:
    ok = update_memory_reflection(mem_id, req.outcome, req.lesson)
    if not ok:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"ok": True}
