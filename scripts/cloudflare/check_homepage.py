"""Compare public HTML while allowing Cloudflare's single known analytics insertion."""
from pathlib import Path
import os
import re
import sys
from urllib.error import URLError
from urllib.request import Request, urlopen

BEACON = re.compile(
    rb'''<script type="module" src="https://static\.cloudflareinsights\.com/beacon\.min\.js/v[a-f0-9]+" '''
    rb'''integrity="sha512-[A-Za-z0-9+/=]+" data-cf-beacon='\{"version":"[0-9.]+","token":"[a-f0-9]{32}",'''
    rb'''"r":1,"spa":2\}' crossorigin="anonymous"></script>'''
)


def matches(reference, live):
    if reference == live:
        return True
    insertion = BEACON.search(live)
    if insertion is None or BEACON.search(live, insertion.end()) is not None:
        return False
    tail = live[insertion.end():]
    for separator in (b"", b"\n"):
        if tail.startswith(separator + b"</body>") and live[:insertion.start()] + tail[len(separator):] == reference:
            return True
    return False


def live_matches(site, run):
    def read(path, limit):
        url = f"https://www.toppymicros.com/{path}?run={run}"
        req = Request(url, headers={"Accept-Encoding": "identity", "User-Agent": "Toppy-publication-check"})
        with urlopen(req, timeout=12) as response:
            if response.status != 200 or response.geturl() != url:
                raise ValueError("Unexpected public URL or HTTP status")
            return response.read(limit + 1)

    published = ".well-known/toppy-publication.json"
    record = (site / published).read_bytes()
    home = (site / "index.html").read_bytes()
    try:
        return read(published, len(record)) == record and matches(home, read("", len(home) + 4096))
    except (OSError, URLError, ValueError):
        return False


if __name__ == "__main__":
    raise SystemExit(0 if live_matches(Path(sys.argv[1]), os.environ["GITHUB_RUN_ID"]) else 1)
