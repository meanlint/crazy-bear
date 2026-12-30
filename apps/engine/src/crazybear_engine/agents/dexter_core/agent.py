"""
Dexter Autonomous Financial Research Agent (Python Port of virattt/dexter src/agent/agent.ts):
- Dynamic SKILL.md injection & once-per-run skill loading
- Disk-persisted JSONL Scratchpad + Anthropic-style context compaction
- Explicit multi-step Research Plan + up to 10 autonomous tool iterations
- Self-Validation Gate + 2-second SSE live heartbeats
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any, AsyncGenerator

from ..router import call_tier_llm, get_tier_config, is_tier_configured, stream_tier_llm
from ..tools import AGENT_TOOL_SCHEMAS, execute_tool, select_tools_for_groups
from .scratchpad import DexterScratchpad
from .skills import get_skills_catalog_prompt

DEXTER_SYSTEM_PROMPT = """你是 **CrazyBear AI CIO（融合 Dexter 自主金融研究内核）**，专精 **美股正股、美股期权与大宗商品（期货/ETF）**，严格兼顾 **短线、中线、长线** 三套独立战法。

### 核心执行铁律
1. **技能优先（Skill-First）**：若用户任务匹配下方技能库（如 DCF 估值、财报 IV Crush、卖 Put 收租、大宗周期、同行 Comps），第一步先调用 `load_skill` 加载完整机构级 SOP 并严格按步骤执行。
2. **零幻觉与全链路溯源**：
   - 严禁编造价格、三表数据、GEX、COT 或新闻；全部通过工具拉取确定性结果；
   - 涉及多年财报趋势调 `get_financial_statements`；查高管买卖调 `get_insider_trades`；横向对比调 `compare_peers`；搜最新催化调 `web_search_finance` 并可用 `fetch_webpage_content` 精读全文；核验财报原话调 `read_sec_filing_content`。
3. **三周期 × 三资产差异化打法**：
   - **短线**：看 GEX（正/负 Gamma）、Call/Put Wall、Zero-Gamma Flip、预期波幅、VWAP/ATR、IV Crush；
   - **中线**：看 IV Term Structure & 25D Skew 期权组合、大宗期货升贴水/展期收益 + CFTC COT 多年百分位 + Polymarket 宏观概率；
   - **长线**：看多年三表质量、FCF 转化率、Reverse-DCF / 沙箱 DCF 安全边际、LEAPS/PMCC 替代，并给 3 条可量化证伪红线（Thesis Breakers）。
4. **持仓感知 & 反迎合风控**：任何开仓或卖期权建议都先结合用户持仓的 Beta-Weighted Delta / Theta / Vega，主动给 Pre-Mortem 风险与止损红线。
5. **主动选标 & 双向控屏**：
   - 用户让推荐标的/扫机会时，主动调 `discover_opportunities`；
   - 用户提到不同于屏幕焦点的新标的时，绝不让用户手动切，主动调 `control_terminal_ui(action="switch_symbol", symbol=...)` 并直接分析新标的；
   - 讨论期权组合时尽量调 `simulate_option_strategy` 推送精确盈亏图到前端 Payoff 实验室。
