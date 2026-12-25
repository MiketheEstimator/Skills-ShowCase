"""Tests for original works (Black Cathedral & The Constant) integrated into the showcase."""
from __future__ import annotations

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
AUTHOR = "Michael Collopy"
FORBIDDEN_TERMS = (
    "subcontractor",
    "rfi",
    "cpm",
    "masterformat",
    "estimator",
    "trade routing",
    "live construction package",
)
EXTERNAL_SCHEMES = ("http://", "https://", "mailto:", "data:", "blob:", "javascript:")


class _RefParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for attr, val in attrs:
            if attr in {"href", "src", "data"} and val:
                self.refs.append(val.strip())


def _check_policy(testcase: unittest.TestCase, label: str, content: str) -> None:
    stripped = re.sub(r"data:[^\"'\s)]+", "data:STRIPPED", content).lower()
    for term in FORBIDDEN_TERMS:
        if term in {"rfi", "cpm"}:
            testcase.assertIsNone(re.search(rf"\b{re.escape(term)}\b", stripped), f"{label}: forbidden term {term}")
        else:
            testcase.assertNotIn(term, stripped, f"{label}: forbidden term {term}")
    testcase.assertNotIn("mikethe" + "esti" + "mator", stripped, label)
    testcase.assertNotIn("github.com/", stripped, label)


class WorksShowcaseTests(unittest.TestCase):
    def test_works_linked_from_index_and_readme(self) -> None:
        index_html = (ROOT / "index.html").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")

        self.assertIn('href="works/black-cathedral.html"', index_html)
        self.assertIn('href="works/the-constant.html"', index_html)
        self.assertIn('data-art="cathedral"', index_html)
        self.assertIn('data-art="constant"', index_html)
        self.assertIn('data-group="Works"', index_html)
        self.assertIn(">Works</button>", index_html)
        self.assertEqual(index_html.count("Original work · " + AUTHOR), 2)
        self.assertIsNotNone(re.search(r"<h2>Project library <span>9</span></h2>", index_html))

        self.assertIn("(works/black-cathedral.html)", readme)
        self.assertIn("(works/the-constant.html)", readme)
        self.assertIn(AUTHOR, readme)

    def test_black_cathedral_attribution_and_policy(self) -> None:
        path = ROOT / "works" / "black-cathedral.html"
        self.assertTrue(path.is_file())
        html = path.read_text(encoding="utf-8")

        self.assertIn(f"<title>Black Cathedral · {AUTHOR}</title>", html)
        self.assertIn(f'<meta name="author" content="{AUTHOR}">', html)
        self.assertIn(f"by {AUTHOR} · Lighting the candles", html)
        self.assertIn(f"by {AUTHOR} · A 2~IT Engine work", html)
        self.assertIn(f"By {AUTHOR} · A 2~IT Engine work.", html)
        self.assertIn(f"author: '{AUTHOR}'", html)
        self.assertIn('href="../index.html#showcase"', html)
        _check_policy(self, "works/black-cathedral.html", html)

    def test_the_constant_reader_page_links_and_policy(self) -> None:
        path = ROOT / "works" / "the-constant.html"
        self.assertTrue(path.is_file())
        html = path.read_text(encoding="utf-8")

        self.assertIn(f"<title>The Constant · {AUTHOR}</title>", html)
        self.assertIn(f'<meta name="author" content="{AUTHOR}">', html)
        self.assertIn(AUTHOR, html)
        self.assertIn('href="the-constant.pdf"', html)
        self.assertIn('data="the-constant.pdf"', html)
        _check_policy(self, "works/the-constant.html", html)

        parser = _RefParser()
        parser.feed(html)
        resolved_root = ROOT.resolve()
        for raw in parser.refs:
            if raw.lower().startswith(EXTERNAL_SCHEMES) or raw.startswith("#"):
                continue
            target_part = unquote(raw.split("#", 1)[0].split("?", 1)[0])
            target = (path.parent / target_part).resolve()
            self.assertTrue(target.is_relative_to(resolved_root), f"Ref escapes repo: {raw}")
            self.assertTrue(target.exists(), f"Missing ref target: {raw}")

    def test_the_constant_pdf_exists_and_is_attributed(self) -> None:
        pdf_path = ROOT / "works" / "the-constant.pdf"
        self.assertTrue(pdf_path.is_file())
        self.assertTrue(pdf_path.read_bytes().startswith(b"%PDF-"))

        try:
            from pypdf import PdfReader
        except ImportError:
            self.skipTest("pypdf not installed in stdlib-only test environment")

        reader = PdfReader(str(pdf_path))
        self.assertEqual(len(reader.pages), 294)
        self.assertEqual((reader.metadata or {}).get("/Author"), AUTHOR)
        page1_text = reader.pages[0].extract_text() or ""
        self.assertIn("T H E  C O N S T A N T", page1_text)
        self.assertIn(f"by {AUTHOR}", page1_text)

    def test_art_and_showcase_css_support_new_works(self) -> None:
        art_js = (ROOT / "assets" / "art.js").read_text(encoding="utf-8")
        showcase_css = (ROOT / "assets" / "showcase.css").read_text(encoding="utf-8")
        for key in ("cathedral", "constant"):
            self.assertIn(f"kind==='{key}'", art_js)
            self.assertIn(f".{key}{{--tint:", showcase_css)


if __name__ == "__main__":
    unittest.main()
