"""3-Tier Dynamic LLM Model Router powered by LiteLLM (Flagship / Balanced / Sentinel) with full streaming support."""
from __future__ import annotations

import os
from typing import Any, AsyncGenerator

import litellm

from ..storage import DEFAULT_MODEL_ROUTER, get_setting, log_usage

litellm.drop_params = True
litellm.suppress_debug_info = True


def get_router_config() -> dict[str, Any]:
    cfg = get_setting("model_router", DEFAULT_MODEL_ROUTER) or DEFAULT_MODEL_ROUTER
    return cfg


def get_tier_config(tier: str) -> dict[str, Any]:
    cfg = get_router_config()
    tiers = cfg.get("tiers", {})
    t = tiers.get(tier) or tiers.get("balanced") or DEFAULT_MODEL_ROUTER["tiers"]["balanced"]
    return t


def is_tier_configured(tier: str) -> bool:
    t = get_tier_config(tier)
    provider = str(t.get("provider", "")).lower()
    if provider == "ollama":
        return bool(t.get("model"))
    if t.get("api_key", "").strip():
        return True
    env_map = {
        "gemini": "GEMINI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
        "deepseek": "DEEPSEEK_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
    }
    env_name = env_map.get(provider)
    return bool(env_name and os.getenv(env_name))


def resolve_litellm_params(tier_cfg: dict[str, Any]) -> dict[str, Any]:
    provider = str(tier_cfg.get("provider", "openai")).lower().strip()
    model = str(tier_cfg.get("model", "")).strip()
    api_key = str(tier_cfg.get("api_key", "")).strip() or None
    base_url = str(tier_cfg.get("base_url", "")).strip() or None

    if model and "/" not in model:
        prefix_map = {
            "gemini": "gemini",
            "anthropic": "anthropic",
            "openai": "openai",
            "deepseek": "deepseek",
            "openrouter": "openrouter",
            "custom": "openai",
            "ollama": "ollama",
        }
        prefix = prefix_map.get(provider, "openai")
        model = f"{prefix}/{model}"
    elif provider == "custom" and not model.startswith("openai/"):
        model = f"openai/{model}"

    params: dict[str, Any] = {
        "model": model,
        "temperature": float(tier_cfg.get("temperature", 0.25)),
        "max_tokens": int(tier_cfg.get("max_tokens", 4096)),
        "timeout": 300,
    }
    if api_key:
        params["api_key"] = api_key
    if base_url:
        params["api_base"] = base_url
    elif provider == "ollama":
        params["api_base"] = "http://127.0.0.1:11434"
    return params


def estimate_cost(
    tier_cfg: dict[str, Any],
    prompt_tokens: int,
    completion_tokens: int,
    cached_tokens: int = 0,
) -> float:
    in_p = float(tier_cfg.get("input_price_per_m", 0.5))
    out_p = float(tier_cfg.get("output_price_per_m", 1.5))
    cached = min(max(cached_tokens, 0), max(prompt_tokens, 0))
    uncached = max(prompt_tokens - cached, 0)
    # Cached prompt tokens typically enjoy ~75%–90% discount across Anthropic/OpenAI/Gemini/DeepSeek
    return (uncached / 1_000_000.0) * in_p + (cached / 1_000_000.0) * (in_p * 0.25) + (completion_tokens / 1_000_000.0) * out_p


def _extract_cached_tokens(usage: Any) -> int:
    if usage is None:
        return 0
    direct = getattr(usage, "cache_read_input_tokens", None)
    if direct:
        return int(direct)
    details = getattr(usage, "prompt_tokens_details", None)
    if details is not None:
        ct = getattr(details, "cached_tokens", None)
        if ct is None and isinstance(details, dict):
            ct = details.get("cached_tokens")
        if ct:
            return int(ct)
    return 0


def _apply_prompt_caching(
    tier_cfg: dict[str, Any],
    model: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]] | None]:
    """Attach Anthropic ephemeral cache_control markers on static system + tool blocks when applicable."""
    provider = str(tier_cfg.get("provider", "")).lower()
    is_claude = provider == "anthropic" or "claude" in model.lower()
    if not is_claude:
        return messages, tools

    out_msgs: list[dict[str, Any]] = []
    for i, m in enumerate(messages):
        if i == 0 and m.get("role") == "system" and isinstance(m.get("content"), str) and len(m["content"]) > 400:
            out_msgs.append(
                {
                    "role": "system",
                    "content": [
                        {
                            "type": "text",
                            "text": m["content"],
                            "cache_control": {"type": "ephemeral"},
                        }
                    ],
                }
            )
        else:
            out_msgs.append(m)

    out_tools = tools
    if tools and len(tools) > 0:
        out_tools = [dict(t) for t in tools]
        out_tools[-1] = {**out_tools[-1], "cache_control": {"type": "ephemeral"}}
    return out_msgs, out_tools


