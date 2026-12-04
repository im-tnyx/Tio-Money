"""Build and operate a single-workflow RFC #92 publisher release."""

import argparse
import base64
import json
import lzma
import os
import re
import subprocess
import sys
import textwrap
import time
import types
from datetime import datetime, timezone
from pathlib import Path

APP_ID = 5032971
CHECK = "Commit attribution guard"
SHADOW_CHECK = "Commit attribution guard (shadow)"
JOURNAL = "Attribution / publisher journal"
JOURNAL_INIT = "rfc92-journal-init:"
TRIGGERS = {"pull_request_target", "issue_comment", "workflow_run", "workflow_dispatch"}
ROOT = Path(__file__).resolve().parent


def load_guard():
    source = ROOT / "attribution_guard.py"
    module = types.ModuleType("attribution_guard")
    module.__file__ = str(source)
    exec(compile(source.read_bytes(), str(source), "exec"), module.__dict__)
    return module


guard = load_guard()


def require_publisher(api, release):
    ref = "refs/tags/" + release["tag"]
    workflow_ref = f"{guard.REPOSITORY}/{guard.PUBLISHER_WORKFLOW}@{ref}"
    oid = guard.sha(os.environ.get("GITHUB_SHA"))
    guard.require(
        os.environ.get("GITHUB_REPOSITORY_ID") == str(guard.REPOSITORY_ID)
        and os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
        and os.environ.get("GITHUB_REF") == ref and os.environ.get("GITHUB_WORKFLOW_REF") == workflow_ref
        and os.environ.get("GITHUB_WORKFLOW_SHA") == oid, "wrong-publisher-context",
    )
    obj = api.get("git/ref/tags/" + release["tag"]).get("object") or {}
    guard.require(obj.get("type") == "commit" and obj.get("sha") == oid, "publisher-tag-changed")
    tree = api.get("git/trees/" + guard.tree_at(api, oid) + "?recursive=1")
    leaves = [(entry["path"], entry["type"], entry["mode"]) for entry in tree["tree"] if entry["type"] != "tree"]
    guard.require(tree.get("truncated") is False and leaves == [
        (guard.PUBLISHER_WORKFLOW, "blob", "100644")
    ], "unexpected-publisher-tree")
    active = guard.live_release(api, release)
    guard.require(oid == active[1], "retired-publisher-tag")
    return active


def dispatcher_evidence(api, release, source, source_sha, *, wait=False):
    guard.positive(source)
    source_sha = guard.sha(source_sha)
    for _ in range(20 if wait else 1):
        run = api.get(f"actions/runs/{source}")
        if run.get("status") == "completed":
            break
        if wait:
            time.sleep(3)
    registered = api.get("actions/workflows/commit-attribution-guard.yml")
    guard.require(
        run.get("id") == source and run.get("status") == "completed" and run.get("conclusion") == "success"
        and run.get("run_attempt") == 1 and run.get("event") == "workflow_dispatch"
        and (run.get("repository") or {}).get("id") == guard.REPOSITORY_ID
        and (run.get("head_repository") or {}).get("id") == guard.REPOSITORY_ID
        and run.get("workflow_id") == registered.get("id") and registered.get("path") == guard.GUARD_WORKFLOW
        and (run.get("path") or "").split("@", 1)[0] == guard.GUARD_WORKFLOW
        and run.get("head_branch") == "main" and run.get("head_sha") == source_sha,
        "unverified-dispatcher-run",
    )
    jobs, pages = api.pages(f"actions/runs/{source}/attempts/1/jobs", key="jobs")
    ids = [guard.positive(job.get("id")) for job in jobs]
    guard.require(
        bool(pages) and all(page.get("total_count") == len(jobs) for page in pages)
        and len(ids) == len(set(ids)), "incomplete-dispatcher-job-evidence",
    )
    selected = [job for job in jobs if job.get("name") == "Attribution / dispatch reviewed publisher"]
    guard.require(len(selected) == 1, "missing-or-ambiguous-dispatcher-job")
    job = selected[0]
    guard.require(
        job.get("run_id") == source and job.get("head_sha") == source_sha
        and job.get("status") == "completed" and job.get("conclusion") == "success",
        "failed-or-unconfirmed-dispatcher-job",
    )
    main = api.get("branches/main")
    live = guard.sha(main["commit"]["sha"])
    guard.require(main.get("protected") is True, "unprotected-dispatcher-branch")
    source_blob = api.get("contents/" + guard.GUARD_WORKFLOW + "?ref=" + source_sha)
    guard.require(source_blob.get("sha") == release["dispatcher_blob"], "unexpected-dispatcher-workflow-blob")
    if live != source_sha:
        ancestry = api.get(f"compare/{source_sha}...{live}?per_page=1")
        guard.require((ancestry.get("merge_base_commit") or {}).get("sha") == source_sha, "dispatcher-source-off-main")
    return live


