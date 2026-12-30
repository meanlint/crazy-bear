"""Proactive Sentinel Engine: Cheap Tier-3 Screening -> Auto-Escalate High-Severity Events to Tier-1 Flagship + Morning Briefing."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from ..services.commodities import get_commodities_dashboard
from ..services.market_data import get_candles, get_macro_pulse
from ..services.options_quant import get_options_intelligence
from ..services.portfolio import get_portfolio_risk_summary
from ..services.prediction_markets import get_prediction_market_signals
from ..storage import get_setting, list_theses, save_sentinel_alert
from .router import call_tier_llm, get_router_config, is_tier_configured


async def _scan_single_symbol(item: dict[str, Any]) -> dict[str, Any]:
    sym = item["symbol"].upper()
    candles = await asyncio.to_thread(get_candles, sym, "1D")
    q = candles.get("quote") or {}
    ind = candles.get("indicators") or {}
    theses = list_theses(sym)

    chg = float(q.get("change_pct") or 0.0)
    rsi = float(ind.get("rsi14") or 50.0)
    price = float(q.get("price") or 0.0)
    atr_pct = float(ind.get("atr_pct") or 0.0)

    triggers: list[str] = []
    score = 25

    if abs(chg) >= 3.5:
        triggers.append(f"单日剧烈波动 {chg:+.2f}%")
        score += 35
    elif abs(chg) >= 2.0:
        triggers.append(f"盘面显著异动 {chg:+.2f}%")
        score += 18

    if rsi >= 72:
        triggers.append(f"RSI14={rsi:.1f} 超买警报")
        score += 20
    elif rsi <= 28:
        triggers.append(f"RSI14={rsi:.1f} 极端超卖")
        score += 25

    if atr_pct >= 4.0:
        triggers.append(f"高波动状态 ATR={atr_pct:.1f}%")
        score += 12

    # Check user Thesis Breakers / Stop prices
    for th in theses:
        stop_p = th.get("stop_price")
        if stop_p and price > 0 and price <= float(stop_p):
            triggers.append(f"跌破你的 Thesis 止损预警位 ${stop_p}")
            score += 45

    # Check options GEX regime for equities
    gex_note = ""
    if "=F" not in sym and not sym.startswith("^"):
        try:
            opt = await asyncio.to_thread(get_options_intelligence, sym, 3)
            s = opt.get("summary") or {}
            if s:
                gex_note = f"Gamma Flip=${s.get('gamma_flip')}, CallWall=${s.get('call_wall')}, PutWall=${s.get('put_wall')}, Regime={s.get('gex_regime')}"
                if price < float(s.get("gamma_flip") or 0):
                    triggers.append("处于负 Gamma 加速区")
                    score += 15
        except Exception:
            pass

    score = min(score, 100)
    severity = "critical" if score >= 75 else ("warning" if score >= 48 else "info")

    return {
        "symbol": sym,
        "horizon": item.get("horizon", "medium"),
        "price": price,
        "change_pct": chg,
        "rsi14": rsi,
        "atr_pct": atr_pct,
        "gex_note": gex_note,
        "triggers": triggers or ["常规运行区间，无极端异动"],
        "score": score,
        "severity": severity,
    }


async def run_sentinel_scan() -> dict[str, Any]:
    """Run watchlist scan with Tier-3 screening and auto-escalation to Tier-1 Flagship on critical triggers."""
    watchlist = get_setting("watchlist", []) or []
    router_cfg = get_router_config()
    auto_escalate = bool(router_cfg.get("auto_escalate", True))
    threshold = int(router_cfg.get("escalation_score_threshold", 75))

    scans = await asyncio.gather(*[_scan_single_symbol(w) for w in watchlist], return_exceptions=True)
    results = [s for s in scans if isinstance(s, dict)]

    # Optional Tier-3 cheap AI summary pass: 1 batched JSON call instead of N serial calls!
    tier3_ready = is_tier_configured("sentinel")
    tier1_ready = is_tier_configured("flagship")
    created_alerts: list[dict[str, Any]] = []
    flagged = [r for r in results if r["score"] >= 45]

    batch_summaries: dict[str, str] = {}
    if tier3_ready and flagged:
        try:
            compact_items = [
                {
                    "symbol": r["symbol"],
                    "price": r["price"],
                    "chg": r["change_pct"],
                    "rsi": r["rsi14"],
                    "score": r["score"],
                    "triggers": r["triggers"],
                    "gex": r["gex_note"],
                }
                for r in flagged
            ]
            t3_res = await call_tier_llm(
                tier="sentinel",
                task_type="sentinel_screen_batch",
                max_tokens=min(120 * len(flagged) + 80, 1200),
                messages=[
                    {
                        "role": "system",
                        "content": "你是极简金融哨兵。针对每个异动标的分别用 1~2 句中文总结要点，严格输出 JSON 对象 {\"SYMBOL\": \"简短总结\"}。",
                    },
                    {"role": "user", "content": json.dumps(compact_items, ensure_ascii=False, separators=(",", ":"))},
                ],
            )
            raw_txt = t3_res.get("content", "")
            s_i, e_i = raw_txt.find("{"), raw_txt.rfind("}")
            if s_i != -1 and e_i > s_i:
                parsed_map = json.loads(raw_txt[s_i : e_i + 1])
                if isinstance(parsed_map, dict):
                    batch_summaries = {str(k).upper(): str(v).strip() for k, v in parsed_map.items() if v}
        except Exception:
            batch_summaries = {}

    # Run any high-severity Tier-1 Flagship escalations concurrently!
    escalate_targets = [r for r in flagged if auto_escalate and r["score"] >= threshold]
    flagship_map: dict[str, str] = {}
    if escalate_targets and tier1_ready:
        async def _escalate_one(item: dict[str, Any]) -> tuple[str, str]:
            try:
                t1_res = await call_tier_llm(
                    tier="flagship",
                    task_type="sentinel_escalation",
                    max_tokens=900,
                    messages=[
                        {
                            "role": "system",
                            "content": "你是旗舰 CIO 风控专家。廉价哨兵刚捕获重大异动并升级给你，请给出：1) 核心风险定性 2) 立即应对/期权对冲剧本 3) 关键观察价位。精炼硬核。",
                        },
                        {"role": "user", "content": json.dumps(item, ensure_ascii=False, separators=(",", ":"))},
                    ],
                )
                return item["symbol"], t1_res.get("content", "").strip()
            except Exception as exc:
                return item["symbol"], f"旗舰模型升级调用失败: {exc}"

        esc_pairs = await asyncio.gather(*[_escalate_one(r) for r in escalate_targets])
        flagship_map = dict(esc_pairs)

    for r in flagged:
        summary = batch_summaries.get(r["symbol"]) or (
            " | ".join(r["triggers"]) + (f" · {r['gex_note']}" if r["gex_note"] else "")
        )
        escalated = bool(auto_escalate and r["score"] >= threshold)
        flagship_text = ""
        if escalated:
            flagship_text = flagship_map.get(
                r["symbol"],
                "已满足升级阈值（Score ≥ 75），配置 Tier 1 旗舰模型 API Key 后将自动生成深度对冲剧本。",
            )

        alert = save_sentinel_alert(
            symbol=r["symbol"],
            severity=r["severity"],
            score=r["score"],
            title=f"{r['symbol']} {r['triggers'][0]} (${r['price']})",
            summary=summary,
            escalated=escalated,
            flagship_analysis=flagship_text,
        )
        created_alerts.append(alert)

    return {
        "scanned_count": len(results),
        "alerts_created": len(created_alerts),
        "tier3_used": tier3_ready,
        "tier1_available": tier1_ready,
        "snapshots": results,
        "new_alerts": created_alerts,
    }


async def generate_morning_briefing() -> dict[str, Any]:
    """Generate a pre-market War Room Morning Briefing across US Equities, Options, Commodities & Macro Odds."""
    macro, pf, poly, cl_dash, gc_dash = await asyncio.gather(
        asyncio.to_thread(get_macro_pulse),
        asyncio.to_thread(get_portfolio_risk_summary),
        asyncio.to_thread(get_prediction_market_signals, "", 6),
        asyncio.to_thread(get_commodities_dashboard, "CL"),
        asyncio.to_thread(get_commodities_dashboard, "GC"),
    )

    packet = {
        "macro_pulse": macro,
        "portfolio_totals": pf.get("totals"),
        "portfolio_stress": pf.get("stress_tests"),
        "polymarket_top": (poly.get("signals") or [])[:5],
        "crude_oil": {
            "structure": cl_dash["term_structure"].get("structure_state"),
            "roll_yield": cl_dash["term_structure"].get("annualized_roll_yield_pct"),
            "cot_pct": cl_dash["cot"].get("percentile_multiyear"),
        },
        "gold": {
            "structure": gc_dash["term_structure"].get("structure_state"),
            "cot_pct": gc_dash["cot"].get("percentile_multiyear"),
            "real_yield_fred": cl_dash["fred_macro"][0] if cl_dash.get("fred_macro") else None,
        },
    }

    # Prefer Tier-3 sentinel or Tier-2 balanced for fast affordable morning briefing
    chosen_tier = "balanced" if is_tier_configured("balanced") else ("sentinel" if is_tier_configured("sentinel") else ("flagship" if is_tier_configured("flagship") else None))

    if chosen_tier:
        try:
            res = await call_tier_llm(
                tier=chosen_tier,
                task_type="morning_briefing",
                messages=[
                    {
                        "role": "system",
                        "content": "你是 CrazyBear 个人对冲基金每日盘前作战简报官。用硬核、高密度的中文 Markdown 输出《今日美股/期权/大宗作战简报》，包含：1) 隔夜宏观与风险偏好脉搏 2) 大宗商品期限结构与拥挤度亮点 3) 预测市场宏观概率异动 4) 针对用户当前持仓 Greeks 的今日风控与操作清单。",
                    },
                    {"role": "user", "content": json.dumps(packet, ensure_ascii=False)},
                ],
            )
            return {"ok": True, "tier": chosen_tier, "model": res["model"], "briefing_md": res["content"], "data": packet}
        except Exception as exc:
            pass

    # Deterministic briefing fallback if no key configured yet
    lines = ["### 🌅 今日盘前作战简报（确定性量化聚合版）", ""]
    lines.append("**1. 全球宏观脉搏**")
    for m in macro[:6]:
        if m.get("ok"):
            lines.append(f"- **{m['display']}**: `{m['price']}` ({m['change_pct']:+.2f}%)")
    lines.append("")
    lines.append("**2. 大宗期限结构 & COT 持仓温度**")
    lines.append(f"- **WTI 原油**: {packet['crude_oil']['structure']} · 年化展期收益 `{packet['crude_oil']['roll_yield']}%` · COT 百分位 `{packet['crude_oil']['cot_pct']}%`")
    lines.append(f"- **COMEX 黄金**: {packet['gold']['structure']} · COT 百分位 `{packet['gold']['cot_pct']}%`")
    lines.append("")
    tot = pf.get("totals") or {}
    lines.append("**3. 你的组合风控体检**")
    lines.append(f"- 总市值 `${tot.get('market_value_usd', 0):,.0f}` · SPY Beta-Weighted Delta `{tot.get('beta_weighted_spy_delta', 0):+.1f}` · 日 Theta `${tot.get('daily_theta_usd', 0):+.1f}` · Net Vega `${tot.get('net_vega_usd', 0):+.1f}`")
    lines.append("")
    lines.append("> 💡 配置好右上角 **模型路由（Tier 3 哨兵/Tier 2 均衡）API Key** 后，简报将自动升级为 AI 深度叙事与具体对冲战术清单。")

    return {"ok": True, "tier": "deterministic", "model": "quant-engine", "briefing_md": "\n".join(lines), "data": packet}
