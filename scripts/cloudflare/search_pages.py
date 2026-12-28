"""Use the final Cloudflare Pages URLs in the production search metadata."""
import re
from html.parser import HTMLParser
from urllib.parse import quote, unquote
import xml.etree.ElementTree as ET

from sources import APT, REPORT, sha

ORIGIN = "https://www.toppymicros.com/"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
# Only these reviewed HTML pages from the two release artifacts are public search results.
RELEASE_PAGES = (f"{APT}/index.html", f"{REPORT}/index.html", f"{REPORT}/report.html")
ABSOLUTE_HTML = re.compile(r"""https://www\.toppymicros\.com/[\w./%~-]+\.html(?=["'?#<\s])""")


class CanonicalLink(HTMLParser):
    def __init__(self):
        super().__init__()
        self.present = False

    def handle_starttag(self, tag, attrs):
        if tag == "link" and "canonical" in (dict(attrs).get("rel") or "").lower().split():
            self.present = True


def prepare_search_pages(output, static):
    """Preserve verified release bytes; return production-only HTTP header rules."""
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
    # The research artifact may publish identical index.html and report.html.
    # Prefer /report (the dashboard linked from the public site) only if the
    # verified digests match and upstream has not declared an HTML canonical.
    report_index = f"{REPORT}/index.html"
    report_page = f"{REPORT}/report.html"
    duplicate_report = (
        report_index in static and report_page in static
        and static[report_index] == static[report_page]
    )
    headers = b""
    if duplicate_report:
        parser = CanonicalLink()
        parser.feed((output / report_page).read_text(encoding="utf-8"))
        parser.close()
        if parser.present:
            duplicate_report = False
        else:
            canonical = ORIGIN + f"{REPORT}/report"
            # Path rules on the www host only; preview noindex is untouched.
            headers = "".join(
                f"\n{url}\n  Link: <{canonical}>; rel=\"canonical\"\n"
                for url in (ORIGIN + f"{REPORT}/", canonical)
            ).encode("utf-8")

    for name in (*RELEASE_PAGES, *monthly):
        if duplicate_report and name == report_index:
            continue
        if name in static:
            url = ORIGIN + quote(name.removesuffix("index.html").removesuffix(".html"))
            add(url)
            entry = ET.SubElement(doc, f"{{{NS}}}url")
            ET.SubElement(entry, f"{{{NS}}}loc").text = url

    ET.register_namespace("", NS)
    ET.indent(doc)
    replace("sitemap.xml", ET.tostring(doc, encoding="utf-8", xml_declaration=True) + b"\n")
    return headers
