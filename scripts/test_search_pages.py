from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).parent / "cloudflare"))
from search_pages import APT, NS, ORIGIN, REPORT, prepare_search_pages, sha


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
