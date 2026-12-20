"""Prepare a verified, fast-forward-only Dolt update in temporary local storage."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

repo = "https://github.com/ToppyMicroServices/toppymicroservices.github.io"
ref = "refs/dolt/data"
base = "387656db6e70601c21d80b8ccb6163465786a735"
snapshot = Path(".beads/issues.jsonl")
events = Path(".beads/interactions.jsonl")
helper = Path("scripts/export_beads_snapshot.py")
root = Path(os.environ["RUNNER_TEMP"]) / "beads-15"
mirror = root / "mirror.git"
trial = root / "trial"
root.mkdir(mode=0o700)
trial.mkdir()
(trial / ".beads").mkdir(mode=0o700)
(root / "bin").mkdir()

def command(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, text=True, timeout=180).strip()

def require(ok, reason):
    if not ok:
        raise SystemExit(reason)

for path, expected_oid in [
    (snapshot, "f9812df00b509b83e9d635e7f3548d6b2861719a"),
    (events, "2d9e23ace2c6c10b28053217707450bb09061136"),
    (helper, "3f5e74876c238bec2c448c6182e0d5e224da0871"),
    (Path(".beads/metadata.json"), "c787975e1ff5b452ae3e29c250bf7fcf77f64789"),
]:
    require(command("git", "hash-object", "--no-filters", path) == expected_oid,
            "Site inputs have changed. Review them before continuing.")
    (trial / path).parent.mkdir(exist_ok=True)
    shutil.copyfile(path, trial / path)

archive = root / "beads.tgz"
command("curl", "-q", "-fsSL", "--proto", "=https", "--max-time", "120", "--retry", "1",
        "https://github.com/gastownhall/beads/releases/download/v1.1.0/beads_1.1.0_linux_amd64.tar.gz",
        "-o", archive)
require(hashlib.sha256(archive.read_bytes()).hexdigest() ==
        "b0f3dd607c3fb989ee08d0a6854fba80d0402971eb108f9af6170bc14d491a34",
        "Unexpected Beads release digest")
command("tar", "-xzf", archive, "-C", root / "bin", "bd")

os.environ.update(BEADS_ACTOR="codex", BEADS_NO_DAEMON="1", GIT_TERMINAL_PROMPT="0",
                  PATH=str(root / "bin") + os.pathsep + os.environ["PATH"])
require(command("bd", "--version", cwd=trial).startswith("bd version 1.1.0 "), "Wrong Beads version")
command("git", "init", "-q", "--bare", "-b", "main", mirror)
command("git", "fetch", "--quiet", "--no-tags", repo, ref + ":" + ref, cwd=mirror)
require(command("git", "rev-parse", ref, cwd=mirror) == base, "Shared ledger moved")
os.environ["GIT_ALLOW_PROTOCOL"] = "file"
os.chdir(trial)
command("git", "init", "-q", "-b", "main")
command("git", "config", "user.name", "github-actions[bot]")
command("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
command("git", "config", "beads.role", "contributor")
Path(".beads/config.yaml").write_text('sync.remote: "git+' + mirror.as_uri() + '"\n')
command("git", "add", "--", ".beads", helper)
command("git", "commit", "-qm", "Local staging baseline")
command("git", "remote", "add", "origin", mirror.as_uri())
# The Git-backed Dolt driver also needs a default branch in this disposable mirror.
command("git", "push", "--quiet", "origin", "HEAD:refs/heads/main")
original_events = events.read_bytes()

plan = {
    "toppymicroservices.github.io-05x": "Verified the HTTP and HTTPS apex redirect to the www host with status 301. An HTTPS deep path retained its path and query. The HTTPS response included host-only HSTS.",
    "toppymicroservices.github.io-47w": "Documented launch scope, version and evidence, publication verification and rollback in README, Launch and release records (PR #41). News entries still need owner approval.",
    "toppymicroservices.github.io-5uq": "PR #41 scoped the manifest, icons, registration and bounded service worker cache to /education/. Chrome job 155182826288 tested offline scoring, uncached fallback and opt-in progress across 64 pages in both URL forms. No physical phone installation is claimed.",
    "toppymicroservices.github.io-7yx": "Limited the Japanese punctuation rule to the RFC drills. The README and validator preserve the separate finance and K-term conventions. PR #41.",
    "toppymicroservices.github.io-am5": "Verified the existing twelve-question RFC 8446 pair, English and Japanese counts, choice punctuation, Japanese punctuation and the published language versions. No duplicate pair was added.",
    "toppymicroservices.github.io-bdz": "Verified that the upstream YOLOZU workflow already uses build_and_test.yml and separates workflow-only changes from the full test path. The website has no matching ci.yml. Site PR #42 keeps the publishing gates separate.",
    "toppymicroservices.github.io-bja": "The authoring policy in README, manifest and validation tooling covers source review, scenarios, explanations, bilingual parity and publication. PR #41 and the strict pair checks passed.",
    "toppymicroservices.github.io-bka": "Introduced a shared template and renderer with per-RFC bilingual JSON. Incrementally migrated 32 pairs, including multi-select. Generated HTML retains established URLs and the shared runtime. The full 71-pair audit passed.",
    "toppymicroservices.github.io-fqu": "Thermo Credit #240 published the balanced two-bank simulation. All 768 synthetic runs had zero ledger residuals. Learned targets showed no consistent advantage. Site PR #51 published both languages with the model and replication links. Verified the source files and live pages after deployment. No real-world policy claim.",
    "toppymicroservices.github.io-ghh": "Reproduced a read-only list failure using synthetic inputs and verified the corrected handling in the deployed revision and current implementation. No live records were accessed. This does not establish the exact cause of the original incident.",
    "toppymicroservices.github.io-miq": "Added ten paired RFC 8470 early-data scenarios, including retry, policy and replay trade-offs (PR #41). Both deployed language pages, strict audit and scoring checks passed.",
    "toppymicroservices.github.io-ni8": "Both Pages builds validate local HTML, links, fragments and assets before publishing. PR #42 fixed the sitemap write race. Successful main deployments and the public revision marker confirm publication.",
    "toppymicroservices.github.io-nv9": "Reviewed and revised the existing six-question QUIC transport pair (RFC 9000, PR #45). Both language versions, punctuation, scoring and publication were checked. Final human sign-off is tracked separately in the review epic.",
    "toppymicroservices.github.io-w9s": "YOLOZU PR #333 moved all eight guide introductions, summaries and narrow-screen command layouts upstream. Site PR #43 refreshed the generated export and preserved the examples and links. The guides were verified after publication.",
    "toppymicroservices.github.io-xy9": "Removed the external font dependency and bundled MathJax 3.2.2 with its license for local equation rendering (PR #41). Verified 111 equations in the theory page. The AI economy pages use local styling."
}
if len(plan) != 15 or any(not re.fullmatch(r"toppymicroservices\.github\.io-[a-z0-9]{3}", k) for k in plan):
    raise SystemExit("Expected fifteen site IDs")

def bd(*args):
    run = subprocess.run(["bd", *args], text=True, capture_output=True, timeout=100)
    if re.search("pending migration|schema mismatch|requires (a )?migration|unresolved conflict",
                 run.stderr + run.stdout, re.I):
        raise SystemExit("Unexpected migration or conflict")
    if run.returncode:
        raise SystemExit("bd " + args[0] + " failed: " + run.stderr[-400:])
    return run.stdout.strip()

def tip():
    info = json.loads(bd("vc", "status", "--json"))
    if info.get("changes") or info["branch"] != "main":
        raise SystemExit("Expected clean Dolt main")
    return info["commit"]

def issues():
    rows = json.loads(bd("--readonly", "list", "--all", "--limit", "0", "--json"))
    index = {row["id"]: row for row in rows}
    if len(index) != 147 or len(rows) != 147:
        raise SystemExit("Unexpected issue set")
    return index

expected = "git+" + Path("../mirror.git").resolve().as_uri()
bd("bootstrap", "--yes", "--json")
if bd("dolt", "remote", "list").split() != ["origin", expected]:
    raise SystemExit("Unexpected temporary Dolt remote")
bd("dolt", "pull")
if tip() != "56u74nbiq39tiv07qr6f0tcgmq5stkhp":
    raise SystemExit("Dolt history changed")
before = issues()
for key in plan:
    expected = "in_progress" if key.rsplit("-", 1)[-1] in {"ni8", "47w"} else "open"
    if before[key]["status"] != expected:
        raise SystemExit("Unexpected starting state for " + key)
for key, reason in plan.items():
    bd("--dolt-auto-commit", "batch", "close", key, "--reason", reason)
    print("Staged " + key, flush=True)

def verify(after):
    if before.keys() != after.keys() or {k for k in before if before[k] != after[k]} != set(plan):
        raise SystemExit("Unexpected issue change")
    for key, reason in plan.items():
        row = after[key]
        if row["status"] != "closed" or row.get("close_reason") != reason or not row.get("closed_at"):
            raise SystemExit("Closure mismatch for " + key)
        diff = {k for k in set(row) | set(before[key]) if before[key].get(k) != row.get(k)}
        if diff - {"status", "close_reason", "closed_at", "updated_at"}:
            raise SystemExit("Unexpected fields " + str(sorted(diff)) + " for " + key)
    print("Verified 15 closures and 132 unchanged issues", flush=True)

verify(issues())
status = json.loads(bd("vc", "status", "--json"))
if status["branch"] != "main" or status["commit"] != "56u74nbiq39tiv07qr6f0tcgmq5stkhp":
    raise SystemExit("Unexpected Dolt base")
bd("dolt", "commit", "-m", "Close fifteen verified website tasks")
new = tip()
if not re.fullmatch("[0-9a-v]{32}", new) or new == status["commit"]:
    raise SystemExit("No new Dolt commit")
verify(issues())
bd("dolt", "push", "--remote", "origin")
print("Staged Dolt commit " + new, flush=True)

require(command("git", "merge-base", base, ref, cwd=mirror) == base,
        "The resulting ledger would overwrite shared history")
candidate = command("git", "rev-parse", ref, cwd=mirror)
require(candidate != base, "The isolated update produced no change")
prior = {item["id"]: item for item in map(json.loads, snapshot.read_bytes().splitlines())}
command(sys.executable, "-I", helper)
final = {item["id"]: item for item in map(json.loads, snapshot.read_bytes().splitlines())}
require(prior.keys() == final.keys() == before.keys(), "Snapshot ID mismatch")
require({k for k in prior if prior[k] != final[k]} == set(plan), "Unexpected snapshot diff")
for key, reason in plan.items():
    changes = {k for k in prior[key].keys() | final[key].keys()
               if prior[key].get(k) != final[key].get(k)}
    require(changes == {"closed_at", "updated_at", "status", "close_reason"}
            and final[key]["status"] == "closed" and final[key]["close_reason"] == reason,
            "Snapshot contains unexpected field changes")
log = events.read_bytes()
require(log.startswith(original_events), "The interaction log was rewritten")
lines = log[len(original_events):].splitlines()
updates = [json.loads(line) for line in lines]
require(len(updates) == 15 and {u["issue_id"] for u in updates} == set(plan), "Unexpected event set")
for event in updates:
    key = event["issue_id"]
    require(set(event) == {"id", "created_at", "issue_id", "kind", "actor", "extra"}
            and event["actor"] == "codex" and event["kind"] == "field_change"
            and re.fullmatch("int-[a-f0-9]{32}", event["id"])
            and re.fullmatch("[0-9TZ:.+-]+", event["created_at"])
            and event["extra"] == {"field": "status", "old_value": before[key]["status"],
                                    "new_value": "closed", "reason": plan[key]},
            "Unexpected interaction data")
# Only the reviewed, public append-only records are needed for the snapshot PR.
for line in lines:
    print("Verified public interaction " + line.decode("utf-8"))
print("Snapshot digest " + hashlib.sha256(snapshot.read_bytes()).hexdigest())
print("Interaction log digest " + hashlib.sha256(log).hexdigest())
print("Prepared Git ref " + candidate)
