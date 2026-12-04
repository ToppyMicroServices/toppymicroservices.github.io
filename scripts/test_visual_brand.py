"""Public brand and homepage visual-contract checks (no external network)."""
import unittest
from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[1]
PAGES = (
    "index.html", "agents-secure-binding.html", "news.html", "contact.html",
    "yolozu/index.html", "zk-license-demo.html", "zk-license-demo-en.html",
    "Economy_AI_ERA.html", "Economy_AI_ERA_ja.html",
)

class Markup(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.elements = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

class VisualBrandTests(unittest.TestCase):
    def test_shared_stylesheet(self):
        self.assertTrue((ROOT / "assets/brand.css").is_file())
        for path in PAGES:
            with self.subTest(path=path):
                html = (ROOT / path).read_text(encoding="utf-8")
                self.assertEqual(html.count('href="/assets/brand.css"'), 1)
                if path in ("contact.html", "yolozu/index.html"):
                    self.assertIn('class="toppy-adaptive"', html)

    def test_home_visual_hierarchy(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        tags = Markup(html).elements
        ids = {a["id"] for _, a in tags if "id" in a}
        primary = [a for t, a in tags if t == "a" and
                   {"btn", "primary"} <= set(a.get("class", "").split())]
        self.assertEqual(len(primary), 1)
        self.assertEqual(primary[0]["href"], "#work")
        self.assertIn("Conceptual ASB verification flow.", html)
        self.assertTrue({"flow-title", "flow-desc", "proof-caption"} <= ids)
        self.assertIn('aria-labelledby="flow-title flow-desc"', html)
        self.assertIn('href="/assets/home-visual.css"', html)
        self.assertIn("not an adopted standard.", html)
        self.assertIn("Closed-loop simulator planned.", html)
        self.assertIn("Available as a Python package.", html)
        self.assertNotIn("@import url('https://fonts.googleapis.com", html)

if __name__ == "__main__":
    unittest.main()
