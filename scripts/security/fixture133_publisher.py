"""One isolated, short observation of genuine App attribution for retained PR 133."""
import json
import os
import sys
import time
import attribution_guard as guard
import attribution_publisher as legacy
import native_attribution as native

TAG = "attribution-fixture-133-v1"
WORKFLOW = ".github/workflows/gate-2a3-publisher-poc.yml"
TARGET = "test/gate-2a3-actor-target"
HEAD_REF = "test/gate-6-15-source-fixture"
HEAD = "3073465fc1f51ebed397a9b58295ed7bce368265"
BASE = "9462b7528908e0ee97dac2a7bb9f533c67f2b7b9"
MERGE = "322ffc51a9383122584293d740763fd806c5bfa1"
INSTALLATION = 163766339
CHECK = "Commit attribution guard"
CI = {"static": ".github/workflows/phase-0-checks.yml",
      "Governance / Python, links and commit attribution": ".github/workflows/gate-2a3-actor-ci.yml"}


def context(api):
    expected = {"GITHUB_REPOSITORY_ID": str(guard.REPOSITORY_ID),
                "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_RUN_ATTEMPT": "1",
                "GITHUB_REF": "refs/tags/" + TAG, "GITHUB_ACTOR_ID": str(guard.OWNER_ID),
                "GITHUB_TRIGGERING_ACTOR": "im-tnyx", "FIXTURE_PR": "133",
                "GITHUB_WORKFLOW_REF": guard.REPOSITORY + "/" + WORKFLOW + "@refs/tags/" + TAG}
    guard.require(all(os.environ.get(k) == v for k, v in expected.items()), "wrong-fixture-context")
    sha = guard.sha(os.environ.get("GITHUB_SHA"))
    guard.require(os.environ.get("GITHUB_WORKFLOW_SHA") == sha, "wrong-workflow-sha")
    tag = api.get("git/ref/tags/" + TAG)["object"]
    guard.require(tag["type"] == "commit" and tag["sha"] == sha, "fixture-tag-changed")
    tree = api.get("git/trees/" + guard.tree_at(api, sha) + "?recursive=1")
    guard.require(tree.get("truncated") is False and
                  [(e["path"], e["mode"], e["type"]) for e in tree["tree"] if e["type"] != "tree"]
                  == [(WORKFLOW, "100644", "blob")], "wrong-fixture-tree")


def evaluate(api):
    facts = native.candidate(api, 133, TARGET)
    guard.require((facts["head"], facts["base"], facts["candidate"], facts["head_ref"]) ==
                  (HEAD, BASE, MERGE, HEAD_REF), "fixture-changed")
    # With no test-merge verdict, GitHub uses the head verdict. Refuse precedence changes.
    checks, envelopes = api.pages(f"commits/{MERGE}/check-runs", key="check_runs", params={"filter": "all"})
    guard.require(all(p["total_count"] == len(checks) for p in envelopes), "incomplete-candidate-checks")
    statuses, _ = api.pages(f"commits/{MERGE}/statuses")
    guard.require(not checks and not statuses, "candidate-check-precedence-changed")
    others, _ = api.pages("pulls", params={"state": "open"})
    guard.require(api.get("branches/main")["commit"]["sha"] != HEAD, "production-sha-alias")
    guard.require(all(p["number"] == 133 or
                      (p["head"]["sha"] != HEAD and p.get("merge_commit_sha") != HEAD)
                      for p in others), "other-pr-sha-alias")
    rows, pages = api.pages(f"commits/{HEAD}/check-runs", key="check_runs", params={"filter": "all"})
    guard.require(all(p["total_count"] == len(rows) for p in pages), "incomplete-check-list")
    proof = []
    for name, path in CI.items():
        matching = [r for r in rows if r["name"] == name and r["app"]["id"] == guard.GITHUB_ACTIONS_ID]
        guard.require(len(matching) == 1, "ambiguous-required-ci")
        check = matching[0]
        guard.require(check["head_sha"] == HEAD and check["status"] == "completed"
                      and check["conclusion"] == "success", "required-ci-failed")
        job = api.get(f"actions/jobs/{check['id']}")
        run = api.get(f"actions/runs/{job['run_id']}")
        registered = api.get("actions/workflows/" + path.rsplit("/", 1)[1])
        associated = run.get("pull_requests", [])
        guard.require(len(associated) == 1 and associated[0]["number"] == 133
                      and associated[0]["base"]["sha"] == BASE
                      and associated[0]["base"]["ref"] == TARGET
                      and associated[0]["head"]["sha"] == HEAD
                      and associated[0]["head"]["ref"] == HEAD_REF
                      and all(associated[0][side]["repo"]["id"] == guard.REPOSITORY_ID
                              for side in ("base", "head")), "ci-pr-binding-mismatch")
        guard.require(job["id"] == check["id"] and job["name"] == name
                      and job["head_sha"] == HEAD and job["status"] == "completed"
                      and job["conclusion"] == "success" and run["head_sha"] == HEAD
                      and run["event"] == "pull_request" and run["run_attempt"] == 1
                      and run["status"] == "completed" and run["conclusion"] == "success"
                      and run["path"] == path and run["workflow_id"] == registered["id"]
                      and run["repository"]["id"] == guard.REPOSITORY_ID
                      and run["head_repository"]["id"] == guard.REPOSITORY_ID, "untrusted-ci-run")
        if name == "static":
            guard.require(str(run["id"]) == os.environ.get("SOURCE_RUN"), "wrong-source-run")
        proof.append([name, check["id"], run["id"]])
    facts["ci"] = proof
    return facts


