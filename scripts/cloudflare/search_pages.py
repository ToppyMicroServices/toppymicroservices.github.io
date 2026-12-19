"""Use the final Cloudflare Pages URLs in the production search metadata."""
import re
from urllib.parse import quote, unquote
import xml.etree.ElementTree as ET

from sources import APT, REPORT, sha

ORIGIN = "https://www.toppymicros.com/"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
# Only these reviewed HTML pages from the two release artifacts are public search results.
RELEASE_PAGES = (f"{APT}/index.html", f"{REPORT}/index.html", f"{REPORT}/report.html")
ABSOLUTE_HTML = re.compile(r"""https://www\.toppymicros\.com/[\w./%~-]+\.html(?=["'?#<\s])""")


def prepare_search_pages(output, static):
    """Keep the GitHub mirror and the verified release files byte-for-byte intact."""
    def replace(name, data):
        if static[name] != sha(data):
            (output / name).write_bytes(data)
            static[name] = sha(data)

    doc = ET.parse(output / "sitemap.xml").getroot()
    pages = {}
    seen = set()

    def add(url):
        if not url.startswith(ORIGIN) or url in seen:
            raise ValueError(f"Unexpected or duplicate Pages URL: {url}")
        seen.add(url)

    for loc in doc.iter(f"{{{NS}}}loc"):
        source = loc.text
        name = unquote(source[len(ORIGIN):]) + ("index.html" if source.endswith("/") else "")
        if name not in static or name.startswith((APT + "/", REPORT + "/")):
            raise ValueError(f"Missing or invalid homepage path: {name}")
        loc.text = source.removesuffix(".html")
        add(loc.text)
        pages[source] = (loc.text, name)

    # Rewrite only links to known, reviewed pages. Preserve anchors and query strings.
    def final_url(match):
        url = match.group()
        return pages[url][0] if url in pages else url

    for name in [entry[1] for entry in pages.values()] + ["yolozu/docs/sitemap.xml"]:
        if name in static:
            before = (output / name).read_text(encoding="utf-8")
            replace(name, ABSOLUTE_HTML.sub(final_url, before).encode("utf-8"))

    # Monthly releases may add new archive pages. Never enumerate arbitrary uploads.
    monthly = sorted(name for name in static
                     if re.fullmatch(re.escape(REPORT) + r"/\d{4}-(?:0[1-9]|1[0-2])/index\.html", name))
    for name in (*RELEASE_PAGES, *monthly):
        if name in static:
            url = ORIGIN + quote(name.removesuffix("index.html").removesuffix(".html"))
            add(url)
            entry = ET.SubElement(doc, f"{{{NS}}}url")
            ET.SubElement(entry, f"{{{NS}}}loc").text = url

    ET.register_namespace("", NS)
    ET.indent(doc)
    replace("sitemap.xml", ET.tostring(doc, encoding="utf-8", xml_declaration=True) + b"\n")
