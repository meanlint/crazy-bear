# CrazyBear Terminal — 开发文档

[English](./DEVELOPMENT.md) | **简体中文** · [返回 README](../README.zh-CN.md) · [使用文档](./USER_GUIDE.zh-CN.md)

本文档专为**在另一台电脑（Linux / macOS / Windows WSL2）无缝继续开发**而编写，涵盖 5 分钟环境拉起、模块架构地图、SSE 协议规范、功能扩展范式与踩坑备忘录。

---

## 1. 新设备 5 分钟极速启动

### 必备工具链
| 工具 | 建议版本 | 安装方式 |
| :--- | :--- | :--- |
| **Git** | 2.30+ | 系统包管理器 |
| **uv**（Python 环境管理） | 0.6+ | `curl -LsSf https://astral.sh/uv/install.sh \| sh`（或 `pacman -S uv` / `brew install uv`） |
| **Node.js** | 20 LTS – 26 | `nvm install --lts`（或 `pacman -S nodejs npm` / `brew install node`） |
| **pnpm** | 10+ | `corepack enable && corepack prepare pnpm@latest --activate`（或 `npm i -g pnpm`） |

> **关于 Python 版本**：`apps/engine/pyproject.toml` 锁定 `requires-python = ">=3.11,<3.14"`（兼容 `scipy`/`pyarrow`/`edgartools` 等科学计算包）。直接执行 **`uv sync --python 3.12`** 即可自动拉取独立的 Python 3.12 虚拟环境到 `apps/engine/.venv`，完全不污染系统 Python。

### 克隆并安装依赖
```bash
git clone https://github.com/meanlint/crazy-bear.git
cd crazy-bear

# 1. 安装后端 Python 3.12 依赖
cd apps/engine
uv sync --python 3.12

# 2. 安装前端 Next.js 依赖
cd ../web
pnpm install
```

### 开发模式运行（支持前后端热重载）
开两个终端（或用 `tmux`）：

**终端 1 — Python FastAPI 量化与多智能体引擎（`:8765`，热重载）：**
```bash
cd apps/engine
uv run uvicorn crazybear_engine.main:app --host 127.0.0.1 --port 8765 --reload
```

**终端 2 — Next.js 前端驾驶舱（`:3000`，HMR 热更新）：**
```bash
cd apps/web
pnpm dev
```

*（日常单命令启动直接跑根目录 `./start.sh` 即可。）*

### 可选 `.env` 环境变量
既可以在网页右上角 **「模型路由」** 可视化填 Key（存在本机 `data/crazybear.db`），也可以复制 `.env.example` 到 `apps/engine/.env`——首次建库时 `storage.py` 会自动读取环境变量中的 `GEMINI_API_KEY` / `DEEPSEEK_API_KEY` / `OPENAI_API_KEY`。

---

## 2. 项目目录与核心模块地图