def active_prs(api):
    main = api.get("branches/main")
    base = guard.sha(main["commit"]["sha"])
    guard.require(main.get("protected") is True, "unprotected-base")
    rows, _ = api.pages("pulls", params={"state": "open", "base": "main", "sort": "created", "direction": "asc"})
    candidates, seen = [], set()
    for row in rows:
        number = guard.positive(row["number"])
        guard.require(number not in seen, "duplicate-pr-membership")
        seen.add(number)
        pr = api.get(f"pulls/{number}")
        guard.require(
            pr.get("number") == number and pr.get("state") == "open" and pr.get("merged") is False
            and (pr.get("base", {}).get("repo") or {}).get("id") == guard.REPOSITORY_ID
            and pr["base"].get("ref") == "main", "changed-pr-membership",
        )
        head = guard.sha(pr["head"].get("sha"))
        head_repo = guard.positive((pr["head"].get("repo") or {}).get("id"))
        reported_base = guard.sha(pr["base"].get("sha"))
        candidate = pr.get("merge_commit_sha")
        if candidate is None and pr.get("mergeable") is False:
            # A definitively conflicted PR has no candidate but can still alias another PR's SHA.
            candidates.append({"pr": number, "head": head, "head_repo": head_repo, "base": reported_base,
                               "sha": None, "parent": None, "tree": None, "draft": pr["draft"]})
            continue
        candidate = guard.sha(candidate)
        test_ref = api.get(f"git/ref/pull/{number}/merge").get("object") or {}
        test_merge = api.get("git/commits/" + candidate)
        parents = [guard.sha(p.get("sha")) for p in test_merge["parents"]]
        guard.require(
            test_ref.get("type") == "commit" and test_ref.get("sha") == test_merge.get("sha") == candidate
            and len(parents) == 2 and parents[1] == head, "unverified-merge-candidate",
        )
        candidates.append({
            "pr": number, "head": head, "head_repo": head_repo, "base": reported_base,
            "sha": candidate, "parent": parents[0], "tree": guard.sha(test_merge["tree"].get("sha")),
            "draft": pr["draft"],
        })
    guard.require(api.get("branches/main")["commit"]["sha"] == base, "base-changed-during-enumeration")
    return base, candidates


def exact_checks(api, oid, name):
    rows, pages = api.pages("commits/" + guard.sha(oid) + "/check-runs", key="check_runs",
                            params={"filter": "all", "check_name": name})
    guard.require(all(p.get("total_count") == len(rows) for p in pages), "incomplete-check-evidence")
    ids = [guard.positive(row.get("id")) for row in rows]
    guard.require(len(ids) == len(set(ids)), "duplicate-check-page")
    guard.require(all(row.get("head_sha") == oid and row.get("name") == name for row in rows),
                  "wrong-check-evidence")
    return rows


def audit_run(api, run_id, oid):
    run = api.get(f"actions/runs/{guard.positive(run_id)}")
    registered = api.get("actions/workflows/commit-attribution-main-audit.yml")
    guard.require(
        run.get("id") == run_id and run.get("head_sha") == oid and run.get("head_branch") == "main"
        and run.get("event") == "push" and run.get("status") == "completed" and run.get("conclusion") == "success"
        and (run.get("repository") or {}).get("id") == guard.REPOSITORY_ID
        and (run.get("head_repository") or {}).get("id") == guard.REPOSITORY_ID
        and run.get("workflow_id") == registered.get("id") and registered.get("path") == guard.AUDIT_WORKFLOW
        and (run.get("path") or "").split("@", 1)[0] == guard.AUDIT_WORKFLOW,
        "untrusted-main-audit-run",
    )
    return guard.positive(run.get("run_attempt"))


def audit_proof(api, oid):
    rows = exact_checks(api, oid, guard.AUDIT_CONTEXT)
    guard.require(bool(rows), "missing-main-audit")
    prefix = re.escape(f"https://github.com/{guard.REPOSITORY}/actions/runs/")
    links = [re.fullmatch(prefix + r"([1-9][0-9]*)/job/([1-9][0-9]*)", row.get("details_url") or "") for row in rows]
    guard.require(
        all(links) and all((row.get("app") or {}).get("id") == guard.GITHUB_ACTIONS_ID for row in rows)
        and len({link[1] for link in links}) == 1, "ambiguous-main-audit-source",
    )
    run_id = int(links[0][1])
    attempt = audit_run(api, run_id, oid)
    jobs, _ = api.pages(f"actions/runs/{run_id}/attempts/{attempt}/jobs", key="jobs")
    selected = [job for job in jobs if job.get("name") == guard.AUDIT_CONTEXT]
    guard.require(len(selected) == 1, "missing-current-main-audit-job")
    job = selected[0]
    matching = [row for row, link in zip(rows, links) if int(link[2]) == job.get("id")]
    guard.require(
        len(matching) == 1 and job.get("run_id") == run_id and job.get("head_sha") == oid
        and job.get("status") == "completed" and job.get("conclusion") == "success"
        and matching[0].get("status") == "completed" and matching[0].get("conclusion") == "success",
        "failed-or-unconfirmed-main-audit",
    )
    return [oid, run_id, attempt, matching[0]["id"]]


