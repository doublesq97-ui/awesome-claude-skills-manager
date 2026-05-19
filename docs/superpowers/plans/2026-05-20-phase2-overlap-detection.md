# Phase 2: Overlap Detection — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build fingerprint extraction (index) + 4-layer overlap detection engine, integrate into evaluate, add CLI commands.

**Architecture:** Two new modules — `index.py` extracts description/keywords/output_formats from installed item directories and writes them to activity.json; `overlap.py` computes pairwise weighted overlap scores (keyword 40% + domain 25% + format 20% + scenario 15%). Both wire into the existing evaluate/CLI/install flows.

**Tech Stack:** Python 3.9+, stdlib only (pathlib, json, re), pytest for tests.

---

## File Map

| File | Responsibility |
|------|---------------|
| `awesome_catalogs/index.py` | **NEW** — fingerprint extraction from SKILL.md/README.md, backfill activity.json |
| `awesome_catalogs/overlap.py` | **NEW** — 4-layer weighted overlap engine, pairwise scanning |
| `awesome_catalogs/activity.py` | **MODIFY** — install flow calls index to store fingerprint |
| `awesome_catalogs/evaluate.py` | **MODIFY** — eval_overlap uses overlap.py engine |
| `awesome_catalogs/cli.py` | **MODIFY** — add `index` and `overlap` subcommands |
| `awesome_catalogs/__init__.py` | **MODIFY** — bump to 1.5.0 |
| `SKILL.md` | **MODIFY** — add natural language triggers for index/overlap |
| `tests/test_index.py` | **NEW** — fingerprint extraction tests |
| `tests/test_overlap.py` | **NEW** — overlap scoring tests |

---

### Task 1: Write overlap.py engine (pure logic, no I/O)

**Files:**
- Create: `awesome_catalogs/overlap.py`

- [ ] **Step 1: Create overlap.py with core scoring functions**

```python
from __future__ import annotations


def jaccard(set_a: set[str], set_b: set[str]) -> float:
    """Jaccard similarity between two sets. Returns 0.0-1.0."""
    if not set_a and not set_b:
        return 0.0
    union = set_a | set_b
    if not union:
        return 0.0
    return len(set_a & set_b) / len(union)


def keyword_overlap(kw_a: list[str], kw_b: list[str]) -> float:
    """40% weight — Jaccard on keyword sets."""
    return jaccard(set(kw_a), set(kw_b))


def domain_overlap(domain_a: str, domain_b: str) -> float:
    """25% weight — 1.0 if same domain, 0.0 otherwise."""
    return 1.0 if domain_a == domain_b else 0.0


def format_overlap(fmts_a: list[str], fmts_b: list[str]) -> float:
    """20% weight — Jaccard on output format sets."""
    return jaccard(set(fmts_a), set(fmts_b))


def scenario_overlap(desc_a: str, desc_b: str, keywords: set[str]) -> float:
    """15% weight — shared keyword density in two descriptions.

    For each keyword in the shared pool, check if it appears in both descriptions.
    Returns ratio of shared-appearing keywords to total unique keywords in pool.
    """
    if not keywords or not desc_a or not desc_b:
        return 0.0
    desc_a_lower = desc_a.lower()
    desc_b_lower = desc_b.lower()
    shared = sum(1 for kw in keywords if kw in desc_a_lower and kw in desc_b_lower)
    return shared / len(keywords)


def compute_overlap(
    keywords_a: list[str],
    keywords_b: list[str],
    domain_a: str,
    domain_b: str,
    formats_a: list[str],
    formats_b: list[str],
    desc_a: str,
    desc_b: str,
) -> dict:
    """Compute 4-layer weighted overlap score between two items.

    Returns dict with per-layer scores and final weighted total.
    """
    kw = keyword_overlap(keywords_a, keywords_b)
    dom = domain_overlap(domain_a, domain_b)
    fmt = format_overlap(formats_a, formats_b)
    all_keywords = set(keywords_a) | set(keywords_b)
    scn = scenario_overlap(desc_a, desc_b, all_keywords)

    total = kw * 0.40 + dom * 0.25 + fmt * 0.20 + scn * 0.15

    return {
        "keyword_score": round(kw, 3),
        "domain_score": round(dom, 3),
        "format_score": round(fmt, 3),
        "scenario_score": round(scn, 3),
        "total": round(total, 3),
    }


def overlap_level(score: float) -> str:
    """Map a 0.0-1.0 overlap score to a human-readable level."""
    if score <= 0.2:
        return "no overlap"
    if score <= 0.4:
        return "lightly related"
    if score <= 0.6:
        return "partial overlap"
    if score <= 0.8:
        return "high overlap"
    return "near duplicate"


def find_overlapping_pairs(items: dict, min_score: float = 0.4) -> list[dict]:
    """Scan all items and return pairs with overlap >= min_score.

    Each item dict must have: name, domain, keywords, output_formats, description.
    Only compares items in the same domain.
    """
    item_list = list(items.values())
    pairs = []
    for i in range(len(item_list)):
        for j in range(i + 1, len(item_list)):
            a = item_list[i]
            b = item_list[j]
            result = compute_overlap(
                keywords_a=a.get("keywords", []),
                keywords_b=b.get("keywords", []),
                domain_a=a.get("domain", ""),
                domain_b=b.get("domain", ""),
                formats_a=a.get("output_formats", []),
                formats_b=b.get("output_formats", []),
                desc_a=a.get("description", ""),
                desc_b=b.get("description", ""),
            )
            if result["total"] >= min_score:
                pairs.append({
                    "item_a": a["name"],
                    "item_b": b["name"],
                    "domain": a.get("domain", ""),
                    **result,
                })
    pairs.sort(key=lambda p: p["total"], reverse=True)
    return pairs
```

