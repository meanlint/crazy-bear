---
name: earnings-options-crush
description: 财报前/重大事件前的美股期权 IV Crush、隐含波幅 (Implied Move)、做市商 GEX 钉住效应与多腿博弈战法
horizon: short
---
# 财报 / 重大事件期权 IV Crush 博弈 SOP

1. **拉取做市商微结构与波动率期限结构**：
   - 调用 `get_options_gex_intel` 获取 ATM IV、HV20、IV 期限结构（是否处于近月倒挂 Backwardation）、1σ 预期波幅（Implied Move）、Call Wall、Put Wall、Zero-Gamma Flip 与 UOA 异动大单。
2. **检索财报预期与市场共识**：
   - 调用 `web_search_finance` 查询最新华尔街 EPS/营收一致预期及关键焦点指标（如数据中心增速、毛利率指引、MLR 赔付率等）。
3. **确定性模拟 IV Crush 冲击（必须调用 `simulate_option_strategy`）**：
   - 对比买方单腿在 `iv_shift_pct=-25`（财报后典型 IV 暴跌 25%）时的真实亏损，严厉警示裸买 OTM 期权的“方向看对仍亏钱”陷阱；
   - 至少用 `simulate_option_strategy` 精确测算 **1 套风险封顶结构**（如牛/熊垂直价差、日历/对角价差 Calendar/Diagonal、或夹在 GEX 墙内的 Iron Condor）在 `iv_shift_pct=-25, dte_elapsed=2` 下的盈亏、胜率 PoP 与 Greeks，并推送到前端 Payoff 实验室。
4. **结合用户持仓检查 Vega 风险**：
   - 调用 `get_portfolio_risk`，确保不导致账户 Net Vega 或单一标的跳空风险失控。
