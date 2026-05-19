from __future__ import annotations

import re
from pathlib import Path

from .activity import load_activity, save_activity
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
    """Extract first meaningful description paragraph from SKILL.md or README."""
    content = text
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            content = parts[2]

    content = re.sub(r"<!--.*?-->", "", content, flags=re.DOTALL)

    lines = content.splitlines()
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            continue
        if stripped.startswith("!["):
            continue
        if set(stripped) <= {"-", "=", "_"}:
            continue
        if re.match(r"^[a-zA-Z0-9._-]+\s*\|\s*", stripped):
            continue
        if re.match(r"^https?://", stripped):
            continue
        text_line = re.sub(r"<[^>]+>", "", stripped)
        text_line = re.sub(r"\*\*(.*?)\*\*", r"\1", text_line)
        text_line = re.sub(r"\*(.*?)\*", r"\1", text_line)
        text_line = re.sub(r"`([^`]*)`", r"\1", text_line)
        text_line = re.sub(r"\s+", " ", text_line).strip()
        if len(text_line) < 12:
            continue
        return text_line[:max_len]
    return ""


def read_item_file(item_dir: Path, item_type: str) -> str:
    """Read the primary description file for an installed item."""
    skill_md = item_dir / "SKILL.md"
    if skill_md.exists():
        return skill_md.read_text(encoding="utf-8", errors="replace")
    for name in ("README.md", "readme.md", "Readme.md"):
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

    content = read_item_file(item_dir, item_type)
    if not content:
        return None

    return {
        "description": extract_description(content),
        "keywords": extract_keywords(content),
        "output_formats": detect_output_formats(content),
    }


def run_index() -> str:
    """Scan all installed items and backfill fingerprint data into activity.json."""
    data = load_activity()
    items = data.get("items", {})
    if not items:
        return "No items in activity.json to index."

    updated = 0
    skipped = 0
    lines: list[str] = []

    for name, item in items.items():
        item_type = item.get("type", "skill")
        fingerprint = index_item(name, item_type)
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
    lines.insert(0, f"Indexed {updated} items, skipped {skipped}.")
    return "\n".join(lines)
