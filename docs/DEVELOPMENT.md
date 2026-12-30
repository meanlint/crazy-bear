# CrazyBear Terminal — Developer Guide

**English** | [简体中文](./DEVELOPMENT.zh-CN.md) · [Back to README](../README.md) · [User Guide](./USER_GUIDE.md)

This document is designed so you can clone **CrazyBear Terminal** on a fresh machine (Linux, macOS, or Windows WSL2) and resume development within 5 minutes, with full clarity on architecture, protocols, extension points, and verification workflows.

---

## 1. Fresh-Machine Bootstrap (5-Minute Setup)

### Required Toolchains
| Tool | Recommended Version | Install Command |
| :--- | :--- | :--- |
| **Git** | 2.30+ | System package manager |
| **uv** (Python manager) | 0.6+ | `curl -LsSf https://astral.sh/uv/install.sh \| sh` (or `pacman -S uv` / `brew install uv`) |
| **Node.js** | 20 LTS – 26 | `nvm install --lts` (or `pacman -S nodejs npm` / `brew install node`) |
| **pnpm** | 10+ | `corepack enable && corepack prepare pnpm@latest --activate` (or `npm i -g pnpm`) |

> **Python Note**: `apps/engine/pyproject.toml` pins `requires-python = ">=3.11,<3.14"` because several scientific/financial wheels lag on Python 3.14. **`uv sync --python 3.12`** automatically downloads an isolated Python 3.12 runtime into `apps/engine/.venv` without touching your system Python.

### Clone & Install
```bash
git clone https://github.com/meanlint/crazy-bear.git
cd crazy-bear

# 1. Backend Python 3.12 virtual environment
cd apps/engine
uv sync --python 3.12

# 2. Frontend Next.js dependencies
cd ../web
pnpm install
```

### Run in Development Mode (Hot Reload)
Open two terminals (or use `tmux`):

**Terminal 1 — Python FastAPI Engine (`:8765`, auto-reload):**
```bash
cd apps/engine
uv run uvicorn crazybear_engine.main:app --host 127.0.0.1 --port 8765 --reload
```

**Terminal 2 — Next.js Web Terminal (`:3000`, HMR):**
```bash
cd apps/web
pnpm dev
```

*(For quick production-like single-command launch, run `./start.sh` from the repo root.)*

### Optional `.env` Setup
You can either configure keys visually inside **Model Router** (stored in `data/crazybear.db`), or copy `.env.example` to `apps/engine/.env`—on first DB initialization, `storage.py` automatically seeds `GEMINI_API_KEY`, `DEEPSEEK_API_KEY`, or `OPENAI_API_KEY` from environment variables.

---

## 2. Repository Structure & Module Map

