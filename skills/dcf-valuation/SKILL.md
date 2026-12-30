---
name: dcf-valuation
description: 机构级多年三表穿透 + 10年期 DCF / Reverse-DCF 估值建模与安全边际评估（适用于美股长线价值评估与财报深研）
horizon: long
---
# 机构级 DCF 与三表穿透估值 SOP

执行本技能时，必须严格按以下 5 步完成，严禁跳过确定性计算：

1. **拉取完整历史财务三表**：调用 `get_financial_statements(symbol, period="annual")` 与 `period="quarterly"`，核查近 4 年及近 5 季的：
   - 营收增速轨迹、毛利率/营业利润率是否出现拐点；
   - 自由现金流（FCF）转化率（FCF / 净利润）与 SBC（股权激励）占 FCF 比重；
   - 资本开支（Capex）周期与净现金/净债务结构。
2. **核查管理层指引与高管行为**：
   - 调用 `read_sec_filing_content` 检查最新 10-K/10-Q 的 MD&A 与风险因素；
   - 调用 `get_insider_trades` 检查内部人真金白银买卖与减持节奏。
3. **三情景确定性 DCF 计算（必须跑 `run_quant_math`）**：
   - 调用 `get_sec_fundamentals` 获取当前市值、净负债与 Reverse-DCF 隐含增速；
   - 使用 `run_quant_math` 在沙箱中精确计算 **悲观 / 基准 / 乐观** 三套 10 年 DCF 每股内在价值（给出 WACC 与永续增长率假设），并与当前股价对比安全边际（Margin of Safety）。
4. **长线期权资金效率方案**：
   - 若具备安全边际，对比 **正股分批建仓** vs **深度实值 LEAPS (Delta 0.75~0.85) / PMCC** 或 **Put Wall 下方卖 CSP 接货** 的资金效率。
5. **输出 3 条可量化证伪红线（Thesis Breakers）**：明确哪 3 个财务指标恶化即说明长线逻辑失效。
