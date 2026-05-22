from __future__ import annotations

from datetime import datetime, timezone

from .activity import calc_score, load_activity, score_bar


def analyze_usage_patterns(
    items: dict,
    recent_days: int = 7,
) -> dict[str, dict]:
    """Build domain-centric usage analysis.

    Returns dict keyed by domain, each with 'active_tools' and 'unused_tools' lists.
    Only includes domains that have at least one active AND one unused tool.
    """
    if not items:
        return {}

    now = datetime.now(timezone.utc)
    domains: dict[str, dict] = {}

    for name, item in items.items():
        domain = item.get("domain", "")
        if not domain:
            domain = "Other"

        # Normalize domain for grouping (strip emoji prefix)
        from .overlap import _strip_non_ascii
        norm_domain = _strip_non_ascii(domain) if domain != "Other" else "Other"

        if norm_domain not in domains:
            domains[norm_domain] = {"active_tools": [], "unused_tools": [], "_raw_domain": domain}

        score = calc_score(item)

        if score >= 4:
            last_used = item.get("last_used_at")
            in_window = True
            if last_used and recent_days > 0:
                try:
                    last_dt = datetime.fromisoformat(last_used)
                    if (now - last_dt).days > recent_days:
                        in_window = False
                except (ValueError, TypeError):
                    in_window = False
            if in_window:
                domains[norm_domain]["active_tools"].append({
                    "name": name,
                    "score": score,
                    "score_bar": score_bar(score),
                    "times_used": item.get("times_used", 0),
                    "description": _fmt_desc(item.get("description", "")),
                })
        elif score <= 1:
            domains[norm_domain]["unused_tools"].append({
                "name": name,
                "description": _fmt_desc(item.get("description", "")),
                "installed_at": (item.get("installed_at", "") or "")[:10],
                "type": item.get("type", "skill"),
                "domain": item.get("domain", ""),
            })

    # Filter to only domains with both active and unused tools
    result = {}
    for domain, data in domains.items():
        if data["active_tools"] and data["unused_tools"]:
            data["active_tools"].sort(key=lambda x: x["times_used"], reverse=True)
            result[domain] = data

    # Sort domains by number of active tools (descending)
    return dict(sorted(result.items(), key=lambda kv: len(kv[1]["active_tools"]), reverse=True))


def _fmt_desc(desc: str) -> str:
    if not desc:
        return "无描述"
    return desc if len(desc) <= 80 else desc[:77] + "..."


def run_recommend(recent_days: int = 7, domain_filter: str | None = None) -> str:
    """Smart recommendation based on usage patterns.

    Cross-references activity.json usage data with catalog to surface
    unused tools in domains the user actively works in.
    """
    data = load_activity()
    items = data.get("items", {})
    if not items:
        return "还没有安装任何工具。先装一些，用起来之后才能有推荐。"

    patterns = analyze_usage_patterns(items, recent_days=recent_days)

    if domain_filter:
        from .overlap import _strip_non_ascii
        norm_filter = _strip_non_ascii(domain_filter)
        patterns = {k: v for k, v in patterns.items() if k == norm_filter}

    if not patterns:
        days_label = f"{recent_days} 天" if recent_days > 0 else "有记录以来"
        return f"最近 {days_label} 内没有发现可推荐的。你的高频域里的工具都已经用起来了。"

    lines = [
        f"发现 {len(patterns)} 个高频域有未使用的工具：",
        "",
    ]

    for domain, data in patterns.items():
        raw_domain = data.get("_raw_domain", domain)
        top_active = data["active_tools"][0]
        lines.append(f"### {raw_domain}")
        lines.append(
            f"你最近用了 **{top_active['name']}** {top_active['score_bar']}"
            f"（{top_active['times_used']} 次）"
        )
        lines.append("")
        lines.append("同一域还有以下从未使用的工具：")
        lines.append("")

        for tool in data["unused_tools"]:
            lines.append(
                f"- **{tool['name']}** — {tool['description']} "
                f"（{tool['type']} · 安装于 {tool['installed_at']}）"
            )
        lines.append("")

    lines.append("*试试这些工具，它们跟你已经在用的东西在同一个领域。*")
    return "\n".join(lines)
