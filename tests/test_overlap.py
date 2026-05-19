from __future__ import annotations

import unittest

from awesome_catalogs.overlap import (
    _strip_non_ascii,
    compute_overlap,
    domain_overlap,
    find_overlapping_pairs,
    format_overlap,
    jaccard,
    keyword_overlap,
    overlap_level,
    scenario_overlap,
)


class StripNonAsciiTests(unittest.TestCase):
    def test_removes_emoji_and_cjk(self) -> None:
        self.assertEqual(_strip_non_ascii("\U0001f3a8 Design"), "Design")

    def test_leaves_ascii_untouched(self) -> None:
        self.assertEqual(_strip_non_ascii("Dev Tools"), "Dev Tools")

    def test_empty_string(self) -> None:
        self.assertEqual(_strip_non_ascii(""), "")

    def test_only_non_ascii(self) -> None:
        self.assertEqual(_strip_non_ascii("\U0001f4e6\U0001f4be"), "")


class JaccardTests(unittest.TestCase):
    def test_identical_sets(self) -> None:
        self.assertEqual(jaccard({"a", "b"}, {"a", "b"}), 1.0)

    def test_disjoint_sets(self) -> None:
        self.assertEqual(jaccard({"a", "b"}, {"c", "d"}), 0.0)

    def test_partial_overlap(self) -> None:
        result = jaccard({"a", "b", "c"}, {"b", "c", "d"})
        self.assertAlmostEqual(result, 2 / 4)

    def test_both_empty(self) -> None:
        self.assertEqual(jaccard(set(), set()), 0.0)

    def test_one_empty(self) -> None:
        self.assertEqual(jaccard({"a"}, set()), 0.0)

    def test_single_element_match(self) -> None:
        self.assertEqual(jaccard({"x"}, {"x"}), 1.0)


class KeywordOverlapTests(unittest.TestCase):
    def test_delegates_to_jaccard(self) -> None:
        self.assertEqual(keyword_overlap(["a", "b"], ["a", "b"]), 1.0)

    def test_empty_lists(self) -> None:
        self.assertEqual(keyword_overlap([], []), 0.0)

    def test_partial_overlap(self) -> None:
        self.assertEqual(keyword_overlap(["a", "b"], ["b", "c"]), 1 / 3)

    def test_duplicates_deduplicated(self) -> None:
        self.assertEqual(keyword_overlap(["a", "a"], ["a"]), 1.0)


class DomainOverlapTests(unittest.TestCase):
    def test_same_domain(self) -> None:
        self.assertEqual(domain_overlap("Design", "Design"), 1.0)

    def test_different_domain(self) -> None:
        self.assertEqual(domain_overlap("Design", "Dev Tools"), 0.0)

    def test_matches_with_emoji_prefix(self) -> None:
        self.assertEqual(domain_overlap("\U0001f3a8 Design", "Design"), 1.0)

    def test_both_have_emoji_prefix(self) -> None:
        self.assertEqual(domain_overlap("\U0001f3a8 Design", "\U0001f3a8 Design"), 1.0)

    def test_different_emoji_same_base_matches(self) -> None:
        self.assertEqual(domain_overlap("\U0001f3a8 Design", "\U0001f4e6 Design"), 1.0)

    def test_empty_strings(self) -> None:
        self.assertEqual(domain_overlap("", ""), 1.0)

    def test_one_empty(self) -> None:
        self.assertEqual(domain_overlap("Design", ""), 0.0)


class FormatOverlapTests(unittest.TestCase):
    def test_identical_formats(self) -> None:
        self.assertEqual(format_overlap(["CLI", "Web"], ["CLI", "Web"]), 1.0)

    def test_disjoint_formats(self) -> None:
        self.assertEqual(format_overlap(["CLI"], ["Web"]), 0.0)

    def test_partial_overlap(self) -> None:
        self.assertEqual(format_overlap(["CLI", "API"], ["CLI", "Web"]), 1 / 3)

    def test_empty_lists(self) -> None:
        self.assertEqual(format_overlap([], []), 0.0)


