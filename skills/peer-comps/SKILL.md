---
name: peer-comps
description: 同赛道多只美股横向对标（Comps 估值矩阵、Rule of 40、护城河与相对强弱筛选）SOP
horizon: long
---
# 机构级同行横向对标 (Peer Comps) SOP

1. **确定 3~5 家核心可比公司**：结合用户关注的赛道选出直接竞争对手。
2. **拉取横向估值与质量矩阵**：调用 `compare_peers(symbols=[...])`，对比市值、Forward PE、EV/EBITDA、营收增速、毛利率、营业利润率、FCF Yield、Rule of 40、RSI14 与 HV20。
3. **结合内部人动向与最新催化**：对胜出的前 2 名调用 `get_insider_trades` 与 `web_search_finance` 验证基本面拐点。
4. **输出 Markdown 对比总表 + 配对/优选建议**：明确指出谁是“估值最贵但护城河最强”、谁是“性价比最高/补涨潜力最大”，以及是否适合做 **多强空弱配对（Pair Trade）** 或期权结构化替代。
