from __future__ import annotations

import re
from pathlib import Path

from .activity import load_activity, save_activity
from .classifier import extract_summary
from .models import CATEGORY_TARGETS

OUTPUT_FORMAT_SIGNALS: dict[str, list[str]] = {
    "html": ["html", "css", "tailwind", "bootstrap", "webpage", "web page"],
    "svg": ["svg", "vector"],
    "png": ["png", "screenshot", "image"],
    "pptx": ["pptx", "powerpoint", "ppt"],
    "pdf": ["pdf", "print"],
    "cli": ["cli", "command-line", "command line", "terminal"],
    "json": ["json", "api"],
    "md": ["markdown", "md "],
    "mp4": ["mp4", "video"],
}

TOPIC_KEYWORDS = [
    "design", "logo", "banner", "color", "palette", "ui", "ux",
    "slide", "ppt", "presentation", "brand", "style", "css",
    "social", "redbook", "wechat", "twitter", "youtube", "video",
    "n8n", "automation", "workflow", "agent", "claude", "codex",
    "skill", "tool", "plugin", "mcp", "api", "cli",
    "data", "scrap", "crawl", "analysis", "visualization",
    "obsidian", "note", "wiki", "pkm", "knowledge",
    "bazi", "astrology", "divination", "esoteric",
    "tts", "audio", "music", "podcast", "image", "diffusion",
    "prompt", "template", "engineering",
    "canvas", "json-canvas", "base",
    "bilibili", "douyin", "kuaishou", "upload",
    "subtitle", "caption", "ffmpeg", "edit",
    "icon", "font", "typography",
    "cloudflare", "tunnel", "deploy",
]


def _strip_frontmatter(text: str) -> str:
    """Remove YAML frontmatter (between --- markers)."""
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            return parts[2]
    return text


def extract_keywords(text: str, max_count: int = 10) -> list[str]:
    """Extract topic keywords from text."""
    lower = text.lower()
    found = [kw for kw in TOPIC_KEYWORDS if kw in lower]
    seen: set[str] = set()
    result: list[str] = []
    for kw in found:
        if kw not in seen:
            seen.add(kw)
            result.append(kw)
    return result[:max_count]


def detect_output_formats(text: str) -> list[str]:
    """Detect output formats from SKILL.md or README content."""
    lower = text.lower()
    formats: list[str] = []
    for fmt, signals in OUTPUT_FORMAT_SIGNALS.items():
        if any(s in lower for s in signals):
            formats.append(fmt)
    return formats


def extract_description(text: str, max_len: int = 120) -> str:
    """Extract first meaningful description, delegating to classifier's summary logic."""
    summary = extract_summary(text, fallback="")
    if not summary:
        return ""
    # classifier extracts bold/HTML tags, we additionally strip italic and code
    summary = re.sub(r"\*(.*?)\*", r"\1", summary)
    summary = re.sub(r"`([^`]*)`", r"\1", summary)
    summary = re.sub(r"\s+", " ", summary).strip()
    return summary[:max_len]


def read_item_file(item_dir: Path) -> str:
    """Read the primary description file for an installed item."""
    skill_md = item_dir / "SKILL.md"
    if skill_md.exists():
        return skill_md.read_text(encoding="utf-8", errors="replace")
    for name in ("README.md", "README.MD", "readme.md", "Readme.md"):
        readme = item_dir / name
        if readme.exists():
            return readme.read_text(encoding="utf-8", errors="replace")
    return ""


def index_item(name: str, item_type: str) -> dict | None:
    """Extract fingerprint for one installed item and return updated item data."""
    target_root = CATEGORY_TARGETS.get(item_type)
    if not target_root:
        return None
    item_dir = target_root / name
    if not item_dir.exists():
        return None

    content = read_item_file(item_dir)
    if not content:
        return None

    body = _strip_frontmatter(content)

    return {
        "description": extract_description(body),
        "keywords": extract_keywords(body),
        "output_formats": detect_output_formats(body),
    }


def run_index() -> str:
    """Scan all installed items and backfill fingerprint data into activity.json."""
    data = load_activity()
    items = data.get("items", {})
    if not items:
        return "No items in activity.json to index."

    updated = 0
    skipped = 0
    errors = 0
    lines: list[str] = []

    for name, item in items.items():
        item_type = item.get("type", "skill")
        try:
            fingerprint = index_item(name, item_type)
        except Exception as exc:
            lines.append(f"  error: {name} — {exc}")
            errors += 1
            continue

        if fingerprint:
            item["description"] = fingerprint["description"]
            item["keywords"] = fingerprint["keywords"]
            item["output_formats"] = fingerprint["output_formats"]
            lines.append(f"  indexed: {name} ({len(fingerprint['keywords'])} keywords, "
                         f"fmt={fingerprint['output_formats']})")
            updated += 1
        else:
            lines.append(f"  skipped: {name} (no readable file found)")
            skipped += 1

    save_activity(data)
    parts = [f"Indexed {updated} items"]
    if skipped:
        parts.append(f"skipped {skipped}")
    if errors:
        parts.append(f"errors {errors}")
    lines.insert(0, ".".join(parts) + ".")
    return "\n".join(lines)