class ScenarioOverlapTests(unittest.TestCase):
    def setUp(self) -> None:
        self.keywords = {"paste", "link", "classify", "catalog"}

    def test_all_keywords_present(self) -> None:
        score = scenario_overlap(
            "Paste a link to classify repos into a catalog.",
            "Paste any GitHub link into the catalog and auto-classify.",
            self.keywords,
        )
        self.assertEqual(score, 1.0)

    def test_no_shared_keywords(self) -> None:
        score = scenario_overlap(
            "Hello world foo bar",
            "Something completely unrelated",
            self.keywords,
        )
        self.assertEqual(score, 0.0)

    def test_partial_match(self) -> None:
        score = scenario_overlap(
            "Paste a link for classification",
            "Paste a link to build a catalog",
            self.keywords,
        )
        self.assertEqual(score, 2 / 4)

    def test_empty_keywords(self) -> None:
        self.assertEqual(scenario_overlap("desc a", "desc b", set()), 0.0)

    def test_empty_description(self) -> None:
        self.assertEqual(scenario_overlap("", "some desc", self.keywords), 0.0)

    def test_case_insensitive(self) -> None:
        score = scenario_overlap(
            "PASTE LINK CLASSIFY CATALOG",
            "paste link classify catalog",
            self.keywords,
        )
        self.assertEqual(score, 1.0)

    def test_keyword_as_substring(self) -> None:
        score = scenario_overlap(
            "pasted links classifying cataloged",
            "pasted links classifying cataloged",
            self.keywords,
        )
        self.assertEqual(score, 1.0)


class ComputeOverlapTests(unittest.TestCase):
    def setUp(self) -> None:
        self.kw_a = ["paste", "link", "classify"]
        self.kw_b = ["paste", "link", "catalog"]
        self.desc_a = "Paste a link and classify repos."
        self.desc_b = "Paste a link and catalog items."

    def test_returns_dict_with_expected_keys(self) -> None:
        result = compute_overlap(
            keywords_a=self.kw_a,
            keywords_b=self.kw_b,
            domain_a="Dev Tools",
            domain_b="Dev Tools",
            formats_a=["CLI"],
            formats_b=["Web"],
            desc_a=self.desc_a,
            desc_b=self.desc_b,
        )
        self.assertEqual(set(result.keys()), {"keyword_score", "domain_score", "format_score", "scenario_score", "total"})

    def test_scores_are_rounded_to_3_decimal_places(self) -> None:
        result = compute_overlap(
            keywords_a=["a", "b", "c"],
            keywords_b=["a"],
            domain_a="X",
            domain_b="Y",
            formats_a=["x"],
            formats_b=["y"],
            desc_a="z",
            desc_b="z",
        )
        for key in result:
            self.assertTrue(len(str(result[key]).split(".")[-1]) <= 3, f"{key} value has >3 decimal places: {result[key]}")

    def test_total_is_weighted_sum(self) -> None:
        result = compute_overlap(
            keywords_a=["paste"],
            keywords_b=["paste"],
            domain_a="Design",
            domain_b="Design",
            formats_a=["CLI"],
            formats_b=["CLI"],
            desc_a="paste link classify catalog",
            desc_b="paste link classify catalog",
        )
        expected = 1.0 * 0.40 + 1.0 * 0.25 + 1.0 * 0.20 + 1.0 * 0.15
        self.assertEqual(result["total"], round(expected, 3))

    def test_zero_total_when_all_disjoint(self) -> None:
        result = compute_overlap(
            keywords_a=["a"],
            keywords_b=["b"],
            domain_a="X",
            domain_b="Y",
            formats_a=["x"],
            formats_b=["y"],
            desc_a="hello",
            desc_b="world",
        )
        self.assertEqual(result["total"], 0.0)

    def test_total_weights_sum_to_1(self) -> None:
        result = compute_overlap(
            keywords_a=["a"],
            keywords_b=["a"],
            domain_a="D",
            domain_b="D",
            formats_a=["x"],
            formats_b=["x"],
            desc_a="a x",
            desc_b="a x",
        )
        expected = 1.0 * 0.40 + 1.0 * 0.25 + 1.0 * 0.20 + 1.0 * 0.15
        self.assertAlmostEqual(result["total"], expected)


