"""Local SQLite storage for CrazyBear Terminal (settings, portfolio, theses, usage, sentinel alerts)."""
from __future__ import annotations

import copy
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[4]
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "crazybear.db"

DEFAULT_MODEL_ROUTER: dict[str, Any] = {
    "tiers": {
        "flagship": {
            "label": "旗舰重推理 (CIO / 红蓝军辩论)",
            "provider": "gemini",
            "model": "gemini/gemini-2.5-pro",
            "api_key": "",
            "base_url": "",
            "temperature": 0.3,
            "max_tokens": 4096,
            "input_price_per_m": 1.25,
            "output_price_per_m": 10.0,
        },
        "balanced": {
            "label": "高速均衡 (日常投研 / 工具调度)",
            "provider": "gemini",
            "model": "gemini/gemini-2.5-flash",
            "api_key": "",
            "base_url": "",
            "temperature": 0.25,
            "max_tokens": 3072,
            "input_price_per_m": 0.15,
            "output_price_per_m": 0.60,
        },
        "sentinel": {
            "label": "极致性价比 (7×24 后台哨兵监控)",
            "provider": "deepseek",
            "model": "deepseek/deepseek-chat",
            "api_key": "",
            "base_url": "",
            "temperature": 0.1,
            "max_tokens": 1024,
            "input_price_per_m": 0.14,
            "output_price_per_m": 0.28,
        },
    },
    "auto_escalate": True,
    "escalation_score_threshold": 75,
}

DEFAULT_DATA_KEYS: dict[str, str] = {
    "edgar_identity": "CrazyBearQuant research@crazybear.local",
    "tavily_api_key": "",
    "exa_api_key": "",
    "fred_api_key": "",
    "eia_api_key": "",
    "polygon_api_key": "",
    "unusual_whales_api_key": "",
    "tradier_api_key": "",
    "alpaca_api_key": "",
    "alpaca_secret_key": "",
}

DEFAULT_WATCHLIST: list[dict[str, Any]] = [
    {"symbol": "NVDA", "asset_type": "stock", "horizon": "medium", "note": "AI 算力龙头 / 高 Gamma 标的"},
    {"symbol": "SPY", "asset_type": "stock", "horizon": "short", "note": "标普500 / 0DTE GEX 锚"},
    {"symbol": "TSLA", "asset_type": "stock", "horizon": "short", "note": "高波动期权博弈"},
    {"symbol": "MSFT", "asset_type": "stock", "horizon": "long", "note": "云与AI基本面复利"},
    {"symbol": "GC=F", "asset_type": "commodity", "horizon": "medium", "note": "COMEX 黄金期货"},
    {"symbol": "CL=F", "asset_type": "commodity", "horizon": "short", "note": "WTI 原油期货"},
    {"symbol": "HG=F", "asset_type": "commodity", "horizon": "long", "note": "COMEX 铜 / AI电力周期"},
]

