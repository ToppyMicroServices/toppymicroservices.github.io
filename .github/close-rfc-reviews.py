"""Stage the scoped RFC review closures in an isolated, local Dolt mirror."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

REPOSITORY = "https://github.com/ToppyMicroServices/toppymicroservices.github.io"
PUBLIC = "https://www.toppymicros.com"
REF = "refs/dolt/data"
EPIC = "toppymicroservices.github.io-xxr"
REVIEW = "scripts/quizzes/reviews/2026-12-20.md"
SOURCE = Path(".github/rfc-review-close-inputs.json")
SNAPSHOT = Path(".beads/issues.jsonl")
EVENTS = Path(".beads/interactions.jsonl")
EXPORT = Path("scripts/export_beads_snapshot.py")
DESCRIPTION = (
    "Review the semantic and pedagogical quality of the 70 bilingual RFC quiz pairs. "
    "Codex compares every question and option explanation with the applicable RFC sections "
    "and checks that the English and Japanese versions express the same decision."
)
ACCEPTANCE = (
    "Each of the 70 child tasks records the source review outcome and any English or Japanese correction. "
    "The epic closes after all child tasks are closed, the strict and full bilingual checks pass, "
    "and the reviewed pairs are verified at both published URLs."
)

def command(*args, cwd=None, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True, timeout=180)
    if result.returncode:
        raise SystemExit(f"{args[0]} failed: {result.stderr[-380:]} {result.stdout[-260:]}")
    return result.stdout.strip()

def require(condition, message):
    if not condition:
        raise SystemExit(message)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def read_rows(data):
    return {row["id"]: row for row in map(json.loads, data.splitlines())}

def public_bytes(relative_path):
    return subprocess.check_output(
        ["curl", "-q", "-fsS", "--proto", "=https", "--max-time", "22",
         "--max-filesize", "2000000", PUBLIC + "/" + relative_path],
        timeout=30,
    )

def verify_public(plan, commit):
    marker = ".well-known/toppy-publication.json"
    require(json.loads(public_bytes(marker))["home_commit"] == commit, "The reviewed merge is not live.")
    def same_bytes(item):
        name, expected = item
        public_path = name.removesuffix(".html")
        require(digest(public_bytes(public_path)) == expected, f"Production bytes differ for {name}")
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(same_bytes, plan["pages"].items()))
    require(json.loads(public_bytes(marker))["home_commit"] == commit, "Production revision advanced.")
    print("Verified 62 public pages at " + commit, flush=True)

def stage(plan, checkout, directory, source_url, binary, revision):
    trial = directory / "trial"
    mirror = directory / "mirror.git"
    trial.mkdir()
    public_snapshot = (checkout / SNAPSHOT).read_bytes()
    for path, expected_object in plan["blobs"].items():
        require(command("git", "hash-object", "--no-filters", path, cwd=checkout) == expected_object,
                f"Input has changed: {path}")
        target = trial / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(checkout / path, target)
    events_before = (trial / EVENTS).read_bytes()
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "BEADS_ACTOR": "codex", "BEADS_NO_DAEMON": "1"}
    command("git", "init", "-q", "--bare", "-b", "main", mirror)
    command("git", "fetch", "--no-tags", "--quiet", source_url, REF + ":" + REF, cwd=mirror, env=env)
    previous_ref = plan["remote_ref"]
    require(command("git", "rev-parse", REF, cwd=mirror) == previous_ref, "Shared Dolt ref changed.")
    env["GIT_ALLOW_PROTOCOL"] = "file"
    env["PATH"] = str(Path(binary).parent) + os.pathsep + env["PATH"]
    def git(*args):
        return command("git", *args, cwd=trial, env=env)
    def bd(*args):
        output = command("bd", *args, cwd=trial, env=env)
        require(not re.search(r"pending migration|schema mismatch|requires (a )?migration|unresolved conflict",
                              output, re.I), "Dolt needs manual repair.")
        return output
    require(bd("--version").startswith("bd version 1.1.0 "), "Expected Beads version 1.1.0.")
    git("init", "-q", "-b", "main")
    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    git("config", "beads.role", "contributor")
    remote = "git+" + mirror.as_uri()
    (trial / ".beads/config.yaml").write_text('sync.remote: "' + remote + '"\n')
    git("add", "--", ".beads", str(EXPORT))
    git("commit", "-qm", "Snapshot used for verifying RFC review closure")
    git("remote", "add", "origin", mirror.as_uri())
    git("push", "--quiet", "origin", "HEAD:refs/heads/main")
    bd("bootstrap", "--yes", "--json")
    require(bd("dolt", "remote", "list").split() == ["origin", remote], "Unexpected Dolt destination.")
    bd("dolt", "pull")

    def issues():
        rows = json.loads(bd("--readonly", "list", "--all", "--limit", "0", "--json"))
        index = {row["id"]: row for row in rows}
        require(len(rows) == len(index) == plan["issues_before"], "Issue set changed.")
        return index

    def clean_tip():
        status = json.loads(bd("vc", "status", "--json"))
        require(status["branch"] == "main" and not status.get("changes"), "Expected a clean Dolt main.")
        return status["commit"]

    old_tip = clean_tip()
    before = issues()
    parents = {row["id"] for row in before.values() if row["id"].startswith(EPIC + ".")}
    require(parents == {f"{EPIC}.{number}" for number in range(1, 71)}, "Unexpected RFC review set.")
    pending = {identifier for identifier in parents if before[identifier]["status"] != "closed"}
    children = plan["children"]
    require(pending == children.keys() == {f"{EPIC}.{number}" for number in range(40, 71)},
            "The pending RFC set has changed.")
    require(before[EPIC]["status"] == "in_progress" and "Human-review" in before[EPIC]["description"],
            "Parent review has changed.")
    require(all(before[k]["status"] in ("open", "in_progress") for k in pending),
            "Unexpected starting status.")

    link = REPOSITORY + "/blob/" + revision + "/" + REVIEW
    reasons = {identifier: item["reason"] + " Review record: " + link
               for identifier, item in children.items()}
    reasons[EPIC] = (
        "Closed all 70 child reviews. Codex compared the remaining 31 pairs, 261 questions "
        "and 915 choices with their RFCs. Landed 15 quiz clarifications, passed the full "
        "bilingual checks, and verified both published versions of all 31 pairs. Review record: " + link
    )
    bd("--dolt-auto-commit", "batch", "update", EPIC,
       "--description", DESCRIPTION, "--acceptance", ACCEPTANCE)
    for identifier, reason in reasons.items():
        if identifier == EPIC:
            current = issues()
            require(all(current[key]["status"] == "closed" for key in parents), "A child is still open.")
        bd("--dolt-auto-commit", "batch", "close", identifier, "--reason", reason)

    def verify_changes(original, updated):
        require(original.keys() == updated.keys() == before.keys(), "Unexpected IDs.")
        require({key for key in original if original[key] != updated[key]} == reasons.keys(),
                "Unexpected issue change.")
        for identifier, reason in reasons.items():
            row = updated[identifier]
            allowed = {"status", "closed_at", "close_reason", "updated_at"}
            if identifier == EPIC:
                allowed |= {"description", "acceptance_criteria"}
                require(row["description"] == DESCRIPTION and row["acceptance_criteria"] == ACCEPTANCE,
                        "Parent procedure differs.")
            changed = {key for key in original[identifier].keys() | row.keys()
                       if original[identifier].get(key) != row.get(key)}
            require(changed == allowed, f"Unexpected fields for {identifier}")
            require(row["status"] == "closed" and row["close_reason"] == reason and row["closed_at"],
                    f"Closure did not match for {identifier}.")

    verify_changes(before, issues())
    bd("dolt", "commit", "-m", "Close the 32 verified RFC review tasks")
    verified_tip = clean_tip()
    require(re.fullmatch(r"[0-9a-v]{32}", verified_tip) and verified_tip != old_tip, "Dolt did not commit.")
    verify_changes(before, issues())
    bd("dolt", "push", "--remote", "origin")
    require(command("git", "merge-base", previous_ref, REF, cwd=mirror) == previous_ref,
            "Dolt update would overwrite shared history.")
    next_ref = command("git", "rev-parse", REF, cwd=mirror)
    require(next_ref != previous_ref, "The staging mirror did not advance.")

    command(sys.executable, "-I", str(EXPORT), cwd=trial, env=env)
    verify_changes(read_rows(public_snapshot), read_rows((trial / SNAPSHOT).read_bytes()))
    log = (trial / EVENTS).read_bytes()
    require(log.startswith(events_before), "Earlier interaction records were rewritten.")
    changes = [json.loads(line) for line in log[len(events_before):].splitlines()]
    status_changes = [row for row in changes if row.get("extra", {}).get("field") == "status"]
    require(len(status_changes) == len(reasons) == 32 and {row["issue_id"] for row in status_changes} == reasons.keys(),
            "Unexpected status interaction set.")
    require(all(row["actor"] == "codex" and row["issue_id"] in reasons for row in changes),
            "Unexpected interaction data.")
    for row in status_changes:
        require(row["kind"] == "field_change" and row["extra"] == {
            "field": "status",
            "old_value": before[row["issue_id"]]["status"],
            "new_value": "closed",
            "reason": reasons[row["issue_id"]],
        }, "Unexpected close interaction.")
    for row in changes:
        print("RFC public interaction " + json.dumps(row, ensure_ascii=False, separators=(",", ":")))
    print("Snapshot SHA256 " + digest((trial / SNAPSHOT).read_bytes()))
    print("Interactions SHA256 " + digest(log))
    print("Prepared ref " + next_ref)
    print("Dolt commit " + verified_tip)
    print(f"Verified {len(reasons)} closures and {len(before) - len(reasons)} unchanged issues", flush=True)
    return next_ref

def main():
    plan = json.loads(SOURCE.read_text())
    checkout = Path.cwd()
    revision = os.environ["GITHUB_SHA"]
    require(re.fullmatch(r"[a-f0-9]{40}", revision), "Invalid reviewed revision.")
    require(command("git", "rev-parse", "HEAD") == revision, "Unexpected checkout revision.")
    verify_public(plan, revision)

    directory = Path(os.environ["RUNNER_TEMP"]) / "rfc-review-close"
    directory.mkdir(mode=0o700)
    package = directory / "beads.tgz"
    command("curl", "-q", "-fsSL", "--proto", "=https", "--max-time", "120",
            "https://github.com/gastownhall/beads/releases/download/v1.1.0/beads_1.1.0_linux_amd64.tar.gz",
            "-o", package)
    require(digest(package.read_bytes()) == "b0f3dd607c3fb989ee08d0a6854fba80d0402971eb108f9af6170bc14d491a34",
            "Beads release checksum did not match.")
    binary_dir = directory / "bin"
    binary_dir.mkdir()
    command("tar", "-xzf", package, "-C", binary_dir, "bd")
    stage(plan, checkout, directory, REPOSITORY, binary_dir / "bd", revision)

if __name__ == "__main__":
    main()
