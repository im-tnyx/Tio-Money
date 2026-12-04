"""Native attribution facts; owner merge authorization is an operating procedure."""
import argparse
import json
import os
import sys
import attribution_guard as guard


def candidate(api, number, target):
    pr = api.get(f"pulls/{number}")
    guard.require(pr.get("number") == number and pr.get("state") == "open"
                  and pr.get("merged") is False and pr.get("draft") is False
                  and pr.get("mergeable") is True, "candidate-not-ready")
    for side in ("base", "head"):
        guard.require(pr[side]["repo"]["id"] == guard.REPOSITORY_ID, "external-candidate")
    guard.require(pr["base"]["ref"] == target, "wrong-target")
    base = guard.sha(api.get("branches/" + target)["commit"]["sha"])
    head = guard.sha(pr["head"]["sha"])
    merge = guard.sha(pr["merge_commit_sha"])
    ref = api.get(f"git/ref/pull/{number}/merge")["object"]
    commit = api.get("git/commits/" + merge)
    guard.require(ref == {"type": "commit", "sha": merge, "url": ref.get("url")}
                  and commit["sha"] == merge
                  and [p["sha"] for p in commit["parents"]] == [base, head], "stale-candidate")
    commits = guard.compare_range(api, base, head)
    guard.require(bool(commits), "empty-candidate")
    identities = []
    for oid in commits:
        row = api.get("commits/" + oid)
        guard.require(row["sha"] == oid, "wrong-commit")
        identities.append(guard.verify_attribution(row, api))
    return {"pr": number, "target": target, "base": base, "head": head, "candidate": merge,
            "tree": guard.sha(commit["tree"]["sha"]), "identities": identities,
            "head_ref": pr["head"]["ref"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--target", default="main")
    args = parser.parse_args()
    api = guard.GitHub(os.environ.get("GH_TOKEN"))
    first = candidate(api, args.pr, args.target)
    guard.require(candidate(api, args.pr, args.target) == first, "candidate-changed")
    print(json.dumps(first, sort_keys=True))
    print("Attribution facts only. Explicit owner merge permission, 24-hour validity, "
          "withdrawal review, fresh CI/preflight and post-merge verification remain required.")


if __name__ == "__main__":
    try:
        main()
    except (guard.EvidenceError, KeyError, TypeError, ValueError):
        sys.exit("Native attribution blocked: incomplete or invalid evidence")
