import json
import struct
import subprocess
import unittest

from render_quizzes import DATA, ROOT, pages, render
from validate_public import home_files


class QuizGeneratorTests(unittest.TestCase):
    def test_generated_pairs_and_both_indexes(self):
        generated = list(pages())
        self.assertGreaterEqual(len(generated), 4)
        for path, text in generated:
            with self.subTest(file=path.name):
                self.assertEqual(path.read_text(encoding="utf-8"), text)
                for hub in ("rfc_quizzes.html", "rfc_quizzes_ja.html"):
                    self.assertIn(path.name, (ROOT/"education"/hub).read_text(encoding="utf-8"))
                self.assertIn("/education/"+path.name, (ROOT/"sitemap.xml").read_text())
                self.assertIn('rel="manifest"', text)

    def test_content_is_text_and_invalid_options_are_rejected(self):
        doc = json.loads((DATA/"rfc8470.json").read_text())
        doc["en"]["subtitle"] = '</script><b>text</b>'
        doc["questions"][0]["en"]["hint"] = '"<b>untrusted</b>'
        result = render(doc, "en")
        self.assertNotIn("<b>", result)
        self.assertIn("&lt;b&gt;", result)
        doc["questions"][0]["answer"] = "z"
        with self.assertRaises(ValueError):
            render(doc, "en")

    def test_multiple_answers_and_bilingual_shape(self):
        doc = json.loads((DATA/"rfc8470.json").read_text())
        doc["related"] = [9110]
        question = doc["questions"][0]
        for lang in ("en", "ja"):
            question[lang]["choices"].pop()
            question[lang]["reasons"].pop()
        question["answer"] = "a,c"
        page = render(doc, "ja")
        self.assertIn('data-type="ms" data-answer="a,c"', page)
        self.assertEqual(page.count('type="checkbox" name="Q1"'), 3)
        self.assertIn("複数選択", page)
        self.assertIn("https://www.rfc-editor.org/rfc/rfc9110", page)
        for bad in ("", "b,a", "a,a", "a,b,c", "a,d", "a,"):
            question["answer"] = bad
            with self.assertRaises(ValueError):
                render(doc, "en")
        question["answer"] = "a"
        question["ja"]["choices"].append("別の選択肢")
        with self.assertRaises(ValueError):
            render(doc, "en")

    def test_manifest_and_published_assets(self):
        files = dict(home_files(ROOT))
        app = json.loads(files["education/quiz.webmanifest"].read_text())
        self.assertEqual(app["scope"], "/education/")
        self.assertIn(app["start_url"].lstrip("/"), files)
        self.assertEqual(app["display"], "standalone")
        self.assertEqual({i["sizes"] for i in app["icons"]}, {"192x192", "512x512"})
        for icon in app["icons"]:
            image = files["education/"+icon["src"]].read_bytes()
            self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
            expected = tuple(map(int, icon["sizes"].split("x")))
            self.assertEqual(struct.unpack(">II", image[16:24]), expected)
        self.assertIn("contentAuthoring", json.loads(files["manifest.json"].read_text()))
        self.assertIn("education/quiz-sw.js", files)

    def test_service_worker_behavior(self):
        subprocess.run(["node", "scripts/test-quiz-offline.cjs"], cwd=ROOT, check=True, timeout=30)