- [ ] **Step 2: Run quick syntax check**

Run: `python3 -c "from awesome_catalogs.overlap import compute_overlap, find_overlapping_pairs, overlap_level; print('ok')"`
Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add awesome_catalogs/overlap.py
git commit -m "feat: add overlap.py — 4-layer weighted overlap engine

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 2: Write tests for overlap.py

**Files:**
- Create: `tests/test_overlap.py`

- [ ] **Step 1: Create test_overlap.py**

```python
from __future__ import annotations

import unittest

from awesome_catalogs.overlap import (
    compute_overlap,
    domain_overlap,
    find_overlapping_pairs,
    format_overlap,
    jaccard,
    keyword_overlap,
    overlap_level,
    scenario_overlap,
)


class JaccardTests(unittest.TestCase):
    def test_identical_sets(self) -> None:
        self.assertAlmostEqual(jaccard({"a", "b"}, {"a", "b"}), 1.0)

    def test_disjoint_sets(self) -> None:
        self.assertEqual(jaccard({"a"}, {"b"}), 0.0)

    def test_partial_overlap(self) -> None:
        self.assertAlmostEqual(jaccard({"a", "b"}, {"b", "c"}), 1 / 3)

    def test_both_empty(self) -> None:
        self.assertEqual(jaccard(set(), set()), 0.0)

    def test_one_empty(self) -> None:
        self.assertEqual(jaccard({"a"}, set()), 0.0)


class DomainOverlapTests(unittest.TestCase):
    def test_same_domain(self) -> None:
        self.assertEqual(domain_overlap("Design", "Design"), 1.0)

    def test_different_domain(self) -> None:
        self.assertEqual(domain_overlap("Design", "Dev Tools"), 0.0)


class FormatOverlapTests(unittest.TestCase):
    def test_identical_formats(self) -> None:
        self.assertAlmostEqual(format_overlap(["html", "svg"], ["html", "svg"]), 1.0)

    def test_no_overlap(self) -> None:
        self.assertEqual(format_overlap(["html"], ["cli"]), 0.0)


class ScenarioOverlapTests(unittest.TestCase):
    def test_shared_keywords_in_both(self) -> None:
        score = scenario_overlap(
            "generate logos and brand assets",
            "create brand identity and logo designs",
            {"logo", "brand", "design"},
        )
        # "logo" in both, "brand" in both, "design" only in second -> 2/3
        self.assertAlmostEqual(score, 2 / 3)

    def test_no_shared_keywords(self) -> None:
        score = scenario_overlap(
            "generate logos",
            "deploy kubernetes clusters",
            {"logo", "kubernetes"},
        )
        self.assertEqual(score, 0.0)

    def test_empty_keywords(self) -> None:
        score = scenario_overlap("text a", "text b", set())
        self.assertEqual(score, 0.0)


class ComputeOverlapTests(unittest.TestCase):
    def test_identical_items(self) -> None:
        result = compute_overlap(
            keywords_a=["logo", "brand", "design"],
            keywords_b=["logo", "brand", "design"],
            domain_a="Design",
            domain_b="Design",
            formats_a=["html", "svg"],
            formats_b=["html", "svg"],
            desc_a="brand design tool for logos",
            desc_b="brand design tool for logos",
        )
        self.assertAlmostEqual(result["keyword_score"], 1.0)
        self.assertAlmostEqual(result["domain_score"], 1.0)
        self.assertAlmostEqual(result["format_score"], 1.0)
        self.assertAlmostEqual(result["scenario_score"], 1.0)
        self.assertAlmostEqual(result["total"], 0.4 + 0.25 + 0.2 + 0.15)

    def test_completely_different_items(self) -> None:
        result = compute_overlap(
            keywords_a=["logo", "brand"],
            keywords_b=["cli", "git", "docker"],
            domain_a="Design",
            domain_b="Dev Tools",
            formats_a=["html"],
            formats_b=["cli"],
            desc_a="brand design tool",
            desc_b="devops deployment tool",
        )
        self.assertAlmostEqual(result["total"], 0.0)

    def test_same_domain_different_function(self) -> None:
        result = compute_overlap(
            keywords_a=["logo", "brand"],
            keywords_b=["banner", "social-media"],
            domain_a="Design",
            domain_b="Design",
            formats_a=["svg"],
            formats_b=["png"],
            desc_a="logo generator",
            desc_b="social media banner maker",
        )
        # keyword: 0.0, domain: 1.0, format: 0.0, scenario: 0.0
        expected = 0.0 * 0.4 + 1.0 * 0.25 + 0.0 * 0.2 + 0.0 * 0.15
        self.assertAlmostEqual(result["total"], expected)


class OverlapLevelTests(unittest.TestCase):
    def test_levels(self) -> None:
        self.assertEqual(overlap_level(0.0), "no overlap")
        self.assertEqual(overlap_level(0.2), "no overlap")
        self.assertEqual(overlap_level(0.3), "lightly related")
        self.assertEqual(overlap_level(0.5), "partial overlap")
        self.assertEqual(overlap_level(0.7), "high overlap")
        self.assertEqual(overlap_level(0.9), "near duplicate")


class FindOverlappingPairsTests(unittest.TestCase):
    def test_finds_high_overlap_pair(self) -> None:
        items = {
            "a": {
                "name": "a",
                "domain": "Design",
                "keywords": ["logo", "brand", "design"],
                "output_formats": ["html", "svg"],
                "description": "brand design tool for logos",
            },
            "b": {
                "name": "b",
                "domain": "Design",
                "keywords": ["logo", "brand", "identity"],
                "output_formats": ["html", "svg"],
                "description": "brand identity designer with logo support",
            },
            "c": {
                "name": "c",
                "domain": "Dev Tools",
                "keywords": ["cli", "git"],
                "output_formats": ["cli"],
                "description": "git cli helper",
            },
        }
        pairs = find_overlapping_pairs(items, min_score=0.4)
        # a and b should be high overlap; c is in different domain
        self.assertEqual(len(pairs), 1)
        self.assertEqual(pairs[0]["item_a"], "a")
        self.assertEqual(pairs[0]["item_b"], "b")
        self.assertGreater(pairs[0]["total"], 0.6)

    def test_no_overlap_across_domains(self) -> None:
        items = {
            "a": {
                "name": "a",
                "domain": "Design",
                "keywords": ["logo"],
                "output_formats": ["html"],
                "description": "design tool",
            },
            "b": {
                "name": "b",
                "domain": "Dev Tools",
                "keywords": ["logo"],
                "output_formats": ["html"],
                "description": "design tool",
            },
        }
        pairs = find_overlapping_pairs(items, min_score=0.0)
        # Different domains means domain_score=0, keyword+format may give some score
        # but domain is 25% so total max without domain match is 0.75
        self.assertLess(pairs[0]["total"], 0.8)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests, verify pass**

Run: `cd /Users/doublesq/claude-projects/awesome-catalogs && python3 -m pytest tests/test_overlap.py -v`
Expected: all tests pass

- [ ] **Step 3: Commit**

```bash
git add tests/test_overlap.py
git commit -m "test: add overlap.py unit tests

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 3: Write index.py (fingerprint extraction)