async def call_tier_llm(
    tier: str,
    messages: list[dict[str, Any]],
    task_type: str = "chat",
    tools: list[dict[str, Any]] | None = None,
    response_format: dict[str, Any] | None = None,
    max_tokens: int | None = None,
    cache_system: bool = False,
) -> dict[str, Any]:
    """Call configured LLM for the specified tier via LiteLLM and log token usage/cost."""
    tier_cfg = get_tier_config(tier)
    params = resolve_litellm_params(tier_cfg)
    if max_tokens is not None and max_tokens > 0:
        params["max_tokens"] = min(int(max_tokens), int(params["max_tokens"]))

    send_msgs, send_tools = (
        _apply_prompt_caching(tier_cfg, params["model"], messages, tools)
        if cache_system
        else (messages, tools)
    )
    params["messages"] = send_msgs
    if send_tools:
        params["tools"] = send_tools
        params["tool_choice"] = "auto"
    if response_format:
        params["response_format"] = response_format

    resp = await litellm.acompletion(**params)
    usage = getattr(resp, "usage", None)
    pt = int(getattr(usage, "prompt_tokens", 0) or 0)
    ct = int(getattr(usage, "completion_tokens", 0) or 0)
    cached_pt = _extract_cached_tokens(usage)

    choice = resp.choices[0]
    msg = choice.message
    tool_calls = getattr(msg, "tool_calls", None) or []
    content = getattr(msg, "content", None) or ""
    reasoning = getattr(msg, "reasoning_content", None) or ""

    if pt == 0 and ct == 0:
        pt = sum(len(str(m.get("content", ""))) for m in messages) // 3
        ct = (len(content) + len(reasoning)) // 3

    cost = estimate_cost(tier_cfg, pt, ct, cached_tokens=cached_pt)
    log_usage(tier, params["model"], task_type, pt, ct, cost)

    return {
        "tier": tier,
        "model": params["model"],
        "content": content,
        "reasoning": reasoning,
        "tool_calls": tool_calls,
        "usage": {
            "prompt_tokens": pt,
            "completion_tokens": ct,
            "cached_tokens": cached_pt,
            "cost_usd": round(cost, 6),
        },
    }


async def stream_tier_llm(
    tier: str,
    messages: list[dict[str, Any]],
    task_type: str = "chat",
    max_tokens: int | None = None,
    cache_system: bool = False,
) -> AsyncGenerator[dict[str, Any], None]:
    """True token-by-token streaming LLM call supporting reasoning_content + content + usage logging."""
    tier_cfg = get_tier_config(tier)
    params = resolve_litellm_params(tier_cfg)
    if max_tokens is not None and max_tokens > 0:
        params["max_tokens"] = min(int(max_tokens), int(params["max_tokens"]))
    send_msgs, _ = (
        _apply_prompt_caching(tier_cfg, params["model"], messages, None)
        if cache_system
        else (messages, None)
    )
    params["messages"] = send_msgs
    params["stream"] = True

    try:
        stream = await litellm.acompletion(**params, stream_options={"include_usage": True})
    except Exception:
        # Some OpenAI-compatible proxies reject stream_options
        stream = await litellm.acompletion(**params)

    full_content = ""
    full_reasoning = ""
    pt = 0
    ct = 0
    cached_pt = 0

    async for chunk in stream:
        usage = getattr(chunk, "usage", None)
        if usage:
            pt = int(getattr(usage, "prompt_tokens", 0) or pt)
            ct = int(getattr(usage, "completion_tokens", 0) or ct)
            cached_pt = _extract_cached_tokens(usage) or cached_pt

        choices = getattr(chunk, "choices", None) or []
        if not choices:
            continue
        delta = getattr(choices[0], "delta", None)
        if delta is None:
            continue

        r_delta = getattr(delta, "reasoning_content", None) or getattr(delta, "reasoning", None) or ""
        c_delta = getattr(delta, "content", None) or ""

        if r_delta:
            full_reasoning += r_delta
            yield {"type": "reasoning", "delta": r_delta}
        if c_delta:
            full_content += c_delta
            yield {"type": "content", "delta": c_delta}

    if pt == 0:
        pt = sum(len(str(m.get("content", ""))) for m in messages) // 3
    if ct == 0:
        ct = (len(full_content) + len(full_reasoning)) // 3

    cost = estimate_cost(tier_cfg, pt, ct, cached_tokens=cached_pt)
    log_usage(tier, params["model"], task_type, pt, ct, cost)

    yield {
        "type": "done",
        "tier": tier,
        "model": params["model"],
        "content": full_content,
        "reasoning": full_reasoning,
        "usage": {
            "prompt_tokens": pt,
            "completion_tokens": ct,
            "cached_tokens": cached_pt,
            "cost_usd": round(cost, 6),
        },
    }


async def test_tier_connection(tier_cfg: dict[str, Any]) -> dict[str, Any]:
    """Quick connectivity test for user-provided API key + model + optional base_url."""
    params = resolve_litellm_params(tier_cfg)
    params["max_tokens"] = 32
    params["timeout"] = 45
    params["messages"] = [{"role": "user", "content": "Reply with strictly: OK"}]
    try:
        resp = await litellm.acompletion(**params)
        text = (resp.choices[0].message.content or "").strip()
        return {"ok": True, "model": params["model"], "reply": text[:80]}
    except Exception as exc:
        return {"ok": False, "model": params["model"], "error": str(exc)[:300]}


def mask_router_for_ui(cfg: dict[str, Any]) -> dict[str, Any]:
    """Return config with status indicators; keeps api_key masked for safe display unless edited."""
    out = {
        "auto_escalate": cfg.get("auto_escalate", True),
        "escalation_score_threshold": cfg.get("escalation_score_threshold", 75),
        "tiers": {},
    }
    for k, v in (cfg.get("tiers") or {}).items():
        raw_key = str(v.get("api_key") or "")
        masked = f"{raw_key[:4]}••••{raw_key[-4:]}" if len(raw_key) > 10 else ("••••" if raw_key else "")
        out["tiers"][k] = {
            **v,
            "api_key": "",
            "api_key_masked": masked,
            "has_key": is_tier_configured(k),
        }
    return out
