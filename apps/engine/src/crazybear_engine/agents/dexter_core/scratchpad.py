"""Disk-Persisted JSONL Scratchpad & Context Window Manager (1:1 port of virattt/dexter src/agent/scratchpad.ts)."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ...storage import DATA_DIR

SCRATCHPAD_DIR = DATA_DIR / "scratchpad"
SCRATCHPAD_DIR.mkdir(parents=True, exist_ok=True)


class DexterScratchpad:
    """Single source of truth for a single research run: logs init/plan/thinking/tool_result/verify/final to .jsonl."""

    def __init__(self, query: str, symbol: str, mode: str) -> None:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        short_id = uuid.uuid4().hex[:6]
        safe_sym = "".join(c for c in symbol.upper() if c.isalnum() or c in ("-", "_")) or "MARKET"
        self.run_id = f"{ts}_{safe_sym}_{short_id}"
        self.filepath: Path = SCRATCHPAD_DIR / f"{self.run_id}.jsonl"
        self.query = query
        self.symbol = symbol
        self.mode = mode
        self.tools_called: list[str] = []
        self.loaded_skills: set[str] = set()
        self.append("init", {"query": query, "symbol": symbol, "mode": mode})

    def append(self, entry_type: str, data: dict[str, Any]) -> None:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "type": entry_type,
            **data,
        }
        try:
            with self.filepath.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except Exception:
            pass

    def log_tool(self, tool_name: str, args: dict[str, Any], result: Any) -> None:
        self.tools_called.append(tool_name)
        raw_str = json.dumps(result, ensure_ascii=False)
        self.append(
            "tool_result",
            {
                "tool": tool_name,
                "args": args,
                "result_chars": len(raw_str),
                "result_preview": raw_str[:4000],
            },
        )

    @staticmethod
    def compact_messages(messages: list[dict[str, Any]], char_budget: int = 34000) -> None:
        """Anthropic/Dexter-style context compaction: trims oldest bulky tool payloads once budget exceeded."""
        total = sum(len(str(m.get("content", ""))) for m in messages)
        if total <= char_budget:
            return
        for idx in range(1, max(1, len(messages) - 4)):
            msg = messages[idx]
            if msg.get("role") == "tool":
                raw = str(msg.get("content", ""))
                if len(raw) > 950:
                    msg["content"] = (
                        f"[Dexter Scratchpad 已压缩 · 原 {len(raw)} 字符，完整记录已落盘 .jsonl] "
                        f"{raw[:780]} ..."
                    )
                    total = sum(len(str(m.get("content", ""))) for m in messages)
                    if total <= char_budget:
                        break
