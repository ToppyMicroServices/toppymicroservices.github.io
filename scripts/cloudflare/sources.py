"""Fetch published inputs. A missing, expired or older input fails the build."""
import hashlib
import io
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

ORG = "ToppyMicroServices"
REPORT = "2025_11_Thermo_Credit"
APT = "agents-secure-binding"
PUBLISHED = "https://toppy-web-staging.pages.dev"
TOOLS = Path(__file__).resolve().parent
VERIFIER = "6e6acd55f3ae6f2b41a9cfb724ca5bdb60e70e83"
MAX_ARCHIVE = 512 * 1024 * 1024


class HTTPSRedirect(HTTPRedirectHandler):
    # Python 3.9 on macOS treats 308 as an error.
    http_error_308 = HTTPRedirectHandler.http_error_302

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise ValueError("Refusing a plaintext redirect")
        return super().redirect_request(req, fp, 302 if code == 308 else code, msg, headers, newurl)


def fetch(url, limit=MAX_ARCHIVE):
    request = Request(url, headers={"User-Agent": "Toppy-public-site-builder", "Accept-Encoding": "identity"})
    # urllib does not carry unredirected headers across redirects to storage.
    if urlsplit(url).netloc == "api.github.com" and os.getenv("GH_TOKEN"):
        request.add_unredirected_header("Authorization", "Bearer " + os.environ["GH_TOKEN"])
    with build_opener(HTTPSRedirect).open(request, timeout=75) as response:
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError("Response exceeds its size bound")
    return content


def metadata(url):
    return json.loads(fetch(url, 12 * 1024 * 1024))


def api(repo, suffix):
    return metadata(f"https://api.github.com/repos/{ORG}/{repo}/{suffix}")


def sha(content):
    return hashlib.sha256(content).hexdigest()


def safe_path(name):
    p = PurePosixPath(name)
    if not re.fullmatch(r"[a-zA-Z0-9_.~+/-]+", name) or p.is_absolute() or ".." in p.parts or str(p) != name:
        raise ValueError(f"Unsafe artifact path: {name!r}")
    if any(part in {"_worker.js", "_headers", "_routes.json", "_redirects", ".git", "CNAME"} for part in p.parts):
        raise ValueError(f"Unexpected Pages control file: {name!r}")
    return p


def baseline():
    return json.loads((TOOLS / "report-baseline.json").read_text())


def deployed_state():
    try:
        state = metadata(PUBLISHED + "/.well-known/toppy-publication.json")
    except HTTPError as e:
        if e.code != 404:
            raise
        live = metadata(f"{PUBLISHED}/{APT}/publication.json")
        if live.get("schema") != "asb.apt-pages/v1" or live["expires"] < 1798298567:
            raise ValueError("Previously verified APT publication is unavailable")
        return {"report": baseline(), "apt": live}
    if state.get("schema") != 1:
        raise ValueError("Unrecognized deployment provenance")
    return state


def report_deployment():
    for dep in api(REPORT, "deployments?environment=github-pages&per_page=15"):
        statuses = api(REPORT, f"deployments/{dep['id']}/statuses?per_page=5")
        if statuses and statuses[0]["state"] == "success":
            pattern = rf"https://github\.com/{ORG}/{REPORT}/actions/runs/(\d+)/job/\d+"
            run_id = re.fullmatch(pattern, statuses[0]["log_url"]).group(1)
            run = api(REPORT, f"actions/runs/{run_id}")
            if (run["head_branch"], run["head_sha"], run["conclusion"], run["path"]) != (
                "main", dep["sha"], "success", ".github/workflows/build-and-publish.yml"
            ):
                raise ValueError("Expected a successful official report publication from main")
            return dep, run_id
    raise ValueError("No successful report deployment found")


def unpack_report(data, dest):
    with ZipFile(io.BytesIO(data)) as archive:
        if archive.namelist() != ["artifact.tar"] or archive.infolist()[0].file_size > MAX_ARCHIVE:
            raise ValueError("Unexpected Pages artifact archive")
        with tarfile.open(fileobj=io.BytesIO(archive.read("artifact.tar"))) as tar:
            total = 0
            for item in tar:
                if item.isdir():
                    continue
                path = safe_path(item.name.removeprefix("./"))
                out = dest / path
                total += item.size
                if not item.isfile() or total > MAX_ARCHIVE or out.exists():
                    raise ValueError(f"Unexpected report member {path}")
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(tar.extractfile(item).read())


def recover_files(dest, files):
    def recover(item):
        name, digest = item
        path = safe_path(name)
        data = fetch(f"{PUBLISHED}/{REPORT}/{quote(name)}")
        if sha(data) != digest:
            raise ValueError(f"Previously published report mismatch: {name}")
        out = dest / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(recover, files.items()))


