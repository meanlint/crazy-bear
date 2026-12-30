<div align="center">

# CrazyBear Terminal

**AI-Native 美股 · 期权 · 大宗商品量化投研驾驶舱**

*4 套暗黑/亮色金融主题 · Dexter + TradingAgents 双核引擎 · 三级 BYOK 大模型动态路由*

[![License](https://img.shields.io/badge/License-Apache_2.0-38bdf8.svg)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-818cf8.svg)](https://www.python.org/)
[![Next.js](https://img.shields.io/badge/Next.js-15-0f172a.svg)](https://nextjs.org/)
[![LiteLLM](https://img.shields.io/badge/LLM_Router-3--Tier_BYOK-f59e0b.svg)](https://github.com/BerriAI/litellm)

[English](./README.md) | **简体中文**

[使用文档](./docs/USER_GUIDE.zh-CN.md) · [开发文档](./docs/DEVELOPMENT.zh-CN.md) · [参考与致谢](#参考与借鉴项目)

</div>

---

## 项目简介

**CrazyBear Terminal** 是一套本地优先、由最新大模型主导的个人量化投研与交易辅助操作系统，覆盖 **美股正股**、**美股期权** 与 **大宗商品（期货/ETF）**，严格区分并兼顾 **短线、中线、长线** 三套独立战法。

不同于传统的静态行情软件或普通聊天套壳，CrazyBear 将 **金融精密暗黑多屏终端**、**确定性 Python 量化计算内核**（模型推理、代码精确算 Greeks/DCF/GEX），以及融合了 **[Dexter](https://github.com/virattt/dexter)** 与 **[TradingAgents](https://github.com/TauricResearch/TradingAgents)** 架构思想的双核多智能体引擎整合在了一起。

全部核心行情、期权链、SEC 财报、CFTC COT、FRED 宏观、Polymarket 赔率与联网检索**均开箱免付费数据 Key**——你只需在网页里填入自己的大模型 API Key（BYOK）即可零门槛起飞。

---

## 核心特性

### 1. 多主题自由分屏量化终端 (`apps/web`)
- **VS Code 级自由停靠分屏 (`Dockview`)**：任意拖拽、合并标签、放大，内置三大作战预设一键切换：**⚡ 短线微结构** / **🌊 中线宏观大宗** / **🏔️ 长线 SEC 深研**。
- **TradingView Lightweight Charts v5**：60fps 精密 K 线 + EMA20/50 + VWAP + RSI14/ATR14/HV20，支持在 K 线主图上直接叠加做市商 **Call Wall / Put Wall / Zero-Gamma Flip** 水平线。
- **期权 GEX / WebGL 3D 曲面 / Payoff & IV Crush 实验室**：实时计算做市商 Gamma 敞口、Max Pain、异动大单扫描（UOA）、可 360° 旋转的 WebGL 3D 隐含波动率曲面，以及带 **时间流逝 (Theta)** 与 **IV Crush 滑块** 的多腿 Black-Scholes 模拟器。
- **大宗商品与宏观情报台**：期货期限结构（贴水 Backwardation / 升水 Contango + 年化展期收益 + ETF 移仓损耗警告）、**CFTC COT** 多年持仓拥挤度温度计、**FRED** 10Y 实际利率与高收益债信用利差，以及免 Key 直连 **Polymarket** 实时宏观与地缘赔率。
- **长线 SEC EDGAR 溯源与 Reverse-DCF**：基于 `edgartools` 直连 SEC 官方 `10-K / 10-Q / 8-K / Form 4` 可点击索引、可调 WACC × 增速的 Reverse-DCF 敏感性热力图，以及个人 **投资逻辑与证伪红线追踪器（Thesis Tracker）**。
- **持仓感知风险账本**：本地 SQLite 账本实时核算正股、多腿期权与大宗仓位的 **SPY Beta-Weighted Delta、每日 Theta、Net Vega** 以及四大黑天鹅场景压力测试。
- **AI 机会雷达 & `Cmd+K` 全局指令棒**：6 大量化战法实时批量扫描 42+ 高流动性跨资产池，或直接用自然语言提需求让 AI 主动选标。
- **4 套内置金融主题（亮色 + 暗色）与红涨绿跌切换**：顶部一键切换 **精密暗黑 / 炭黑金终端 / 清透亮白 / 暖纸研报**，TradingView K 线与 ECharts/3D 曲面实时同步重绘并持久记忆；默认「红涨绿跌」支持一键切回美股「绿涨红跌」；右侧 AI 副驾驶支持标准 / 58% 宽屏 / 100% 全屏沉浸缩放与多会话本地持久化。

### 2. Dexter × TradingAgents 双核多智能体大脑 (`apps/engine`)
- **Dexter 自主研究内核 (`agents/dexter_core/`)** —— *驱动 `旗舰` / `均衡` / `极速` 对话模式*：
  - **动态 `SKILL.md` 战法技能库**：内置 5 套机构级 SOP（`dcf-valuation`、`earnings-options-crush`、`wheel-income`、`commodity-macro-cycle`、`peer-comps`）。只需往 `/skills/` 目录放一个自定义 `.md`，免重启即可教会 AI 你的独家战法。
  - **17 个免付费 Key 量化与投研工具**：4 年/5 季完整三大财务报表、Form 4 内部人买卖净流向、同行横向 Comps 矩阵、SEC 财报正文精读、实时联网财经搜索（默认 DuckDuckGo `ddgs` + Google News RSS 兜底，支持热插拔 Tavily/Exa）、网页全文抓取、期权 GEX/Payoff 模拟、大宗 COT、组合风控与双向控屏。
  - **落盘 `.jsonl` Scratchpad 审计 + 上下文压缩 + 自检门控**。
- **TradingAgents 机构战情室内核 (`agents/tradingagents_core/`)** —— *驱动 `辩论` 战情室模式*：
  - **完整 5 阶段华尔街交易公司流水线**：
    1. **四大专家分析师并发研报**（技术与期权微结构 · 基本面三表 · 宏观大宗新闻 · 市场情绪筹码）
    2. **红蓝军两轮对抗辩论**（多头首席研究员 vs 做空机构杠精：独立立论 → 第二轮交叉反驳）
    3. **交易员 Agent 实盘提案**（结合历史记忆给出入场、仓位、期权结构与止损）
    4. **三方风控委员会辩论**（激进派 / 保守派 / 中性派紧扣你**真实持仓 Greeks** 审理提案）
    5. **Tier 1 旗舰基金经理终审**（流式思维链直播、Pre-Mortem 事前验尸与一键导出 Markdown 研报）
  - **BM25 情景记忆库 (`FinancialSituationMemory`)**：本地 SQLite + BM25 自动沉淀并召回历史相似行情与复盘教训，无需外部向量库。
- **三级 BYOK 模型动态路由 (`LiteLLM`) + Tier-3 语义路由中枢**：
  - 独立配置 **Tier 1 旗舰重推理** / **Tier 2 高速均衡** / **Tier 3 极致性价比哨兵**，支持 **Gemini / Claude / OpenAI / DeepSeek / OpenRouter / 自定义 OpenAI 兼容中转 / 本地 Ollama**；
  - 后台哨兵支持 **Tier 3 低成本初筛 → 高危异动自动升级唤醒 Tier 1 旗舰**；
  - 对话前由 Tier 3 轻量模型一步语义判别 **问题归属范围（当前屏个股 / 切换新标的 / 脱离主屏通用问题）+ 难易度 + 周期 + 布局联动 + 技能匹配**。

---

## 快速开始

### 环境要求
- **Python 3.11 – 3.13** 与 **[`uv`](https://docs.astral.sh/uv/)**
- **Node.js 20+** 与 **[`pnpm`](https://pnpm.io/)**

### 1. 克隆并安装依赖
```bash
git clone https://github.com/meanlint/crazy-bear.git
cd crazy-bear

# 安装 Python 量化与多智能体后端
cd apps/engine && uv sync --python 3.12

# 安装 Next.js 前端终端
cd ../web && pnpm install
```

### 2. 一键启动
在仓库根目录运行：
```bash
chmod +x start.sh
./start.sh
```
浏览器打开 **http://127.0.0.1:3000**（后端引擎运行于 `http://127.0.0.1:8765`）。

### 3. 配置你自己的模型 API Key
点击页面右上角 **「模型路由」**，分别为 **旗舰 / 均衡 / 哨兵** 填好服务商、模型名和你的 API Key（仅存在本机 `data/crazybear.db`，绝不上传第三方），点击 **测试连通** 并保存即可开始使用！

> **详细操作手册**：请阅读 **[中文使用文档](./docs/USER_GUIDE.zh-CN.md)**（[English User Guide](./docs/USER_GUIDE.md)）。
> **另一台设备继续开发 / 扩展技能与工具**：请阅读 **[中文开发文档](./docs/DEVELOPMENT.zh-CN.md)**（[English Developer Guide](./docs/DEVELOPMENT.md)）。

---

## 参考与借鉴项目

CrazyBear Terminal 博采众长，核心设计参考并致敬了以下优秀开源项目与金融工程生态：

| 项目 / 生态 | 协议 | 借鉴与吸收的核心思想 |
| :--- | :--- | :--- |
| **[virattt/dexter](https://github.com/virattt/dexter)** | MIT | 动态 `SKILL.md` 战法技能库、落盘 `.jsonl` Scratchpad 审计、上下文压缩与自主规划自检循环 |
| **[TauricResearch/TradingAgents](https://github.com/TauricResearch/TradingAgents)** | Apache-2.0 | 5 阶段机构交易公司流水线（4 分析师 → 多空辩论 → 交易员 → 三方风控辩论 → 基金经理终审）与情景记忆机制 |
| **[OpenBB](https://github.com/OpenBB-finance/OpenBB)** & **[edgartools](https://github.com/dgunning/edgartools)** | AGPL / MIT | MCP 协议化金融数据架构与 SEC EDGAR 官方 XBRL/财报正文直连 |
| **[AI4Finance FinRobot](https://github.com/AI4Finance-Foundation/FinRobot)** & **[FinMem](https://github.com/pipiku915/FinMem-LLM-StockTrading)** | Apache-2.0 / MIT | *“模型负责推理、代码负责计算、系统负责校验”* 的确定性量化分离原则与分层记忆思路 |
| **[SpotGamma](https://spotgamma.com/) / [MenthorQ](https://menthorq.com/) / [OptionLab](https://github.com/rgaveiga/optionlab)** | — / MIT | 期权做市商 Gamma 敞口（GEX）、Zero-Gamma Flip、Call/Put Wall 微结构与多腿盈亏建模 |
| **核心底层开源库** | Apache-2.0 / MIT | [TradingView Lightweight Charts v5](https://github.com/tradingview/lightweight-charts)、[Dockview](https://github.com/mathuo/dockview)、[Apache ECharts & echarts-gl](https://echarts.apache.org/)、[LiteLLM](https://github.com/BerriAI/litellm)、[Next.js](https://nextjs.org/)、[FastAPI](https://fastapi.tiangolo.com/)、`yfinance`、`cot-reports`、`ddgs`、Polymarket Gamma API、FRED、EIA |

---

## 免责声明与开源协议

> **风险提示**：CrazyBear Terminal 仅作为量化投研、数据分析与交易决策辅助工具使用，系统及大模型生成的任何分析、估值或期权策略均**不构成投资建议**。美股、期权与大宗商品期货具有高波动与本金亏损风险，实盘下单前请务必独立核验数据并做好风控。

本项目采用 **[Apache License 2.0](./LICENSE)** 协议开源，完整第三方致谢见 [NOTICE](./NOTICE)。