```text
crazybear/
├── apps/
│   ├── engine/                              # Python FastAPI 量化 + 双核多智能体后端
│   │   ├── pyproject.toml                   # Python 依赖与构建定义
│   │   ├── uv.lock                          # 依赖锁文件
│   │   └── src/crazybear_engine/
│   │       ├── main.py                      # FastAPI 路由入口（REST + SSE 流）
│   │       ├── storage.py                   # SQLite 表结构与读写（设置/持仓/逻辑/花费/哨兵告警）
│   │       ├── services/                    # 确定性量化与数据层（不含 LLM 调用）
│   │       │   ├── market_data.py           # 全球脉搏、OHLCV K线、EMA/VWAP/RSI/ATR、新闻
│   │       │   ├── options_quant.py         # 向量化 Black-Scholes、GEX/Flip/Wall、3D IV、UOA、Payoff
│   │       │   ├── commodities.py           # 期货期限结构、CFTC COT 多年百分位、FRED、EIA
│   │       │   ├── fundamentals.py          # SEC EDGAR (edgartools) 溯源与 Reverse-DCF 求解器
│   │       │   ├── deep_finance.py          # 4年/5季完整三表、Form 4 内部人流向、同行 Comps
│   │       │   ├── prediction_markets.py    # Polymarket Gamma API 实时宏观/地缘赔率
│   │       │   ├── screener.py              # 42+ 跨资产机会雷达（6 大量化扫描视角）
│   │       │   ├── portfolio.py             # 实时重估、SPY Beta-Weighted Delta、Greeks 与 4 大压力测试
│   │       │   └── web_research.py          # Tavily / Exa / DuckDuckGo (ddgs) / Google News RSS + 网页正文提取
│   │       └── agents/                      # 大模型编排与双核引擎
│   │           ├── router.py                # LiteLLM 三级 BYOK 路由 + 真流式 Token/思维链推送
│   │           ├── tools.py                 # 17 个工具 Schema 与异步调度器（可触发 GenUI/UI 控制）
│   │           ├── orchestrator.py          # 极简双核总控：Tier-3 语义路由 -> Dexter 或 TradingAgents
│   │           ├── sentinel.py              # Tier-3 哨兵初筛 -> Tier-1 自动升级 + 盘前简报
│   │           ├── dexter_core/             # 移植自 virattt/dexter
│   │           │   ├── skills.py            # 动态扫描 `/skills/*/SKILL.md` 注册器
│   │           │   ├── scratchpad.py        # 落盘 `.jsonl` 审计日志 + 上下文压缩
│   │           │   └── agent.py             # Tier-3 语义分流 + 10 轮自主迭代循环 + 自检官
│   │           └── tradingagents_core/      # 移植自 TauricResearch/TradingAgents
│   │               ├── memory.py            # SQLite + BM25 中英双语情景记忆库
│   │               └── graph.py             # 5 阶段机构流水线（4分析师->红蓝军->交易员->三方风控->基金经理）
│   │
│   └── web/                                 # Next.js 15 + React 19 + TypeScript 精密暗黑前端
│       ├── next.config.ts                   # 反向代理 `/api/engine/*` -> `http://127.0.0.1:8765/api/*`
│       └── src/
│           ├── app/
│           │   ├── globals.css              # 4 套亮/暗主题色变量、红涨绿跌变量与 Dockview 皮肤
│           │   ├── layout.tsx               # Inter + JetBrains Mono 字体与页面元信息
│           │   └── page.tsx                 # 顶栏 + DockWorkspace + 可拖拽/放大 CopilotDock
│           ├── store/terminalStore.ts       # 全局 Zustand 状态（焦点标的、预设、主题、涨跌色、AI/UI 联动）
│           ├── lib/
│           │   ├── api.ts                   # REST 客户端 + 直连 `:8765` 的 SSE 解析器
│           │   ├── format.ts                # 红涨绿跌调色板与等宽数字格式化
│           │   └── theme.ts                 # 4 套主题注册表与 TradingView / ECharts 图表画布配色 Token
│           └── components/
│               ├── TopPulseBar.tsx          # 全球脉搏、布局切换、组合 HUD、涨跌色切换、弹窗入口
│               ├── DockWorkspace.tsx        # Dockview 停靠布局管理器与 3 套预设
│               ├── CommandPalette.tsx       # Raycast 风格 Cmd+K 全局指令棒
│               ├── panels/                  # Chart / OptionsLab / CommoditiesMacro / Fundamentals / PortfolioRisk / OpportunityRadar
│               ├── copilot/                 # CopilotDock（多会话/计划/思维链/审计）+ GenUICards（8 种卡片）
│               └── modals/                  # ModelRouterModal（BYOK/MCP/花费）+ SentinelModal（巡检/简报）
│
├── skills/                                  # 动态 SKILL.md 战法库（运行时热加载）
├── data/                                    # 已加入 .gitignore：本地 SQLite、COT 缓存与 .jsonl 轨迹
├── docs/                                    # 中英双语使用与开发文档
├── start.sh                                 # 一键启动脚本
├── LICENSE                                  # Apache-2.0 协议
└── NOTICE                                   # 第三方开源项目致谢声明
```

---

## 3. 核心架构约定与通信协议

### A. REST 代理 vs. SSE 直连
- 常规 JSON 请求通过 Next.js `rewrites` 转发：`/api/engine/*` → `http://127.0.0.1:8765/api/*`。
- **AI 副驾驶 SSE 流**（`apps/web/src/lib/api.ts` 中的 `streamCopilot`）**直连** `http://<hostname>:8765/api/copilot/stream`，彻底规避 Next.js 代理层在重推理模型长思考时的空闲断连；后端每 **2 秒** 自动推送一次 `status` 保活心跳与耗时统计。

### B. AG-UI 风格 SSE 事件协议
`/api/copilot/stream` 输出标准 SSE 帧（`event: <name>\ndata: <json>\n\n`）：

| 事件名 | 数据结构 | 前端行为 |
| :--- | :--- | :--- |
| `plan` | `{ title, steps: [{ id, title, status }] }` | 渲染并实时勾选 Dexter / TradingAgents 进度清单 |
| `status` | `{ agent, tool, status, detail, tool_args?, tool_result? }` | 更新 Mission Control 节点 + 可展开的原始 JSON 审计抽屉 |
| `reasoning` | `{ delta }` | 流式追加到可折叠的「旗舰深度思维链」框 |
| `ui_action` | `{ action: "switch_symbol" \| "switch_preset" \| "focus_panel" \| "load_option_strategy", ... }` | 反向操控左侧 Dockview 工作台 |
| `gen_ui` | `{ type: "<card_type>", data: {...} }` | 在对话流内动态挂载可交互 React 组件卡片 |
| `token` | `{ delta }` | 流式输出 Markdown 正文 |
| `usage` | `{ tier, model, prompt_tokens, completion_tokens, cost_usd }` | 实时累加会话花费并同步至本地账单 |
| `done` | `{ tier, model, scratchpad_id? }` | 结束本轮流 |

### C. 本地 SQLite 数据库表 (`data/crazybear.db`)
启动时自动建表（见 `storage.py` 与 `tradingagents_core/memory.py`）：
- `kv_settings` — 存储 `model_router`、`data_keys`、`watchlist`、`mcp_servers` JSON 配置
- `positions` — 个人持仓账本（正股 / 多腿期权 / 大宗）
- `theses` — 长线投资逻辑、证伪红线与目标/预警价
- `usage_log` — 三档模型逐次 Token 与估算美元花费记录
- `sentinel_alerts` — 哨兵告警与旗舰升级分析记录
- `ta_memories` — TradingAgents BM25 历史情景记忆与复盘教训

---

## 4. 常见二次开发扩展指南

### 1. 新增一套交易战法 (`SKILL.md`) —— 零代码！
在 `skills/<技能名>/SKILL.md` 新建带 YAML Frontmatter（`name` / `description` / `horizon`）的 Markdown 文件，下一轮对话即可被 `dexter_core/skills.py` 和 Tier-3 语义路由自动发现。

### 2. 新增一个量化工具 + Generative UI 卡片
1. 在 `apps/engine/src/crazybear_engine/services/` 编写纯确定性 Python 计算函数；
2. 在 `apps/engine/src/crazybear_engine/agents/tools.py` 的 `AGENT_TOOL_SCHEMAS` 注册工具 Schema，并在 `execute_tool()` 中编写调用逻辑；
3. 如需专属视觉卡片，从 `execute_tool()` 返回 `gen_ui = {"type": "my_card", "data": ...}`；
4. 在 `apps/web/src/components/copilot/GenUICards.tsx` 新增对应 `card.type` 渲染分支。

### 3. 新增一个工作台面板
1. 在 `apps/web/src/components/panels/` 新建客户端组件；
2. 在 `apps/web/src/components/DockWorkspace.tsx` 的 `PANEL_COMPONENTS` 和布局预设中注册；
3. 在 `tools.py` 与 `dexter_core/agent.py` 的 `focus_panel` 枚举里加上面板 ID，AI 即可自动聚焦该面板。

---

## 5. 自检与编译命令

### 后端冒烟检查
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

### 前端类型校验与生产构建
```bash
cd apps/web
pnpm build
```

### 开发踩坑备忘录（已踩平，改代码时留意）
- **ECharts `value` 轴防崩溃**：带有精确数值 `markLine`（如 Payoff 现价线）的图表必须用 `xAxis: { type: "value" }` 配 `[x, y]` 坐标对，避免 ECharts 内部 `coord` 空指针报错。
- **条件渲染容器的图表挂载**：若图表 `div` 在 `loading === false` 后才渲染，初始化该图表的 `useEffect` 依赖数组里**必须包含 `loading`**，否则首屏加载完后会出现空白画布。
- **`echarts-gl` SSR 兼容**：通过 `apps/web/src/types/echarts-gl.d.ts` 声明类型，并在 `useEffect` 内异步 `await import("echarts-gl")`，确保 Next.js 15 生产构建零报错。
- **严禁提交 `data/`**：`data/crazybear.db` 保存着你的个人 API Key、自定义中转地址和真实持仓，`.gitignore` 已屏蔽 `data/*`（仅保留 `data/.gitkeep`）。

---

## 6. 后续演进方向建议
- 接入券商只读持仓同步与待确认下单草稿 MCP（`IBKR`、`Tastytrade`、`Alpaca`、`Schwab`）
- 接入付费实时期权扫单与做市商定位流（`Unusual Whales`、`FlashAlpha`、`Massive/Polygon`、`ThetaData`）
- 增加定时守护任务，将哨兵高危告警与每日盘前简报推送到 Telegram / 飞书 / 企业微信 / Discord
- 增加 BM25 历史记忆复盘管理面板（后端已预留 `GET /api/memories` 与 `POST /api/memories/{id}/reflect` 接口）
