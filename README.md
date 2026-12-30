<div align="center">

# CrazyBear Terminal

**AI-Native Quant Cockpit for US Equities, Options & Commodities**

*4 Dark & Light Financial Themes · Dual-Core Dexter + TradingAgents Engine · 3-Tier BYOK Model Router*

[![License](https://img.shields.io/badge/License-Apache_2.0-38bdf8.svg)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-818cf8.svg)](https://www.python.org/)
[![Next.js](https://img.shields.io/badge/Next.js-15-0f172a.svg)](https://nextjs.org/)
[![LiteLLM](https://img.shields.io/badge/LLM_Router-3--Tier_BYOK-f59e0b.svg)](https://github.com/BerriAI/litellm)

**English** | [简体中文](./README.zh-CN.md)

[User Guide](./docs/USER_GUIDE.md) · [Developer Guide](./docs/DEVELOPMENT.md) · [Acknowledgements](#acknowledgements--inspirations)

</div>

---

## What is CrazyBear Terminal?

**CrazyBear Terminal** is a local-first, LLM-driven personal hedge fund operating system covering **US Equities**, **US Equity Options**, and **Commodities (Futures & ETFs)** across **Short-, Medium-, and Long-Term horizons**.

Instead of a static dashboard or a plain chatbot wrapper, CrazyBear pairs a **precision-dark multi-pane terminal** with a **deterministic Python quant kernel** and a **dual-core multi-agent AI architecture** (combining the best patterns of [Dexter](https://github.com/virattt/dexter) and [TradingAgents](https://github.com/TauricResearch/TradingAgents)).

All core market, options, SEC EDGAR, CFTC COT, FRED macro, Polymarket, and web search tools work **out-of-the-box with zero paid data keys**—just plug in your own LLM API keys (BYOK) inside the web UI.

---

## Key Highlights

### 1. Multi-Pane Quant Cockpit (`apps/web`)
- **VS Code–Style Docking (`Dockview`)**: Drag, split, stack, or maximize any panel with **3 one-click tactical layouts** (`Short-Term Microstructure`, `Mid-Term Macro & Commodities`, `Long-Term SEC Deep Dive`).
- **TradingView Lightweight Charts v5**: 60fps candlestick canvas with EMA20/50, VWAP, RSI14/ATR14/HV20, and live **Dealer GEX Call Wall / Put Wall / Zero-Gamma Flip** lines overlaid directly on price.
- **Options GEX, WebGL 3D IV Surface & Payoff/IV Crush Lab**: Real-time Dealer Gamma Exposure, Max Pain, Unusual Options Activity (UOA), rotatable 3D implied volatility surface (`echarts-gl`), and an interactive multi-leg Black-Scholes simulator with live **Theta decay** and **IV Crush** sliders.
- **Commodities & Macro Intelligence**: Futures term structure (`Contango` / `Backwardation` + annualized roll yield + ETF roll-drag warning), **CFTC COT** multi-year positioning percentile thermometer, **FRED** real yields & credit spreads, and live **Polymarket** macro/geopolitical odds.
- **Long-Term SEC EDGAR & Reverse-DCF**: Direct SEC `10-K / 10-Q / 8-K / Form 4` filing citations (`edgartools`), interactive WACC × Growth Reverse-DCF sensitivity heatmap, and personal **Thesis & Falsification Tracker**.
- **Portfolio-Aware Risk Ledger**: Local SQLite ledger tracking stocks, multi-leg options, and commodities with live **SPY Beta-Weighted Delta, Daily Theta, Net Vega**, and **4 black-swan stress tests**.
- **AI Opportunity Radar & `Cmd+K` Omni-Bar**: Screen 42+ liquid equities, ETFs, and commodities across 6 quantitative lenses—or describe what you want in natural language.
- **4 Built-In Themes (Dark & Light) & Color Convention Toggle**: Switch instantly between **Obsidian** (Dark), **Carbon Gold** (Dark), **Daylight** (Crisp Light), and **FT Paper** (Warm Research Paper)—with live TradingView candlestick, ECharts, and WebGL 3D canvas re-theming—plus one-click Red-Up/Green-Down vs. US Green-Up/Red-Down switching.

### 2. Dual-Core Agentic Brain (`apps/engine`)
- **Dexter Core (`agents/dexter_core/`)** — *Powers `Flagship`, `Balanced`, and `Fast` chat modes*:
  - **Dynamic `SKILL.md` Playbook Registry**: Built-in institutional SOPs (`dcf-valuation`, `earnings-options-crush`, `wheel-income`, `commodity-macro-cycle`, `peer-comps`). Drop any custom `SKILL.md` into `/skills/` to teach the AI your personal playbook without restarting.
  - **17 Zero-Key Quant & Research Tools**: 4-year / 5-quarter 3-statement financials, Form 4 insider flows, horizontal Peer Comps, SEC full-text reader, live web search (`ddgs` DuckDuckGo + Google News RSS fallback; optional Tavily/Exa), webpage reader, GEX/Payoff quant kernel, COT/Term Structure, Polymarket, portfolio risk, and bidirectional UI control.
  - **Disk-Persisted `.jsonl` Scratchpad + Context Compaction + Self-Validation Gate**.
- **TradingAgents Core (`agents/tradingagents_core/`)** — *Powers `Debate` War Room mode*:
  - **Full 5-Stage Institutional Firm Pipeline**:
    1. **4 Parallel Analysts** (Market/Options GEX · Fundamentals/3-Stmt · News/Macro/COT · Sentiment/Flow)
    2. **2-Round Adversarial Debate** (Bull Researcher vs. Bear Skeptic opening & cross-rebuttal)
    3. **Trader Agent Proposal** (Concrete entry, sizing, options structure & stop)
    4. **3-Way Risk Management Debate** (Risky vs. Safe vs. Neutral against your *actual* portfolio Greeks)
    5. **Tier-1 Flagship Portfolio Manager Final Verdict** (Streaming reasoning, Pre-Mortem & 1-click Markdown export)
  - **BM25 Episodic Memory (`FinancialSituationMemory`)**: Recalls similar historical market setups and past lessons locally in SQLite with zero external vector DB required.
- **3-Tier Dynamic BYOK Model Router (`LiteLLM`) + Tier-3 Semantic Triage**:
  - Bind different providers/models for **Tier 1 Flagship** (deep reasoning), **Tier 2 Balanced** (tool execution), and **Tier 3 Sentinel** (ultra-cheap 7×24 monitoring & semantic routing).
  - Supports **Google Gemini, Anthropic Claude, OpenAI, DeepSeek, OpenRouter, any custom OpenAI-compatible proxy, and local Ollama**.
  - **Smart Semantic Scope & Complexity Routing**: Tier-3 lightweight model automatically distinguishes casual/general/macro questions (skips planning and decouples from the active chart ticker) from deep single-stock or multi-asset research.

---

## Architecture Overview

```text
┌────────────────────────────────────────────────────────────────────────────┐
│  apps/web — Custom Precision-Dark Terminal (Next.js 15 + React 19 + TS)    │
│  • Top Macro Pulse Bar & Cmd+K Omni-Bar                                    │
│  • Dockview Multi-Pane Workspace (Chart+GEX | Options 3D/Payoff | Macro    │
│    COT/Polymarket | SEC/Reverse-DCF | Portfolio Stress | AI Radar)         │
│  • Expandable AI CIO Copilot (Generative UI Cards, Live Thinking, Sessions)│
└───────────────────────────────┬────────────────────────────────────────────┘
                                │ REST (/api/engine/*) + Direct SSE (2s heartbeat)
┌───────────────────────────────▼────────────────────────────────────────────┐
│  apps/engine — FastAPI Quant & Dual-Core Agentic Backend (Python 3.12)     │
│  • Tier-3 Semantic Triage Router (Scope / Complexity / Skill / UI Sync)    │
│  • dexter_core/         (SKILL.md Registry, .jsonl Scratchpad, 17 Tools)   │
│  • tradingagents_core/  (5-Stage Firm Pipeline + SQLite BM25 Memory)       │
│  • LiteLLM 3-Tier BYOK Router + Proactive Sentinel (Tier-3 -> Tier-1)      │
│  • Deterministic Quant Kernel (Black-Scholes, GEX, Reverse-DCF, Screener)  │
└───────────────────────────────┬────────────────────────────────────────────┘
                                │ Free Built-in Feeds + Optional Paid Hot-Swap
┌───────────────────────────────▼────────────────────────────────────────────┐
│  yfinance · edgartools (SEC) · CFTC COT · FRED · Polymarket · ddgs · EIA   │
│  Local SQLite (`data/crazybear.db`) & JSONL Logs (`data/scratchpad/`)      │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Quick Start

### Prerequisites
- **Python 3.11 – 3.13** and **[`uv`](https://docs.astral.sh/uv/)**
- **Node.js 20+** and **[`pnpm`](https://pnpm.io/)**

### 1. Clone & Install
```bash
git clone https://github.com/meanlint/crazy-bear.git
cd crazy-bear

# Install Python engine dependencies
cd apps/engine && uv sync --python 3.12

# Install Next.js frontend dependencies
cd ../web && pnpm install
```

### 2. Launch the Terminal
From the repository root:
```bash
chmod +x start.sh
./start.sh
```
Open **http://127.0.0.1:3000** in your browser.
*(Backend FastAPI engine runs on `http://127.0.0.1:8765`.)*

### 3. Configure Your Own Model API Keys (BYOK)
Click **Model Router (`模型路由`)** in the top-right corner of the UI to configure your **Tier 1 Flagship**, **Tier 2 Balanced**, and **Tier 3 Sentinel** models (API keys are stored locally in `data/crazybear.db` and never uploaded anywhere). Click **Test Connection**, save, and you are live!

> **New to CrazyBear?** Read the step-by-step **[User Guide](./docs/USER_GUIDE.md)** ([中文使用文档](./docs/USER_GUIDE.zh-CN.md)).
> **Setting up on a second machine or contributing?** See the **[Developer Guide](./docs/DEVELOPMENT.md)** ([中文开发文档](./docs/DEVELOPMENT.zh-CN.md)).

---

## Acknowledgements & Inspirations

CrazyBear Terminal stands on the shoulders of the open-source AI finance and quant engineering community. Special thanks to:

| Project / Ecosystem | License | What We Learned / Adapted |
| :--- | :--- | :--- |
| **[virattt/dexter](https://github.com/virattt/dexter)** | MIT | Dynamic `SKILL.md` playbook architecture, `.jsonl` Scratchpad audit logs, context compaction, and autonomous self-validating financial research loop |
| **[TauricResearch/TradingAgents](https://github.com/TauricResearch/TradingAgents)** | Apache-2.0 | 5-stage institutional firm pipeline (Parallel Analysts → Bull/Bear Debate → Trader → 3-Way Risk Debate → Portfolio Manager) and episodic financial memory |
| **[OpenBB](https://github.com/OpenBB-finance/OpenBB)** & **[edgartools](https://github.com/dgunning/edgartools)** | AGPL / MIT | Unified MCP financial data philosophy and official SEC EDGAR XBRL/filing integration |
| **[AI4Finance FinRobot](https://github.com/AI4Finance-Foundation/FinRobot)** & **[FinMem](https://github.com/pipiku915/FinMem-LLM-StockTrading)** | Apache-2.0 / MIT | *"Models Reason, Code Computes, Systems Verify"* deterministic computation separation and layered memory principles |
| **[SpotGamma](https://spotgamma.com/) / [MenthorQ](https://menthorq.com/) / [OptionLab](https://github.com/rgaveiga/optionlab)** | — / MIT | Dealer Gamma Exposure (GEX), Zero-Gamma Flip, Call/Put Wall microstructure and multi-leg options payoff modeling |
| **Core Stack** | Apache-2.0 / MIT | [TradingView Lightweight Charts v5](https://github.com/tradingview/lightweight-charts), [Dockview](https://github.com/mathuo/dockview), [Apache ECharts & echarts-gl](https://echarts.apache.org/), [LiteLLM](https://github.com/BerriAI/litellm), [Next.js](https://nextjs.org/), [FastAPI](https://fastapi.tiangolo.com/), `yfinance`, `cot-reports`, `ddgs`, Polymarket Gamma API, FRED, EIA |

---

## Disclaimer & License

> **Financial Disclaimer**: CrazyBear Terminal is strictly an educational, quantitative research, and decision-support tool. Nothing produced by the software or any connected LLM constitutes financial, investment, tax, or legal advice. Trading equities, options, and futures carries substantial risk of loss. Always verify data independently and manage your own risk.

Licensed under the **[Apache License 2.0](./LICENSE)**. See [NOTICE](./NOTICE) for full third-party attributions.
