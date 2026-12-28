"""Build the complete www site from a checkout and verified public releases."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlsplit

from search_pages import prepare_search_pages
from sources import APT, ORG, REPORT, TOOLS, apt, deployed_state, report, safe_path, sha

PUBLIC_DIRS = {"assets", "education", "ai", "products", "yolozu"}
PUBLIC_SUFFIXES = {".html", ".css", ".js", ".json", ".ico", ".png", ".svg", ".txt", ".xml", ".bib"}
EXTRA = {"education/quiz.webmanifest", ".well-known/security.txt", "yolozu/docs/agents.md", "yolozu/docs/start.md"}
MAX_STATIC = 25 * 1024 * 1024


def home_files(root):
    candidates = [p for p in root.iterdir() if p.is_file()]
    for name in PUBLIC_DIRS | {".well-known"}:
        candidates.extend((root / name).rglob("*"))
    for p in sorted(candidates):
        if p.is_symlink():
            raise ValueError(f"Refusing symbolic link: {p}")
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if rel.as_posix() not in EXTRA:
            if any(s.startswith(".") for s in rel.parts):
                continue
            if p.suffix not in PUBLIC_SUFFIXES and not (rel.parts[0] == "ai" and p.suffix == ".md"):
                continue
        yield rel.as_posix(), p


def assemble(root, output, apt_site, study, metadata, releases):
    # Only these entries become part of the site's origin code or routing.
    static = {}
    large = {}
    for prefix, entries in (
        ("", home_files(root)),
        (APT + "/", ((p.relative_to(apt_site).as_posix(), p) for p in sorted(apt_site.rglob("*")) if p.is_file())),
        (REPORT + "/", ((p.relative_to(study).as_posix(), p) for p in sorted(study.rglob("*")) if p.is_file())),
    ):
        for name, f in entries:
            safe_path(name)
            rel = prefix + name
            if f.is_symlink() or rel in static or "/" + rel in large:
                raise ValueError(f"Unexpected duplicate or linked file: {rel}")
            size = f.stat().st_size
            digest = sha(f.read_bytes())
            if prefix == REPORT + "/" and digest != metadata["report"]["files"][name]:
                raise ValueError(f"Changed research artifact: {rel}")
            if prefix == APT + "/" and name != "publication.json" and digest != metadata["apt"]["files"][name]:
                raise ValueError(f"Changed signed distribution file: {rel}")
            if size <= MAX_STATIC:
                dest = output / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dest)
                static[rel] = digest
                continue
            if not (prefix == APT + "/" and name.startswith("apt/pool/main/a/asb/") and name.endswith(".deb")):
                raise ValueError(f"File exceeds the supported Pages limit: {rel}")
            asset = releases.get("sha256:" + digest)
            if not asset or asset["size"] != size:
                raise ValueError("Missing official release with the signed package digest: " + rel)
            url = asset["browser_download_url"]
            parts = urlsplit(url)
            if (parts.scheme, parts.netloc) != ("https", "github.com") or not parts.path.startswith(f"/{ORG}/{APT}/releases/download/"):
                raise ValueError("Invalid package distribution URL")
            large["/" + rel] = url
    for name in ("index.html", "404.html", ".well-known/security.txt", "ai/index.html", "yolozu/index.html",
                 APT + "/asb.sources", APT + "/apt/dists/asb-preview/InRelease", REPORT + "/report.html"):
        if name not in static:
            raise ValueError("Missing site route " + name)
    search_headers = prepare_search_pages(output, static)
    controls = {name: (TOOLS / name).read_bytes() for name in ("_headers", "_routes.json")}
    controls["_headers"] += search_headers
    template = (TOOLS / "worker.js").read_text()
    if template.count("REPLACE_RELEASE_ASSETS") != 1:
        raise ValueError("Invalid large-asset Worker template")
    mapping = json.dumps(sorted(large.items()), separators=(",", ":"))
    controls["_worker.js"] = template.replace("REPLACE_RELEASE_ASSETS", mapping).encode()
    controls[".well-known/toppy-publication.json"] = (json.dumps(metadata, sort_keys=True) + "\n").encode()
    for name, data in controls.items():
        if name in static:
            raise ValueError(f"Public/control file collision: {name}")
        (output / name).write_bytes(data)
        static[name] = sha(data)
    inventory = {p.relative_to(output).as_posix(): sha(p.read_bytes()) for p in output.rglob("*") if p.is_file()}
    if inventory != static:
        raise ValueError("Final deploy directory differs from validated inputs")
    print(f"Validated {len(static)} static and control files and {len(large)} release-backed assets.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output directory")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise ValueError("Build output must be a new directory")
    root = TOOLS.parents[1]
    previous = deployed_state()
    home_commit = os.getenv("GITHUB_SHA")
    if home_commit is not None and not re.fullmatch(r"[0-9a-f]{40}", home_commit):
        raise ValueError("Invalid homepage revision")
    with tempfile.TemporaryDirectory(prefix="toppy-publish-", dir=output.parent) as tmp:
        work = Path(tmp)
        apt_site, study, result = (work / k for k in ("apt-site", "report-site", "result"))
        apt_metadata, assets = apt(apt_site, work, previous["apt"])
        report_metadata = report(study, previous["report"])
        result.mkdir()
        assemble(root, result, apt_site, study, {"schema": 1, "home_commit": home_commit, "apt": apt_metadata, "report": report_metadata}, assets)
        os.rename(result, output)


if __name__ == "__main__":
    main()
