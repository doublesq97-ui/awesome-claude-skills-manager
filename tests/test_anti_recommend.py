from __future__ import annotations

import unittest

from awesome_catalogs.anti_recommend import get_detailed_overlaps


class GetDetailedOverlapsTests(unittest.TestCase):
    def setUp(self):
        self.items = {
            "design": {
                "name": "design", "domain": "Design",
                "keywords": ["design", "logo", "color", "brand"],
                "output_formats": ["svg", "png"],
                "description": "Brand design and logo generation",
                "last_used_at": "2026-05-15T00:00:00+08:00", "times_used": 5,
            },
            "slides": {
                "name": "slides", "domain": "Design",
                "keywords": ["slide", "ppt", "presentation"],
                "output_formats": ["html"],
                "description": "HTML presentation slides",
                "last_used_at": None, "times_used": 0,
            },
            "redbook": {
                "name": "redbook", "domain": "Social Media",
                "keywords": ["social", "redbook", "xiaohongshu"],
                "output_formats": [],
                "description": "Xiaohongshu social media tool",
                "last_used_at": "2026-05-20T00:00:00+08:00", "times_used": 10,
            },
        }
        self.overlap_results = [
            ("design", 0.65),
            ("slides", 0.35),
            ("redbook", 0.05),
        ]

    def test_returns_overlapping_items(self):
        result = get_detailed_overlaps(self.items, self.overlap_results)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["name"], "design")

    def test_sorted_by_score_descending(self):
        result = get_detailed_overlaps(self.items, self.overlap_results)
        scores = [r["overlap_score"] for r in result]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_respects_min_score_threshold(self):
        result = get_detailed_overlaps(self.items, self.overlap_results, min_score=0.4)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["name"], "design")

    def test_includes_usage_data(self):
        result = get_detailed_overlaps(self.items, self.overlap_results)
        design = result[0]
        self.assertIn("usage_score", design)
        self.assertIn("usage_bar", design)
        self.assertIn("times_used", design)
        self.assertIn("overlap_level", design)

    def test_handles_empty_results(self):
        result = get_detailed_overlaps(self.items, [])
        self.assertEqual(result, [])

    def test_handles_missing_item(self):
        results = [("nonexistent", 0.8)]
        result = get_detailed_overlaps(self.items, results)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["description"], "无描述")
