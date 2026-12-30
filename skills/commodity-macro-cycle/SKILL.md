---
name: commodity-macro-cycle
description: 大宗商品（原油/黄金/白银/铜/天然气）期货期限结构、CFTC COT 拥挤度、实际利率与地缘赔率共振交易 SOP
horizon: medium
---
# 大宗商品宏观与结构共振分析 SOP

1. **拉取期限结构与 CFTC COT 拥挤度**：
   - 调用 `get_commodities_macro`（或先用 `discover_opportunities(lens="commodities_macro")` 横向扫描全商品），分析：
     - **期限结构**：贴水 Backwardation（现货紧缺 + 正向展期收益）vs 升水 Contango（供应宽松 + 警惕 USO/UNG 等 ETF 的移仓损耗）；
     - **CFTC COT 多年百分位**：≤20% 警惕空头拥挤暴力回补，≥80% 警惕多头拥挤踩踏；
     - **FRED 宏观锚**：10Y 实际利率（DFII10）、美债利差（T10Y2Y）与高收益债利差（HY OAS）。
2. **交叉验证真金白银地缘/政策赔率与最新库存新闻**：
   - 调用 `get_prediction_odds` 检查 Polymarket 上美联储利率、通胀、地缘冲突与关税赔率；
   - 调用 `web_search_finance` 检索最新 EIA/OPEC+/央行购金/矿山供给催化。
3. **给出交易载体选择与对冲剧本**：
   - 明确比较 **期货合约 vs 现货/展期 ETF (GLD/USO/COPX/URA) vs 矿业股/期权** 的优劣（尤其在深度 Contango 时警告不要长持展期 ETF），并给清晰入场位与失效止损。