def audit_is_current(api, release, base):
    if release["mode"] == "shadow":
        return []
    anchor = release["audit_anchor"]
    current, chain, seen = base, [], set()
    while current != anchor:
        guard.require(len(chain) < 1000 and current not in seen, "unverified-audit-continuity")
        seen.add(current)
        chain.append(audit_proof(api, current))
        commit = api.get("git/commits/" + current)
        guard.require(commit.get("sha") == current and len(commit.get("parents", [])) == 1,
                      "audit-cutover-anchor-unreachable")
        current = guard.sha(commit["parents"][0].get("sha"))
    return chain


def candidate_decision(api, release, base, pr):
    # Keep forks in the snapshot for alias detection and red reconciliation, but never admit their lane.
    guard.require(pr["head_repo"] == guard.REPOSITORY_ID, "external-fork-lane-blocked")
    # GitHub can keep a historical PR base.sha. The live branch and test-merge parent establish freshness.
    guard.require(pr["parent"] == base, "stale-pr-base")
    commits = guard.compare_range(api, base, pr["head"])
    identities = []
    for oid in commits:
        data = api.get("commits/" + oid)
        guard.require(data.get("sha") == oid, "wrong-commit-evidence")
        identities.append(guard.verify_attribution(data, api))
    delta = guard.guard_delta(api, base, pr["head"])
    authority = None
    if delta:
        receipt = guard.merge_receipt(api, pr["pr"], {
            "repo": guard.REPOSITORY_ID, "pr": pr["pr"], "base": base, "head": pr["head"],
            "tree": pr["tree"], "epoch": release["epoch"], "method": "squash", "guard_delta": delta,
        }, guard.trusted_now(api))
        authority = guard.digest(receipt)
    return {"commits": identities, "guard_delta": delta, "guard_authority": authority}


def decisions(api, release):
    base, prs = active_prs(api)
    by_sha = {}
    try:
        audit_chain = audit_is_current(api, release, base)
        audit_error = None
    except guard.EvidenceError as exc:
        audit_error = str(exc)
    for pr in prs:
        if pr["sha"] is None:
            continue
        try:
            guard.require(audit_error is None, audit_error)
            evidence = candidate_decision(api, release, base, pr)
            verdict = {"result": "success", "evidence": evidence, "audit": guard.digest(audit_chain)}
        except guard.EvidenceError as exc:
            verdict = {"result": "failure", "reason": str(exc)}
        by_sha.setdefault(pr["sha"], []).append({"pr": pr, **verdict})
    for pr in prs:
        if pr["head"] in by_sha and pr["head"] != pr["sha"]:
            by_sha[pr["head"]].append({"pr": pr, "result": "failure", "reason": "sha-aliases-pr-head"})
    guard.require(active_prs(api) == (base, prs), "changed-candidates-during-validation")
    return base, prs, by_sha


def conclusion_for(records):
    facts = {(item["pr"]["head"], item["pr"]["parent"], item["pr"]["tree"]) for item in records}
    verdicts = {guard.digest({k: v for k, v in item.items() if k != "pr"}) for item in records}
    valid = len(facts) == 1 and len(verdicts) == 1 and all(item["result"] == "success" for item in records)
    return "success" if valid else "failure"


def wanted(active, base, oid, records):
    identity = {
        "repository": guard.REPOSITORY_ID, "active_release": active, "base": base, "evaluated_sha": oid,
        "records": records,
    }
    return "rfc92-v1:" + guard.digest(identity), conclusion_for(records)


def check_state(api, oid, name):
    rows = exact_checks(api, oid, name)
    guard.require(len(rows) <= 1 and all((r.get("app") or {}).get("id") == APP_ID for r in rows),
                  "ambiguous-or-wrong-check-source")
    return rows[0] if rows else None


def matches(row, marker, conclusion):
    return row and row.get("external_id") == marker and row.get("status") == "completed" and (
        row.get("conclusion") == conclusion
    )


def put_check(api, oid, name, row, payload):
    try:
        if row:
            api.repo("PATCH", f"check-runs/{row['id']}", payload)
        else:
            api.repo("POST", "check-runs", {**payload, "head_sha": oid})
    except guard.EvidenceError:
        # A timed-out create or patch can already have committed. The caller verifies read-back.
        pass
    return check_state(api, oid, name)