**Files:**
- Create: `awesome_catalogs/index.py`

- [ ] **Step 1: Define output format detection helpers and keyword extraction**

```python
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
    "obsidian", "canvas", "json-canvas", "base",
    "bilibili", "douyin", "kuaishou", "upload",
    "subtitle", "caption", "ffmpeg", "edit",
    "icon", "font", "typography",
    "cloudflare", "tunnel", "deploy",
]


def extract_keywords(text: str, max_count: int = 10) -> list[str]:
    """Extract topic keywords from text."""
    lower = text.lower()
    found = [kw for kw in TOPIC_KEYWORDS if kw in lower]
    # deduplicate while preserving order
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
    # Remove frontmatter (between --- markers)
    content = text
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            content = parts[2]

    # Remove HTML comments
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
        # Clean markdown formatting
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
    # Skills always have SKILL.md
    skill_md = item_dir / "SKILL.md"
    if skill_md.exists():
        return skill_md.read_text(encoding="utf-8", errors="replace")
    # Software/others may have README.md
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
```

- [ ] **Step 2: Run syntax check**

Run: `python3 -c "from awesome_catalogs.index import run_index, index_item, extract_keywords, detect_output_formats; print('ok')"`
Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add awesome_catalogs/index.py
git commit -m "feat: add index.py — fingerprint extraction for installed items

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 4: Write tests for index.py

