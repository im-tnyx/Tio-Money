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
from datetime import datetime, timezone
from pathlib import Path

import attribution_guard as guard

APP_ID = 5032971
CHECK = "Commit attribution guard"
SHADOW_CHECK = "Commit attribution guard (shadow)"
TAG = re.compile(r"attribution-publisher-v[1-9][0-9]{0,8}\Z")
EPOCH = re.compile(r"[a-z0-9.-]{1,50}\Z")
TRIGGERS = {"pull_request_target", "push", "workflow_dispatch"}
PUBLISHER_SOURCES = {"push", "workflow_dispatch"}
ROOT = Path(__file__).resolve().parent


def checked_release(release):
    guard.require(isinstance(release, dict) and set(release) == {
        "tag", "epoch", "dispatcher_blob", "audit_anchor", "installation_id", "mode",
    }, "incomplete-release-manifest")
    guard.require(TAG.fullmatch(release["tag"]) and EPOCH.fullmatch(release["epoch"]), "invalid-release")
    guard.require(release["mode"] in {"shadow", "enforced"}, "invalid-release-mode")
    guard.sha(release["dispatcher_blob"])
    guard.sha(release["audit_anchor"])
    guard.positive(release["installation_id"])
    return dict(sorted(release.items()))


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
        and run.get("run_attempt") == 1 and run.get("event") in PUBLISHER_SOURCES
        and (run.get("repository") or {}).get("id") == guard.REPOSITORY_ID
        and (run.get("head_repository") or {}).get("id") == guard.REPOSITORY_ID
        and run.get("workflow_id") == registered.get("id") and registered.get("path") == guard.GUARD_WORKFLOW
        and (run.get("path") or "").split("@", 1)[0] == guard.GUARD_WORKFLOW
        and run.get("head_branch") == "main" and run.get("head_sha") == source_sha,
        "unverified-dispatcher-run",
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


def audit_is_current(api, release, base):
    if release["mode"] == "shadow" or base == release["audit_anchor"]:
        return
    rows = exact_checks(api, base, guard.AUDIT_CONTEXT)
    guard.require(len(rows) == 1, "missing-or-ambiguous-base-audit")
    row = rows[0]
    prefix = re.escape(f"https://github.com/{guard.REPOSITORY}/actions/runs/")
    link = re.fullmatch(prefix + r"([1-9][0-9]*)(?:/job/[1-9][0-9]*)?", row.get("details_url") or "")
    guard.require(
        (row.get("app") or {}).get("id") == guard.GITHUB_ACTIONS_ID and row.get("status") == "completed"
        and row.get("conclusion") == "success" and link, "missing-or-stale-base-audit",
    )
    run = api.get(f"actions/runs/{int(link[1])}")
    guard.require(
        run.get("head_sha") == base and run.get("head_branch") == "main" and run.get("event") == "push"
        and run.get("status") == "completed" and run.get("conclusion") == "success"
        and (run.get("repository") or {}).get("id") == guard.REPOSITORY_ID
        and (run.get("head_repository") or {}).get("id") == guard.REPOSITORY_ID
        and (run.get("path") or "").split("@", 1)[0] == guard.AUDIT_WORKFLOW,
        "untrusted-base-audit",
    )


def candidate_decision(api, release, base, pr):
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
        }, datetime.now(timezone.utc))
        authority = guard.digest(receipt)
    return {"commits": identities, "guard_delta": delta, "guard_authority": authority}


def decisions(api, release):
    base, prs = active_prs(api)
    by_sha = {}
    try:
        audit_is_current(api, release, base)
        audit_error = None
    except guard.EvidenceError as exc:
        audit_error = str(exc)
    for pr in prs:
        if pr["sha"] is None:
            continue
        try:
            guard.require(audit_error is None, audit_error)
            evidence = candidate_decision(api, release, base, pr)
            verdict = {"result": "success", "evidence": evidence}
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