def report(dest, previous):
    dep, run_id = report_deployment()
    if dep["id"] < max(previous["deployment"], baseline()["deployment"]):
        raise ValueError("Refusing to roll back the published research report")
    dest.mkdir()
    if previous["deployment"] == dep["id"]:
        if previous["commit"] != dep["sha"]:
            raise ValueError("Report commit differs from the deployed release")
        recover_files(dest, previous["files"])
    else:
        if previous["commit"] != dep["sha"]:
            comparison = api(REPORT, f"compare/{previous['commit']}...{dep['sha']}")
            if comparison["status"] != "ahead":
                raise ValueError("Report source is not a descendant of the previous release")
        artifacts = api(REPORT, f"actions/runs/{run_id}/artifacts")["artifacts"]
        current = [a for a in artifacts if a["name"] == "github-pages" and not a["expired"]]
        if len(current) != 1:
            raise ValueError("New official report artifact is unavailable; preserve the current deployment")
        artifact = current[0]
        digest = artifact.get("digest", "")
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise ValueError("The upstream Actions artifact has no verifiable SHA-256")
        try:
            data = fetch(f"https://api.github.com/repos/{ORG}/{REPORT}/actions/artifacts/{artifact['id']}/zip")
        except HTTPError as e:
            if e.code not in (401, 403, 404):
                raise
            # Public transport fallback for repository-scoped GITHUB_TOKEN.
            # Its bytes have no authority: only the official GitHub digest is accepted.
            print("Reading the public artifact mirror; verifying against the official GitHub SHA-256.")
            data = fetch(f"https://nightly.link/{ORG}/{REPORT}/actions/runs/{run_id}/github-pages.zip")
        if "sha256:" + sha(data) != digest:
            raise ValueError("Upstream Actions ZIP digest mismatch")
        unpack_report(data, dest)
        # A monthly build may include only its own archive. Keep older published
        # monthly URLs byte-for-byte when the new source omits them.
        historical = {n: h for n, h in previous["files"].items()
                      if re.fullmatch(r"\d{4}-\d{2}/[\w.-]+", n) and not (dest / n).exists()}
        recover_files(dest, historical)
    files = {p.relative_to(dest).as_posix(): sha(p.read_bytes()) for p in sorted(dest.rglob("*")) if p.is_file()}
    # The publisher can add releases. Removing a supported public API requires review.
    if not set(baseline()["files"]) <= files.keys() or not set(previous["files"]) <= files.keys():
        raise ValueError("Required public report content disappeared")
    if files["index.html"] != files["report.html"] or (dest / "report.html").stat().st_size < 100000:
        raise ValueError("Incomplete research report")
    dates = {}
    for region, csv, size in (("jp", "indicators.csv", 500), ("eu", "indicators_eu.csv", 5000), ("us", "indicators_us.csv", 200)):
        record = json.loads((dest / f"api/v1/regions/{region}/latest.json").read_bytes())
        if (dest / csv).stat().st_size < size or record["region"] != region:
            raise ValueError(f"Missing {region} indicators")
        dates[region] = record["latest_date"]
        if date.fromisoformat(dates[region]) < date.fromisoformat(previous["latest_dates"][region]):
            raise ValueError(f"Research observations regressed for {region}")
    return {"deployment": dep["id"], "commit": dep["sha"], "files": files, "latest_dates": dates}


def apt(dest, work, previous):
    # Release order is not guaranteed by tag names. Select the latest published
    # signed distribution archive, then independently validate its contents.
    releases = []
    for page in range(1, 11):
        batch = api(APT, f"releases?per_page=100&page={page}")
        releases.extend(item for item in batch if not item["draft"])
        if len(batch) < 100:
            break
    else:
        raise ValueError("More releases than expected; review the source selection")
    archives = [(item["published_at"], asset) for item in releases if item["tag_name"].startswith("apt-preview-")
                for asset in item["assets"] if asset["name"] == "asb-apt-site.tar"]
    asset = max(archives, key=lambda candidate: candidate[0])[1]
    raw = fetch(asset["browser_download_url"])
    if "sha256:" + sha(raw) != asset.get("digest") or len(raw) != asset["size"]:
        raise ValueError("ASB release archive digest mismatch")
    archive = work / "apt.tar"
    archive.write_bytes(raw)
    with tarfile.open(archive) as tar:
        members = [m for m in tar if m.name.removeprefix("./") == "publication.json" and m.isfile() and m.size < 100000]
        if len(members) != 1:
            raise ValueError("Missing ASB publication metadata")
        source = json.loads(tar.extractfile(members[0]).read())["source_commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", source):
        raise ValueError("Invalid ASB source commit")
    for name in ("scripts/asb-apt-pages.py", "scripts/asb-apt-repository.py", "packaging/debian/archive-signers.json"):
        url = f"https://raw.githubusercontent.com/{ORG}/{APT}/{VERIFIER}/{name}"
        (work / Path(name).name).write_bytes(fetch(url, 1000000))
    subprocess.run([sys.executable, str(work / "asb-apt-pages.py"), "unpack", "--policy", str(work / "archive-signers.json"),
                    "--source-commit", source, "--archive", str(archive), "--sha256", sha(raw), "--output", str(dest)],
                   check=True, env={k: v for k, v in os.environ.items() if k != "GH_TOKEN"})
    pub = json.loads((dest / "publication.json").read_bytes())
    if pub["expires"] < previous["expires"]:
        raise ValueError("Refusing older APT metadata")
    subprocess.run(["dpkg", "--compare-versions", pub["version"], "ge", previous["version"]], check=True)
    if pub["expires"] == previous["expires"] and previous.get("files") and pub["files"] != previous["files"]:
        raise ValueError("APT content changed without advancing the release epoch")
    assets = {a.get("digest"): a for r in releases for a in r["assets"] if a["name"].endswith(".deb")}
    return {"expires": pub["expires"], "version": pub["version"], "files": pub["files"]}, assets
