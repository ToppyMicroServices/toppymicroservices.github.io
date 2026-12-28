from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).parent / "cloudflare"))
from search_pages import APT, NS, ORIGIN, REPORT, prepare_search_pages, sha
from build import assemble


class ProductionSearchTests(unittest.TestCase):
    def test_production_urls_and_hashes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {
                "sitemap.xml": (f'<urlset xmlns="{NS}"><url><loc>{ORIGIN}</loc></url>'
                                f'<url><loc>{ORIGIN}a.html</loc><lastmod>2026-07-01</lastmod></url></urlset>'),
                "index.html": f'<a href="{ORIGIN}a.html?q=2#part"><a href="{ORIGIN}other.html">',
                "a.html": f'<link rel="canonical" href="{ORIGIN}a.html">',
                "yolozu/docs/sitemap.xml": f"<loc>{ORIGIN}a.html</loc>",
                f"{APT}/index.html": "release",
                f"{REPORT}/report.html": f"{ORIGIN}a.html",
                f"{REPORT}/2025-12/index.html": "monthly",
                f"{REPORT}/private/index.html": "excluded",
            }
            for name, data in files.items():
                (root / name).parent.mkdir(exist_ok=True, parents=True)
                (root / name).write_text(data)
            static = {k: sha(v.encode()) for k, v in files.items()}
            prepare_search_pages(root, static)
            xml = ET.parse(root / "sitemap.xml")
            self.assertEqual([loc.text for loc in xml.iter(f"{{{NS}}}loc")],
                             [ORIGIN, ORIGIN+"a", ORIGIN+APT+"/", ORIGIN+REPORT+"/report",
                              ORIGIN+REPORT+"/2025-12/"])
            self.assertEqual(xml.findtext(".//{*}lastmod"), "2026-07-01")
            self.assertIn(f'"{ORIGIN}a"', (root / "a.html").read_text())
            self.assertIn("a?q=2#part", (root / "index.html").read_text())
            self.assertIn("other.html", (root / "index.html").read_text())
            self.assertEqual((root / "yolozu/docs/sitemap.xml").read_text(), f"<loc>{ORIGIN}a</loc>")
            self.assertEqual((root / REPORT / "report.html").read_text(), f"{ORIGIN}a.html")
            self.assertEqual(static, {k: sha((root / k).read_bytes()) for k in files})

    def test_identical_research_alias_is_not_a_second_sitemap_location(self):
        self.check_report_alias("same dashboard", "same dashboard", True)

    def test_distinct_research_pages_remain_separately_listed(self):
        self.check_report_alias("landing page", "dashboard", False)

    def test_upstream_canonical_is_not_overridden(self):
        doc = f'<link rel="canonical" href="{ORIGIN}{REPORT}/">'
        self.check_report_alias(doc, doc, False)

    def check_report_alias(self, index, report, deduplicated):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {
                "sitemap.xml": f'<urlset xmlns="{NS}"><url><loc>{ORIGIN}</loc></url></urlset>',
                "index.html": "home",
                f"{REPORT}/index.html": index,
                f"{REPORT}/report.html": report,
                f"{REPORT}/2025-12/index.html": "monthly",
            }
            for name, data in files.items():
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text(data)
            static = {name: sha(data.encode()) for name, data in files.items()}
            headers = prepare_search_pages(root, static).decode()
            urls = [loc.text for loc in ET.parse(root / "sitemap.xml").iter(f"{{{NS}}}loc")]
            canonical = f"{ORIGIN}{REPORT}/report"
            self.assertIn(canonical, urls)
            self.assertIn(f"{ORIGIN}{REPORT}/2025-12/", urls)
            if deduplicated:
                self.assertNotIn(f"{ORIGIN}{REPORT}/", urls)
                self.assertEqual(headers.strip().splitlines(), [
                    f"{ORIGIN}{REPORT}/", f'  Link: <{canonical}>; rel="canonical"',
                    "", canonical, f'  Link: <{canonical}>; rel="canonical"',
                ])
            else:
                self.assertIn(f"{ORIGIN}{REPORT}/", urls)
                self.assertEqual(headers, "")
            for name in files:
                self.assertEqual(static[name], sha((root / name).read_bytes()))
                if name.startswith(f"{REPORT}/"):
                    self.assertEqual((root / name).read_text(), files[name])

    def test_assembled_site_emits_header_without_modifying_release_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root, output, apt, study = [base / name for name in ("home", "output", "apt", "study")]
            for directory in (root, output, apt, study):
                directory.mkdir()
            home = {
                "index.html": "home",
                "404.html": "not found",
                ".well-known/security.txt": "security",
                "ai/index.html": "AI",
                "yolozu/index.html": "YOLOZU",
                "sitemap.xml": f'<urlset xmlns="{NS}"><url><loc>{ORIGIN}</loc></url></urlset>',
            }
            apt_files = {"index.html": "APT", "asb.sources": "sources", "apt/dists/asb-preview/InRelease": "signed"}
            study_files = {"index.html": "same dashboard", "report.html": "same dashboard"}
            for directory, files in ((root, home), (apt, apt_files), (study, study_files)):
                for name, data in files.items():
                    target = directory / name
                    target.parent.mkdir(exist_ok=True, parents=True)
                    target.write_text(data)
            metadata = {
                "report": {"files": {name: sha(data.encode()) for name, data in study_files.items()}},
                "apt": {"files": {name: sha(data.encode()) for name, data in apt_files.items()}},
            }
            assemble(root, output, apt, study, metadata, {})
            headers = (output / "_headers").read_text()
            self.assertIn(f'{ORIGIN}{REPORT}/\n  Link: <{ORIGIN}{REPORT}/report>; rel="canonical"', headers)
            self.assertIn("https://:project.pages.dev/*\n  X-Robots-Tag: noindex", headers)
            locations = [loc.text for loc in ET.parse(output / "sitemap.xml").iter(f"{{{NS}}}loc")]
            self.assertNotIn(f"{ORIGIN}{REPORT}/", locations)
            self.assertIn(f"{ORIGIN}{REPORT}/report", locations)
            for prefix, files in ((APT, apt_files), (REPORT, study_files)):
                for name, data in files.items():
                    self.assertEqual((output / prefix / name).read_text(), data)