class OverlapLevelTests(unittest.TestCase):
    def test_no_overlap_boundaries(self) -> None:
        self.assertEqual(overlap_level(0.0), "no overlap")
        self.assertEqual(overlap_level(0.2), "no overlap")

    def test_lightly_related_boundaries(self) -> None:
        self.assertEqual(overlap_level(0.21), "lightly related")
        self.assertEqual(overlap_level(0.4), "lightly related")

    def test_partial_overlap_boundaries(self) -> None:
        self.assertEqual(overlap_level(0.41), "partial overlap")
        self.assertEqual(overlap_level(0.6), "partial overlap")

    def test_high_overlap_boundaries(self) -> None:
        self.assertEqual(overlap_level(0.61), "high overlap")
        self.assertEqual(overlap_level(0.8), "high overlap")

    def test_near_duplicate_boundaries(self) -> None:
        self.assertEqual(overlap_level(0.81), "near duplicate")
        self.assertEqual(overlap_level(1.0), "near duplicate")


class FindOverlappingPairsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.item1 = {
            "name": "paste-classifier",
            "domain": "Dev Tools",
            "keywords": ["paste", "link", "classify"],
            "output_formats": ["CLI"],
            "description": "Paste a GitHub link and auto-classify repos.",
        }
        self.item2 = {
            "name": "repo-sorter",
            "domain": "Dev Tools",
            "keywords": ["sort", "repo", "organize"],
            "output_formats": ["CLI"],
            "description": "Organize repos by sorting them into folders.",
        }
        self.item3 = {
            "name": "link-catalog",
            "domain": "Dev Tools",
            "keywords": ["paste", "link", "catalog"],
            "output_formats": ["Web"],
            "description": "Paste a link to build a searchable catalog.",
        }

    def _make_items(self, *items: dict) -> dict:
        return {item["name"]: item for item in items}

    def test_returns_pairs_above_min_score(self) -> None:
        items = self._make_items(self.item1, self.item3, self.item2)
        results = find_overlapping_pairs(items, min_score=0.4)
        self.assertGreaterEqual(len(results), 1)
        for r in results:
            self.assertGreaterEqual(r["total"], 0.4)

    def test_pairs_sorted_by_total_descending(self) -> None:
        items = self._make_items(self.item1, self.item3, self.item2)
        results = find_overlapping_pairs(items)
        totals = [r["total"] for r in results]
        self.assertEqual(totals, sorted(totals, reverse=True))

    def test_no_pairs_below_high_min_score(self) -> None:
        items = self._make_items(self.item1, self.item3, self.item2)
        results = find_overlapping_pairs(items, min_score=0.95)
        self.assertEqual(results, [])

    def test_identical_items_produce_near_duplicate(self) -> None:
        items = self._make_items(self.item1, self.item1.copy())  # same content, different name
        # give second a different name so both are in the dict
        items["paste-classifier-2"] = dict(self.item1, name="paste-classifier-2")
        results = find_overlapping_pairs(items)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["total"], 1.0)

    def test_single_item_no_pairs(self) -> None:
        items = self._make_items(self.item1)
        results = find_overlapping_pairs(items)
        self.assertEqual(results, [])

    def test_pair_dict_has_expected_keys(self) -> None:
        items = self._make_items(self.item1, self.item3)
        results = find_overlapping_pairs(items)
        pair = results[0]
        for key in ("item_a", "item_b", "domain", "keyword_score", "domain_score", "format_score", "scenario_score", "total"):
            self.assertIn(key, pair)

    def test_different_domains_no_overlap(self) -> None:
        item_design = dict(self.item1, name="design-tool", domain="Design", keywords=["color", "font"])
        items = self._make_items(item_design, self.item2)
        results = find_overlapping_pairs(items, min_score=0.4)
        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()
