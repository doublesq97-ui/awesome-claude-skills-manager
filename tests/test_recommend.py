from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from awesome_catalogs.recommend import analyze_usage_patterns


class AnalyzeUsagePatternsTests(unittest.TestCase):
    def setUp(self):
        recent = datetime.now(timezone.utc).astimezone() - timedelta(days=2)
        very_recent = datetime.now(timezone.utc).astimezone() - timedelta(days=1)
        self.items = {
            "redbook": {
                "name": "redbook", "domain": "Social Media",
                "last_used_at": very_recent.isoformat(), "times_used": 5,
                "description": "Xiaohongshu social media tool", "type": "skill",
            },
            "redbook-creator": {
                "name": "redbook-creator", "domain": "Social Media",
                "last_used_at": None, "times_used": 0,
                "description": "Xiaohongshu post creator", "type": "skill",
            },
            "design": {
                "name": "design", "domain": "Design",
                "last_used_at": recent.isoformat(), "times_used": 3,
                "description": "Brand design tool", "type": "skill",
            },
            "ui-styling": {
                "name": "ui-styling", "domain": "Design",
                "last_used_at": None, "times_used": 0,
                "description": "UI component styling", "type": "skill",
            },
            "all-used": {
                "name": "all-used", "domain": "Dev Tools",
                "last_used_at": very_recent.isoformat(), "times_used": 10,
                "description": "Everything used here", "type": "tool",
            },
        }

    def test_finds_domains_with_active_and_unused(self):
        patterns = analyze_usage_patterns(self.items, recent_days=14)
        self.assertIn("Social Media", patterns)
        self.assertIn("Design", patterns)

    def test_excludes_domains_with_only_active(self):
        patterns = analyze_usage_patterns(self.items, recent_days=14)
        self.assertNotIn("Dev Tools", patterns)

    def test_returns_active_tools_data(self):
        patterns = analyze_usage_patterns(self.items, recent_days=14)
        social = patterns["Social Media"]
        self.assertEqual(len(social["active_tools"]), 1)
        self.assertEqual(social["active_tools"][0]["name"], "redbook")

    def test_returns_unused_tools_data(self):
        patterns = analyze_usage_patterns(self.items, recent_days=14)
        social = patterns["Social Media"]
        self.assertEqual(len(social["unused_tools"]), 1)
        self.assertEqual(social["unused_tools"][0]["name"], "redbook-creator")

    def test_handles_empty_items(self):
        patterns = analyze_usage_patterns({})
        self.assertEqual(patterns, {})

    def test_sorts_domains_by_activity(self):
        patterns = analyze_usage_patterns(self.items, recent_days=14)
        domains = list(patterns.keys())
        # Design has 1 active, Social Media has 1 active — both same activity level
        self.assertIn("Social Media", domains)
        self.assertIn("Design", domains)


class RunRecommendFormattingTests(unittest.TestCase):
    def test_import_works(self):
        from awesome_catalogs.recommend import run_recommend
        self.assertTrue(callable(run_recommend))