def verify_check(row, identifier, conclusion):
    guard.require(row["head_sha"] == HEAD and row["name"] == CHECK
                  and row["app"]["id"] == legacy.APP_ID and row["external_id"] == identifier
                  and row["status"] == "completed" and row["conclusion"] == conclusion,
                  "check-readback-mismatch")


def run(operation):
    api = guard.GitHub(os.environ.get("GH_TOKEN"))
    context(api)
    facts = evaluate(api)
    guard.require(evaluate(api) == facts, "fixture-raced")
    snapshot = guard.digest(facts)
    if operation == "validate":
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            out.write("digest=" + snapshot + "\n")
        return
    guard.require(operation == "publish" and os.environ.get("VALIDATION_DIGEST") == snapshot,
                  "admission-changed")
    app = legacy.app_token(os.environ.pop("ATTRIBUTION_APP_PEM", None), {"installation_id": INSTALLATION})
    check_id = None
    identifier = "fixture133:" + os.environ["GITHUB_RUN_ID"] + ":" + snapshot
    try:
        context(api)
        guard.require(evaluate(api) == facts, "fixture-changed-before-write")
        rows, _ = api.pages(f"commits/{HEAD}/check-runs", key="check_runs", params={"filter": "all"})
        guard.require(not any(r["name"] == CHECK and r["app"]["id"] == legacy.APP_ID for r in rows),
                      "existing-app-verdict")
        # Create red first so uncertainty after the write cannot silently open the fixture.
        body = {"name": CHECK, "head_sha": HEAD, "external_id": identifier,
                "status": "completed", "conclusion": "failure",
                "output": {"title": "Fixture admission pending", "summary": json.dumps(facts, sort_keys=True)}}
        row, _ = app.repo("POST", "check-runs", body)
        check_id = guard.positive(row["id"])
        verify_check(row, identifier, "failure")
        guard.require(evaluate(api) == facts, "fixture-changed-after-create")
        app.repo("PATCH", f"check-runs/{check_id}", {"conclusion": "success"})
        verify_check(api.get(f"check-runs/{check_id}"), identifier, "success")
        print(f"Fixture App check {check_id}: genuine attribution success; no merge authorization")
        time.sleep(60)
    finally:
        try:
            if check_id is not None:
                app.repo("PATCH", f"check-runs/{check_id}", {"conclusion": "failure"})
                verify_check(api.get(f"check-runs/{check_id}"), identifier, "failure")
                print(f"Fixture App check {check_id}: observation ended")
        finally:
            app.request("DELETE", "/installation/token")


if __name__ == "__main__":
    try:
        run(sys.argv[1])
    except Exception:
        sys.exit("Fixture publisher blocked; inspect retained public evidence and check state")
