import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "cloudflare"))
from build import home_files
from check_homepage import matches
from sources import safe_path


class PublicationTests(unittest.TestCase):
    def test_homepage_edge_transform(self):
        base = b"<html><body>www</body></html>"
        snippet = (b'<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js/v1234" '
                   b'integrity="sha512-YWI=" data-cf-beacon=\'{"version":"1.0","token":"'
                   + b"0" * 32 + b'","r":1,"spa":2}\' crossorigin="anonymous"></script>')
        self.assertTrue(matches(base, base))
        self.assertTrue(matches(base, base.replace(b"</body>", snippet + b"\n</body>")))
        self.assertFalse(matches(base, base.replace(b"</body>", snippet * 2 + b"</body>")))
        self.assertFalse(matches(base, base.replace(b"<body>", snippet + b"<body>")))
        self.assertFalse(matches(base, base.replace(b"www", b"changed" + snippet)))

    def test_public_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for file in ("index.html", "assets/brand.css", ".well-known/security.txt",
                         ".github/settings.json", ".beads/private.json", "scripts/control.js", ".env"):
                target = root / file
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch()
            self.assertEqual({name for name, _ in home_files(root)}, {"index.html", "assets/brand.css", ".well-known/security.txt"})
            (root / "assets/linked.js").symlink_to(root / "scripts/control.js")
            with self.assertRaises(ValueError):
                list(home_files(root))
        for name in ("../outside", "/absolute", "data/_worker.js", "_headers", "CNAME"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                safe_path(name)
