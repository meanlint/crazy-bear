---
name: wheel-income
description: 期权卖方收租战法（Cash-Secured Put 低吸、Covered Call 备兑、Iron Condor 铁鹰）筛选与风控执行 SOP
horizon: medium
---
# 期权卖方收租 (Wheel / Iron Condor) 实战 SOP

1. **筛选或检验标的资格**：
   - 若用户未指定标的，先调用 `discover_opportunities(lens="options_wheel_sell")` 找出高 HV20/IV 溢价且趋势未崩坏的优质标的；
   - 绝不对基本面暴雷或即将发财报的高跳空标的盲目裸卖 Put。
2. **锁定做市商支撑/阻力墙**：
   - 调用 `get_options_gex_intel`，把 Short Put 行权价锚定在 **Put Wall 或下方（Delta 0.15~0.28）**，Short Call 锚定在 **Call Wall 或上方**；检查 GEX 区间是否处于有利卖方的 **正 Gamma 稳定区**。
3. **量化测算年化回报与最坏接货价**：
   - 调用 `simulate_option_strategy` 精确计算权利金收入、最大亏损、胜率 PoP 与每日 Theta；
   - 调用 `run_quant_math` 计算 **年化权利金收益率（Return on Capital Annualized）** 与 **有效接货成本（Strike - Premium）**。
4. **持仓集中度与黑天鹅压力体检**：
   - 调用 `get_portfolio_risk`，明确给出大盘暴跌 -5%/-10% 时的保证金压力与展期（Roll Down & Out）预案。