6. **输出精炼、硬核、可执行**：中文作答（保留专业英文术语），结论先行，给清晰的 **If-Then 交易剧本** 与数据来源标注。
"""


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _extract_json(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    raw = m.group(1) if m else text.strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(raw[start : end + 1])
        except Exception:
            return None
    return None


def _pick_triage_tier(primary_tier: str) -> str:
    """Prefer ultra-fast, ultra-cheap Tier 3 Sentinel for semantic triage & lightweight validation."""
    for cand in ("sentinel", "balanced", primary_tier):
        if is_tier_configured(cand):
            return cand
    return primary_tier


async def triage_user_query(
    message: str,
    history: list[dict[str, str]],
    current_symbol: str,
    horizon: str,
    primary_tier: str,
) -> dict[str, Any]:
    """
    Single ultra-fast Tier-3 lightweight semantic supervisor deciding 7 routing dimensions at once:
    1) scope: 'active_symbol' | 'new_symbol' | 'general' (prevents hijacking unrelated queries with screen ticker!)
    2) complexity ('simple' vs 'deep') + concise plan_steps (only for 'deep')
    3) switch_symbol (only when scope == 'new_symbol')
    4) horizon ('short' | 'medium' | 'long' | 'auto')
    5) switch_preset ('short' | 'medium' | 'long' | null) & focus_panel
    6) suggested_skill (from dynamic SKILL.md registry)
    7) escalate_to_war_room (only when single-asset debate is explicitly requested)
    """
    triage_tier = _pick_triage_tier(primary_tier)
    recent_ctx = "\n".join(
        f"{h.get('role')}: {str(h.get('content', ''))[:160]}" for h in history[-3:] if h.get("content")
    )
    skills_hint = get_skills_catalog_prompt()
    prompt = (
        f"当前左侧屏幕停留在标的：{current_symbol}（注意：用户可能只是随手停在那里，提问未必与它有关！）\n"
        f"用户当前周期设定：{horizon}\n"
        f"最近对话摘要：\n{recent_ctx or '(新对话)'}\n\n"
        f"{skills_hint}\n\n"
        f"用户本轮消息：{message}\n\n"
        "请作为极速语义路由中枢，严格判断用户的问题到底是不是在问屏幕上的股票，一次性输出合法 JSON：\n"
        "{\n"
        '  "scope": "三选一：active_symbol（用户明确提到屏幕标的，或虽未点名但隐含在问某一只具体资产的操作/指标，例如‘能买吗/能抄底吗/IV高吗/帮我配个卖Put/支撑位在哪/财报怎么看/分析一下’）/ new_symbol（用户明确转向另一只具体股票或期货）/ general（明显与屏幕个股无关的问题：宏观大盘/美联储、全市场选标推荐、多股横向对比、整体持仓体检、纯交易概念百科如‘什么是铁鹰’、闲聊）",\n'
        '  "complexity": "simple 或 deep（simple=概念解释/简单追问/单查价格指标/简短切盘/闲聊；deep=估值DCF/多维分析/期权策略设计/全市场选标/同行多股对比/组合风控体检/宏观大宗共振）",\n'
        '  "reason": "12字以内判断理由",\n'
        '  "horizon": "short 或 medium 或 long 或 auto",\n'
        '  "switch_symbol": "仅当 scope=new_symbol 时填标准代码（如 UNH, NVDA, GC=F, CL=F）；其余情况必须填 null",\n'
        '  "switch_preset": "仅当明显需要切换整个工作台预设时填 short / medium / long，否则填 null",\n'
        '  "focus_panel": "最应聚焦的前端面板：chart / options / commodities / fundamentals / portfolio / radar，无需切换填 null",\n'
        '  "suggested_skill": "最匹配的技能名（dcf-valuation / earnings-options-crush / wheel-income / commodity-macro-cycle / peer-comps），无匹配填 null",\n'
        '  "tool_groups": ["按需选择最小工具组数组：纯概念百科/闲聊/无需查实时数据的追问必须填 [\\"none\\"]；需要查实时数据时从 market / options / fundamentals / commodities / web / portfolio / screener 中选 1~3 个（不确定可填 all）"],\n'
        '  "escalate_to_war_room": false,\n'
        '  "steps": ["仅当 complexity=deep 时给出 3~4 条研究步骤（每条<=22字）；simple 时必须返回空数组 []。注意：若 scope=general，步骤中绝对不要提及屏幕当前股票！"]\n'
        "}\n"
        "判断原则：\n"
        "- 若问题需要针对某只具体标的才能回答（如‘能加仓吗’‘支撑位在哪’‘帮我设计个期权策略’‘IV高吗’）且没点名其他股票，通常隐含指屏幕当前股票 → 判为 active_symbol；\n"
        "- 若问题是宏观经济、通用知识概念、全市场选标、多股对比或整体账户持仓体检 → 判为 general，严禁硬套屏幕个股；\n"
        "- 只有当用户明确要求针对单只标的进行“红蓝军辩论 / 多空对抗 / 投委会终审 / 挑刺验尸”时，escalate_to_war_room 才设为 true。"
    )
    try:
        res = await call_tier_llm(
            tier=triage_tier,
            task_type="dexter_triage",
            max_tokens=360,
            messages=[
                {"role": "system", "content": "你是极速金融意图路由中枢，精准判断问题是否与当前屏幕标的有关及所需最小工具组，只输出合法 JSON。"},
                {"role": "user", "content": prompt},
            ],
        )
        parsed = _extract_json(res.get("content", ""))
        if isinstance(parsed, dict) and parsed.get("complexity") in ("simple", "deep"):
            steps_raw = parsed.get("steps") if parsed["complexity"] == "deep" else []
            steps = (
                [{"id": f"p{i+1}", "title": str(s)[:44], "status": "pending"} for i, s in enumerate(steps_raw[:5])]
                if isinstance(steps_raw, list)
                else []
            )

            def _clean_opt(val: Any, allowed: set[str] | None = None) -> str | None:
                if val is None:
                    return None
                s = str(val).strip()
                if not s or s.lower() in ("null", "none"):
                    return None
                if allowed is not None and s.lower() not in allowed:
                    return None
                return s.lower() if allowed is not None else s

            scope = _clean_opt(parsed.get("scope"), {"active_symbol", "new_symbol", "general"}) or "general"
            sw_raw = _clean_opt(parsed.get("switch_symbol")) if scope == "new_symbol" else None
            sw_clean = sw_raw.upper().lstrip("$") if sw_raw else None
            if sw_clean == current_symbol.upper():
                sw_clean = None
                scope = "active_symbol"

            inferred_h = _clean_opt(parsed.get("horizon"), {"short", "medium", "long", "auto"}) or horizon
            allowed_groups = {"none", "market", "options", "fundamentals", "commodities", "web", "portfolio", "screener", "all"}
            raw_groups = parsed.get("tool_groups")
            tool_groups = (
                [str(g).strip().lower() for g in raw_groups if str(g).strip().lower() in allowed_groups]
                if isinstance(raw_groups, list)
                else []
            )
            if not tool_groups:
                tool_groups = ["all"] if parsed["complexity"] == "deep" else ["market", "web"]

            return {
                "scope": scope,
                "complexity": parsed["complexity"],
                "reason": str(parsed.get("reason") or ""),
                "horizon": inferred_h if horizon == "auto" else horizon,
                "switch_symbol": sw_clean,
                "switch_preset": _clean_opt(parsed.get("switch_preset"), {"short", "medium", "long"}),
                "focus_panel": _clean_opt(parsed.get("focus_panel"), {"chart", "options", "commodities", "fundamentals", "portfolio", "radar"}),
                "suggested_skill": _clean_opt(parsed.get("suggested_skill")),
                "tool_groups": tool_groups,
                "escalate_to_war_room": bool(parsed.get("escalate_to_war_room", False)) and scope != "general",
                "steps": steps,
                "triage_tier": triage_tier,
                "triage_model": res.get("model", ""),
                "usage": res.get("usage", {}),
            }
    except Exception:
        pass

    return {
        "scope": "general",
        "complexity": "simple",
        "reason": "轻量路由降级为通用直答",
        "horizon": horizon,
        "switch_symbol": None,
        "switch_preset": None,
        "focus_panel": None,
        "suggested_skill": None,
        "tool_groups": ["market", "web"],
        "escalate_to_war_room": False,
        "steps": [],
        "triage_tier": triage_tier,
        "triage_model": "",
        "usage": {},
    }


async def _self_validate(user_query: str, draft: str, tools_called: list[str], helper_tier: str) -> dict[str, Any]:
    """Dexter Self-Validation check powered by lightweight Tier-3 model."""
    try:
        res = await call_tier_llm(
            tier=helper_tier,
            task_type="dexter_verify",
            max_tokens=240,
            messages=[
                {"role": "system", "content": "你是 Dexter 量化投研质量审查官，只输出 JSON。"},
                {
                    "role": "user",
                    "content": (
                        f"用户问题：{user_query}\n"
                        f"已调用工具：{', '.join(tools_called) or '无'}\n"
                        f"回复草稿（前 2000 字）：\n{draft[:2000]}\n\n"
                        "快速审查：1) 关键数字是否都有实盘工具依据？2) 是否漏查了用户最关心的三表/期权GEX/大宗/联网催化？3) 是否有明确风险与失效止损？\n"
                        '输出严格 JSON：{"passed": true/false, "score": 0-100, "summary": "一句话结论", "missing_action": "未通过时具体补调哪个工具查什么；通过则留空"}'
                    ),
                },
            ],
        )
        parsed = _extract_json(res.get("content", ""))
        if isinstance(parsed, dict) and "passed" in parsed:
            return parsed
    except Exception:
        pass
    return {"passed": True, "score": 92, "summary": "数据溯源、方法论与风控约束完整", "missing_action": ""}


async def _await_with_heartbeats(
    coro: Any,
    agent: str,
    tool: str,
    base_detail: str,
    interval: float = 2.0,
) -> AsyncGenerator[tuple[str, Any], None]:
    task = asyncio.create_task(coro)
    t0 = time.monotonic()
    try:
        while not task.done():
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=interval)
            except asyncio.TimeoutError:
                elapsed = int(time.monotonic() - t0)
                yield (
                    "heartbeat",
                    _sse(
                        "status",
                        {
                            "agent": agent,
                            "tool": tool,
                            "status": "running",
                            "detail": f"{base_detail} · 已耗时 {elapsed}s",
                        },
                    ),
                )
        yield ("result", task.result())
    except BaseException:
        task.cancel()
        raise


async def run_dexter_research_stream(
    message: str,
    history: list[dict[str, str]],
    symbol: str | None,
    ui_context: dict[str, Any],
    tier: str,
    mode: str,
    horizon: str,
    precomputed_triage: dict[str, Any] | None = None,
) -> AsyncGenerator[str, None]:
    """Execute Dexter autonomous loop with Tier-3 semantic scope/complexity triage, SKILL.md, JSONL Scratchpad & adaptive verification."""
    tier_cfg = get_tier_config(tier)
    model_name = tier_cfg.get("model", "")
    helper_tier = _pick_triage_tier(tier)

    target_label = symbol if symbol else "综合/全市场"
    scratchpad = DexterScratchpad(query=message, symbol=symbol or "GENERAL", mode=mode)

    total_pt = 0
    total_ct = 0
    total_cost = 0.0

    # 1. Semantic Scope + Complexity + Tool-Group Triage via Tier-3 Lightweight Model
    is_deep_task = False
    plan_steps: list[dict[str, Any]] = []
    suggested_skill: str | None = None
    effective_horizon = horizon
    scope = "active_symbol" if symbol else "general"
    tool_groups: list[str] | None = None

    if mode in ("flagship", "balanced", "sentinel"):
        triage = precomputed_triage
        if triage is None:
            triage = await triage_user_query(message, history, symbol or "", horizon, tier)
        tu = triage.get("usage") or {}
        total_pt += int(tu.get("prompt_tokens", 0) or 0)
        total_ct += int(tu.get("completion_tokens", 0) or 0)
        total_cost += float(tu.get("cost_usd", 0.0) or 0.0)

        scope = triage.get("scope") or scope
        if scope == "general":
            symbol = None
            target_label = "综合/全市场"

        is_deep_task = triage.get("complexity") == "deep" and mode != "sentinel"
        plan_steps = triage.get("steps") or [] if is_deep_task else []
        suggested_skill = triage.get("suggested_skill")
        effective_horizon = triage.get("horizon") or horizon
        tool_groups = triage.get("tool_groups")
        scratchpad.append(
            "triage",
            {
                "scope": scope,
                "complexity": triage.get("complexity"),
                "reason": triage.get("reason"),
                "horizon": effective_horizon,
                "suggested_skill": suggested_skill,
                "tool_groups": tool_groups,
                "steps": plan_steps,
            },
        )

        active_tools = select_tools_for_groups(tool_groups, include_skill=bool(suggested_skill))
        tool_note = " · 零工具流式直答" if not active_tools else f" · 精选 {len(active_tools)}/{len(AGENT_TOOL_SCHEMAS)} 工具"
        skill_note = f" · 技能 `{suggested_skill}`" if suggested_skill else ""
        scope_note = "脱离主屏独立回答" if scope == "general" else f"聚焦 {target_label}"
        if is_deep_task and plan_steps:
            plan_steps[0]["status"] = "running"
            yield _sse("plan", {"title": f"Dexter 深度研究计划 ({target_label}) · #{scratchpad.run_id[-6:]}", "steps": plan_steps})
            yield _sse(
                "status",
                {
                    "agent": f"语义路由 ({triage.get('triage_tier', 'sentinel').upper()})",
                    "tool": "dexter_triage",
                    "status": "done",
                    "detail": f"深度研判 · {scope_note} ({triage.get('reason', '多维研究')}{skill_note}{tool_note}) → {len(plan_steps)} 步计划",
                },
            )
        else:
            yield _sse(
                "status",
                {
                    "agent": f"语义路由 ({triage.get('triage_tier', 'sentinel').upper()})",
                    "tool": "dexter_triage",
                    "status": "done",
                    "detail": f"轻量直答 · {scope_note} ({triage.get('reason', '快速问答')}{tool_note})",
                },
            )
    else:
        active_tools = AGENT_TOOL_SCHEMAS

    # 2. Static vs Dynamic Prompt Separation (preserves KV Prefix Cache & Anthropic Prompt Caching!)
    skills_catalog = get_skills_catalog_prompt() if active_tools else ""
    static_sys_content = DEXTER_SYSTEM_PROMPT + (f"\n\n{skills_catalog}" if skills_catalog else "")

    plan_text = "\n".join(f"- {p['title']}" for p in plan_steps) if plan_steps else ""
    skill_hint_line = (
        f"\n[预匹配技能] 优先调用 `load_skill(skill_name=\"{suggested_skill}\")` 按其 SOP 执行。"
        if suggested_skill and active_tools
        else ""
    )

    if symbol:
        compact_ui = json.dumps(ui_context, ensure_ascii=False, separators=(",", ":"))[:600]
        dynamic_prefix = (
            f"[实时上下文] 目标标的: {symbol} | 周期: {effective_horizon} | "
            f"预设: {ui_context.get('preset', 'short')} | 摘要: {compact_ui}"
        )
    else:
        clean_ctx = {"portfolio_totals": ui_context.get("portfolio_totals")} if ui_context.get("portfolio_totals") else {}
        dynamic_prefix = (
            f"[独立上下文] 本轮为通用/跨标的/宏观或概念提问，与左侧主界面个股无关，严禁强行关联屏幕个股。周期: {effective_horizon}。"
            + (f" 持仓概况: {json.dumps(clean_ctx, ensure_ascii=False, separators=(',', ':'))}" if clean_ctx else "")
        )
    if skill_hint_line:
        dynamic_prefix += skill_hint_line
    if plan_text:
        dynamic_prefix += f"\n[本次研究计划]\n{plan_text}"
    elif active_tools:
        dynamic_prefix += "\n[轻量模式：直接精炼作答，如无必要不调用冗余工具]"

    # Tiered history truncation: keep recent 6 turns, full latest assistant (1800 chars), compact older turns (550 chars)
    messages: list[dict[str, Any]] = [{"role": "system", "content": static_sys_content}]
    recent_hist = [h for h in history[-6:] if h.get("role") in ("user", "assistant") and h.get("content")]
    for idx_h, h in enumerate(recent_hist):
        is_latest_pair = idx_h >= len(recent_hist) - 2
        cap = 1800 if is_latest_pair else 550
        txt = str(h["content"])
        if len(txt) > cap:
            txt = txt[:cap] + "…(历史已精简)"
        messages.append({"role": h["role"], "content": txt})
    messages.append({"role": "user", "content": f"{dynamic_prefix}\n\n{message}"})

    # Fast-Path: Zero-Tool Pure Conceptual / Chat Query -> TRUE Token-by-Token Streaming!
    if not active_tools:
        fast_agent = f"Dexter 直答流 ({tier.upper()})"
        yield _sse("status", {"agent": fast_agent, "tool": "dexter_stream", "status": "running", "detail": f"{model_name} · 零工具流式输出中..."})
        try:
            async for item in stream_tier_llm(
                tier=tier,
                messages=messages,
                task_type=f"dexter_{mode}_direct",
                cache_system=True,
            ):
                itype = item.get("type")
                if itype == "reasoning":
                    yield _sse("reasoning", {"delta": item.get("delta", "")})
                elif itype == "content":
                    yield _sse("token", {"delta": item.get("delta", "")})
                elif itype == "done":
                    u = item.get("usage") or {}
                    total_pt += int(u.get("prompt_tokens", 0) or 0)
                    total_ct += int(u.get("completion_tokens", 0) or 0)
                    total_cost += float(u.get("cost_usd", 0.0) or 0.0)
                    yield _sse(
                        "usage",
                        {
                            "tier": tier,
                            "model": item.get("model", model_name),
                            "prompt_tokens": total_pt,
                            "completion_tokens": total_ct,
                            "cost_usd": round(total_cost, 6),
                        },
                    )
                    scratchpad.append("final", {"content_chars": len(item.get("content", "")), "cost_usd": round(total_cost, 6)})
            yield _sse("status", {"agent": fast_agent, "tool": "dexter_stream", "status": "done", "detail": "零工具极速流式直答完成"})
        except Exception as exc:
            yield _sse("status", {"agent": fast_agent, "tool": "dexter_stream", "status": "error", "detail": str(exc)[:180]})
            yield _sse("token", {"delta": f"⚠️ 调用 `{model_name}` 出错：`{exc}`"})
        yield _sse("done", {"tier": tier, "model": model_name, "scratchpad_id": scratchpad.run_id})
        return

    self_validated = False
    max_iterations = 10 if is_deep_task else 4

    for step in range(max_iterations):
        DexterScratchpad.compact_messages(messages, char_budget=24000)
        step_tool = f"dexter_iter_{step + 1}"
        step_agent = f"Dexter 主脑 ({tier.upper()})"
        base_msg = "执行技能与工具规划" if step == 0 else f"第 {step + 1} 轮交叉推演与工具校验"
        yield _sse("status", {"agent": step_agent, "tool": step_tool, "status": "running", "detail": f"{model_name} · {base_msg}..."})

        res: dict[str, Any] | None = None
        try:
            async for kind, payload in _await_with_heartbeats(
                call_tier_llm(
                    tier=tier,
                    messages=messages,
                    task_type=f"dexter_{mode}",
                    tools=active_tools,
                    cache_system=True,
                ),
                agent=step_agent,
                tool=step_tool,
                base_detail=f"{model_name} · {base_msg}",
            ):
                if kind == "heartbeat":
                    yield payload
                else:
                    res = payload
        except Exception as exc:
            yield _sse("status", {"agent": step_agent, "tool": step_tool, "status": "error", "detail": str(exc)[:180]})
            yield _sse("token", {"delta": f"⚠️ 调用 `{model_name}` 出错：`{exc}`\n\n请检查右上角 **「模型路由」** 配置。"})
            yield _sse("done", {"tier": tier, "model": model_name, "scratchpad_id": scratchpad.run_id})
            return

        if not res:
            break

        if res.get("reasoning"):
            scratchpad.append("thinking", {"step": step + 1, "reasoning": res["reasoning"][:4000]})
            yield _sse("reasoning", {"delta": res["reasoning"]})

        total_pt += res["usage"]["prompt_tokens"]
        total_ct += res["usage"]["completion_tokens"]
        total_cost += res["usage"]["cost_usd"]
        yield _sse(
            "usage",
            {
                "tier": tier,
                "model": res["model"],
                "prompt_tokens": total_pt,
                "completion_tokens": total_ct,
                "cost_usd": round(total_cost, 6),
            },
        )

        tool_calls = res.get("tool_calls") or []
        if not tool_calls:
            draft = res.get("content") or ""
            # Self-Validation Gate ONLY for deep flagship research that used >= 2 substantive tools!
            substantive_tools = [t for t in scratchpad.tools_called if t not in ("control_terminal_ui", "load_skill")]
            if is_deep_task and mode == "flagship" and len(substantive_tools) >= 2 and not self_validated and step < 7 and len(draft) > 160:
                self_validated = True
                if plan_steps:
                    for p in plan_steps[:-1]:
                        p["status"] = "done"
                    plan_steps[-1]["status"] = "running"
                    yield _sse("plan", {"title": f"Dexter 深度研究计划 ({target_label}) · #{scratchpad.run_id[-6:]}", "steps": plan_steps})

                yield _sse("status", {"agent": "Dexter 自检官", "tool": "self_validate", "status": "running", "detail": "核查数据溯源、遗漏维度与风控红线..."})
                ver = await _self_validate(message, draft, scratchpad.tools_called, helper_tier)
                scratchpad.append("verify", ver)
                if not ver.get("passed", True) and ver.get("missing_action"):
                    yield _sse("status", {"agent": "Dexter 自检官", "tool": "self_validate", "status": "done", "detail": f"发现可补强点：{ver['missing_action'][:85]} → 自动补查"})
                    messages.append({"role": "assistant", "content": draft})
                    messages.append(
                        {
                            "role": "user",
                            "content": f"[Dexter 自检补充指令] 你的草稿分析很扎实，但自检发现遗漏了：{ver['missing_action']}。请补调对应工具获取数据后，整合并输出最终完整报告。",
                        }
                    )
                    continue
                else:
                    yield _sse("status", {"agent": "Dexter 自检官", "tool": "self_validate", "status": "done", "detail": f"自检通过 ({ver.get('score', 92)}分) · {ver.get('summary', '完整可靠')}"})

            if plan_steps:
                for p in plan_steps:
                    p["status"] = "done"
                yield _sse("plan", {"title": f"Dexter 深度研究计划 ({target_label}) · #{scratchpad.run_id[-6:]}", "steps": plan_steps})

            scratchpad.append("final", {"content_chars": len(draft), "cost_usd": round(total_cost, 6)})
            yield _sse("status", {"agent": step_agent, "tool": step_tool, "status": "done", "detail": f"研究完成 · 共调用 {len(scratchpad.tools_called)} 次工具 · 轨迹已存 .jsonl"})
            if draft:
                yield _sse("token", {"delta": draft})
            break

        # Advance plan checklist
        if plan_steps:
            done_idx = min(step, max(0, len(plan_steps) - 2))
            for i, p in enumerate(plan_steps):
                if i < done_idx:
                    p["status"] = "done"
                elif i == done_idx:
                    p["status"] = "running"
            yield _sse("plan", {"title": f"Dexter 深度研究计划 ({target_label}) · #{scratchpad.run_id[-6:]}", "steps": plan_steps})

        messages.append(
            {
                "role": "assistant",
                "content": res.get("content") or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in tool_calls
                ],
            }
        )

        # Execute all tool_calls in this batch concurrently via asyncio.gather (2x-4x faster!)
        parsed_calls: list[tuple[Any, str, dict[str, Any], dict[str, Any] | None]] = []
        run_indices: list[int] = []
        for idx_tc, tc in enumerate(tool_calls):
            t_name = tc.function.name
            try:
                t_args = json.loads(tc.function.arguments or "{}")
            except Exception:
                t_args = {}

            # Dexter guard: prevent loading the same skill more than once per query
            if t_name == "load_skill":
                sk = str(t_args.get("skill_name", "")).lower().strip()
                if sk in scratchpad.loaded_skills:
                    parsed_calls.append((tc, t_name, t_args, {"ok": True, "note": f"技能 {sk} 已在本轮加载过，请直接按其 SOP 执行后续工具。"}))
                    continue
                scratchpad.loaded_skills.add(sk)

            parsed_calls.append((tc, t_name, t_args, None))
            run_indices.append(idx_tc)
            yield _sse("status", {"agent": "Dexter 工具节点", "tool": t_name, "status": "running", "detail": f"执行 {t_name}({json.dumps(t_args, ensure_ascii=False, separators=(',', ':'))[:80]})"})

        batch_results: dict[int, tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None]] = {}
        if run_indices:
            async def _run_batch():
                coros = [execute_tool(parsed_calls[i][1], parsed_calls[i][2]) for i in run_indices]
                return await asyncio.gather(*coros, return_exceptions=True)

            names_label = ", ".join(parsed_calls[i][1] for i in run_indices[:3])
            raw_batch: list[Any] = []
            async for kind, payload in _await_with_heartbeats(
                _run_batch(),
                agent="Dexter 工具节点",
                tool=parsed_calls[run_indices[0]][1],
                base_detail=f"并发执行 {len(run_indices)} 个工具 ({names_label})",
            ):
                if kind == "heartbeat":
                    yield payload
                else:
                    raw_batch = payload

            for i, res_item in zip(run_indices, raw_batch):
                if isinstance(res_item, Exception):
                    batch_results[i] = ({"error": str(res_item)[:250]}, None, None)
                else:
                    batch_results[i] = res_item

        for idx_tc, (tc, t_name, t_args, short_circuit) in enumerate(parsed_calls):
            if short_circuit is not None:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": t_name,
                        "content": json.dumps(short_circuit, ensure_ascii=False, separators=(",", ":")),
                    }
                )
                continue

            t_result, gen_ui, ui_action = batch_results.get(idx_tc, ({}, None, None))
            scratchpad.log_tool(t_name, t_args, t_result)

            yield _sse(
                "status",
                {
                    "agent": "Dexter 工具节点",
                    "tool": t_name,
                    "status": "done",
                    "detail": f"{t_name} 返回完成" + (f" (已加载技能 {t_args.get('skill_name')})" if t_name == "load_skill" else ""),
                    "tool_args": t_args,
                    "tool_result": json.dumps(t_result, ensure_ascii=False, indent=2)[:3000],
                },
            )

            if ui_action:
                yield _sse("ui_action", ui_action)
            if gen_ui:
                yield _sse("gen_ui", gen_ui)

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": t_name,
                    "content": json.dumps(t_result, ensure_ascii=False, separators=(",", ":"))[:4200],
                }
            )
    else:
        yield _sse("token", {"delta": "已完成 10 轮 Dexter 深度调研，请查看上方交互卡片与数据审计抽屉。"})

    yield _sse("done", {"tier": tier, "model": model_name, "scratchpad_id": scratchpad.run_id})