def reconcile(api, oid, name, marker, conclusion, still_current, *, still_active=lambda: None):
    row = check_state(api, oid, name)
    still_current()
    if matches(row, marker, conclusion):
        return row["id"]
    payload = {
        "name": name, "status": "completed", "conclusion": conclusion, "external_id": marker,
        "output": {"title": "Commit attribution", "summary": f"Policy verdict: {conclusion}."},
    }
    observed = put_check(api, oid, name, row, payload)
    guard.require(matches(observed, marker, conclusion), "unconfirmed-check-write")
    if conclusion == "success":
        try:
            still_current()
        except guard.EvidenceError:
            still_active()
            invalidated = "invalidated:" + marker
            red = put_check(api, oid, name, observed, {
                **payload, "external_id": invalidated, "conclusion": "failure",
                "output": {"title": "Commit attribution", "summary": "Evidence changed during publication."},
            })
            guard.require(matches(red, invalidated, "failure"),
                          "possibly-stale-success-requires-merge-hold")
            raise guard.EvidenceError("success-invalidated-after-write") from None
    print(f"Reconciled check {observed['id']} at {oid}: {conclusion}")
    return observed["id"]


def journal_name(name):
    return JOURNAL + (" (shadow)" if name == SHADOW_CHECK else "")


def read_journal(api, name):
    row = check_state(api, guard.BASELINE, journal_name(name))
    if row is None:
        return None, set()
    try:
        raw = json.loads((row.get("output") or {})["text"])
        if isinstance(raw, dict):
            guard.require(set(raw) == {"version", "candidates", "revocations"}
                          and raw["version"] == 2 and isinstance(raw["revocations"], list)
                          and len(raw["revocations"]) <= 1000
                          and raw["revocations"] == sorted(set(raw["revocations"]))
                          and all(type(value) is int and value > 0 for value in raw["revocations"]),
                          "invalid-publisher-journal")
            values = raw["candidates"]
            marker_expected = "rfc92-journal-v2:" + guard.digest(raw)
            guard.require(raw["revocations"] == sorted(item["comment_id"]
                                                       for item in guard.revocation_tombstones(api)),
                          "revocation-journal-mismatch")
        else:
            values = raw
            marker_expected = "rfc92-journal:" + guard.digest(values)
        guard.require(isinstance(values, list) and len(values) <= 1000, "invalid-publisher-journal")
        ids = {guard.sha(value) for value in values}
        marker = row.get("external_id")
        valid = marker == marker_expected or (
            not ids and isinstance(marker, str) and marker.startswith(JOURNAL_INIT)
            and guard.DIGEST.fullmatch(marker.removeprefix(JOURNAL_INIT))
        )
        guard.require(values == sorted(ids) and valid and matches(row, marker, "success"),
                      "invalid-publisher-journal")
        return row, ids
    except (KeyError, TypeError, ValueError):
        raise guard.EvidenceError("invalid-publisher-journal") from None


def migrate_journal_v2(api, name, expected_id, still_current):
    """Explicit recovery operation; never called by normal publisher dispatch."""
    row, candidates = journal_state(api, name, expected_id)
    raw = json.loads((row.get("output") or {})["text"])
    guard.require(isinstance(raw, list), "journal-already-migrated")
    tombstones = guard.revocation_tombstones(api)
    payload = {"version": 2, "candidates": sorted(candidates),
               "revocations": sorted(item["comment_id"] for item in tombstones)}
    guard.require(len(payload["revocations"]) == len(set(payload["revocations"])),
                  "duplicate-revocation-journal")
    still_current()
    observed = put_check(api, guard.BASELINE, journal_name(name), row, {
        "name": journal_name(name), "external_id": "rfc92-journal-v2:" + guard.digest(payload),
        "status": "completed", "conclusion": "success",
        "output": {"title": "Publisher reconciliation journal", "summary": "Versioned inventory.",
                   "text": json.dumps(payload, sort_keys=True, separators=(",", ":"))},
    })
    guard.require(observed["id"] == expected_id and read_journal(api, name)[1] == candidates,
                  "unconfirmed-journal-migration")
    return observed


def journal_state(api, name, expected_id):
    guard.require(expected_id is not None, "publisher-journal-initialization-only")
    row, ids = read_journal(api, name)
    guard.require(row is not None, "established-publisher-journal-missing")
    guard.require(row["id"] == expected_id, "established-publisher-journal-id-changed")
    return row, ids


def persist_journal(api, name, row, ids, still_current, *, initial_marker=None):
    guard.require(row is not None or initial_marker is not None, "journal-initialization-not-authorized")
    guard.require(initial_marker is None or not ids, "nonempty-initial-journal")
    values = sorted(ids)
    guard.require(len(values) <= 1000, "publisher-journal-capacity-exceeded")
    old = json.loads((row.get("output") or {}).get("text", "[]")) if row else []
    contents = ({"version": 2, "candidates": values, "revocations": old["revocations"]}
                if isinstance(old, dict) else values)
    marker = initial_marker or ("rfc92-journal-v2:" if isinstance(contents, dict)
                                else "rfc92-journal:") + guard.digest(contents)
    still_current()
    if matches(row, marker, "success"):
        return row
    observed = put_check(api, guard.BASELINE, journal_name(name), row, {
        "name": journal_name(name), "external_id": marker, "status": "completed", "conclusion": "success",
        "output": {"title": "Publisher reconciliation journal", "summary": "Internal publication inventory.",
                   "text": json.dumps(contents, sort_keys=True, separators=(",", ":"))},
    })
    guard.require(matches(observed, marker, "success") and (row is None or row["id"] == observed["id"])
                  and (observed.get("output") or {}).get("text") == json.dumps(contents, sort_keys=True, separators=(",", ":")),
                  "unconfirmed-publisher-journal-write")
    return observed


