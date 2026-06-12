---
name: awesome-catalogs
description: Universal GitHub resource and local agent-skill manager. Use when the user wants to classify/install GitHub repos, maintain catalogs, evaluate overlap, track usage, clean unused tools, or audit skills across Claude Code, Codex, Hermes, Marvis, and WorkBuddy.
---

# awesome-catalogs

When the user gives a GitHub link, wants to manage local tools/skills, asks about GitHub Stars, or wants to audit/deduplicate agent skills across Claude Code, Codex, Hermes, Marvis, and WorkBuddy, use this skill.

## How to Use

This project is a **Python CLI** installed at `awesome`. All operations go through it.

```bash
awesome install <url>          # classify → install → update catalog
awesome install <url> --dry-run  # preview only
awesome classify <path>        # analyze local repo
awesome list [category]        # browse catalog
awesome search <keyword>       # search across catalogs
awesome import-stars <user>    # batch import GitHub Stars
awesome cleanup                # scan zombie items (0-1 score), confirm then delete
awesome evaluate <url>         # 7-dimension pre-install evaluation (+ anti-recommend)
awesome index                  # scan installed items, backfill descriptions/keywords
awesome overlap [url]          # detect functional overlap (with URL: compare; without: find pairs)
awesome recommend [--days N] [--domain X]  # smart recommendations from usage patterns
awesome anti-recommend <url>   # evaluate + detailed alternatives when rejected
awesome audit-skills           # audit local Claude/Codex/Hermes/Marvis/WorkBuddy skills
awesome audit-skills --no-write  # preview audit without writing reports
```

## Core Capabilities

1. **Auto-classify** — Analyze repo structure, classify into: skill / tool / script / plugin / software
2. **One-click install** — Install to the appropriate directory based on type
3. **Catalog maintenance** — Update the corresponding CATALOG.md after each install
4. **Star import** — Batch-scan GitHub Stars, classify and recommend
5. **Smart summary** — Extract a one-line description from each repo's README
6. **Activity tracking** — Track install time, usage count, 5-point scoring, zombie detection
7. **Pre-install evaluation** — 7-dimension repo evaluation with recommendation tiers + anti-recommendation
8. **Overlap detection** — 4-layer weighted comparison (keyword, domain, format, scenario)
9. **Smart recommendation** — Cross-reference usage patterns with catalog to surface unused tools in active domains
10. **Multi-agent skill audit** — Scan Claude/Codex/Hermes/Marvis/WorkBuddy skill roots and suggest keep / port-to-codex / merge / review / archive
11. **Natural language** — User can operate in plain language: drop a link, ask "what skills do I have?", etc.

## Classification Engine

See [references/classifier.md](references/classifier.md) for detailed detection rules.

### Five Categories & Install Targets

| Category | Directory | Detection |
|------|------|------|
| 🧩 Skill | `~/.claude/skills/` by default; Codex entry can live in `~/.codex/skills/` | Contains `SKILL.md` |
| 🔧 Tool | `~/.claude/tools/` | Has CLI entry: `bin/`, `main.go`, `cli.py` |
| 📜 Script | `~/.claude/scripts/` | Single-file, `.sh`/`.py`/`.js` |
| 🔌 Plugin | `~/.claude/plugins/` | Claude Code plugin format, MCP server |
| 📦 Software | `~/claude-projects/` | Full application or standalone project |

## Catalog System

Maintain catalogs under `~/.claude/awesome-catalogs/`:

```
~/.claude/awesome-catalogs/
├── CATALOG.md           # Master catalog — all categories overview
├── SKILLS_CATALOG.md    # Skills only
├── TOOLS_CATALOG.md     # Tools only
├── SCRIPTS_CATALOG.md   # Scripts only
├── PLUGINS_CATALOG.md   # Plugins only
├── SOFTWARE_CATALOG.md  # Software only
└── activity.json        # Usage tracking data
```

## Multi-Agent Skill Audit

Use:

```bash
awesome audit-skills
```

It scans:

- `~/.codex/skills`
- `~/.claude/skills`
- `~/.hermes/skills`
- `~/.workbuddy/skills`
- `~/Library/Application Support/com.tencent.mac.marvis`

Outputs:

- `~/.claude/awesome-catalogs/SKILL_AUDIT.md`
- `~/.claude/awesome-catalogs/SKILL_AUDIT_ZH.md`
- `~/.claude/awesome-catalogs/skill_audit.json`

Do not delete or move skills solely because the audit suggests `archive`. Treat the audit as a decision report first; perform destructive cleanup only after user approval.

## Activity Tracking (Phase 0)

Tracked in `~/.claude/awesome-catalogs/activity.json`:

- `installed_at` — when installed
- `times_used` — usage count (incremented by Claude Code when skill is invoked)
- `last_used_at` — last usage timestamp
- 5-point score: █████ (<7d) → ░░░░░ (never used)

Use `awesome cleanup` to scan for zombie items (score 0-1), confirm, then batch delete + update catalog.

## Domain Tags

| Tag | Covers |
|------|------|
| 🤖 AI/Automation | n8n, AI agents, workflow automation |
| 🏗️ Dev Tools | CLI, git, devops, build tools |
| 🎨 Design | UI/UX, logo, banner, color systems |
| ✍️ Content | Copywriting, blogging, SEO, writing |
| 🌐 Social Media | Redbook, WeChat, Twitter tools |
| 📊 Data | Scraping, analytics, visualization |
| 📦 Knowledge Mgmt | Obsidian, notes, wiki, PKM |
| 🎬 Video/Image | Editing, generation, subtitles |
| 🎵 Audio | TTS, music, podcast |
| 🖼️ Image Gen | Stable Diffusion, DALL-E |
| 📝 Prompt Eng | Prompt templates, prompt engineering |
| 🔮 Esoteric | Bazi, astrology, divination |
| 🧩 Other | Uncategorized |

## Natural Language Triggers

| User says (any language) | Action |
|------|------|
| Paste a GitHub link | `awesome install <url>` |
| "查看/显示目录" / "show catalog" | `awesome list` |
| "看看我的 skill" / "show skills" | `awesome list skills` |
| "搜索 <keyword>" / "search <keyword>" | `awesome search <keyword>` |
| "我还有哪些 star 没装" | `awesome import-stars <user>` |
| "清理僵尸 skill" / "cleanup" | `awesome cleanup` |
| "幫我看看/評估這個適不適合裝" / "推薦嗎" / "你覺得我需要裝這個嗎" | `awesome evaluate <url>` |
| "為什麼不建議裝 X" / "有什麼替代" | `awesome anti-recommend <url>` |
| "整理/掃描/更新已安裝" / "index" / "把之前裝的都過一下" | `awesome index` |
| "這兩個是不是重複了" / "檢查重疊" | `awesome overlap <url>` |
| "我裝了哪些重複的" / "find duplicates" | `awesome overlap` |
| "有什麼推薦的嗎" / "我還有什麼沒用過的" / "recommend" | `awesome recommend` |
