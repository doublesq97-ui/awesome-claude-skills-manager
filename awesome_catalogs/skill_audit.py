from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .activity import calc_score, load_activity, score_bar
from .index import detect_output_formats, extract_keywords
from .overlap import compute_overlap, overlap_level


HOME = Path.home()

SKILL_ROOTS = {
    "codex": HOME / ".codex" / "skills",
    "claude": HOME / ".claude" / "skills",
    "hermes": HOME / ".hermes" / "skills",
    "workbuddy": HOME / ".workbuddy" / "skills",
    "marvis": HOME / "Library" / "Application Support" / "com.tencent.mac.marvis",
}

MARVIS_ROOT = HOME / "Library" / "Application Support" / "com.tencent.mac.marvis"
REPORT_PATH = HOME / ".claude" / "awesome-catalogs" / "SKILL_AUDIT.md"
ZH_REPORT_PATH = HOME / ".claude" / "awesome-catalogs" / "SKILL_AUDIT_ZH.md"
JSON_PATH = HOME / ".claude" / "awesome-catalogs" / "skill_audit.json"


DOMAIN_KEYWORDS = [
    ("Dev Tools", ["github", "code", "debug", "test", "tdd", "codex", "claude-code", "opencode", "repo", "mcp", "n8n"]),
    ("Content", ["content", "copy", "blog", "wechat", "xiaohongshu", "redbook", "instagram", "twitter", "x-content", "caption"]),
    ("Design", ["design", "ui", "ux", "banner", "brand", "slides", "ppt", "presentation", "logo", "infographic"]),
    ("Video/Image", ["video", "image", "subtitle", "caption", "ffmpeg", "comfyui", "gif", "pixel", "ascii"]),
    ("Knowledge Mgmt", ["obsidian", "note", "notion", "knowledge", "memo", "canvas"]),
    ("Research", ["research", "paper", "arxiv", "polymarket", "blogwatcher", "llm-wiki"]),
    ("Productivity", ["airtable", "google", "workspace", "pdf", "ocr", "reminders", "calendar", "meeting", "email", "powerpoint"]),
    ("Finance", ["finance", "a-share", "trading", "stock"]),
    ("ML/MLOps", ["mlops", "huggingface", "vllm", "llama", "dspy", "wandb", "evaluation", "model"]),
    ("Mac/Local Apps", ["apple", "macos", "imessage", "findmy", "home", "spotify", "openhue"]),
]

KEEP_NAME_SIGNALS = {
    "awesome-catalogs",
    "content-creation",
    "content-matrix-board",
    "wechat-to-xiaohongshu",
    "obsidian",
    "n8n-workflow-patterns",
    "n8n-mcp-tools-expert",
    "n8n-expression-syntax",
    "github-pr-workflow",
    "github-code-review",
    "codebase-inspection",
    "a-share-technical-analysis",
    "trading-discipline-review",
    "daily-closeout-workflow-v2",
}

ARCHIVE_NAME_SIGNALS = {
    "godmode",
    "pokemon-player",
    "minecraft-modpack-server",
    "openhue",
    "spotify",
    "findmy",
}


@dataclass(frozen=True)
class SkillItem:
    agent: str
    name: str
    path: Path
    description: str
    domain: str
    keywords: list[str]
    output_formats: list[str]
    portability: str
    recommendation: str
    reason: str
    times_used: int | None = None
    last_used_at: str | None = None
    score: int | None = None