def initialize_journal(api, active, still_active):
    guard.require(active[3] is None, "journal-initialization-not-authorized")
    name = SHADOW_CHECK if active[2]["mode"] == "shadow" else CHECK
    marker = JOURNAL_INIT + guard.digest([name, active[0], active[1]])
    row, ids = read_journal(api, name)
    guard.require(not ids and (row is None or matches(row, marker, "success")), "publisher-journal-already-exists")
    initialized = persist_journal(api, name, row, set(), still_active, initial_marker=marker)
    print(f"Journal initialization confirmed at check {initialized['id']}. Owner binding required before publication.")
    return initialized["id"]


def publish_snapshot(api, active, state, still_current, still_active):
    release = active[2]
    base, _, by_sha = state
    name = SHADOW_CHECK if release["mode"] == "shadow" else CHECK
    journal, tracked = journal_state(api, name, active[3])
    settled = set()
    unresolved = set()
    # Remove orphaned successes and apply explicit failures before allowing a new success.
    for oid in sorted(tracked - by_sha.keys()):
        marker = "rfc92-removed:" + guard.digest([guard.REPOSITORY_ID, name, oid])
        try:
            # Resolve existing state and make at most one red write. Delay pruning until canonical read-back.
            reconcile(api, oid, name, marker, "failure", still_current, still_active=still_active)
        except guard.EvidenceError as exc:
            if str(exc) != "unconfirmed-check-write":
                raise
            unresolved.add(oid)
        else:
            settled.add(oid)
    successes = {}
    for oid, records in sorted(by_sha.items()):
        marker, outcome = wanted(active, base, oid, records)
        if outcome == "success":
            successes[oid] = marker
        else:
            reconcile(api, oid, name, marker, outcome, still_current, still_active=still_active)
            settled.add(oid)
    retained = tracked - settled
    if unresolved:
        if retained != tracked:
            persist_journal(api, name, journal, retained, still_current)
        raise guard.EvidenceError("unconfirmed-removed-candidate")
    pending = retained | successes.keys()
    if pending != tracked or journal["external_id"].startswith(JOURNAL_INIT):
        persist_journal(api, name, journal, pending, still_current)
    for oid, marker in successes.items():
        reconcile(api, oid, name, marker, "success", still_current, still_active=still_active)


def persist_revocations(read_api, app, active, prs, still_active):
    """Acknowledge each observed owner revocation with an App-owned tombstone."""
    name = SHADOW_CHECK if active[2]["mode"] == "shadow" else CHECK
    journal = check_state(app, guard.BASELINE, journal_name(name))
    guard.require(journal is not None and journal["id"] == active[3], "established-publisher-journal-missing")
    raw = json.loads((journal.get("output") or {})["text"])
    guard.require(isinstance(raw, dict) and raw.get("version") == 2,
                  "revocation-journal-migration-required")
    existing = guard.revocation_tombstones(app)
    by_comment = {item["comment_id"]: item for item in existing}
    guard.require(len(by_comment) == len(existing), "duplicate-revocation-journal")
    for pr in prs:
        for item in guard.owner_revocations(read_api, pr["pr"]):
            old = by_comment.get(item["comment_id"])
            if old is not None:
                # A confirmed tombstone survives later comment edits or deletion.
                continue
            marker = "rfc92-revocation:" + guard.digest(item)
            payload = {"name": guard.REVOCATION_CONTEXT, "head_sha": guard.BASELINE,
                       "external_id": marker, "status": "completed", "conclusion": "success",
                       "output": {"title": "Receipt revocation evidence", "summary": "Owner revocation acknowledged.",
                                  "text": json.dumps(item, sort_keys=True, separators=(",", ":"))}}
            try:
                app.repo("POST", "check-runs", payload)
            except guard.EvidenceError:
                pass  # A timeout may follow a committed write; inspect canonical read-back.
            after = guard.revocation_tombstones(app)
            matches = [row for row in after if row == item]
            guard.require(len(matches) == 1, "unconfirmed-revocation-write")
            by_comment[item["comment_id"]] = item
    new_ids = sorted(by_comment)
    if raw["revocations"] != new_ids:
        guard.require(set(raw["revocations"]).issubset(new_ids), "revocation-journal-rollback")
        revised = {**raw, "revocations": new_ids}
        still_active()
        observed = put_check(app, guard.BASELINE, journal_name(name), journal, {
            "name": journal_name(name), "external_id": "rfc92-journal-v2:" + guard.digest(revised),
            "status": "completed", "conclusion": "success",
            "output": {"title": "Publisher reconciliation journal", "summary": "Versioned inventory.",
                       "text": json.dumps(revised, sort_keys=True, separators=(",", ":"))},
        })
        guard.require(observed["id"] == active[3] and read_journal(app, name)[1] == set(revised["candidates"]),
                      "unconfirmed-revocation-journal-write")