def wanted(release, base, oid, records):
    identity = {
        "repository": guard.REPOSITORY_ID, "release": release, "base": base, "evaluated_sha": oid,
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


def reconcile(api, oid, name, marker, conclusion, still_current):
    row = check_state(api, oid, name)
    still_current()
    if matches(row, marker, conclusion):
        return row["id"]
    payload = {
        "name": name, "status": "completed", "conclusion": conclusion, "external_id": marker,
        "output": {"title": "Commit attribution", "summary": f"Policy verdict: {conclusion}."},
    }
    try:
        if row:
            api.repo("PATCH", f"check-runs/{row['id']}", payload)
        else:
            api.repo("POST", "check-runs", {**payload, "head_sha": oid})
    except guard.EvidenceError:
        # Resolve an uncertain response through the same canonical record. Never blindly retry a write.
        pass
    observed = check_state(api, oid, name)
    guard.require(matches(observed, marker, conclusion), "unconfirmed-check-write")
    if conclusion == "success":
        try:
            still_current()
        except guard.EvidenceError:
            invalidated = "invalidated:" + marker
            try:
                api.repo("PATCH", f"check-runs/{observed['id']}", {
                    **payload, "external_id": invalidated, "conclusion": "failure",
                    "output": {"title": "Commit attribution", "summary": "Evidence changed during publication."},
                })
            except guard.EvidenceError:
                pass
            guard.require(matches(check_state(api, oid, name), invalidated, "failure"),
                          "possibly-stale-success-requires-merge-hold")
            raise guard.EvidenceError("success-invalidated-after-write") from None
    print(f"Reconciled check {observed['id']} at {oid}: {conclusion}")
    return observed["id"]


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
    if event == "pull_request_target":
        # Normalize to a protected-main workflow_dispatch run before requesting a candidate verdict.
        api.repo("POST", "actions/workflows/commit-attribution-guard.yml/dispatches", {"ref": "main"})
        return
    tag = os.environ.get("ATTRIBUTION_PUBLISHER_TAG") or ""
    pinned = guard.sha(os.environ.get("ATTRIBUTION_PUBLISHER_SHA"))
    guard.require(TAG.fullmatch(tag), "invalid-dispatch-tag")
    ref = api.get("git/ref/tags/" + tag).get("object") or {}
    guard.require(ref.get("type") == "commit" and ref.get("sha") == pinned, "untrusted-dispatch-ref")
    number = guard.positive(int(os.environ["GITHUB_RUN_ID"]))
    api.repo("POST", "actions/workflows/commit-attribution-publisher.yml/dispatches", {
        "ref": tag, "inputs": {"source_run": str(number), "source_sha": commit},
    })


def bundled(release, operation):
    sources = b"\0".join((ROOT / name).read_bytes() for name in ("attribution_guard.py", "attribution_publisher.py"))
    compressed = base64.b64encode(lzma.compress(sources, preset=9)).decode("ascii")
    packed = "\n".join("    " + repr(line) for line in textwrap.wrap(compressed, 96))
    return "\n".join((
        "import base64, lzma, sys, types",
        f"packed = (\n{packed}\n)",
        "guard_source, publisher_source = lzma.decompress(base64.b64decode(packed, validate=True)).split(b'\\0')",
        'guard_module = types.ModuleType("attribution_guard")',
        'guard_module.__file__ = "attribution_guard.py"',
        'sys.modules["attribution_guard"] = guard_module',
        "exec(compile(guard_source, guard_module.__file__, 'exec'), guard_module.__dict__)",
        'publisher_module = types.ModuleType("attribution_publisher")',
        'publisher_module.__file__ = "attribution_publisher.py"',
        "exec(compile(publisher_source, publisher_module.__file__, 'exec'), publisher_module.__dict__)",
        f"publisher_module.run_release({release!r}, {operation!r})",
    ))


def render(release):
    release = checked_release(release)
    template = (ROOT / "attribution-publisher.yml.in").read_text(encoding="utf-8")
    template = template.replace("@TAG@", release["tag"])
    for op in ("validate", "publish"):
        marker = "          @" + op.upper() + "@"
        guard.require(template.count(marker) == 1, "invalid-release-template")
        source = bundled(release, op)
        guard.require(len(source.encode()) < 20_000, "bundled-workflow-step-too-large")
        template = template.replace(marker, "\n".join("          " + row for row in source.splitlines()))
    return template


def run_release(release, operation):
    try:
        release = checked_release(release)
        api = guard.GitHub(os.environ.get("GH_TOKEN"))
        require_publisher(api, release)
        raw = os.environ.get("SOURCE_RUN") or ""
        guard.require(re.fullmatch(r"[1-9][0-9]{0,17}", raw), "invalid-source-run")
        source = int(raw)
        source_sha = guard.sha(os.environ.get("SOURCE_SHA"))
        dispatcher_evidence(api, release, source, source_sha, wait=(operation == "validate"))
        state = decisions(api, release)
        base, prs, by_sha = state
        snapshot = guard.digest(state)
        if operation == "validate":
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                output.write(f"digest={snapshot}\n")
            return
        guard.require(operation == "publish" and snapshot == os.environ.get("VALIDATION_DIGEST"),
                      "validation-snapshot-changed")
        if not by_sha:
            return
        app = app_token(os.environ.pop("ATTRIBUTION_APP_PEM", None), release)
        name = SHADOW_CHECK if release["mode"] == "shadow" else CHECK

        def still_current():
            require_publisher(api, release)
            guard.require(decisions(api, release) == state, "changed-candidates-before-write")

        for oid, records in sorted(by_sha.items()):
            marker, outcome = wanted(release, base, oid, records)
            reconcile(app, oid, name, marker, outcome, still_current)
    except guard.EvidenceError as exc:
        sys.exit(f"Publisher blocked ({exc})")
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        sys.exit("Publisher blocked (incomplete-evidence)")


def preflight(api, release, number, message):
    release = checked_release(release)
    guard.require(release["mode"] == "enforced", "non-enforcing-release")
    state = decisions(api, release)
    base, prs, by_sha = state
    selected = [row for row in prs if row["pr"] == number]
    guard.require(len(selected) == 1 and selected[0]["draft"] is False, "missing-ready-pr")
    pr = selected[0]
    guard.require(pr["sha"] in by_sha, "missing-merge-candidate")
    marker, result = wanted(release, base, pr["sha"], by_sha[pr["sha"]])
    guard.require(result == "success" and matches(check_state(api, pr["sha"], CHECK), marker, result),
                  "missing-current-trusted-success")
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
    }, datetime.now(timezone.utc))
    guard.require(decisions(api, release) == state, "pr-changed-after-preflight")
    guard.require(matches(check_state(api, pr["sha"], CHECK), marker, "success"), "check-changed-after-preflight")
    require_resolved_threads(api, number)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    renderer = sub.add_parser("render")
    renderer.add_argument("--manifest", type=Path, required=True)
    sub.add_parser("dispatch")
    check = sub.add_parser("preflight")
    check.add_argument("--manifest", type=Path, required=True)
    check.add_argument("--pr", type=int, required=True)
    check.add_argument("--message", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "dispatch":
        dispatch(guard.GitHub(os.environ.get("GH_TOKEN")))
    else:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        if args.command == "render":
            sys.stdout.write(render(manifest))
        else:
            with args.message.open(encoding="utf-8", newline="") as message:
                text = message.read()
            print(json.dumps(preflight(guard.GitHub(os.environ.get("GH_TOKEN")), manifest, args.pr, text)))


if __name__ == "__main__":
    try:
        main()
    except guard.EvidenceError as exc:
        sys.exit(f"Publisher blocked ({exc})")
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        sys.exit("Publisher blocked (incomplete-evidence)")