```text
crazybear/
├── apps/
│   ├── engine/                              # Python FastAPI Quant + Multi-Agent Backend
│   │   ├── pyproject.toml                   # Python dependencies & hatchling build config
│   │   ├── uv.lock                          # Deterministic lockfile
│   │   └── src/crazybear_engine/
│   │       ├── main.py                      # FastAPI routes (REST + SSE streaming)
│   │       ├── storage.py                   # SQLite schema & CRUD (settings, portfolio, theses, usage, alerts)
│   │       ├── services/                    # Deterministic quant & market data services (ZERO LLM calls)
│   │       │   ├── market_data.py           # Macro Pulse, OHLCV candles, EMA/VWAP/RSI/ATR, news
│   │       │   ├── options_quant.py         # Vectorized Black-Scholes, Dealer GEX/Flip/Walls, 3D IV, UOA, Payoff
│   │       │   ├── commodities.py           # Futures term structure, CFTC COT percentiles, FRED, EIA
│   │       │   ├── fundamentals.py          # SEC EDGAR (edgartools) citations & Reverse-DCF solver
│   │       │   ├── deep_finance.py          # Multi-period 3-statement financials, Form 4 insiders, Peer Comps
│   │       │   ├── prediction_markets.py    # Live Polymarket Gamma API macro/geopolitical odds
│   │       │   ├── screener.py              # 42+ ticker cross-asset opportunity scanner (6 lenses)
│   │       │   ├── portfolio.py             # Live MTM, Beta-Weighted SPY Delta, Greeks & 4 stress tests
│   │       │   └── web_research.py          # Tavily / Exa / DuckDuckGo (ddgs) / Google News RSS + Webpage reader
│   │       └── agents/                      # LLM Orchestration & Dual-Core Architecture
│   │           ├── router.py                # LiteLLM 3-tier BYOK router + true token/reasoning streaming
│   │           ├── tools.py                 # 17 agent tool JSON schemas & async dispatcher (emits GenUI/UI actions)
│   │           ├── orchestrator.py          # Pure thin router -> Tier-3 triage -> Dexter or TradingAgents
│   │           ├── sentinel.py              # Tier-3 watchlist screening -> Tier-1 escalation + Morning Briefing
│   │           ├── dexter_core/             # Port of virattt/dexter
│   │           │   ├── skills.py            # Dynamic `/skills/*/SKILL.md` frontmatter loader
│   │           │   ├── scratchpad.py        # Disk `.jsonl` audit logger + context compaction
│   │           │   └── agent.py             # Tier-3 semantic triage + 10-step autonomous loop + self-validation
│   │           └── tradingagents_core/      # Port of TauricResearch/TradingAgents
│   │               ├── memory.py            # SQLite + BM25 bilingual episodic financial memory
│   │               └── graph.py             # 5-Stage Institutional Firm Pipeline (4 Analysts -> Debate -> Trader -> 3-Way Risk -> PM)
│   │
│   └── web/                                 # Next.js 15 + React 19 + TypeScript Precision-Dark UI
│       ├── next.config.ts                   # Proxies `/api/engine/*` -> `http://127.0.0.1:8765/api/*`
│       └── src/
│           ├── app/
│           │   ├── globals.css              # 4-theme CSS variables (Obsidian/Midnight/Daylight/Paper) & Dockview skin
│           │   ├── layout.tsx               # Inter + JetBrains Mono fonts & metadata
│           │   └── page.tsx                 # Top bar + DockWorkspace + resizable/expandable CopilotDock
│           ├── store/terminalStore.ts       # Global Zustand state (activeSymbol, presets, theme, colorMode, UI sync)
│           ├── lib/
│           │   ├── api.ts                   # Typed REST client + Direct SSE parser (`:8765/api/copilot/stream`)
│           │   ├── format.ts                # Red/Green palette helpers & tabular number formatters
│           │   └── theme.ts                 # 4-theme registry & live TradingView/ECharts canvas color tokens
│           └── components/
│               ├── TopPulseBar.tsx          # Macro tape, presets, portfolio HUD, color toggle, modal triggers
│               ├── DockWorkspace.tsx        # Dockview layout manager + 3 tactical presets
│               ├── CommandPalette.tsx       # Raycast-style Cmd+K omni-bar
│               ├── panels/                  # ChartPanel, OptionsLabPanel, CommoditiesMacroPanel, FundamentalsPanel, PortfolioRiskPanel, OpportunityRadarPanel
│               ├── copilot/                 # CopilotDock (sessions, plan, thinking, audit) + GenUICards (8 card types)
│               └── modals/                  # ModelRouterModal (BYOK/MCP/Usage) + SentinelModal (Scan/Briefing)
│
├── skills/                                  # Dynamic SKILL.md playbooks (hot-loaded at runtime)
├── data/                                    # Git-ignored local SQLite DB, parquet cache & `.jsonl` scratchpads
├── docs/                                    # Bilingual User & Developer Guides
├── start.sh                                 # Single-command launcher
├── LICENSE                                  # Apache-2.0
└── NOTICE                                   # Third-party attributions
```

---

## 3. Core Architectural Contracts

### A. REST vs. Direct SSE Transport
- Standard JSON calls go through Next.js rewrites: `/api/engine/*` → `http://127.0.0.1:8765/api/*`.
- **Copilot SSE Streaming** (`streamCopilot` in `apps/web/src/lib/api.ts`) connects **directly** to `http://<hostname>:8765/api/copilot/stream` to avoid Next.js rewrite idle timeouts during long flagship reasoning runs. The FastAPI engine emits a heartbeat `status` event every **2 seconds**.

### B. AG-UI Inspired SSE Event Protocol
Every message from `/api/copilot/stream` uses standard SSE frames (`event: <name>\ndata: <json>\n\n`):

| Event | Payload Shape | UI Behavior |
| :--- | :--- | :--- |
| `plan` | `{ title, steps: [{ id, title, status }] }` | Renders live Dexter / TradingAgents progress checklist |
| `status` | `{ agent, tool, status, detail, tool_args?, tool_result? }` | Updates Mission Control trace + clickable JSON audit drawer |
| `reasoning` | `{ delta }` | Appends live thinking tokens into collapsible reasoning box |
| `ui_action` | `{ action: "switch_symbol" \| "switch_preset" \| "focus_panel" \| "load_option_strategy", ... }` | Remotely controls the left Dockview workspace |
| `gen_ui` | `{ type: "<card_type>", data: {...} }` | Mounts interactive React widget inline in chat |
| `token` | `{ delta }` | Streams Markdown prose response |
| `usage` | `{ tier, model, prompt_tokens, completion_tokens, cost_usd }` | Updates live session & database cost ledger |
| `done` | `{ tier, model, scratchpad_id? }` | Finalizes stream |

### C. Local SQLite Schema (`data/crazybear.db`)
Managed automatically in `storage.py` and `tradingagents_core/memory.py`:
- `kv_settings` — JSON blobs for `model_router`, `data_keys`, `watchlist`, `mcp_servers`
- `positions` — User holdings (stocks, multi-leg options, commodities)
- `theses` — Long-term investment theses, falsification breakers, target/stop prices
- `usage_log` — Per-call token & USD cost audit across all 3 tiers
- `sentinel_alerts` — Tier-3 alerts & Tier-1 escalated analysis
- `ta_memories` — TradingAgents BM25 episodic market situation memories & reflections

---

## 4. Common Extension Recipes

### 1. Add a New Playbook Skill (`SKILL.md`) — Zero Code!
Create `skills/<your-skill>/SKILL.md` with YAML frontmatter (`name`, `description`, `horizon`). `dexter_core/skills.py` discovers it dynamically on the next query.

### 2. Add a New Quantitative Tool + Generative UI Card
1. Implement deterministic Python logic under `apps/engine/src/crazybear_engine/services/`.
2. Register its OpenAI-compatible tool schema in `AGENT_TOOL_SCHEMAS` and handle execution in `execute_tool()` inside `apps/engine/src/crazybear_engine/agents/tools.py`.
3. Optionally return `gen_ui = {"type": "my_custom_card", "data": ...}` from `execute_tool()`.
4. Add a matching renderer branch in `apps/web/src/components/copilot/GenUICards.tsx`.

### 3. Add a New Workspace Panel
1. Create a React client component under `apps/web/src/components/panels/`.
2. Register it in `PANEL_COMPONENTS` and preset layouts inside `apps/web/src/components/DockWorkspace.tsx`.
3. Add its ID to `focus_panel` enums in `tools.py` and `dexter_core/agent.py` so the AI can focus it automatically.

---

## 5. Verification & Build Commands

### Backend Smoke Check
```bash
cd apps/engine
uv run python -c "
import crazybear_engine.main
from crazybear_engine.agents.tools import AGENT_TOOL_SCHEMAS
from crazybear_engine.agents.dexter_core.skills import discover_skills
print('Routes:', len(crazybear_engine.main.app.routes))
print('Tools:', len(AGENT_TOOL_SCHEMAS))
print('Skills:', [s['name'] for s in discover_skills()])
"
```

### Frontend Type-Check & Production Build
```bash
cd apps/web
pnpm build
```

### Key Frontend Gotchas (Already Handled — Keep in Mind!)
- **ECharts `value` vs `category` X-axis**: When rendering dynamic `markLine` coordinates (like Payoff Spot markers), use `xAxis: { type: "value" }` with `[x, y]` data pairs to avoid ECharts `coord` undefined exceptions.
- **ECharts Mounting inside Conditional Loading States**: Always include `loading` in the `useEffect` dependency array of chart components whose container `div` only mounts once `loading === false`.
- **`echarts-gl` Types**: Kept in `apps/web/src/types/echarts-gl.d.ts` (`declare module "echarts-gl";`) and dynamically imported on the client (`await import("echarts-gl")`) to remain SSR-safe in Next.js 15.
- **Never Commit `data/`**: `data/crazybear.db` contains local API keys and personal positions; `.gitignore` blocks all files in `data/` except `data/.gitkeep`.

---

## 6. Roadmap Ideas for Future Development
- Live brokerage read-only sync & draft order staging via MCP (`IBKR`, `Tastytrade`, `Alpaca`, `Schwab`)
- Paid real-time options flow & dealer positioning hot-swap (`Unusual Whales`, `FlashAlpha`, `Massive/Polygon`, `ThetaData`)
- Scheduled background daemon pushing Sentinel alerts & Morning Briefings to Telegram / Lark / WeCom / Discord
- UI panel for browsing, tagging (`win`/`loss`), and writing post-trade reflections directly into TradingAgents BM25 memory (`POST /api/memories/{id}/reflect`)