def b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def app_token(pem, release):
    guard.require(isinstance(pem, str) and pem.startswith("-----BEGIN ") and len(pem) <= 16384, "missing-app-pem")
    now = int(time.time())
    claims = {"iat": now - 30, "exp": now + 480, "iss": str(APP_ID)}
    message = ".".join(b64(json.dumps(part, separators=(",", ":")).encode())
                       for part in ({"alg": "RS256", "typ": "JWT"}, claims))
    fd = os.memfd_create("attribution-app-key")
    try:
        with os.fdopen(os.dup(fd), "wb") as stream:
            stream.write(pem.encode())
        os.lseek(fd, 0, os.SEEK_SET)
        result = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", f"/proc/self/fd/{fd}"], input=message.encode(),
            pass_fds=(fd,), capture_output=True, timeout=10, env={"PATH": os.environ.get("PATH", "")},
        )
    finally:
        os.close(fd)
    guard.require(result.returncode == 0 and bool(result.stdout), "app-authentication-unavailable")
    app = guard.GitHub(message + "." + b64(result.stdout))
    who, _ = app.request("GET", "/app")
    guard.require(who.get("id") == APP_ID, "wrong-app-registration")
    installation = release["installation_id"]
    answer, _ = app.request("POST", f"/app/installations/{installation}/access_tokens", {
        "repository_ids": [guard.REPOSITORY_ID], "permissions": {"checks": "write"},
    })
    guard.require(answer.get("permissions") == {"checks": "write", "metadata": "read"}, "unexpected-token-scope")
    token = guard.GitHub(answer.get("token"))
    scope, links = token.request("GET", "/installation/repositories?per_page=100")
    guard.require(not links and scope.get("total_count") == 1 and
                  [repo.get("id") for repo in scope["repositories"]] == [guard.REPOSITORY_ID],
                  "unexpected-token-repository")
    return token


def dispatch(api):
    event = os.environ.get("GITHUB_EVENT_NAME")
    guard.require(os.environ.get("GITHUB_REPOSITORY_ID") == str(guard.REPOSITORY_ID)
                  and os.environ.get("GITHUB_REF") == "refs/heads/main"
                  and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
                  and event in TRIGGERS, "wrong-dispatch-context")
    commit = guard.sha(os.environ.get("GITHUB_WORKFLOW_SHA"))
    main = api.get("branches/main")
    guard.require(main.get("protected") is True and main["commit"]["sha"] == commit, "untrusted-dispatch-source")
    active = guard.live_release(api)
    if event in {"pull_request_target", "issue_comment", "workflow_run"}:
        if event == "issue_comment":
            with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as stream:
                payload = json.load(stream)
            issue = payload.get("issue") or {}
            comment = payload.get("comment") or {}
            guard.require(payload.get("action") in {"created", "edited", "deleted"}
                          and (payload.get("repository") or {}).get("id") == guard.REPOSITORY_ID
                          and isinstance(issue.get("pull_request"), dict)
                          and type(issue.get("number")) is int and issue["number"] > 0
                          and (comment.get("user") or {}).get("id") == guard.OWNER_ID
                          and type(comment.get("id")) is int and comment["id"] > 0,
                          "ineligible-comment-wakeup")
        if event == "workflow_run":
            with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as stream:
                audit_run_id = guard.positive(json.load(stream)["workflow_run"].get("id"))
            guard.require(audit_proof(api, commit)[1] == audit_run_id, "unexpected-audit-completion")
        # Normalize to a protected-main workflow_dispatch run before requesting a candidate verdict.
        guard.require(guard.live_release(api) == active, "release-control-changed")
        api.repo("POST", "actions/workflows/commit-attribution-guard.yml/dispatches", {"ref": "main"})
        return
    tag = active[2]["tag"]
    blob = api.get("contents/" + guard.GUARD_WORKFLOW + "?ref=" + commit)
    guard.require(blob.get("sha") == active[2]["dispatcher_blob"], "unexpected-dispatcher-workflow-blob")
    number = guard.positive(int(os.environ["GITHUB_RUN_ID"]))
    guard.require(guard.live_release(api) == active, "release-control-changed")
    api.repo("POST", "actions/workflows/commit-attribution-publisher.yml/dispatches", {
        "ref": tag, "inputs": {"source_run": str(number), "source_sha": commit},
    })