def run_skill_audit(write: bool = True) -> str:
    items = scan_all_skills()
    pairs = find_skill_overlaps(items, min_score=0.55)
    marvis = inspect_marvis()
    report = render_report(items, pairs, marvis)
    zh_report = render_zh_report(items, pairs, marvis)
    if write:
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(report, encoding="utf-8")
        ZH_REPORT_PATH.write_text(zh_report, encoding="utf-8")
        JSON_PATH.write_text(
            json.dumps(
                {
                    "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
                    "items": [serialize_item(item) for item in items],
                    "overlaps": pairs,
                    "marvis": marvis,
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
    return f"Audited {len(items)} skills. Report: {REPORT_PATH}\nChinese report: {ZH_REPORT_PATH}\nData: {JSON_PATH}"


def scan_all_skills() -> list[SkillItem]:
    activity = load_activity().get("items", {})
    items: list[SkillItem] = []
    for agent, root in SKILL_ROOTS.items():
        if not root.exists():
            continue
        for skill_path in sorted(root.glob("**/SKILL.md")):
            rel_parts = skill_path.relative_to(root).parts
            if ".git" in rel_parts:
                continue
            if agent == "marvis" and "_internal" in rel_parts:
                continue
            text = safe_read_skill(skill_path)
            if not is_readable_skill(text):
                continue
            name = extract_frontmatter_value(text, "name") or fallback_name(root, skill_path)
            description = extract_frontmatter_value(text, "description") or first_meaningful_line(text)
            domain = infer_domain(name, description, skill_path.relative_to(root))
            keywords = extract_keywords(f"{name}\n{description}\n{text}", max_count=12)
            output_formats = detect_output_formats(text)
            usage = activity.get(name, {})
            score = calc_score(usage) if usage else None
            portability = assess_portability(agent, text, output_formats)
            recommendation, reason = recommend_skill(agent, name, description, portability, score)
            items.append(
                SkillItem(
                    agent=agent,
                    name=name,
                    path=skill_path,
                    description=description,
                    domain=domain,
                    keywords=keywords,
                    output_formats=output_formats,
                    portability=portability,
                    recommendation=recommendation,
                    reason=reason,
                    times_used=usage.get("times_used") if usage else None,
                    last_used_at=usage.get("last_used_at") if usage else None,
                    score=score,
                )
            )
    return items


def inspect_marvis() -> dict:
    if not MARVIS_ROOT.exists():
        return {"status": "missing", "root": str(MARVIS_ROOT), "skill_files": 0, "notes": "Marvis app data was not found."}

    skill_files = list(MARVIS_ROOT.glob("**/SKILL.md"))
    readable = []
    encrypted_or_wrapped = []
    internal = []
    for path in skill_files:
        rel_parts = path.relative_to(MARVIS_ROOT).parts
        text = safe_read_skill(path)
        if "_internal" in rel_parts:
            internal.append(path)
        elif is_readable_skill(text):
            readable.append(path)
        else:
            encrypted_or_wrapped.append(path)
    manifest_files = list(MARVIS_ROOT.glob("**/manifest.json"))
    json_files = list(MARVIS_ROOT.glob("**/*.json"))
    yaml_files = list(MARVIS_ROOT.glob("**/*.yaml")) + list(MARVIS_ROOT.glob("**/*.yml"))
    components = sorted(p.name for p in (MARVIS_ROOT / "components").glob("*")) if (MARVIS_ROOT / "components").exists() else []
    return {
        "status": "app-data-only" if not skill_files else "has-skill-files",
        "root": str(MARVIS_ROOT),
        "skill_files": len(skill_files),
        "readable_skill_files": len(readable),
        "encrypted_or_wrapped_skill_files": len(encrypted_or_wrapped),
        "internal_skill_files": len(internal),
        "readable_skill_names": [fallback_name(MARVIS_ROOT, p) for p in readable],
        "manifest_files": len(manifest_files),
        "json_files": len(json_files),
        "yaml_files": len(yaml_files),
        "components": components,
        "notes": "No open SKILL.md-style Marvis skill library was found." if not readable else "Marvis has readable user/market SKILL.md files plus encrypted or bundled internal skills.",
    }


def find_skill_overlaps(items: list[SkillItem], min_score: float = 0.55) -> list[dict]:
    pairs: list[dict] = []
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            if a.path == b.path:
                continue
            result = compute_overlap(
                keywords_a=a.keywords,
                keywords_b=b.keywords,
                domain_a=a.domain,
                domain_b=b.domain,
                formats_a=a.output_formats,
                formats_b=b.output_formats,
                desc_a=a.description,
                desc_b=b.description,
            )
            exact_name_bonus = 0.15 if normalize_name(a.name) == normalize_name(b.name) else 0
            total = min(1.0, round(result["total"] + exact_name_bonus, 3))
            if total >= min_score:
                pairs.append(
                    {
                        "score": total,
                        "level": overlap_level(total),
                        "a": f"{a.agent}:{a.name}",
                        "b": f"{b.agent}:{b.name}",
                        "domain": a.domain if a.domain == b.domain else f"{a.domain} / {b.domain}",
                        "suggestion": merge_suggestion(a, b),
                    }
                )
    pairs.sort(key=lambda p: p["score"], reverse=True)
    return pairs


def render_report(items: list[SkillItem], pairs: list[dict], marvis: dict) -> str:
    now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    by_agent = count_by(items, "agent")
    by_rec = count_by(items, "recommendation")
    by_domain = count_by(items, "domain")

    lines = [
        "# Local Skill Audit",
        "",
        f"> Generated: {now}",
        "",
        "## Summary",
        "",
        f"- Total open skill files: {len(items)}",
        f"- By agent: {format_counts(by_agent)}",
        f"- By recommendation: {format_counts(by_rec)}",
        f"- Marvis: {marvis['status']} at `{marvis['root']}`; SKILL.md files: {marvis['skill_files']}; readable: {marvis.get('readable_skill_files', 0)}",
        "",
        "## Recommended Keep / Port",
        "",
        "| Agent | Name | Domain | Action | Why |",
        "|---|---|---|---|---|",
    ]
    for item in sorted(items, key=lambda x: (rank_recommendation(x.recommendation), x.agent, x.domain, x.name)):
        if item.recommendation not in {"keep", "port-to-codex"}:
            continue
        lines.append(f"| {item.agent} | {escape_md(item.name)} | {escape_md(item.domain)} | {item.recommendation} | {escape_md(item.reason)} |")

    lines.extend([
        "",
        "## Merge Candidates",
        "",
        "| Score | Level | A | B | Domain | Suggestion |",
        "|---:|---|---|---|---|---|",
    ])
    for pair in pairs[:80]:
        lines.append(
            f"| {pair['score']:.2f} | {pair['level']} | {escape_md(pair['a'])} | {escape_md(pair['b'])} | "
            f"{escape_md(pair['domain'])} | {escape_md(pair['suggestion'])} |"
        )

    lines.extend([
        "",
        "## Archive Candidates",
        "",
        "| Agent | Name | Domain | Portability | Why |",
        "|---|---|---|---|---|",
    ])
    for item in sorted(items, key=lambda x: (x.agent, x.domain, x.name)):
        if item.recommendation == "archive":
            lines.append(
                f"| {item.agent} | {escape_md(item.name)} | {escape_md(item.domain)} | {item.portability} | {escape_md(item.reason)} |"
            )

    lines.extend([
        "",
        "## Usage From Existing awesome-catalogs Activity",
        "",
        "| Name | Agent | Uses | Score | Last Used |",
        "|---|---|---:|---|---|",
    ])
    for item in sorted([x for x in items if x.times_used is not None], key=lambda x: (-(x.times_used or 0), x.name)):
        score = score_bar(item.score or 0)
        lines.append(
            f"| {escape_md(item.name)} | {item.agent} | {item.times_used or 0} | {score} | {item.last_used_at or 'never'} |"
        )

    lines.extend([
        "",
        "## Domain Inventory",
        "",
        "| Domain | Count |",
        "|---|---:|",
    ])
    for domain, count in sorted(by_domain.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {escape_md(domain)} | {count} |")

    lines.extend([
        "",
        "## Marvis Finding",
        "",
        f"- Root: `{marvis['root']}`",
        f"- Status: `{marvis['status']}`",
        f"- Components: {', '.join(marvis.get('components', [])) or 'none found'}",
        f"- Readable skills: {', '.join(marvis.get('readable_skill_names', [])) or 'none found'}",
        f"- Encrypted/wrapped skill files: {marvis.get('encrypted_or_wrapped_skill_files', 0)}; internal bundled skill files: {marvis.get('internal_skill_files', 0)}",
        f"- JSON files: {marvis.get('json_files', 0)}; YAML files: {marvis.get('yaml_files', 0)}; manifest files: {marvis.get('manifest_files', 0)}",
        f"- Note: {marvis['notes']}",
        "",
        "## All Skills",
        "",
        "| Agent | Name | Domain | Action | Portability | Description | Path |",
        "|---|---|---|---|---|---|---|",
    ])
    for item in sorted(items, key=lambda x: (x.agent, x.domain, x.name)):
        lines.append(
            f"| {item.agent} | {escape_md(item.name)} | {escape_md(item.domain)} | {item.recommendation} | "
            f"{item.portability} | {escape_md(truncate(item.description, 110))} | `{item.path}` |"
        )
    return "\n".join(lines) + "\n"


def render_zh_report(items: list[SkillItem], pairs: list[dict], marvis: dict) -> str:
    now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    by_agent = count_by(items, "agent")
    by_rec = count_by(items, "recommendation")
    by_domain = count_by(items, "domain")

    lines = [
        "# 本机技能审计报告",
        "",
        f"> 生成时间：{now}",
        "",
        "## 总览",
        "",
        f"- 开放技能文件总数：{len(items)}",
        f"- 按来源统计：{format_counts(by_agent)}",
        f"- 按处理建议统计：{format_zh_recommendation_counts(by_rec)}",
        f"- Marvis：位于 `{marvis['root']}`；发现 SKILL.md 文件 {marvis['skill_files']} 个，其中可读 {marvis.get('readable_skill_files', 0)} 个",
        "",
        "## 建议保留 / 迁移到 Codex",
        "",
        "| 来源 | 技能名 | 领域 | 建议 | 原因 |",
        "|---|---|---|---|---|",
    ]
    for item in sorted(items, key=lambda x: (rank_recommendation(x.recommendation), x.agent, x.domain, x.name)):
        if item.recommendation not in {"keep", "port-to-codex"}:
            continue
        lines.append(
            f"| {item.agent} | {escape_md(item.name)} | {translate_domain(item.domain)} | "
            f"{translate_recommendation(item.recommendation)} | {escape_md(translate_reason(item.reason))} |"
        )

    lines.extend([
        "",
        "## 合并候选",
        "",
        "| 分数 | 重叠程度 | 技能 A | 技能 B | 领域 | 建议 |",
        "|---:|---|---|---|---|---|",
    ])
    for pair in pairs[:80]:
        lines.append(
            f"| {pair['score']:.2f} | {translate_overlap_level(pair['level'])} | {escape_md(pair['a'])} | "
            f"{escape_md(pair['b'])} | {escape_md(translate_pair_domain(pair['domain']))} | "
            f"{escape_md(translate_merge_suggestion(pair['suggestion']))} |"
        )

    lines.extend([
        "",
        "## 归档候选",
        "",
        "| 来源 | 技能名 | 领域 | 可迁移性 | 原因 |",
        "|---|---|---|---|---|",
    ])
    for item in sorted(items, key=lambda x: (x.agent, x.domain, x.name)):
        if item.recommendation == "archive":
            lines.append(
                f"| {item.agent} | {escape_md(item.name)} | {translate_domain(item.domain)} | "
                f"{translate_portability(item.portability)} | {escape_md(translate_reason(item.reason))} |"
            )

    lines.extend([
        "",
        "## awesome-catalogs 已记录的使用情况",
        "",
        "| 技能名 | 来源 | 使用次数 | 评分 | 最近使用 |",
        "|---|---|---:|---|---|",
    ])
    for item in sorted([x for x in items if x.times_used is not None], key=lambda x: (-(x.times_used or 0), x.name)):
        score = score_bar(item.score or 0)
        lines.append(f"| {escape_md(item.name)} | {item.agent} | {item.times_used or 0} | {score} | {item.last_used_at or '从未使用'} |")

    lines.extend([
        "",
        "## 领域分布",
        "",
        "| 领域 | 数量 |",
        "|---|---:|",
    ])
    for domain, count in sorted(by_domain.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {translate_domain(domain)} | {count} |")

    lines.extend([
        "",
        "## Marvis 发现",
        "",
        f"- 根目录：`{marvis['root']}`",
        f"- 状态：`{translate_marvis_status(marvis['status'])}`",
        f"- 组件：{', '.join(marvis.get('components', [])) or '未发现'}",
        f"- 可读技能：{', '.join(marvis.get('readable_skill_names', [])) or '未发现'}",
        f"- 加密/封装技能文件：{marvis.get('encrypted_or_wrapped_skill_files', 0)} 个；内置捆绑技能文件：{marvis.get('internal_skill_files', 0)} 个",
        f"- JSON 文件：{marvis.get('json_files', 0)} 个；YAML 文件：{marvis.get('yaml_files', 0)} 个；manifest 文件：{marvis.get('manifest_files', 0)} 个",
        f"- 说明：{translate_marvis_note(marvis['notes'])}",
        "",
        "## 全部技能清单",
        "",
        "| 来源 | 技能名 | 领域 | 建议 | 可迁移性 | 简介 | 路径 |",
        "|---|---|---|---|---|---|---|",
    ])
    for item in sorted(items, key=lambda x: (x.agent, x.domain, x.name)):
        lines.append(
            f"| {item.agent} | {escape_md(item.name)} | {translate_domain(item.domain)} | "
            f"{translate_recommendation(item.recommendation)} | {translate_portability(item.portability)} | "
            f"{escape_md(truncate(item.description, 110))} | `{item.path}` |"
        )
    return "\n".join(lines) + "\n"


def extract_frontmatter_value(text: str, key: str) -> str:
    if not text.startswith("---"):
        return ""
    match = re.search(rf"^{re.escape(key)}:\s*(.+)$", text.split("---", 2)[1], re.MULTILINE)
    if not match:
        return ""
    value = match.group(1).strip()
    if value in {"|-", "|", ">"}:
        return ""
    return value.strip("\"'")


def fallback_name(root: Path, skill_path: Path) -> str:
    rel = skill_path.relative_to(root)
    if rel.parent.name and rel.parent.name != ".":
        return rel.parent.name
    return skill_path.parent.name


def first_meaningful_line(text: str) -> str:
    body = text.split("---", 2)[2] if text.startswith("---") and len(text.split("---", 2)) == 3 else text
    for line in body.splitlines():
        line = line.strip().strip("#").strip()
        if line and not line.startswith("```") and len(line) > 8:
            return line[:180]
    return ""


def infer_domain(name: str, description: str, rel_path: Path) -> str:
    haystack = f"{name} {description} {' '.join(rel_path.parts)}".lower()
    name_path = f"{name} {' '.join(rel_path.parts)}".lower()
    if any(signal in name_path for signal in ["design", "ui-ux", "frontend", "banner", "brand", "slides", "ppt"]):
        return "Design"
    if any(signal in name_path for signal in ["ths", "stock", "trading", "finance", "a-share"]):
        return "Finance"
    if any(signal in name_path for signal in ["possession", "columbina", "furina", "qimen", "huaxia"]):
        return "Other"
    for domain, signals in DOMAIN_KEYWORDS:
        if any(has_signal(haystack, signal) for signal in signals):
            return domain
    return "Other"


def has_signal(haystack: str, signal: str) -> bool:
    if len(signal) <= 3 and signal.isascii() and signal.replace("-", "").isalnum():
        return re.search(rf"(?<![a-z0-9]){re.escape(signal)}(?![a-z0-9])", haystack) is not None
    return signal in haystack


def safe_read_skill(path: Path, max_chars: int = 80000) -> str:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            return f.read(max_chars)
    except OSError:
        return ""


def is_readable_skill(text: str) -> bool:
    stripped = text.lstrip()
    if not stripped:
        return False
    if stripped.startswith("gAAAA"):
        return False
    return stripped.startswith("---") or "description:" in stripped[:2000] or "# " in stripped[:2000]


def assess_portability(agent: str, text: str, output_formats: list[str]) -> str:
    lower = text.lower()
    if agent == "codex":
        return "native"
    if "delegate_task" in lower or "hermes" in lower and "codex" not in lower:
        return "needs-adapter"
    if "allowed-tools" in lower or "bash" in lower or "read,write" in lower:
        return "portable"
    if output_formats or "skill.md" in lower:
        return "portable"
    return "manual-review"


def recommend_skill(agent: str, name: str, description: str, portability: str, score: int | None) -> tuple[str, str]:
    normalized = normalize_name(name)
    desc = description.lower()
    if agent == "codex":
        return "keep", "Already installed as a Codex skill."
    if normalized in KEEP_NAME_SIGNALS:
        action = "port-to-codex" if agent != "codex" else "keep"
        return action, "Matches a high-frequency personal workflow or Codex engineering workflow."
    if normalized in ARCHIVE_NAME_SIGNALS:
        return "archive", "Low expected fit for current Codex workflows."
    if score is not None and score == 0:
        return "archive", "Tracked by existing activity.json but never used."
    if any(signal in desc for signal in ["芋泥", "小红书", "公众号", "n8n", "obsidian", "github", "code review", "debug"]):
        return "port-to-codex", "Likely relevant to recurring local workflows."
    if portability == "needs-adapter":
        return "merge", "Useful only after adapter work or merging into an existing Codex/plugin workflow."
    return "review", "Keep in source library for now; migrate only when a real task needs it."


def merge_suggestion(a: SkillItem, b: SkillItem) -> str:
    if a.agent == "codex" and b.agent != "codex":
        return f"Keep Codex `{a.name}`; fold useful notes from `{b.agent}:{b.name}` only if needed."
    if b.agent == "codex" and a.agent != "codex":
        return f"Keep Codex `{b.name}`; fold useful notes from `{a.agent}:{a.name}` only if needed."
    if normalize_name(a.name) == normalize_name(b.name):
        return "Same skill name across agents; keep one source of truth and archive duplicates."
    if a.domain == "Design" and b.domain == "Design":
        return "Design stack overlap; keep one general design skill plus one specialized asset skill at most."
    if a.domain == b.domain:
        return "Same domain and high fingerprint overlap; merge trigger rules and references."
    return "Review manually before merging; overlap may be shared vocabulary."


def count_by(items: list[SkillItem], attr: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        key = getattr(item, attr)
        counts[key] = counts.get(key, 0) + 1
    return counts


def rank_recommendation(value: str) -> int:
    return {"keep": 0, "port-to-codex": 1, "merge": 2, "review": 3, "archive": 4}.get(value, 9)


def format_counts(counts: dict[str, int]) -> str:
    return ", ".join(f"{key}={value}" for key, value in sorted(counts.items()))


def normalize_name(name: str) -> str:
    return name.lower().replace("ckm:", "").replace(":", "-").strip()


def escape_md(value: str) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def truncate(value: str, max_len: int) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) <= max_len:
        return value
    return value[: max_len - 1].rstrip() + "..."


def serialize_item(item: SkillItem) -> dict:
    data = item.__dict__.copy()
    data["path"] = str(item.path)
    return data


def translate_domain(domain: str) -> str:
    mapping = {
        "Content": "内容创作",
        "Design": "设计 / UI",
        "Video/Image": "视频 / 图像",
        "Dev Tools": "开发工具",
        "Knowledge Mgmt": "知识管理",
        "Research": "研究",
        "Productivity": "生产力",
        "Finance": "金融 / 交易",
        "ML/MLOps": "机器学习 / MLOps",
        "Mac/Local Apps": "Mac / 本地应用",
        "Other": "其他",
    }
    return mapping.get(domain, domain)


def translate_pair_domain(domain: str) -> str:
    if " / " not in domain:
        return translate_domain(domain)
    return " / ".join(translate_domain(part.strip()) for part in domain.split(" / "))


def translate_recommendation(value: str) -> str:
    mapping = {
        "keep": "保留",
        "port-to-codex": "迁移到 Codex",
        "merge": "合并",
        "review": "人工复核",
        "archive": "归档候选",
    }
    return mapping.get(value, value)


def translate_portability(value: str) -> str:
    mapping = {
        "native": "原生可用",
        "portable": "可迁移",
        "needs-adapter": "需要适配",
        "manual-review": "需人工判断",
    }
    return mapping.get(value, value)


def translate_reason(reason: str) -> str:
    mapping = {
        "Already installed as a Codex skill.": "已经是 Codex 技能。",
        "Matches a high-frequency personal workflow or Codex engineering workflow.": "匹配高频个人工作流或 Codex 工程工作流。",
        "Low expected fit for current Codex workflows.": "和当前 Codex 工作流匹配度较低。",
        "Tracked by existing activity.json but never used.": "已被 activity.json 记录，但从未使用。",
        "Likely relevant to recurring local workflows.": "可能和本机高频工作流相关。",
        "Useful only after adapter work or merging into an existing Codex/plugin workflow.": "需要适配，或合并进现有 Codex/plugin 工作流后才有用。",
        "Keep in source library for now; migrate only when a real task needs it.": "暂时保留在原技能库；等真实任务需要时再迁移。",
    }
    return mapping.get(reason, reason)


def translate_overlap_level(value: str) -> str:
    mapping = {
        "no overlap": "无明显重叠",
        "lightly related": "轻度相关",
        "partial overlap": "部分重叠",
        "high overlap": "高度重叠",
        "near duplicate": "接近重复",
    }
    return mapping.get(value, value)


def translate_merge_suggestion(value: str) -> str:
    replacements = {
        "Same skill name across agents; keep one source of truth and archive duplicates.": "跨 agent 同名技能；建议保留一个单一事实来源，其他作为重复项归档。",
        "Design stack overlap; keep one general design skill plus one specialized asset skill at most.": "设计类技能重叠；最多保留一个通用设计技能，再保留一个强专项资产技能。",
        "Same domain and high fingerprint overlap; merge trigger rules and references.": "同领域且指纹高度重叠；建议合并触发规则和参考资料。",
        "Review manually before merging; overlap may be shared vocabulary.": "合并前人工复核；当前重叠可能只是术语相似。",
    }
    if value in replacements:
        return replacements[value]
    value = re.sub(
        r"Keep Codex `([^`]+)`; fold useful notes from `([^`]+)` only if needed\\.",
        r"保留 Codex `\\1`；仅在需要时吸收 `\\2` 的有用内容。",
        value,
    )
    return value


def translate_marvis_status(value: str) -> str:
    mapping = {
        "missing": "未发现",
        "app-data-only": "只有应用数据",
        "has-skill-files": "发现技能文件",
    }
    return mapping.get(value, value)


def translate_marvis_note(value: str) -> str:
    mapping = {
        "No open SKILL.md-style Marvis skill library was found.": "没有发现开放的 SKILL.md 形式 Marvis 技能库。",
        "Marvis has SKILL.md files under app data.": "Marvis 应用数据目录下存在 SKILL.md 文件。",
        "Marvis has readable user/market SKILL.md files plus encrypted or bundled internal skills.": "Marvis 有可读的用户/市场技能，也有加密或内置捆绑技能。",
    }
    return mapping.get(value, value)


def format_zh_recommendation_counts(counts: dict[str, int]) -> str:
    ordered = ["keep", "port-to-codex", "merge", "review", "archive"]
    parts = []
    for key in ordered:
        if key in counts:
            parts.append(f"{translate_recommendation(key)}={counts[key]}")
    for key, value in sorted(counts.items()):
        if key not in ordered:
            parts.append(f"{key}={value}")
    return ", ".join(parts)
