"""Check the reviewed URL list and refresh dates only inside the build."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
import subprocess
from urllib.parse import quote
import xml.etree.ElementTree as ET

from validate_public import ORIGIN, ROOT, home_files

NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
EXCLUDED = {"google4386f603eb3252c6.html"}


class Robots(HTMLParser):
    def __init__(self):
        super().__init__()
        self.indexable = True

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        fields = {name: (value or "").lower() for name, value in attrs}
        if fields.get("name") == "robots":
            tokens = fields.get("content", "").replace(",", " ").split()
            if {"none", "noindex"}.intersection(tokens):
                self.indexable = False


def locations(files):
    result = {}
    for name, path in files:
        if name in EXCLUDED or not name.endswith(".html"):
            continue
        parser = Robots()
        parser.feed(path.read_text(encoding="utf-8"))
        parser.close()
        if not parser.indexable:
            continue
        slug = name[:-len("index.html")] if name.split("/")[-1] == "index.html" else name
        url = ORIGIN + quote(slug, safe="/")
        if url in result:
            raise ValueError(f"Duplicate URL {url}")
        result[url] = name
    return result


def check(xml, pages):
    root = ET.fromstring(xml)
    if root.tag != f"{{{NS}}}urlset":
        raise ValueError("Expected a sitemap urlset")
    urls = []
    for entry in root:
        locs = entry.findall(f"{{{NS}}}loc")
        if entry.tag != f"{{{NS}}}url" or len(locs) != 1 or not locs[0].text:
            raise ValueError("Expected one location per URL")
        urls.append(locs[0].text)
    if not pages or len(set(urls)) != len(urls):
        raise ValueError("Empty site or duplicate sitemap entry")
    if set(urls) != set(pages):
        raise ValueError(f"Missing {sorted(set(pages)-set(urls))}, unexpected {sorted(set(urls)-set(pages))}")


def render(pages, modified):
    root = ET.Element("urlset", xmlns=NS)
    for url in sorted(pages):
        node = ET.SubElement(root, "url")
        ET.SubElement(node, "loc").text = url
        stamp = modified(pages[url])
        if stamp:
            ET.SubElement(node, "lastmod").text = stamp
    ET.indent(root, space="")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="compare the tracked URL list")
    mode.add_argument("--write", action="store_true", help="generate the XML in this checkout")
    args = parser.parse_args()
    pages = locations(home_files(ROOT))
    target = ROOT / "sitemap.xml"
    if args.write:
        # A shallow boundary reports false modification dates for untouched pages.
        shallow = git("rev-parse", "--is-shallow-repository") == "true"
        data = render(pages, lambda name: "" if shallow else git("log", "-1", "--format=%cI", "--", name))
        check(data, pages)
        target.write_bytes(data)
    check(target.read_bytes(), pages)
    print(f"Verified {len(pages)} published locations")


if __name__ == "__main__":
    main()