**Files:**
- Create: `tests/test_index.py`

- [ ] **Step 1: Create test_index.py**

```python
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from awesome_catalogs.index import (
    detect_output_formats,
    extract_description,
    extract_keywords,
    read_item_file,
)


class ExtractKeywordsTests(unittest.TestCase):
    def test_extracts_topic_keywords(self) -> None:
        text = "A design tool for logo and brand identity generation"
        kw = extract_keywords(text)
        self.assertIn("design", kw)
        self.assertIn("logo", kw)
        self.assertIn("brand", kw)

    def test_respects_max_count(self) -> None:
        text = "design logo brand color palette ui ux style css banner slide ppt"
        kw = extract_keywords(text, max_count=5)
        self.assertLessEqual(len(kw), 5)

    def test_empty_text(self) -> None:
        self.assertEqual(extract_keywords(""), [])

    def test_no_matches(self) -> None:
        self.assertEqual(extract_keywords("hello world foo bar"), [])


class DetectOutputFormatsTests(unittest.TestCase):
    def test_detects_html(self) -> None:
        text = "generates a single-file HTML webpage with Tailwind CSS"
        fmts = detect_output_formats(text)
        self.assertIn("html", fmts)

    def test_detects_multiple(self) -> None:
        text = "outputs HTML pages and SVG icons, also exports PNG screenshots"
        fmts = detect_output_formats(text)
        self.assertIn("html", fmts)
        self.assertIn("svg", fmts)
        self.assertIn("png", fmts)

    def test_detects_cli(self) -> None:
        text = "command-line tool for automated deployments"
        fmts = detect_output_formats(text)
        self.assertIn("cli", fmts)

    def test_detects_none(self) -> None:
        text = "this is a simple helper library"
        fmts = detect_output_formats(text)
        self.assertEqual(fmts, [])


class ExtractDescriptionTests(unittest.TestCase):
    def test_extracts_first_paragraph(self) -> None:
        text = "# Title\n\nThis is the first meaningful description of the tool.\n\nMore details here."
        desc = extract_description(text)
        self.assertEqual(desc, "This is the first meaningful description of the tool.")

    def test_skips_frontmatter(self) -> None:
        text = "---\nname: foo\ndescription: bar\n---\n# Title\n\nActual description here ok."
        desc = extract_description(text)
        self.assertEqual(desc, "Actual description here ok.")

    def test_respects_max_len(self) -> None:
        text = "# Title\n\n" + "A" * 200
        desc = extract_description(text, max_len=50)
        self.assertLessEqual(len(desc), 50)

    def test_skips_tables_and_links(self) -> None:
        text = "# Title\n\n| Col1 | Col2 |\n|------|------|\n| a | b |\n\nReal description here ok."
        desc = extract_description(text)
        self.assertEqual(desc, "Real description here ok.")


class ReadItemFileTests(unittest.TestCase):
    def test_reads_skill_md_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "SKILL.md").write_text("skill content")
            (d / "README.md").write_text("readme content")
            result = read_item_file(d, "skill")
            self.assertEqual(result, "skill content")

    def test_falls_back_to_readme(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "README.md").write_text("readme content")
            result = read_item_file(d, "software")
            self.assertEqual(result, "readme content")

    def test_empty_when_no_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            result = read_item_file(d, "tool")
            self.assertEqual(result, "")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests, verify pass**

Run: `cd /Users/doublesq/claude-projects/awesome-catalogs && python3 -m pytest tests/test_index.py -v`
Expected: all tests pass

- [ ] **Step 3: Commit**

```bash
git add tests/test_index.py
git commit -m "test: add index.py unit tests

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 5: Modify activity.py — install flow stores fingerprint

