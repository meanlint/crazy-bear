# CrazyBear Terminal — User Guide

**English** | [简体中文](./USER_GUIDE.zh-CN.md) · [Back to README](../README.md)

Welcome to **CrazyBear Terminal**. This guide walks you through setup, configuring your 3-tier AI models, and using every quantitative module across short-, medium-, and long-term workflows.

---

## Table of Contents

1. [First-Time Setup & Model Router (BYOK)](#1-first-time-setup--model-router-byok)
2. [Workspace Navigation & Shortcuts](#2-workspace-navigation--shortcuts)
3. [Trading Workflows by Horizon (Short / Medium / Long)](#3-trading-workflows-by-horizon)
4. [Mastering the AI CIO Copilot (Dexter + TradingAgents)](#4-mastering-the-ai-cio-copilot)
5. [Portfolio Risk Ledger & Stress Testing](#5-portfolio-risk-ledger--stress-testing)
6. [AI Opportunity Radar (Demand-Driven Discovery)](#6-ai-opportunity-radar)
7. [Proactive Sentinel & Morning Briefing](#7-proactive-sentinel--morning-briefing)
8. [Teaching the AI Your Own Playbooks (`SKILL.md`)](#8-teaching-the-ai-your-own-playbooks)
9. [Troubleshooting & FAQ](#9-troubleshooting--faq)

---

## 1. First-Time Setup & Model Router (BYOK)

Start the terminal with `./start.sh` and open **http://127.0.0.1:3000**.

Even **before** adding an LLM key, all live market charts, Options GEX, 3D IV Surface, Payoff Simulator, Commodities Term Structure, CFTC COT, FRED macro, Polymarket odds, SEC filings, Reverse-DCF, and Portfolio Stress Testing work immediately using free built-in feeds.

To unlock the **AI CIO Copilot**, **TradingAgents 5-Stage War Room**, and **Proactive Sentinel**:

1. Click **Model Router (`模型路由`)** in the top-right corner.
2. Configure up to **3 model tiers** using your own API keys:
   - **Tier 1 · Flagship (`旗舰重推理档`)**: Used for deep reasoning, `Flagship` chat, TradingAgents Portfolio Manager final verdict, and critical Sentinel escalations. *Recommended: Gemini Pro / Claude Opus or Sonnet / OpenAI o3 / DeepSeek Reasoner.*
   - **Tier 2 · Balanced (`高速均衡档`)**: Used for `Balanced` chat, parallel TradingAgents analysts/debaters, and fast tool execution. *Recommended: Gemini Flash / Claude Sonnet / GPT-4o-mini.*
   - **Tier 3 · Sentinel (`极致性价比档`)**: Used for ultra-fast semantic query routing (deciding scope, complexity, skill & UI sync in <2s) and 7×24 watchlist monitoring. *Recommended: Gemini Flash-Lite / DeepSeek-Chat / local Ollama.*
3. **Using a custom OpenAI-compatible proxy or local Ollama**:
   - Select **Custom OpenAI-Compatible Proxy** or **Ollama** under `Provider`.
   - Enter your model name (e.g., `your-model-id`) and `Base URL` (e.g., `https://your-proxy.example.com/v1` or `http://127.0.0.1:11434`).
4. Click **Test Connection (`测试连通`)** on each tier, then click **Save (`保存三级模型路由配置`)**.
5. *(Optional)* Switch to the **Data Keys & MCP (`数据源 Key & MCP 插拔`)** tab to add optional **Tavily / Exa** keys (for upgraded AI web search; otherwise free DuckDuckGo + Google News RSS is used automatically) or **EIA** key (free registration for weekly crude oil inventory).

> **Privacy Note**: All API keys, positions, theses, and usage logs are stored exclusively on your local machine inside `data/crazybear.db`.

---

## 2. Workspace Navigation & Shortcuts

### Top Global Pulse Bar
- **Active Ticker Pill (`$NVDA ⌘K`)**: Shows the current chart symbol; click or press **`Cmd+K` / `Ctrl+K`** to open the Command Palette.
- **3 Tactical Layout Presets**:
  - `Short-Term Microstructure (短线微结构)`: K-Line + GEX overlay, Options Lab, Portfolio Risk & AI Radar.
  - `Mid-Term Macro & Commodities (中线宏观大宗)`: Futures Term Structure, CFTC COT, FRED, Polymarket alongside K-Line & Options.
  - `Long-Term SEC Deep Dive (长线 SEC 深研)`: SEC EDGAR filings, Reverse-DCF matrix & Thesis Tracker alongside long-term K-Line.
- **Live Cross-Asset Tape**: Click any ticker (`SPX`, `NDX`, `VIX`, `US10Y`, `DXY`, `GOLD`, `WTI`, `COPPER`, `BTC`) to jump straight to it.
- **Color Convention Toggle**: Click **`红涨绿跌`** / **`绿涨红跌`** anytime to flip between Chinese (Red Up / Green Down) and US (Green Up / Red Down) colors across all charts, candlesticks, GEX bars, and PnL tables.
- **4-Theme Switcher (Dark & Light)**: Click the theme button next to the color toggle to switch between **Obsidian** (Dark), **Carbon Gold** (Dark), **Daylight** (Crisp Light), and **FT Paper** (Warm Light). All TradingView, ECharts, and WebGL 3D canvases redraw immediately, and your preference is persisted in `localStorage`.

### Global Command Palette (`Cmd+K` / `Ctrl+K`)
Type any ticker (`TSLA`, `UNH`, `GC=F`, `CL=F`, `BTC-USD`) or slash command:
- `/scan` — Open the AI Opportunity Radar
- `/debate` — Launch the TradingAgents 5-Stage War Room on the active ticker
- `/gex` / `/3d` / `/payoff` — Jump directly to GEX Radar, 3D IV Surface, or Payoff Lab
- `/cot` — Open Commodities Term Structure & CFTC COT
- `/stress` — Run an AI portfolio hedge review
- `/router` / `/briefing` — Open Model Router or Sentinel Morning Briefing
- `/theme obsidian` | `midnight` | `daylight` | `paper` — Switch between Dark & Light terminal themes

### Docking & Copilot Expansion
- Every panel tab in the left workspace can be **dragged, split side-by-side, stacked, or resized**.
- The right **AI CIO Copilot** supports 3 width modes (icons in Copilot header):
  - **Normal** (drag the vertical divider up to 78% width)
  - **Wide Split (`58%`)** — Comfortable side-by-side reading while keeping charts visible
  - **Fullscreen (`100%`)** — Immersive report reading with side-by-side Bull vs. Bear columns (press **`ESC`** to restore)

---

## 3. Trading Workflows by Horizon

### Short-Term Workflow (Intraday – 2 Weeks)
1. Switch to **Short-Term Microstructure** and check the **Chart Panel**: toggle `GEX 墙` to see dealer **Call Wall**, **Put Wall**, and **Zero-Gamma Flip** directly on candlesticks.
   - *Above Gamma Flip (Positive Gamma)*: Dealers dampen moves → favors mean reversion, selling credit spreads / Iron Condors inside the walls.
   - *Below Gamma Flip (Negative Gamma)*: Dealers amplify moves → favors momentum breakouts or defined-risk debit spreads.
2. Open **Options Lab → Payoff & IV Crush Lab**: pick a preset (Bull Call Spread, Iron Condor, CSP, Straddle, PMCC), then drag the **Time Decay (+DTE)** and **IV Crush (-25%)** sliders to see exact Black-Scholes PnL before earnings or FOMC.
3. Click **`+ Add to Portfolio`** to test how the new option legs impact your total account Greeks.

### Mid-Term Workflow (2 Weeks – 6 Months)
1. Open **Commodities & Macro (`大宗期限结构 / COT / 宏观概率`)** and switch between `CL` (WTI Crude), `GC` (Gold), `SI` (Silver), `HG` (Copper), and `NG` (NatGas).
2. Read three signals together:
   - **Futures Term Structure**: Backwardation (positive annualized roll yield) signals physical tightness; deep Contango warns against holding roll-decay ETFs like `USO`/`UNG`.
   - **CFTC COT Percentile Thermometer**: `<20%` indicates crowded shorts primed for a squeeze; `>85%` warns of crowded longs vulnerable to a flush.
   - **FRED Real Yields + Polymarket Odds**: Cross-check Fed rate cuts, inflation, and geopolitical probabilities priced by real money.
3. Open **Options Lab → 3D IV Surface** to spot term-structure inversions and 25-delta skew dislocations.

### Long-Term Workflow (6 Months – 3+ Years)
1. Open **SEC EDGAR & Reverse-DCF (`SEC 溯源 / Reverse-DCF`)**.
2. Drag the **WACC** and **Terminal Growth** sliders to see what **10-year FCF CAGR** the market is currently pricing into the stock—and inspect the WACC × Growth upside/downside heatmap.
3. Click any **SEC `10-K / 10-Q / 8-K / Form 4`** row to open the official filing on `sec.gov`.
4. Record your investment thesis and **3 falsification triggers (`Thesis Breakers`)** plus a **Sentinel Stop Price**—the background Sentinel will alert you automatically if price breaks your red line.

---

## 4. Mastering the AI CIO Copilot

### Choosing a Mode (Top Bar of Copilot)
| Mode | Engine & Tier | Best Used For |
| :--- | :--- | :--- |
| **`Flagship (旗舰)`** | **Dexter Core** · Tier 1 | Deep freeform research, DCF valuation, multi-stock Comps, complex option strategy design, and demand-driven stock picking |
| **`Debate (辩论)`** | **TradingAgents 5-Stage** · Tier 2 + Tier 1 | High-conviction buy/sell decisions needing 4 parallel analysts, 2-round Bull vs. Bear debate, Trader proposal, 3-way Risk debate & Pre-Mortem |
| **`Balanced (均衡)`** | **Dexter Core** · Tier 2 | Fast everyday tool-assisted research at lower token cost |
| **`Fast (极速)`** | **Dexter Core** · Tier 3 | Instant lookups and lightweight Q&A |

### Smart Automatic Behaviors
- **Automatic Scope Detection**: You do *not* need to leave a chart to ask general questions. Asking *"What's the Fed rate cut probability?"* or *"Explain Iron Condor"* while viewing `NVDA` automatically detaches from `NVDA`. Asking *"Is IV high right now?"* or *"Can I buy the dip?"* naturally references the stock on screen.
- **Automatic Ticker & Layout Sync**: Asking *"Analyze UNH fundamentals"* while viewing `UBER` automatically switches the terminal to `UNH` and pulls `UNH`'s live data.
- **Audit Every Quant Number**: In the `Mission Control` trace box above each reply, click **`Data >` (`数据 >`)** on any tool call to inspect the exact arguments and raw JSON returned by the deterministic Python engine.
- **Multi-Session Persistence & Export**: Conversations auto-save locally in your browser. Click **`+ New Chat (`新对话`)`** anytime to keep context clean, switch past sessions via the **History (`N`)** dropdown, or click **`Export Markdown Memo`** at the bottom of any report.

---

## 5. Portfolio Risk Ledger & Stress Testing

1. Open the **`Portfolio Risk & Stress Test (持仓风控 & 压力测试)`** tab in the workspace.
2. Sample positions are preloaded on first launch so you can see the Greeks engine immediately—click the yellow **Clear Samples (`含示例仓位 · 点此清空`)** badge when ready to enter your own holdings.
3. Click **`+ Add Position (`录入仓位`)`** to record:
   - **US Stocks** (positive for long, negative for short)
   - **US Options** (enter **negative** quantity like `-1` for short puts / covered calls, plus Call/Put, Strike, and Expiry)
   - **Commodities** (ETFs like `GLD`/`USO`/`COPX` or futures like `GC=F`/`CL=F`)
4. Every AI recommendation automatically inspects your real **SPY Beta-Weighted Delta**, **Daily Theta**, **Net Vega**, and **4 stress-test scenarios** (`-5% Crash + IV Surge`, `-10% Black Swan`, `+5% Short Squeeze`, `Stagflation Equities -4% / Commodities +8%`).

---

## 6. AI Opportunity Radar

Don't know what to trade today? Click **`AI Radar (`AI 选标雷达`)`** in the top bar (or press `Cmd+K` → `/scan`):
- **6 Live Quantitative Lenses**: *Short-Term Breakout*, *Oversold Bounce*, *Options Wheel Income (with live Put Wall & IV)*, *Volatility Breakout*, *Commodities Term-Structure / COT Dislocation*, and *Long-Term Compounders*.
- **Natural-Language Demand Bar**: Type any criteria (e.g., *"Find 3 AI or power stocks pulling back to EMA20 suitable for selling cash-secured puts without duplicating my portfolio"*) and let the AI scan, filter, and render interactive recommendation cards with one-click **Chart / Options / Debate** buttons.

---

## 7. Proactive Sentinel & Morning Briefing

Click **`Sentinel Briefing (`哨兵简报`)`** in the top-right bar:
- **Watchlist Sentinel Scan**: Manages your custom watchlist and runs **Tier-3 low-cost screening** across daily moves, RSI extremes, Negative-Gamma flips, and your Thesis Stop prices.
- **Auto-Escalation to Tier-1 Flagship**: Whenever an alert score exceeds your configured threshold (default `≥ 75`), the engine automatically wakes your **Tier-1 Flagship model** to write an immediate risk & hedging action plan.
- **Pre-Market Morning Briefing**: One-click synthesis of global indices, VIX, real yields, oil/gold term structure & COT, Polymarket odds, and your portfolio Greeks.

---

## 8. Teaching the AI Your Own Playbooks (`SKILL.md`)

CrazyBear dynamically discovers every `skills/<skill-name>/SKILL.md` file at runtime (no restart required!).

To add your own trading methodology, create `skills/my-strategy/SKILL.md`:

```markdown
---
name: my-strategy
description: When the AI should activate this playbook (e.g., post-earnings drift momentum entry rules)
horizon: short
---
# My Custom Strategy SOP

1. First call `get_market_technicals` and check that RSI14 is between 50 and 68...
2. Next call `get_options_gex_intel` and verify price is above Zero-Gamma Flip...
3. Always enforce a hard stop-loss at 1.5x ATR14 below entry.
```

---

## 9. Troubleshooting & FAQ

- **Why did the AI fall back to "Offline Quant Baseline" mode?**
  None of the 3 tiers in **Model Router** currently has a configured API key. Add at least one API key and click Save.
- **Why does `GC=F` or `CL=F` show options data for `GLD` or `USO`?**
  Free Yahoo Finance feeds do not carry CME futures options chains, so CrazyBear automatically maps futures to their most liquid US ETF option proxies (`CL=F → USO`, `GC=F → GLD`, `SI=F → SLV`, `HG=F → COPX`, `^GSPC → SPY`, `^NDX → QQQ`).
- **A flagship thinking model takes 45–90 seconds—will it time out?**
  No. The Copilot connects directly to the local FastAPI SSE endpoint (`:8765`) with **2-second live heartbeats**, a 300-second timeout, and live streaming of both reasoning tokens and final output.
- **Where is my data stored?**
  Everything stays local: SQLite DB in `data/crazybear.db`, COT parquet cache in `data/`, Dexter audit trails in `data/scratchpad/*.jsonl`, and chat sessions in browser `localStorage`.