def packed_source(name):
    compressed = base64.b64encode(lzma.compress((ROOT / name).read_bytes(), preset=9)).decode("ascii")
    packed = "\n".join("    " + repr(line) for line in textwrap.wrap(compressed, 96))
    return "\n".join((
        "import base64, lzma, os",
        "from pathlib import Path",
        f"packed = (\n{packed}\n)",
        'root = Path(os.environ["RUNNER_TEMP"]) / "tio-rfc92-publisher"',
        "root.mkdir(mode=0o700, exist_ok=True)",
        f"with (root / {name!r}).open('xb') as stream:",
        "    stream.write(lzma.decompress(base64.b64decode(packed, validate=True)))",
    ))


def bundled(release, operation):
    return "\n".join((
        "import os, types",
        "from pathlib import Path",
        'source = Path(os.environ["RUNNER_TEMP"]) / "tio-rfc92-publisher" / "attribution_publisher.py"',
        'publisher = types.ModuleType("attribution_publisher")',
        "publisher.__file__ = str(source)",
        "exec(compile(source.read_bytes(), str(source), 'exec'), publisher.__dict__)",
        f"publisher.run_release({release!r}, {operation!r})",
    ))


def render(release):
    release = guard.checked_release(release)
    template = (ROOT / "attribution-publisher.yml.in").read_text(encoding="utf-8")
    template = template.replace("@TAG@", release["tag"])
    for label, file in (("GUARD_SOURCE", "attribution_guard.py"), ("PUBLISHER_SOURCE", "attribution_publisher.py")):
        marker = "          @" + label + "@"
        guard.require(template.count(marker) == 2, "invalid-release-template")
        source = packed_source(file)
        guard.require(len(source.encode()) < 20_000, "bundled-workflow-step-too-large")
        template = template.replace(marker, "\n".join("          " + row for row in source.splitlines()))
    for op in ("validate", "publish"):
        marker = "          @" + op.upper() + "@"
        guard.require(template.count(marker) == 1, "invalid-release-template")
        source = bundled(release, op)
        guard.require(len(source.encode()) < 20_000, "bundled-workflow-step-too-large")
        template = template.replace(marker, "\n".join("          " + row for row in source.splitlines()))
    return template


def run_release(release, operation):
    try:
        release = guard.checked_release(release)
        api = guard.GitHub(os.environ.get("GH_TOKEN"))
        active = require_publisher(api, release)
        raw = os.environ.get("SOURCE_RUN") or ""
        guard.require(re.fullmatch(r"[1-9][0-9]{0,17}", raw), "invalid-source-run")
        source = int(raw)
        source_sha = guard.sha(os.environ.get("SOURCE_SHA"))
        dispatcher_evidence(api, release, source, source_sha, wait=(operation == "validate"))
        if active[3] is None:
            guard.require_first_journal(api, active)
            state = None
        else:
            state = decisions(api, release)
        snapshot = guard.digest([active, state])
        def still_active():
            guard.require(guard.live_release(api, release) == active, "release-control-changed")

        still_active()
        if operation == "validate":
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                output.write(f"digest={snapshot}\n")
            return
        guard.require(operation == "publish" and snapshot == os.environ.get("VALIDATION_DIGEST"),
                      "validation-snapshot-changed")
        app = app_token(os.environ.pop("ATTRIBUTION_APP_PEM", None), release)
        if active[3] is None:
            initialize_journal(app, active, still_active)
            return

        persist_revocations(api, app, active, state[1], still_active)

        def still_current():
            still_active()
            guard.require(decisions(api, release) == state, "changed-candidates-before-write")
            still_active()

        publish_snapshot(app, active, state, still_current, still_active)
    except guard.EvidenceError as exc:
        sys.exit(f"Publisher blocked ({exc})")
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        sys.exit("Publisher blocked (incomplete-evidence)")


