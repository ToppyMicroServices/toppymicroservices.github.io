"""Cover URL review and the publication race independently of network access."""
from pathlib import Path
import tempfile
import unittest

import site_sitemap as sm


class SitemapTests(unittest.TestCase):
    def test_checked_in_locations_match_public_html(self):
        sm.check((sm.ROOT / "sitemap.xml").read_bytes(), sm.locations(sm.home_files(sm.ROOT)))

    def test_directories_noindex_escaping_and_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            files = []
            for name, meta in [
                ("index.html", ""), ("foo/index.html", ""), ("foo/a b.html", ""),
                ("foo/myindex.html", ""), ("unused.html", '<meta content="follow,NOINDEX" name="Robots">'),
                ("hidden.html", '<META NAME=robots CONTENT=none>'),
                ("google4386f603eb3252c6.html", ""), ("asset.txt", ""),
            ]:
                path = Path(temp) / name
                path.parent.mkdir(exist_ok=True)
                path.write_text(meta, encoding="utf-8")
                files.append((name, path))
            pages = sm.locations(files)
            self.assertEqual(set(pages), {sm.ORIGIN+s for s in ("", "foo/", "foo/a%20b.html", "foo/myindex.html")})
            full = sm.render(pages, lambda _: "2026-01-02T03:04:05+00:00")
            shallow = sm.render(pages, lambda _: "")
            self.assertEqual(full.count(b"<lastmod>"), 4)
            self.assertNotIn(b"lastmod", shallow)
            for contents in (full, shallow):
                sm.check(contents, pages)
            for invalid in (full.replace(b"myindex", b"other"),
                            full.replace(b"foo/myindex.html", b"foo/"),
                            full.replace(b"<loc>", b"<loc>extra</loc><loc>"),
                            b"<urlset/>"):
                with self.assertRaises(ValueError):
                    sm.check(invalid, pages)

    def test_no_push_racing_the_publication(self):
        workflows = sm.ROOT / ".github/workflows"
        job = (workflows/"sitemap.yml").read_text(encoding="utf-8")
        self.assertIn("contents: read", job)
        for unexpected in ("contents: write", "git push", "git commit"):
            self.assertNotIn(unexpected, job)
        for name in ("static.yml", "cloudflare-pages.yml"):
            pipeline = (workflows/name).read_text(encoding="utf-8")
            self.assertIn("fetch-depth: 0", pipeline)
            self.assertLess(pipeline.index("unittest discover"), pipeline.index("site_sitemap.py --write"))
            self.assertLess(pipeline.index("site_sitemap.py --write"), pipeline.index("uses: actions/upload-"))
            self.assertIn("needs: build", pipeline)
            self.assertIn("github.ref == 'refs/heads/main'", pipeline)
        self.assertIn('test "$current" = "$GITHUB_SHA"', (workflows/"cloudflare-pages.yml").read_text())
