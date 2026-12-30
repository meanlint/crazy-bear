"""FinancialSituationMemory (Port of TauricResearch/TradingAgents memory.py using SQLite + BM25, zero embedding API cost)."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from rank_bm25 import BM25Okapi

from ...storage import get_conn


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _tokenize(text: str) -> list[str]:
    """Bilingual tokenizer supporting English financial tickers/terms and Chinese character bigrams."""
    t = (text or "").lower()
    en_tokens = re.findall(r"[a-z0-9_=-]{2,}", t)
    cn_chars = re.findall(r"[\u4e00-\u9fff]", t)
    cn_bigrams = [cn_chars[i] + cn_chars[i + 1] for i in range(len(cn_chars) - 1)]
    return en_tokens + cn_bigrams + cn_chars


def init_memory_table() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ta_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'portfolio_manager',
                situation TEXT NOT NULL,
                decision TEXT NOT NULL,
                lesson TEXT NOT NULL DEFAULT '',
                outcome TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def record_memory(
    symbol: str,
    situation: str,
    decision: str,
    lesson: str = "",
    role: str = "portfolio_manager",
    outcome: str = "pending",
) -> dict[str, Any]:
    init_memory_table()
    now = _now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO ta_memories (symbol, role, situation, decision, lesson, outcome, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (symbol.upper().strip(), role, situation[:2000], decision[:1000], lesson[:1200], outcome, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM ta_memories WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def update_memory_reflection(mem_id: int, outcome: str, lesson: str) -> bool:
    init_memory_table()
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE ta_memories SET outcome = ?, lesson = ? WHERE id = ?",
            (outcome, lesson[:1200], mem_id),
        )
        conn.commit()
        return cur.rowcount > 0


def list_memories(limit: int = 20) -> list[dict[str, Any]]:
    init_memory_table()
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM ta_memories ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


def recall_similar_situations(current_situation: str, symbol: str = "", top_k: int = 3) -> list[dict[str, Any]]:
    """Retrieve top-K most similar past market situations & lessons using BM25."""
    init_memory_table()
    with get_conn() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM ta_memories ORDER BY id DESC LIMIT 200").fetchall()]
    if not rows:
        return []

    query_tokens = _tokenize(f"{symbol} {current_situation}")
    if not query_tokens:
        return rows[:top_k]

    corpus = [_tokenize(f"{r['symbol']} {r['situation']} {r['decision']} {r['lesson']}") for r in rows]
    try:
        bm25 = BM25Okapi(corpus)
        scores = bm25.get_scores(query_tokens)
        ranked = sorted(zip(scores, rows), key=lambda x: x[0], reverse=True)
        out = []
        for sc, r in ranked[:top_k]:
            if sc > 0.1:
                out.append({**r, "similarity_score": round(float(sc), 2)})
        return out
    except Exception:
        return rows[:top_k]