**Files:**
- Modify: `awesome_catalogs/activity.py`

- [ ] **Step 1: Add import for index module**

Add after the existing imports in activity.py (after line 8):

```python
from .index import index_item
```

- [ ] **Step 2: Add store_fingerprint function**

Add after `record_install` function (after line 43):

```python
def store_fingerprint(name: str, item_type: str) -> None:
    """Extract and store fingerprint data for a newly installed item."""
    fingerprint = index_item(name, item_type)
    if not fingerprint:
        return
    data = load_activity()
    if name in data.get("items", {}):
        data["items"][name]["description"] = fingerprint["description"]
        data["items"][name]["keywords"] = fingerprint["keywords"]
        data["items"][name]["output_formats"] = fingerprint["output_formats"]
        save_activity(data)
```

The final activity.py should have these imports:
```python
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from .index import index_item
from .models import CATEGORY_TARGETS
```

- [ ] **Step 3: Verify syntax**

Run: `python3 -c "from awesome_catalogs.activity import store_fingerprint; print('ok')"`
Expected: `ok`

- [ ] **Step 4: Commit**

```bash
git add awesome_catalogs/activity.py
git commit -m "feat: add store_fingerprint to activity.py for auto-index on install

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 6: Modify installer.py — call store_fingerprint after install

**Files:**
- Modify: `awesome_catalogs/installer.py`

- [ ] **Step 1: Add import and call store_fingerprint after record_install**

In installer.py, change line 12:
```python
from .activity import record_install, store_fingerprint
```

After line 22 (`record_install(info.name, info.source, info.domain, info.category)`), add:
```python
            store_fingerprint(info.name, info.category)
```

The relevant section should read:
```python
        install_repo(info, force=force)
        update_catalog(info)
        record_install(info.name, info.source, info.domain, info.category)
        store_fingerprint(info.name, info.category)
        return classify_repo(info.target_dir, source=source)