DEFAULT_MCP_SERVERS: list[dict[str, Any]] = [
    {
        "id": "edgartools",
        "name": "SEC EDGAR (edgartools built-in)",
        "transport": "builtin",
        "command": "python -m edgar.ai",
        "enabled": True,
        "status": "ready",
        "description": "免 Key 直连 SEC 官方 10-K / 10-Q / 8-K / Form 4 XBRL 溯源数据",
    },
    {
        "id": "cftc-cot-fred",
        "name": "Macro & Commodities (CFTC COT + FRED + EIA)",
        "transport": "builtin",
        "command": "builtin://commodities",
        "enabled": True,
        "status": "ready",
        "description": "CFTC 持仓报告百分位、期货期限结构、美联储 FRED 与 EIA 能源数据",
    },
    {
        "id": "polymarket-kalshi",
        "name": "Prediction Markets (Polymarket + Kalshi)",
        "transport": "builtin",
        "command": "builtin://prediction_markets",
        "enabled": True,
        "status": "ready",
        "description": "真金白银博弈出的 FOMC 降息、CPI、衰退与地缘冲突实时概率",
    },
    {
        "id": "options-quant-kernel",
        "name": "Options GEX & Payoff Quant Kernel",
        "transport": "builtin",
        "command": "builtin://options_quant",
        "enabled": True,
        "status": "ready",
        "description": "Black-Scholes Greeks、做市商 GEX/Zero-Gamma、3D IV 曲面与多腿压力测试",
    },
    {
        "id": "openbb-mcp",
        "name": "OpenBB MCP Server (External)",
        "transport": "stdio",
        "command": "uvx --from openbb-mcp-server --with openbb openbb-mcp --transport stdio",
        "enabled": False,
        "status": "optional",
        "description": "可选热插拔：挂载 OpenBB 统一数据底座与扩展数据源",
    },
    {
        "id": "unusual-whales-mcp",
        "name": "Unusual Whales Official MCP (External)",
        "transport": "stdio",
        "command": "npx -y @unusualwhales/mcp-server",
        "enabled": False,
        "status": "optional",
        "description": "可选热插拔：接入付费期权扫单流、暗池大单与机构订单流",
    },
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS kv_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                asset_type TEXT NOT NULL DEFAULT 'stock',
                quantity REAL NOT NULL,
                avg_cost REAL NOT NULL,
                option_type TEXT,
                strike REAL,
                expiry TEXT,
                notes TEXT DEFAULT '',
                is_sample INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS theses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                horizon TEXT NOT NULL DEFAULT 'long',
                stance TEXT NOT NULL DEFAULT 'bullish',
                thesis TEXT NOT NULL,
                breakers TEXT NOT NULL DEFAULT '[]',
                target_price REAL,
                stop_price REAL,
                status TEXT NOT NULL DEFAULT 'active',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS usage_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tier TEXT NOT NULL,
                model TEXT NOT NULL,
                task_type TEXT NOT NULL,
                prompt_tokens INTEGER NOT NULL DEFAULT 0,
                completion_tokens INTEGER NOT NULL DEFAULT 0,
                cost_usd REAL NOT NULL DEFAULT 0.0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sentinel_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                severity TEXT NOT NULL,
                score INTEGER NOT NULL DEFAULT 50,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                escalated INTEGER NOT NULL DEFAULT 0,
                flagship_analysis TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )

        # Seed defaults if missing
        defaults = {
            "model_router": DEFAULT_MODEL_ROUTER,
            "data_keys": DEFAULT_DATA_KEYS,
            "watchlist": DEFAULT_WATCHLIST,
            "mcp_servers": DEFAULT_MCP_SERVERS,
        }
        for k, v in defaults.items():
            row = conn.execute("SELECT 1 FROM kv_settings WHERE key = ?", (k,)).fetchone()
            if not row:
                # Hydrate env API keys if present in environment
                if k == "model_router":
                    v = json.loads(json.dumps(v))
                    if os.getenv("GEMINI_API_KEY"):
                        v["tiers"]["flagship"]["api_key"] = os.getenv("GEMINI_API_KEY", "")
                        v["tiers"]["balanced"]["api_key"] = os.getenv("GEMINI_API_KEY", "")
                    if os.getenv("DEEPSEEK_API_KEY"):
                        v["tiers"]["sentinel"]["api_key"] = os.getenv("DEEPSEEK_API_KEY", "")
                    if os.getenv("OPENAI_API_KEY") and not v["tiers"]["flagship"]["api_key"]:
                        v["tiers"]["flagship"]["provider"] = "openai"
                        v["tiers"]["flagship"]["model"] = "openai/gpt-4o"
                        v["tiers"]["flagship"]["api_key"] = os.getenv("OPENAI_API_KEY", "")
                conn.execute(
                    "INSERT INTO kv_settings (key, value, updated_at) VALUES (?, ?, ?)",
                    (k, json.dumps(v, ensure_ascii=False), _now_iso()),
                )

        # Seed sample positions on fresh install so the cockpit is immediately demonstrable
        pos_count = conn.execute("SELECT COUNT(*) as c FROM positions").fetchone()["c"]
        if pos_count == 0:
            now = _now_iso()
            sample_positions = [
                ("NVDA", "stock", 100, 128.50, None, None, None, "核心 AI 算力多头底仓 [示例]", 1, now),
                ("NVDA", "option", -1, 4.20, "call", 155.0, "2027-01-15", "备兑 Call 收租 (Covered Call) [示例]", 1, now),
                ("SPY", "option", 1, 5.60, "put", 580.0, "2027-01-15", "组合尾部风险保护 Put [示例]", 1, now),
                ("GLD", "commodity", 50, 248.00, None, None, None, "宏观对冲黄金 ETF 仓位 [示例]", 1, now),
            ]
            conn.executemany(
                """
                INSERT INTO positions (symbol, asset_type, quantity, avg_cost, option_type, strike, expiry, notes, is_sample, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                sample_positions,
            )

        # Seed sample thesis tracker
        thesis_count = conn.execute("SELECT COUNT(*) as c FROM theses").fetchone()["c"]
        if thesis_count == 0:
            now = _now_iso()
            conn.execute(
                """
                INSERT INTO theses (symbol, horizon, stance, thesis, breakers, target_price, stop_price, status, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "NVDA",
                    "long",
                    "bullish",
                    "数据中心推理+训练资本开支周期延续，CUDA+NVLink生态护城河维持高毛利与强自由现金流。",
                    json.dumps(
                        [
                            "毛利率连续 2 个季度跌破 70%",
                            "四大云厂商年度 Capex 指引同步下修",
                            "自定义 ASIC 在推理端份额增速超出预期导致数据中心 YoY 增速跌破 25%",
                        ],
                        ensure_ascii=False,
                    ),
                    175.0,
                    112.0,
                    "active",
                    now,
                ),
            )
        conn.commit()


