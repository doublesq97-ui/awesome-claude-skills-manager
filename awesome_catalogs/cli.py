from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .activity import record_usage, run_cleanup
from .catalog import find_duplicate_source, list_catalog, search_catalog
from .classifier import classify_repo
from .anti_recommend import run_anti_recommend
from .evaluate import run_evaluate
from .index import run_index
from .installer import install_source
from .recommend import run_recommend
from .models import CATEGORY_LABELS, RepoInfo
from .overlap import find_overlapping_pairs
from .skill_audit import run_skill_audit
from .stars import run_stars_import


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "classify":
            info = classify_repo(Path(args.source), source=args.source)
            print_report(info)
            return 0
        if args.command == "install":
            dupe = find_duplicate_source(args.source)
            if dupe:
                print(f"awesome: note: this source already exists in catalog as '{dupe}'")
            info = install_source(args.source, dry_run=args.dry_run, force=args.force)
            print_report(info)
            return 0
        if args.command == "list":
            print(list_catalog(args.category))
            return 0
        if args.command == "search":
            rows = search_catalog(args.keyword)
            if rows:
                print("| Domain | Name | Repo | Summary | Status |")
                print("|---|---|---|---|---|")
                print("\n".join(rows))
            else:
                print(f"No catalog entries matched: {args.keyword}")
            return 0
        if args.command == "import-stars":
            output = run_stars_import(
                args.username,
                limit=args.limit,
                show_skipped=args.show_skipped,
            )
            print(output)
            return 0
        if args.command == "cleanup":
            print(run_cleanup(force=args.force))
            return 0
        if args.command == "recommend":
            print(run_recommend(recent_days=args.days, domain_filter=args.domain))
            return 0
        if args.command == "record-usage":
            result = record_usage(args.name)
            if result:
                print(f"Recorded usage for '{args.name}' (used {result['times_used']} times)")
            else:
                print(f"awesome: note: '{args.name}' not found in activity.json")
            return 0
        if args.command == "evaluate":
            text, _ = run_evaluate(args.url, with_anti_recommend=True)
            print(text)
            return 0
        if args.command == "anti-recommend":
            print(run_anti_recommend(args.url))
            return 0
        if args.command == "index":
            print(run_index())
            return 0
        if args.command == "overlap":
            if args.url:
                text, _ = run_evaluate(args.url, with_anti_recommend=False)
                print(text)
            else:
                from .activity import load_activity
                from .overlap import overlap_level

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
                    print(
                        f"| {p['total']:.2f} | {overlap_level(p['total'])} "
                        f"| {p['item_a']} | {p['item_b']} | {p['domain']} |"
                    )
            return 0
        if args.command == "audit-skills":
            print(run_skill_audit(write=not args.no_write))
            return 0
    except Exception as exc:
        print(f"awesome: error: {exc}", file=sys.stderr)
        return 1

    parser.print_help()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="awesome", description="Classify, install, and catalog GitHub repos.")
    parser.add_argument("--version", action="version", version=f"awesome-catalogs v{__version__}")
    sub = parser.add_subparsers(dest="command")

    classify = sub.add_parser("classify", help="Classify a local repo path.")
    classify.add_argument("source")

    install = sub.add_parser("install", help="Install a GitHub repo or local path.")
    install.add_argument("source")
    install.add_argument("--dry-run", action="store_true", help="Classify and report without copying files.")
    install.add_argument("--force", action="store_true", help="Replace an existing install target.")

    list_cmd = sub.add_parser("list", help="Print a catalog.")
    list_cmd.add_argument("category", nargs="?", help="skill/tools/scripts/plugins/software")

    search = sub.add_parser("search", help="Search all catalogs.")
    search.add_argument("keyword")

    stars = sub.add_parser("import-stars", help="Import and classify GitHub Stars.")
    stars.add_argument("username")
    stars.add_argument("--limit", type=int, help="Max repos to process.")
    stars.add_argument("--show-skipped", action="store_true", help="Show skipped items in output.")

    cleanup = sub.add_parser("cleanup", help="Scan and remove zombie items (score 0-1).")
    cleanup.add_argument("--force", action="store_true", help="Actually delete zombie items.")

    record = sub.add_parser("record-usage", help="Record a usage event for an item.")
    record.add_argument("name", help="Name of the skill/tool/script.")

    evaluate = sub.add_parser("evaluate", help="Evaluate a GitHub repo before installing.")
    evaluate.add_argument("url", help="GitHub repo URL to evaluate.")

    anti_rec = sub.add_parser("anti-recommend", help="Full evaluation with anti-recommendation alternatives.")
    anti_rec.add_argument("url", help="GitHub repo URL to evaluate.")

    recommend_cmd = sub.add_parser("recommend", help="Smart recommendations based on usage patterns.")
    recommend_cmd.add_argument("--days", type=int, default=7, help="Lookback window in days (default: 7).")
    recommend_cmd.add_argument("--domain", type=str, help="Filter recommendations to a specific domain.")

    index_cmd = sub.add_parser("index", help="Scan installed items and backfill fingerprint data.")

    overlap_cmd = sub.add_parser("overlap", help="Detect functional overlap between tools.")
    overlap_cmd.add_argument("url", nargs="?", help="GitHub URL to compare against installed items.")

    audit_cmd = sub.add_parser("audit-skills", help="Audit local Claude/Codex/Hermes/Marvis/WorkBuddy skills and suggest consolidation.")
    audit_cmd.add_argument("--no-write", action="store_true", help="Run the audit without writing report files.")

    return parser


def print_report(info: RepoInfo) -> None:
    print(f"Name:      {info.name}")
    print(f"Category:  {info.category} ({CATEGORY_LABELS[info.category]})")
    print(f"Domain:    {info.domain}")
    print(f"Summary:   {info.summary}")
    print(f"Source:    {info.source}")
    print(f"Target:    {info.target_dir}")
    print(f"Status:    {'already installed' if info.already_installed else 'ready'}")
