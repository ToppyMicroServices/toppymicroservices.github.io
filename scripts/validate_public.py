"""Offline checks for HTML structure, internal references and published assets."""
from __future__ import annotations

import posixpath
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/cloudflare"))
from build import home_files

VOID = set("area base br col embed hr img input link meta param source track wbr".split())
ORIGIN = "https://www.toppymicros.com/"
HOSTS = {"www.toppymicros.com", "toppymicros.com"}
URLS = {"href", "src", "poster", "action", "formaction"}
CSS_URL = re.compile(r"""url\(\s*['"]?([^'")\s]+)['"]?\s*\)""", re.I)
# Separate publications have independent inputs. Match a complete path component.
PROJECTS = {"DMARC4all", "Kanariya-site", "mta-sts.toppymicros.com",
            "agents-secure-binding", "2025_11_Thermo_Credit"}


class Document(HTMLParser):
    def __init__(self, name, text):
        super().__init__()
        self.name = name
        self.tags = []
        self.links = []
        self.ids = set()
        self.stack = []
        self.errors = []
        self.feed(text)
        self.close()
        if self.stack:
            self.fail("unclosed " + ", ".join(self.stack))
        for tag in ("html", "head", "title", "body"):
            if self.tags.count(tag) != 1:
                self.fail(f"expected one {tag} element")

    def fail(self, detail):
        self.errors.append(f"{self.name}:{self.getpos()[0]}: {detail}")

    def handle_starttag(self, tag, attrs):
        if tag != "title" or self.stack == ["html", "head"]:
            self.tags.append(tag)
        if tag == "p" and self.stack and self.stack[-1] == "p":
            self.fail("paragraph inside paragraph")
        if tag not in VOID:
            self.stack.append(tag)
        names = set()
        for key, raw in attrs:
            if key in names:
                self.fail(f"duplicate {key} on {tag}")
            names.add(key)
            if key == "id" or (tag == "a" and key == "name"):
                if key == "id" and (not raw or raw in self.ids):
                    self.fail(f"empty or duplicate id {raw!r}")
                self.ids.add(raw)
            if key in URLS and raw:
                self.links.append((self.getpos()[0], raw))
            if key == "style" and raw:
                self.css(raw)
            if key == "srcset" and raw and not raw.startswith("data:"):
                self.links.extend((self.getpos()[0], x.split()[0]) for x in raw.split(",") if x.strip())

    def css(self, text):
        for value in CSS_URL.findall(re.sub(r"/\*.*?\*/", "", text, flags=re.S)):
            if not value.startswith("#"):
                self.links.append((self.getpos()[0], value))

    def handle_data(self, data):
        if self.stack and self.stack[-1] == "style":
            self.css(data)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            if "svg" not in self.stack and "math" not in self.stack:
                self.fail(f"self-closing HTML element {tag}")
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.fail(f"unexpected </{tag}>, open {self.stack[-3:]}")
            if tag not in self.stack:
                return
            while self.stack[-1] != tag:
                self.stack.pop()
        self.stack.pop()


def internal(source, raw):
    value = urlsplit(urljoin(ORIGIN+source, raw.strip()))
    if value.scheme not in ("http", "https") or value.hostname not in HOSTS:
        return None
    path = unquote(value.path, errors="strict")
    name = posixpath.normpath("/"+path.lstrip("/")).lstrip("/")
    if path.endswith("/") or not name:
        name = posixpath.join(name, "index.html")
    if name.split("/")[0] in PROJECTS and "/" in name:
        return None
    return name, unquote(value.fragment, errors="strict")


def validate(files):
    # files maps deployed paths to local Paths, never to arbitrary checkout paths.
    pages, refs, errors = {}, [], []
    for name, path in files.items():
        if name == "google4386f603eb3252c6.html":
            if path.read_text().strip() != f"google-site-verification: {name}":
                errors.append(f"{name}: invalid ownership file")
            continue
        if name.endswith(".html"):
            parsed = Document(name, path.read_text(encoding="utf-8"))
            pages[name] = parsed.ids
            errors.extend(parsed.errors)
            refs.extend((name, line, raw) for line, raw in parsed.links)
        if name.endswith(".css"):
            text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
            refs.extend((name, text.count("\n", 0, m.start())+1, m[1])
                        for m in CSS_URL.finditer(text) if not m[1].startswith("#"))
    for source, line, raw in refs:
        try:
            target = internal(source, raw)
        except ValueError:
            errors.append(f"{source}:{line}: malformed URL {raw!r}")
            continue
        if target is None:
            continue
        name, fragment = target
        if name not in files:
            for candidate in (name+".html", name+"/index.html"):
                if candidate in files:
                    name = candidate
                    break
            else:
                errors.append(f"{source}:{line}: unpublished file {name}")
                continue
        if fragment and name in pages and fragment not in pages[name] and fragment.lower() != "top":
            errors.append(f"{source}:{line}: missing fragment {name}#{fragment}")
    return errors


def check():
    return validate(dict(home_files(ROOT)))


if __name__ == "__main__":
    issues = check()
    if issues:
        print("\n".join(issues), file=sys.stderr)
        sys.exit(1)
    print("Public HTML, internal links, fragments and static assets passed.")