def preflight(api, release, number, message):
    release = guard.checked_release(release)
    active = guard.live_release(api, release)
    guard.require(release["mode"] == "enforced", "non-enforcing-release")
    guard.require(active[3] is not None, "publisher-journal-initialization-only")
    state = decisions(api, release)
    base, prs, by_sha = state
    selected = [row for row in prs if row["pr"] == number]
    guard.require(len(selected) == 1 and selected[0]["draft"] is False, "missing-ready-pr")
    pr = selected[0]
    guard.require(pr["sha"] in by_sha, "missing-merge-candidate")
    marker, result = wanted(active, base, pr["sha"], by_sha[pr["sha"]])
    guard.require(result == "success", "missing-current-trusted-success")
    guard.require(matches(check_state(api, pr["sha"], CHECK), marker, result),
                  "candidate-reconciliation-required")
    journal, tracked = journal_state(api, CHECK, active[3])
    guard.require(journal is not None and pr["sha"] in tracked and not (tracked - by_sha.keys()),
                  "unresolved-publisher-journal")
    detail = api.get(f"pulls/{number}")
    guard.require(detail.get("mergeable") is True and detail["head"]["sha"] == pr["head"]
                  and detail["base"]["ref"] == "main" and not detail.get("auto_merge"), "pr-merge-state-changed")
    for name in guard.INCUMBENT_CHECKS:
        rows = exact_checks(api, pr["sha"], name) or exact_checks(api, pr["head"], name)
        guard.require(
            len(rows) == 1 and (rows[0].get("app") or {}).get("id") == guard.GITHUB_ACTIONS_ID
            and rows[0].get("status") == "completed" and rows[0].get("conclusion") == "success",
            "missing-current-incumbent-check",
        )
    reviews, _ = api.pages(f"pulls/{number}/reviews")
    latest = {}
    for review in sorted(reviews, key=lambda row: guard.positive(row.get("id"))):
        if review.get("state") in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            latest[guard.positive((review.get("user") or {}).get("id"))] = review["state"]
    guard.require("CHANGES_REQUESTED" not in latest.values(), "blocking-review")
    require_resolved_threads(api, number)
    actor, _ = api.request("GET", "/user")
    guard.admin(api, actor)
    delta = guard.guard_delta(api, base, pr["head"])
    guard.verify_message(message)
    receipt_id, _ = guard.merge_receipt(api, number, {
        "repo": guard.REPOSITORY_ID, "pr": number, "base": base, "head": pr["head"], "tree": pr["tree"],
        "actor": actor["id"], "method": "squash", "epoch": release["epoch"], "guard_delta": delta,
        "message_sha256": guard.message_digest(message),
    }, guard.trusted_now(api))
    guard.require(decisions(api, release) == state, "pr-changed-after-preflight")
    guard.require(matches(check_state(api, pr["sha"], CHECK), marker, "success"), "check-changed-after-preflight")
    guard.require(journal_state(api, CHECK, active[3]) == (journal, tracked), "journal-changed-after-preflight")
    require_resolved_threads(api, number)
    guard.require(guard.live_release(api, release) == active, "release-control-changed")
    return {"pr": number, "base": base, "head": pr["head"], "checked_sha": pr["sha"], "receipt": receipt_id}


def require_resolved_threads(api, number):
    query = (
        "query($pr:Int!, $cursor:String) { repository(owner:\"im-tnyx\", name:\"Tio-Money\") "
        "{ pullRequest(number:$pr) { reviewThreads(first:100,after:$cursor) "
        "{ nodes { isResolved } pageInfo { hasNextPage endCursor } } } } }"
    )
    cursor = None
    for _ in range(100):
        response, _ = api.request("POST", "/graphql", {"query": query, "variables": {"pr": number, "cursor": cursor}})
        guard.require(not response.get("errors"), "review-thread-evidence-unavailable")
        threads = response["data"]["repository"]["pullRequest"]["reviewThreads"]
        guard.require(all(row.get("isResolved") is True for row in threads["nodes"]), "unresolved-review-thread")
        page = threads["pageInfo"]
        if page["hasNextPage"] is False:
            return
        next_cursor = page.get("endCursor")
        guard.require(isinstance(next_cursor, str) and next_cursor and next_cursor != cursor,
                      "incomplete-review-thread-evidence")
        cursor = next_cursor
    raise guard.EvidenceError("incomplete-review-thread-evidence")


def prepare_merge_request(api, release, number, message):
    """Prepare an exact squash payload after preflight, without sending a merge."""
    title, _, body = message.partition("\n\n")
    guard.require(bool(title) and "\n" not in title and "\r" not in message
                  and message == title + ("\n\n" + body if body else ""),
                  "noncanonical-squash-message")
    receipt = preflight(api, release, number, message)
    return {
        "preflight": receipt,
        "message_sha256": guard.message_digest(message),
        "request": {
            "method": "PUT", "path": f"repos/{guard.REPOSITORY}/pulls/{number}/merge",
            "body": {"sha": receipt["head"], "merge_method": "squash",
                     "commit_title": title, "commit_message": body},
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    renderer = sub.add_parser("legacy-render", help="Historical receipt publisher reproduction only")
    sub.add_parser("render", help="Disabled after owner policy redesign")
    renderer.add_argument("--manifest", type=Path, required=True)
    sub.add_parser("dispatch")
    for command in ("preflight", "prepare-merge-request"):
        check = sub.add_parser(command)
        check.add_argument("--manifest", type=Path, required=True)
        check.add_argument("--pr", type=int, required=True)
        check.add_argument("--message", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "render":
        parser.error("Receipt publisher rendering is retired; use render_fixture133.py for the isolated fixture")
    if args.command == "dispatch":
        dispatch(guard.GitHub(os.environ.get("GH_TOKEN")))
    else:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        if args.command == "legacy-render":
            sys.stdout.write(render(manifest))
        else:
            with args.message.open(encoding="utf-8", newline="") as message:
                text = message.read()
            operation = preflight if args.command == "preflight" else prepare_merge_request
            print(json.dumps(operation(guard.GitHub(os.environ.get("GH_TOKEN")), manifest, args.pr, text)))


if __name__ == "__main__":
    try:
        main()
    except guard.EvidenceError as exc:
        sys.exit(f"Publisher blocked ({exc})")
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        sys.exit("Publisher blocked (incomplete-evidence)")