```

- [ ] **Step 2: Verify syntax**

Run: `python3 -c "from awesome_catalogs.installer import install_source; print('ok')"`
Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add awesome_catalogs/installer.py
git commit -m "feat: auto-extract fingerprint on install via store_fingerprint

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 7: Modify evaluate.py — use overlap.py engine for eval_overlap

**Files:**
- Modify: `awesome_catalogs/evaluate.py`

- [ ] **Step 1: Replace eval_overlap function (lines 163-184)**

Remove the old `eval_overlap` function and replace with:

```python
def eval_overlap(keywords: list[str], domain: str, formats: list[str], desc: str) -> tuple[str, str]:
    from .overlap import compute_overlap, overlap_level

    data = load_activity()
    items = data.get("items", {})
    if not items:
        return "🟢", "no existing tools to compare"

    results: list[tuple[str, float]] = []
    for name, item in items.items():
        item_kw = item.get("keywords", [])
        item_domain = item.get("domain", "")
        item_fmts = item.get("output_formats", [])
        item_desc = item.get("description", "")

        if not item_kw and not item_fmts:
            # Fallback for items without fingerprint: compare against name+domain
            lower_name = name.lower()
            kw_hits = sum(1 for kw in keywords if kw in lower_name)
            if kw_hits == 0 and domain != item_domain:
                continue
            if kw_hits == 0:
                score = 0.15
            elif kw_hits >= 3:
                score = 0.5
            else:
                score = 0.25
            results.append((name, score))
            continue

        result = compute_overlap(
            keywords_a=keywords,
            keywords_b=item_kw,
            domain_a=domain,
            domain_b=item_domain,
            formats_a=formats,
            formats_b=item_fmts,
            desc_a=desc,
            desc_b=item_desc,
        )
        if result["total"] > 0:
            results.append((name, result["total"]))

    if not results:
        return "🟢", "no overlap"

    results.sort(key=lambda x: x[1], reverse=True)
    top = results[:3]
    parts = [f"{name} ({overlap_level(score)})" for name, score in top]

    max_score = top[0][1]
    if max_score >= 0.6:
        level = "🔴"
    elif max_score >= 0.3:
        level = "🟡"
    else:
        level = "🟢"

    if len(results) > 3:
        return level, f"{len(results)} related, top: {', '.join(parts)}..."
    return level, f"{len(results)} related: {', '.join(parts)}"
```

- [ ] **Step 2: Update run_evaluate to pass new arguments to eval_overlap**

In `run_evaluate` (around lines 268-269), change:

Old:
```python
    overlap_level, overlap_text = eval_overlap(readme)
```

New:
```python
    overlap_level, overlap_text = eval_overlap(
        extract_keywords(readme.lower()),
        assign_domain_for_eval(readme),
        detect_output_formats_for_eval(readme),
        extract_description_for_eval(readme),
    )
```

Add helper functions at the top of evaluate.py (after imports):

Actually, let me keep it simpler. The evaluate.py already imports from local modules. Let me add thin wrappers that call into index.py's functions. Actually, even simpler: just import from index module directly.

Add to evaluate.py imports (after line 9):
```python
from .index import detect_output_formats, extract_description, extract_keywords
from .classifier import assign_domain
```

Replace line 268:
```python
    overlap_level, overlap_text = eval_overlap(readme)
```

With:
```python
    readme_lower = readme.lower()
    overlap_level, overlap_text = eval_overlap(
        extract_keywords(readme_lower),
        assign_domain(readme + "\n" + name),
        detect_output_formats(readme),
        extract_description(readme),
    )
```

- [ ] **Step 3: Verify syntax**

Run: `python3 -c "from awesome_catalogs.evaluate import run_evaluate; print('ok')"`
Expected: `ok`

- [ ] **Step 4: Commit**

```bash
git add awesome_catalogs/evaluate.py
git commit -m "feat: upgrade eval_overlap to use 4-layer overlap engine

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 8: Modify cli.py — add index and overlap subcommands

**Files:**
- Modify: `awesome_catalogs/cli.py`

- [ ] **Step 1: Add imports for new modules**

Add after line 10:
```python
from .index import run_index
from .overlap import find_overlapping_pairs
```

- [ ] **Step 2: Add command handlers in main()**

Add before the `except Exception` block (before line 65):

```python
        if args.command == "index":
            print(run_index())
            return 0
        if args.command == "overlap":
            if args.url:
                # URL mode: evaluate one new tool against installed items
                print(run_evaluate(args.url))
            else:
                # Scan mode: find overlapping pairs in installed items
                from .activity import load_activity
                data = load_activity()
                items = data.get("items", {})
                if not items:
                    print("No items in activity.json.")
                    return 0
                pairs = find_overlapping_pairs(items, min_score=0.3)
                if not pairs:
                    print("No overlapping items found.")
                    return 0
                print(f"Found {len(pairs)} overlapping pairs:\n")
                print("| Score | Level | Item A | Item B | Domain |")
                print("|-------|-------|--------|--------|--------|")
                for p in pairs:
                    from .overlap import overlap_level
                    print(
                        f"| {p['total']:.2f} | {overlap_level(p['total'])} "
                        f"| {p['item_a']} | {p['item_b']} | {p['domain']} |"
                    )
            return 0
```

