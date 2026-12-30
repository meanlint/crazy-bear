"""Dynamic SKILL.md Registry (1:1 port of virattt/dexter src/skills/registry.ts)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ...storage import ROOT_DIR

SKILLS_DIR = ROOT_DIR / "skills"


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if not m:
        return {}, raw.strip()
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    return meta, m.group(2).strip()


def discover_skills() -> list[dict[str, Any]]:
    """Dynamically scan /skills/*/SKILL.md so users can drop custom trading playbooks at runtime."""
    if not SKILLS_DIR.exists():
        return []
    out: list[dict[str, Any]] = []
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        try:
            raw = path.read_text(encoding="utf-8")
            meta, body = _parse_frontmatter(raw)
            name = meta.get("name") or path.parent.name
            out.append(
                {
                    "name": name,
                    "description": meta.get("description") or f"Custom trading skill: {name}",
                    "horizon": meta.get("horizon") or "auto",
                    "path": str(path),
                    "instructions": body,
                }
            )
        except Exception:
            continue
    return out


def get_skills_catalog_prompt() -> str:
    skills = discover_skills()
    if not skills:
        return ""
    lines = ["### 可动态加载的专业投研技能库 (`load_skill`)"]
    lines.append("当用户需求匹配以下专业方法论时，优先调用 `load_skill(skill_name=...)` 加载完整机构级 SOP 并严格执行：")
    for s in skills:
        lines.append(f"- `{s['name']}` ({s['horizon']}): {s['description']}")
    return "\n".join(lines)


def load_skill_by_name(skill_name: str) -> dict[str, Any]:
    target = skill_name.strip().lower()
    for s in discover_skills():
        if s["name"].lower() == target:
            return {
                "ok": True,
                "name": s["name"],
                "horizon": s["horizon"],
                "description": s["description"],
                "instructions": s["instructions"],
            }
    avail = [s["name"] for s in discover_skills()]
    return {"ok": False, "error": f"未找到技能 '{skill_name}'，可用技能：{avail}"}
