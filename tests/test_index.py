from __future__ import annotations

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
        text = "A design tool for UI work with n8n automation and CLI scripting."
        result = extract_keywords(text)
        self.assertIn("design", result)
        self.assertIn("ui", result)
        self.assertIn("n8n", result)
        self.assertIn("automation", result)
        self.assertIn("cli", result)

    def test_respects_max_count(self) -> None:
        text = "design logo banner color palette ui ux slide ppt presentation brand style css social"
        result = extract_keywords(text, max_count=5)
        self.assertEqual(len(result), 5)
        # first 5 keywords in TOPIC_KEYWORDS order that appear
        self.assertEqual(result, ["design", "logo", "banner", "color", "palette"])

    def test_empty_text(self) -> None:
        self.assertEqual(extract_keywords(""), [])

    def test_no_matches(self) -> None:
        result = extract_keywords("xyzzy something completely unrelated")
        self.assertEqual(result, [])


class DetectOutputFormatsTests(unittest.TestCase):
    def test_detects_html(self) -> None:
        text = "This produces an HTML webpage with tailwind CSS styling."
        result = detect_output_formats(text)
        self.assertIn("html", result)

    def test_detects_multiple(self) -> None:
        text = "Output as HTML webpage with SVG vector graphics and PNG images."
        result = detect_output_formats(text)
        self.assertIn("html", result)
        self.assertIn("svg", result)
        self.assertIn("png", result)

    def test_detects_cli(self) -> None:
        text = "A command line tool for terminal-based automation."
        result = detect_output_formats(text)
        self.assertIn("cli", result)

    def test_detects_none(self) -> None:
        result = detect_output_formats("Some random text about nothing in particular.")
        self.assertEqual(result, [])


class ExtractDescriptionTests(unittest.TestCase):
    def test_extracts_first_paragraph(self) -> None:
        text = "# My Tool\n\nThis is a long enough description of the project for testing."
        result = extract_description(text)
        self.assertIn("This is a long enough description", result)

    def test_respects_max_len(self) -> None:
        text = "# Title\n\nThis is a very long description that is way over twenty characters long."
        result = extract_description(text, max_len=20)
        self.assertLessEqual(len(result), 20)
        self.assertGreater(len(result), 0)

    def test_empty_text(self) -> None:
        self.assertEqual(extract_description(""), "")

    def test_strips_italic_and_code(self) -> None:
        text = "# Title\n\nThis is a *starred* description with `backtick` code here."
        result = extract_description(text)
        self.assertNotIn("*", result)
        self.assertNotIn("`", result)
        self.assertIn("starred", result)
        self.assertIn("backtick", result)


class ReadItemFileTests(unittest.TestCase):
    def test_reads_skill_md_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            item_dir = Path(tmp)
            (item_dir / "SKILL.md").write_text("skill content")
            (item_dir / "README.md").write_text("readme content")
            result = read_item_file(item_dir)
            self.assertEqual(result, "skill content")

    def test_falls_back_to_readme(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            item_dir = Path(tmp)
            (item_dir / "README.md").write_text("readme content")
            result = read_item_file(item_dir)
            self.assertEqual(result, "readme content")

    def test_falls_back_to_readme_uppercase(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            item_dir = Path(tmp)
            (item_dir / "README.MD").write_text("uppercase readme")
            result = read_item_file(item_dir)
            self.assertEqual(result, "uppercase readme")

    def test_returns_empty_when_no_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            item_dir = Path(tmp)
            result = read_item_file(item_dir)
            self.assertEqual(result, "")


if __name__ == "__main__":
    unittest.main()
