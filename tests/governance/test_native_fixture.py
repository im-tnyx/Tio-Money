import copy
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/security"))
import fixture133_publisher as fixture
import native_attribution as native
import render_fixture133 as renderer

g = native.guard
FACTS = {"pr": 133, "head": fixture.HEAD, "base": fixture.BASE,
         "candidate": fixture.MERGE, "head_ref": fixture.HEAD_REF,
         "tree": "a" * 40, "identities": [[fixture.HEAD, 1, 1, "unsigned"]]}


def fixture_api():
    api = Mock()
    rows = []
    values = {"branches/main": {"commit": {"sha": "a" * 40}}}
    for index, (name, path) in enumerate(fixture.CI.items(), 10):
        rows.append({"name": name, "app": {"id": g.GITHUB_ACTIONS_ID}, "id": index,
                     "head_sha": fixture.HEAD, "status": "completed", "conclusion": "success"})
        values[f"actions/jobs/{index}"] = dict(rows[-1], run_id=index + 10)
        values[f"actions/runs/{index + 10}"] = {
            "id": index + 10, "head_sha": fixture.HEAD, "event": "pull_request", "run_attempt": 1,
            "status": "completed", "conclusion": "success", "path": path, "workflow_id": index,
            "repository": {"id": g.REPOSITORY_ID}, "head_repository": {"id": g.REPOSITORY_ID},
            "pull_requests": [{"number": 133, "base": {"sha": fixture.BASE, "ref": fixture.TARGET, "repo": {"id": g.REPOSITORY_ID}}, "head": {"sha": fixture.HEAD, "ref": fixture.HEAD_REF, "repo": {"id": g.REPOSITORY_ID}}}]}
        values["actions/workflows/" + path.rsplit("/", 1)[1]] = {"id": index}
    api.get.side_effect = lambda key: copy.deepcopy(values[key])
    api.pages.side_effect = lambda path, **kw: (copy.deepcopy(rows), [{"total_count": len(rows)}]) if fixture.HEAD in path else ([], [])
    return api, rows, values