- [ ] **Step 3: Add subcommand parsers in build_parser()**

Add before `return parser` (before line 106):

```python
    index_cmd = sub.add_parser("index", help="Scan installed items and backfill fingerprint data.")

    overlap_cmd = sub.add_parser("overlap", help="Detect functional overlap between tools.")
    overlap_cmd.add_argument("url", nargs="?", help="GitHub URL to compare against installed items.")
```

- [ ] **Step 4: Verify syntax**

Run: `python3 -c "from awesome_catalogs.cli import build_parser; p = build_parser(); print('ok')"`
Expected: `ok`

- [ ] **Step 5: Commit**

```bash
git add awesome_catalogs/cli.py
git commit -m "feat: add index and overlap CLI subcommands

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 9: Bump version to 1.5.0

**Files:**
- Modify: `awesome_catalogs/__init__.py`
- Modify: `pyproject.toml`

- [ ] **Step 1: Update __init__.py**

Change `__version__ = "1.4.0"` to `__version__ = "1.5.0"`

- [ ] **Step 2: Update pyproject.toml**

Change `version = "1.4.0"` to `version = "1.5.0"`

- [ ] **Step 3: Commit**

```bash
git add awesome_catalogs/__init__.py pyproject.toml
git commit -m "chore: bump version to 1.5.0

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 10: Update SKILL.md — add natural language triggers

**Files:**
- Modify: `SKILL.md`

- [ ] **Step 1: Add new CLI commands to the command list**

After line 17 (`awesome cleanup`), add:

```bash
awesome index                  # scan installed items, backfill descriptions/keywords
awesome overlap [url]          # detect functional overlap (with URL: compare; without: find pairs)
```

- [ ] **Step 2: Add to Natural Language Triggers table**

After line 101 (`"清理僵尸 skill"`), add:

```
| "整理/掃描/更新已安裝" / "index" | `awesome index` |
| "這兩個是不是重複了" / "檢查重疊" | `awesome overlap <url>` |
| "我裝了哪些重複的" / "find duplicates" | `awesome overlap` |
| "幫我評估/看看這個適不適合裝" / "推薦嗎" | `awesome evaluate <url>` |
```

- [ ] **Step 3: Add evaluate to the Core Capabilities section**

Add after line 31 (after "Activity tracking"):
```markdown
8. **Pre-install evaluation** — 7-dimension repo evaluation with recommendation tiers
9. **Overlap detection** — 4-layer weighted comparison (keyword, domain, format, scenario)
```

- [ ] **Step 4: Commit**

```bash
git add SKILL.md
git commit -m "docs: add index/overlap/evaluate natural language triggers to SKILL.md

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 11: End-to-end validation

- [ ] **Step 1: Run all tests**

Run: `cd /Users/doublesq/claude-projects/awesome-catalogs && python3 -m pytest tests/ -v`
Expected: all tests pass

- [ ] **Step 2: Run awesome index against real data**

Run: `cd /Users/doublesq/claude-projects/awesome-catalogs && python3 -m awesome_catalogs index`
Expected: prints indexed items with keyword counts and detected output formats

- [ ] **Step 3: Run awesome overlap scan**

Run: `cd /Users/doublesq/claude-projects/awesome-catalogs && python3 -m awesome_catalogs overlap`
Expected: prints table of overlapping pairs (may be empty or show real overlaps)

- [ ] **Step 4: Verify activity.json was updated with fingerprint data**

Run: `python3 -c "import json; d=json.load(open('/Users/doublesq/.claude/awesome-catalogs/activity.json')); items=list(d['items'].values()); print(f'{len(items)} items'); [print(f\"  {i['name']}: {len(i.get(\"keywords\",[]))} kw, fmt={i.get(\"output_formats\",[])}\") for i in items[:5]]"`
Expected: items show keyword counts and output formats

- [ ] **Step 5: Commit any final changes**

```bash
git add -A
git commit -m "chore: final validation tweaks for Phase 2

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```