_SETTINGS_LOCK = threading.RLock()
_SETTINGS_CACHE: dict[str, Any] = {}


def get_setting(key: str, default: Any = None) -> Any:
    with _SETTINGS_LOCK:
        if key in _SETTINGS_CACHE:
            return copy.deepcopy(_SETTINGS_CACHE[key])
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM kv_settings WHERE key = ?", (key,)).fetchone()
        if not row:
            return default
        val = json.loads(row["value"])
    with _SETTINGS_LOCK:
        _SETTINGS_CACHE[key] = copy.deepcopy(val)
    return val


def set_setting(key: str, value: Any) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO kv_settings (key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (key, json.dumps(value, ensure_ascii=False), _now_iso()),
        )
        conn.commit()
    with _SETTINGS_LOCK:
        _SETTINGS_CACHE[key] = copy.deepcopy(value)


def list_positions() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM positions ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]


def add_position(payload: dict[str, Any]) -> dict[str, Any]:
    now = _now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO positions (symbol, asset_type, quantity, avg_cost, option_type, strike, expiry, notes, is_sample, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                payload["symbol"].upper().strip(),
                payload.get("asset_type", "stock"),
                float(payload["quantity"]),
                float(payload["avg_cost"]),
                payload.get("option_type"),
                float(payload["strike"]) if payload.get("strike") not in (None, "") else None,
                payload.get("expiry") or None,
                payload.get("notes", ""),
                now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM positions WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def delete_position(pos_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM positions WHERE id = ?", (pos_id,))
        conn.commit()
        return cur.rowcount > 0


def clear_sample_positions() -> int:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM positions WHERE is_sample = 1")
        conn.commit()
        return cur.rowcount


def list_theses(symbol: str | None = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if symbol:
            rows = conn.execute(
                "SELECT * FROM theses WHERE UPPER(symbol) = ? ORDER BY updated_at DESC",
                (symbol.upper(),),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM theses ORDER BY updated_at DESC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["breakers"] = json.loads(d["breakers"])
            except Exception:
                d["breakers"] = []
            out.append(d)
        return out


def upsert_thesis(payload: dict[str, Any]) -> dict[str, Any]:
    now = _now_iso()
    breakers = payload.get("breakers", [])
    if isinstance(breakers, str):
        breakers = [b.strip() for b in breakers.split("\n") if b.strip()]
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO theses (symbol, horizon, stance, thesis, breakers, target_price, stop_price, status, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload["symbol"].upper().strip(),
                payload.get("horizon", "long"),
                payload.get("stance", "bullish"),
                payload["thesis"],
                json.dumps(breakers, ensure_ascii=False),
                float(payload["target_price"]) if payload.get("target_price") not in (None, "") else None,
                float(payload["stop_price"]) if payload.get("stop_price") not in (None, "") else None,
                payload.get("status", "active"),
                now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM theses WHERE id = ?", (cur.lastrowid,)).fetchone()
        d = dict(row)
        d["breakers"] = json.loads(d["breakers"])
        return d


def delete_thesis(thesis_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM theses WHERE id = ?", (thesis_id,))
        conn.commit()
        return cur.rowcount > 0


def log_usage(tier: str, model: str, task_type: str, prompt_tokens: int, completion_tokens: int, cost_usd: float) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO usage_log (tier, model, task_type, prompt_tokens, completion_tokens, cost_usd, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (tier, model, task_type, int(prompt_tokens), int(completion_tokens), float(cost_usd), _now_iso()),
        )
        conn.commit()


def get_usage_summary() -> dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT tier,
                   COUNT(*) as calls,
                   COALESCE(SUM(prompt_tokens), 0) as prompt_tokens,
                   COALESCE(SUM(completion_tokens), 0) as completion_tokens,
                   COALESCE(SUM(cost_usd), 0.0) as cost_usd
            FROM usage_log
            GROUP BY tier
            """
        ).fetchall()
        by_tier = {r["tier"]: dict(r) for r in rows}
        total_cost = sum(r["cost_usd"] for r in by_tier.values())
        total_tokens = sum(r["prompt_tokens"] + r["completion_tokens"] for r in by_tier.values())
        recent = conn.execute("SELECT * FROM usage_log ORDER BY id DESC LIMIT 20").fetchall()
        return {
            "total_cost_usd": round(total_cost, 6),
            "total_tokens": int(total_tokens),
            "by_tier": by_tier,
            "recent": [dict(r) for r in recent],
        }


def save_sentinel_alert(
    symbol: str,
    severity: str,
    score: int,
    title: str,
    summary: str,
    escalated: bool = False,
    flagship_analysis: str = "",
) -> dict[str, Any]:
    now = _now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO sentinel_alerts (symbol, severity, score, title, summary, escalated, flagship_analysis, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (symbol.upper(), severity, int(score), title, summary, 1 if escalated else 0, flagship_analysis, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM sentinel_alerts WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def list_sentinel_alerts(limit: int = 30) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM sentinel_alerts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