class NativeFixtureTests(unittest.TestCase):
    def test_untrusted_dispatch_never_reads_or_writes(self):
        api = Mock()
        with patch.dict(os.environ, {"GITHUB_REF": "refs/heads/main"}, clear=True):
            with self.assertRaises(g.EvidenceError): fixture.context(api)
        api.get.assert_not_called()

    def test_context_accepts_only_exact_immutable_workflow_tree(self):
        sha = "a" * 40
        env = {"GITHUB_REPOSITORY_ID": str(g.REPOSITORY_ID), "GITHUB_EVENT_NAME": "workflow_dispatch",
               "GITHUB_RUN_ATTEMPT": "1", "GITHUB_REF": "refs/tags/" + fixture.TAG,
               "GITHUB_ACTOR_ID": str(g.OWNER_ID), "GITHUB_TRIGGERING_ACTOR": "im-tnyx", "FIXTURE_PR": "133",
               "GITHUB_WORKFLOW_REF": g.REPOSITORY + "/" + fixture.WORKFLOW + "@refs/tags/" + fixture.TAG,
               "GITHUB_SHA": sha, "GITHUB_WORKFLOW_SHA": sha}
        for mutation in ("pass", "tag", "extra-file", "truncated", "mode", "actor", "attempt", "workflow-sha"):
            api = Mock()
            tag = {"object": {"type": "commit", "sha": sha}}
            tree = {"truncated": False, "tree": [{"path": fixture.WORKFLOW, "mode": "100644", "type": "blob"}]}
            current = dict(env)
            if mutation == "tag": tag["object"]["sha"] = "b" * 40
            if mutation == "extra-file": tree["tree"].append({"path": "other", "mode": "100644", "type": "blob"})
            if mutation == "truncated": tree["truncated"] = True
            if mutation == "mode": tree["tree"][0]["mode"] = "120000"
            if mutation == "actor": current["GITHUB_ACTOR_ID"] = "99"
            if mutation == "attempt": current["GITHUB_RUN_ATTEMPT"] = "2"
            if mutation == "workflow-sha": current["GITHUB_WORKFLOW_SHA"] = "b" * 40
            api.get.side_effect = [tag, tree]
            with self.subTest(mutation=mutation), patch.dict(os.environ, current, clear=True), patch.object(g, "tree_at", return_value="c" * 40):
                if mutation == "pass": fixture.context(api)
                else:
                    with self.assertRaises(g.EvidenceError): fixture.context(api)

    def test_incomplete_check_inventory_rejects(self):
        api, rows, _ = fixture_api()
        api.pages.side_effect = lambda path, **kw: (rows, [{"total_count": 99}]) if fixture.HEAD in path else ([], [])
        with patch.object(native, "candidate", return_value=FACTS), self.assertRaises(g.EvidenceError):
            fixture.evaluate(api)

    def test_candidate_inventory_and_sha_aliases_reject(self):
        for mutation in ("incomplete-merge", "main-alias", "other-head", "other-merge"):
            api, rows, values = fixture_api()
            if mutation == "main-alias": values["branches/main"]["commit"]["sha"] = fixture.HEAD
            def pages(path, **kwargs):
                if path == "pulls":
                    return ([{"number": 99, "head": {"sha": fixture.HEAD if mutation == "other-head" else "b" * 40},
                              "merge_commit_sha": fixture.HEAD if mutation == "other-merge" else "c" * 40}], [])
                if fixture.MERGE in path and mutation == "incomplete-merge":
                    return ([], [{"total_count": 1}])
                return (rows, [{"total_count": len(rows)}]) if fixture.HEAD in path else ([], [])
            api.pages.side_effect = pages
            with self.subTest(mutation=mutation), patch.object(native, "candidate", return_value=FACTS), self.assertRaises(g.EvidenceError):
                fixture.evaluate(api)

    def test_positive_and_untrusted_ci_fail_closed(self):
        for mutation in ("pass", "app", "failed", "skip", "path", "attempt", "fork", "duplicate", "pr-binding"):
            api, rows, values = fixture_api()
            if mutation == "app": rows[0]["app"]["id"] = 999
            if mutation == "failed": rows[0]["conclusion"] = "failure"
            if mutation == "skip": values["actions/jobs/10"]["conclusion"] = "skipped"
            if mutation == "path": values["actions/runs/20"]["path"] = ".github/workflows/untrusted.yml"
            if mutation == "attempt": values["actions/runs/20"]["run_attempt"] = 2
            if mutation == "fork": values["actions/runs/20"]["head_repository"]["id"] = 5
            if mutation == "pr-binding": values["actions/runs/20"]["pull_requests"][0]["number"] = 132
            if mutation == "duplicate": rows.append(copy.deepcopy(rows[0]))
            with self.subTest(mutation=mutation), patch.object(native, "candidate", return_value=FACTS), patch.dict(os.environ, {"SOURCE_RUN": "20"}):
                if mutation == "pass":
                    self.assertEqual(len(fixture.evaluate(api)["ci"]), 2)
                else:
                    with self.assertRaises(g.EvidenceError): fixture.evaluate(api)

    def test_changed_candidate_and_merge_verdict_reject(self):
        api, _, _ = fixture_api()
        changed = dict(FACTS, head="f" * 40)
        with patch.object(native, "candidate", return_value=changed), self.assertRaises(g.EvidenceError):
            fixture.evaluate(api)
        api.pages.return_value = ([{"name": "any"}], [])
        api.pages.side_effect = None
        with patch.object(native, "candidate", return_value=FACTS), self.assertRaises(g.EvidenceError):
            fixture.evaluate(api)

    def test_native_candidate_identity_and_parent_checks(self):
        api = Mock()
        pr = {"number": 133, "state": "open", "merged": False, "draft": False, "mergeable": True,
              "base": {"ref": "main", "repo": {"id": g.REPOSITORY_ID}},
              "head": {"sha": fixture.HEAD, "ref": "source", "repo": {"id": g.REPOSITORY_ID}},
              "merge_commit_sha": fixture.MERGE}
        values = {"pulls/133": pr, "branches/main": {"commit": {"sha": fixture.BASE}},
                  "git/ref/pull/133/merge": {"object": {"type": "commit", "sha": fixture.MERGE, "url": "url"}},
                  "git/commits/" + fixture.MERGE: {"sha": fixture.MERGE, "parents": [{"sha": fixture.BASE}, {"sha": fixture.HEAD}], "tree": {"sha": "a" * 40}},
                  "commits/" + fixture.HEAD: {"sha": fixture.HEAD}}
        api.get.side_effect = lambda k: values[k]
        with patch.object(g, "compare_range", return_value=[fixture.HEAD]), patch.object(g, "verify_attribution", return_value=["identity"]) as verify, patch.object(g, "merge_receipt", side_effect=AssertionError("receipts cannot grant attribution")):
            self.assertEqual(native.candidate(api, 133, "main")["identities"], [["identity"]])
            verify.side_effect = g.EvidenceError("bad-identity")
            with self.assertRaises(g.EvidenceError): native.candidate(api, 133, "main")
            pr["head"]["repo"]["id"] = 4
            with self.assertRaises(g.EvidenceError): native.candidate(api, 133, "main")

    def test_red_first_retirement_and_token_revocation(self):
        api, app = Mock(), Mock()
        api.pages.return_value = ([], [])
        identifier = "fixture133:8:" + g.digest(FACTS)
        row = {"id": 91, "head_sha": fixture.HEAD, "name": fixture.CHECK,
               "app": {"id": fixture.legacy.APP_ID}, "external_id": identifier,
               "status": "completed", "conclusion": "failure"}
        app.repo.side_effect = lambda method, path, body: (dict(row), "") if method == "POST" else (None, "")
        api.get.side_effect = [dict(row, conclusion="success"), row]
        with patch.object(g, "GitHub", return_value=api), patch.object(fixture, "context"), patch.object(fixture, "evaluate", return_value=FACTS), patch.object(fixture.legacy, "app_token", return_value=app), patch.object(fixture.time, "sleep", side_effect=RuntimeError("observation-interrupted")), patch.dict(os.environ, {"VALIDATION_DIGEST": g.digest(FACTS), "GITHUB_RUN_ID": "8", "ATTRIBUTION_APP_PEM": "test"}):
            with self.assertRaises(RuntimeError): fixture.run("publish")
        self.assertEqual([c.args[2]["conclusion"] for c in app.repo.call_args_list], ["failure", "success", "failure"])
        app.request.assert_called_once_with("DELETE", "/installation/token")

    def test_admission_mismatch_never_acquires_key(self):
        with patch.object(fixture, "context"), patch.object(fixture, "evaluate", return_value=FACTS), patch.object(fixture.legacy, "app_token") as token, patch.dict(os.environ, {"VALIDATION_DIGEST": "wrong"}):
            with self.assertRaises(g.EvidenceError): fixture.run("publish")
            token.assert_not_called()

    def test_wrong_source_readback_fails(self):
        row = {"head_sha": fixture.HEAD, "name": fixture.CHECK, "app": {"id": 15368},
               "external_id": "id", "status": "completed", "conclusion": "success"}
        with self.assertRaises(g.EvidenceError): fixture.verify_check(row, "id", "success")

    def test_deterministic_artifact_and_credential_boundary(self):
        first = renderer.render()
        self.assertEqual(first, renderer.render())
        self.assertEqual(first, (ROOT / "docs/security/artifacts/fixture133-publisher.yml").read_text())
        admission, publication = first.split("  publish:")
        self.assertNotIn("secrets.", admission)
        self.assertIn("environment: attribution-fixture-133-v1", publication)
        self.assertEqual(first.count("secrets."), 1)
        self.assertNotIn("checkout@", first)
