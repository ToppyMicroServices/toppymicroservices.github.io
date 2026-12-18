"""Both publishing pipelines run unittest discovery before packaging the site."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from quiz_policy_check import check_file
from rfc_quiz_audit import audit, RFC_FILE_RE
from validate_public import ROOT, check, validate


def page(content):
    return ('<!doctype html><html lang="en"><head><title>Fixture</title></head>'
            '<body>' + content + '</body></html>')


class PublicGate(unittest.TestCase):
    def test_all_public_pages(self):
        self.assertEqual(check(), [])

    def test_deploys_check_before_publishing(self):
        command = "python3 -m unittest discover -s scripts -p 'test_*.py'"
        for name, package in [("static.yml", "actions/upload-pages-artifact@"),
                              ("cloudflare-pages.yml", "actions/upload-artifact@")]:
            text = (ROOT/".github/workflows"/name).read_text()
            self.assertLess(text.index(command), text.index(package))
        self.assertIn("needs: build", (ROOT/".github/workflows/cloudflare-pages.yml").read_text())

    def test_incomplete_documents_and_unpublished_paths_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for broken, expected in [
                ("<details><p>A</details>", "unexpected </details>"),
                ('<p id="item"></p><p id="item"></p>', "duplicate id"),
                ('<a href="/not-shipped.html">Go</a>', "unpublished file"),
                ('<a href="https://www.toppymicros.com/x#missing">x</a>', "missing fragment"),
                ('<img src="bad.png">', "unpublished file"),
                ('<style>p{background:url(./bad.svg)}</style>', "unpublished file"),
            ]:
                target = root/"x.html"
                target.write_text(page(broken))
                with self.subTest(broken=broken):
                    self.assertIn(expected, "\n".join(validate({"x.html": target})))
            target.write_text(page('<svg><title>T</title></svg><p id="a"></p>'
                                   '<a href="/x?view=full#%61">Go</a>'
                                   '<a href="https://example.org/">External</a>'))
            self.assertEqual(validate({"x.html": target}), [])

    def test_rfc_corpus_and_strict_policy(self):
        errors, count, questions = audit(ROOT)
        self.assertEqual(errors, [])
        self.assertGreaterEqual(count, 70)
        self.assertGreaterEqual(questions, 612)
        sources = [p for p in (ROOT/"education").glob("quiz_rfc*.html")
                   if RFC_FILE_RE.fullmatch(p.name)]
        self.assertEqual(len(sources), count*2)
        for path in sources:
            with self.subTest(page=path.name):
                report = check_file(path)
                self.assertTrue(report.is_quiz)
                self.assertEqual(list(report.failures) + list(report.warnings), [])

    def test_japanese_rfc_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, expect in (("quiz_rfc8446_ja.html", True), ("quiz_k_terms_ja.html", False)):
                source = ROOT/"education/quiz_rfc8446_ja.html"
                path = Path(directory)/name
                path.write_text(source.read_text().replace('data-hint="', 'data-hint="句読点。', 1))
                self.assertEqual(any(r.code == "FAIL_RFC_JA_PUNCTUATION"
                                     for r in check_file(path).failures), expect)

    def test_equations_and_typefaces_do_not_depend_on_cdn(self):
        for name in ["theory.html", "Economy_AI_ERA.html", "Economy_AI_ERA_ja.html",
                     "assets/mai-economy.css", "assets/brand.css"]:
            text = (ROOT/name).read_text()
            for cdn in ("fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net"):
                self.assertNotIn(cdn, text)
        bundle = "assets/mathjax-3.2.2/tex-svg.js"
        self.assertIn(f'src="/{bundle}"', (ROOT/"theory.html").read_text())
        self.assertEqual(hashlib.sha256((ROOT/bundle).read_bytes()).hexdigest(),
                         "d4295dc33744836935c1399feece5159577b34c5c8ffb9f1c6324cd82e03a882")
        self.assertIn("Apache License", (ROOT/bundle).with_name("LICENSE.txt").read_text())
