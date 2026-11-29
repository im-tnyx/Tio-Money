import os
import re
import sys
import textwrap
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "security"))
import attribution_guard as guard
import attribution_publisher as publisher

BASE, HEAD, CANDIDATE, TREE = "a" * 40, "b" * 40, "c" * 40, "d" * 40
MANIFEST = {"tag": "attribution-publisher-v1", "epoch": "v1", "dispatcher_blob": "e" * 40,
            "audit_anchor": BASE, "installation_id": 27, "mode": "shadow"}
PR = {"pr": 12, "head": HEAD, "head_repo": guard.REPOSITORY_ID, "base": BASE,
      "sha": CANDIDATE, "parent": BASE, "tree": TREE, "draft": False}
RECORD = {"pr": PR, "result": "success", "evidence": {"commits": [HEAD], "guard_delta": None}}
MARKER, _ = publisher.wanted(MANIFEST, BASE, CANDIDATE, [RECORD])


def check(marker=MARKER, result="success", source=publisher.APP_ID):
    return {"id": 24, "head_sha": CANDIDATE, "name": publisher.CHECK, "app": {"id": source},
            "status": "completed", "conclusion": result, "external_id": marker}


class ReleaseTests(unittest.TestCase):
    def test_deterministic_release_separates_key_access(self):
        rendered = publisher.render(dict(MANIFEST))
        self.assertEqual(rendered, publisher.render(dict(MANIFEST)))
        self.assertEqual(rendered, publisher.render(dict(reversed(list(MANIFEST.items())))))
        self.assertNotEqual(rendered, publisher.render(dict(MANIFEST, epoch="v2")))
        validate, publish = rendered.split("\n  publish:\n", 1)
        self.assertNotIn("secrets.", validate)
        self.assertNotIn("\n    environment:", validate)
        self.assertIn("needs: validate", publish)
        self.assertIn("environment: '" + MANIFEST["tag"] + "'", publish)
        self.assertEqual(publish.count("secrets.ATTRIBUTION_APP_PEM"), 1)
        self.assertNotIn("uses: actions/checkout", rendered)
        self.assertNotIn("actions: write", rendered)
        bodies = re.findall(r"python3 - <<'PY'\n(.*?)\n          PY", rendered, flags=re.S)
        self.assertEqual(len(bodies), 2)
        for body in bodies:
            source = textwrap.dedent(body)
            self.assertLess(len(source.encode()), 20_000)
            compile(source, "publisher-release", "exec")
            with patch.dict(sys.modules):
                scope = {}
                exec(compile(source.rsplit("\n", 1)[0], "publisher-build", "exec"), scope)
                self.assertTrue(callable(scope["publisher_module"].run_release))

    def test_main_registration_inert_and_other_workflows_secretless(self):
        main = (ROOT / guard.PUBLISHER_WORKFLOW).read_text(encoding="utf-8")
        self.assertIn("if: ${{ false }}", main)
        self.assertNotIn("secrets.", main)
        self.assertNotIn("environment:", main)
        launch = (ROOT / guard.GUARD_WORKFLOW).read_text(encoding="utf-8")
        push = (ROOT / ".github/workflows/commit-attribution-push.yml").read_text(encoding="utf-8")
        audit = (ROOT / guard.AUDIT_WORKFLOW).read_text(encoding="utf-8")
        self.assertIn("ATTRIBUTION_DISPATCH_ENABLED == 'true'", launch)
        self.assertIn("ref: ${{ github.workflow_sha }}", launch)
        self.assertEqual(launch.count("actions: write"), 1)
        for workflow in (push, launch, audit):
            self.assertNotIn("secrets.", workflow)
            self.assertNotIn("schedule:", workflow)
            self.assertIn("persist-credentials: false", workflow)
        self.assertIn("branches: ['**']", push)
        self.assertIn("fetch-depth: 0", push)

    def test_invalid_manifest_fails_closed(self):
        for change in ({"tag": "main"}, {"epoch": "evil\nid"}, {"dispatcher_blob": "bad"},
                       {"installation_id": True}, {"mode": "auto"}):
            with self.subTest(change=change), self.assertRaises(guard.EvidenceError):
                publisher.render(dict(MANIFEST, **change))

    def test_publisher_checks_exact_repo_event_ref_workflow_and_tree(self):
        ref = "refs/tags/" + MANIFEST["tag"]
        env = {"GITHUB_REPOSITORY_ID": str(guard.REPOSITORY_ID), "GITHUB_EVENT_NAME": "workflow_dispatch",
               "GITHUB_RUN_ATTEMPT": "1", "GITHUB_SHA": HEAD, "GITHUB_WORKFLOW_SHA": HEAD, "GITHUB_REF": ref,
               "GITHUB_WORKFLOW_REF": guard.REPOSITORY + "/" + guard.PUBLISHER_WORKFLOW + "@" + ref}
        api = Mock()
        api.get.side_effect = [{"object": {"type": "commit", "sha": HEAD}}, {"sha": HEAD, "tree": {"sha": TREE}},
                               {"truncated": False, "tree": [{"path": guard.PUBLISHER_WORKFLOW,
                                                             "type": "blob", "mode": "100644"}]}]
        with patch.dict(os.environ, env, clear=True):
            publisher.require_publisher(api, MANIFEST)
        for name, value in (("GITHUB_REF", "refs/heads/main"), ("GITHUB_RUN_ATTEMPT", "2"),
                            ("GITHUB_EVENT_NAME", "pull_request_target"), ("GITHUB_REPOSITORY_ID", "9"),
                            ("GITHUB_WORKFLOW_SHA", BASE)):
            with patch.dict(os.environ, dict(env, **{name: value}), clear=True), self.assertRaisesRegex(
                guard.EvidenceError, "wrong-publisher-context"
            ):
                publisher.require_publisher(Mock(), MANIFEST)

    def test_dispatcher_checks_protected_main_and_reviewed_run_blob(self):
        run = {"id": 91, "status": "completed", "conclusion": "success", "run_attempt": 1,
               "event": "workflow_dispatch", "repository": {"id": guard.REPOSITORY_ID},
               "head_repository": {"id": guard.REPOSITORY_ID}, "workflow_id": 22, "path": guard.GUARD_WORKFLOW,
               "head_branch": "main", "head_sha": BASE}
        registered = {"id": 22, "path": guard.GUARD_WORKFLOW}
        branch = {"protected": True, "commit": {"sha": BASE}}
        api = Mock()
        api.get.side_effect = [run, registered, branch, {"sha": MANIFEST["dispatcher_blob"]}]
        self.assertEqual(publisher.dispatcher_evidence(api, MANIFEST, 91, BASE), BASE)
        api.get.side_effect = [dict(run, head_sha=HEAD), registered]
        with self.assertRaisesRegex(guard.EvidenceError, "unverified-dispatcher-run"):
            publisher.dispatcher_evidence(api, MANIFEST, 91, BASE)
        api.get.side_effect = [run, registered, branch, {"sha": HEAD}]
        with self.assertRaisesRegex(guard.EvidenceError, "unexpected-dispatcher-workflow-blob"):
            publisher.dispatcher_evidence(api, MANIFEST, 91, BASE)

    def test_dispatch_normalizes_the_pr_event_and_pins_the_release_for_main_runs(self):
        api = Mock()
        branch = {"protected": True, "commit": {"sha": BASE}}
        env = {"GITHUB_REPOSITORY_ID": str(guard.REPOSITORY_ID), "GITHUB_REF": "refs/heads/main",
               "GITHUB_RUN_ATTEMPT": "1", "GITHUB_EVENT_NAME": "pull_request_target",
               "GITHUB_WORKFLOW_SHA": BASE, "GITHUB_RUN_ID": "29",
               "ATTRIBUTION_PUBLISHER_TAG": MANIFEST["tag"], "ATTRIBUTION_PUBLISHER_SHA": HEAD}
        api.get.return_value = branch
        with patch.dict(os.environ, env, clear=True):
            publisher.dispatch(api)
        api.repo.assert_called_once_with("POST", "actions/workflows/commit-attribution-guard.yml/dispatches", {"ref": "main"})
        api.reset_mock()
        api.get.side_effect = [branch, {"object": {"type": "commit", "sha": HEAD}}]
        with patch.dict(os.environ, dict(env, GITHUB_EVENT_NAME="workflow_dispatch"), clear=True):
            publisher.dispatch(api)
        api.repo.assert_called_once_with("POST", "actions/workflows/commit-attribution-publisher.yml/dispatches", {
            "ref": MANIFEST["tag"], "inputs": {"source_run": "29", "source_sha": BASE},
        })

    def test_installation_credential_scope_using_mock_signing(self):
        jwt, token = Mock(), Mock()
        jwt.request.side_effect = [
            ({"id": publisher.APP_ID}, ""),
            ({"token": "mock-token", "permissions": {"checks": "write", "metadata": "read"}}, ""),
        ]
        token.request.return_value = ({"total_count": 1, "repositories": [{"id": guard.REPOSITORY_ID}]}, "")
        with patch.object(guard, "GitHub", side_effect=[jwt, token]), patch.object(
            publisher.subprocess, "run", return_value=Mock(returncode=0, stdout=b"mock-signature")
        ) as signer:
            self.assertIs(publisher.app_token("-----BEGIN FAKE FIXTURE ONLY-----", MANIFEST), token)
        self.assertNotIn("ATTRIBUTION_APP_PEM", signer.call_args.kwargs["env"])
        jwt.request.assert_any_call("POST", "/app/installations/27/access_tokens", {
            "repository_ids": [guard.REPOSITORY_ID], "permissions": {"checks": "write"},
        })


class DecisionTests(unittest.TestCase):
    def test_active_pr_snapshot_checks_github_test_ref_and_both_parents(self):
        api = Mock()
        api.pages.return_value = ([{"number": 12}], [])
        branch = {"protected": True, "commit": {"sha": BASE}}
        detail = {
            "number": 12, "state": "open", "merged": False, "draft": False, "merge_commit_sha": CANDIDATE,
            "head": {"sha": HEAD, "repo": {"id": guard.REPOSITORY_ID}},
            "base": {"ref": "main", "sha": BASE, "repo": {"id": guard.REPOSITORY_ID}},
        }
        ref = {"object": {"sha": CANDIDATE, "type": "commit"}}
        merge = {"sha": CANDIDATE, "parents": [{"sha": BASE}, {"sha": HEAD}], "tree": {"sha": TREE}}
        api.get.side_effect = [branch, detail, ref, merge, branch]
        self.assertEqual(publisher.active_prs(api), (BASE, [PR]))
        api.get.side_effect = [branch, detail, ref, dict(merge, parents=[{"sha": BASE}, {"sha": TREE}])]
        with self.assertRaisesRegex(guard.EvidenceError, "unverified-merge-candidate"):
            publisher.active_prs(api)

    def test_digest_tracks_base_version_and_same_sha_membership(self):
        self.assertEqual(publisher.wanted(MANIFEST, BASE, CANDIDATE, [RECORD]), (MARKER, "success"))
        self.assertNotEqual(publisher.wanted(dict(MANIFEST, epoch="next"), BASE, CANDIDATE, [RECORD])[0], MARKER)
        self.assertNotEqual(publisher.wanted(MANIFEST, HEAD, CANDIDATE, [RECORD])[0], MARKER)
        compatible = dict(RECORD, pr=dict(PR, pr=20))
        conflicting = {"pr": dict(PR, pr=20), "result": "failure", "reason": "policy-failed"}
        self.assertEqual(publisher.conclusion_for([RECORD, compatible]), "success")
        self.assertEqual(publisher.conclusion_for([RECORD, conflicting]), "failure")
        self.assertNotEqual(publisher.wanted(MANIFEST, BASE, CANDIDATE, [RECORD, compatible])[0], MARKER)

    def test_candidate_aliased_by_another_pr_head_blocks(self):
        other = dict(PR, head=CANDIDATE, pr=13, sha=None, tree=None, parent=None)
        with patch.object(publisher, "active_prs", return_value=(BASE, [PR, other])), patch.object(
            publisher, "candidate_decision", return_value=RECORD["evidence"]
        ):
            _, _, result = publisher.decisions(Mock(), MANIFEST)
        self.assertEqual(publisher.conclusion_for(result[CANDIDATE]), "failure")

    def test_stale_base_fails_before_reading_commit_range(self):
        api = Mock()
        with self.assertRaisesRegex(guard.EvidenceError, "stale-pr-base"):
            publisher.candidate_decision(api, MANIFEST, BASE, dict(PR, parent=HEAD))
        api.get.assert_not_called()

    def test_changed_validation_snapshot_never_accesses_key(self):
        env = {"SOURCE_RUN": "29", "SOURCE_SHA": BASE, "VALIDATION_DIGEST": guard.digest("old")}
        with patch.dict(os.environ, env, clear=True), patch.object(guard, "GitHub"), patch.object(
            publisher, "require_publisher"
        ), patch.object(publisher, "dispatcher_evidence"), patch.object(
            publisher, "decisions", return_value=(BASE, [PR], {CANDIDATE: [RECORD]})
        ), patch.object(publisher, "app_token") as credential, self.assertRaisesRegex(SystemExit, "snapshot-changed"):
            publisher.run_release(MANIFEST, "publish")
        credential.assert_not_called()

    def test_wrong_app_duplicate_and_incomplete_checks_block(self):
        api = Mock()
        for rows in ([check(source=999)], [check(), dict(check(), id=72)]):
            api.pages.return_value = (rows, [{"total_count": len(rows)}])
            with self.assertRaisesRegex(guard.EvidenceError, "ambiguous-or-wrong-check-source"):
                publisher.check_state(api, CANDIDATE, publisher.CHECK)
        api.pages.return_value = ([], [{"total_count": 1}])
        with self.assertRaisesRegex(guard.EvidenceError, "incomplete-check-evidence"):
            publisher.check_state(api, CANDIDATE, publisher.CHECK)

    def test_enforced_release_requires_a_verified_main_audit_beyond_cutover(self):
        release = dict(MANIFEST, mode="enforced")
        with patch.object(publisher, "exact_checks", return_value=[]) as listing:
            publisher.audit_is_current(Mock(), release, BASE)
            listing.assert_not_called()
            with self.assertRaisesRegex(guard.EvidenceError, "base-audit"):
                publisher.audit_is_current(Mock(), release, HEAD)

    def test_human_preflight_binds_receipt_check_and_incumbent_success(self):
        release = dict(MANIFEST, mode="enforced")
        state = (BASE, [PR], {CANDIDATE: [RECORD]})
        marker, _ = publisher.wanted(release, BASE, CANDIDATE, [RECORD])
        api = Mock()
        api.get.return_value = {"mergeable": True, "head": {"sha": HEAD}, "base": {"ref": "main"}}
        api.pages.return_value = ([], [])
        api.request.return_value = ({"id": guard.OWNER_ID, "login": "im-tnyx", "type": "User"}, "")
        with patch.object(publisher, "decisions", return_value=state), patch.object(
            publisher, "check_state", return_value=check(marker)
        ), patch.object(publisher, "exact_checks", return_value=[check(source=guard.GITHUB_ACTIONS_ID)]) as incumbent, \
                patch.object(publisher, "require_resolved_threads"), patch.object(guard, "admin"), \
                patch.object(guard, "guard_delta", return_value=None), patch.object(
                    guard, "merge_receipt", return_value=(73, {})
                ) as receipt:
            result = publisher.preflight(api, release, 12, "Exact squash message")
            self.assertEqual(result, {"pr": 12, "base": BASE, "head": HEAD, "checked_sha": CANDIDATE, "receipt": 73})
            self.assertEqual(receipt.call_args.args[2]["message_sha256"], guard.message_digest("Exact squash message"))
            incumbent.return_value = [check(source=guard.GITHUB_ACTIONS_ID, result="failure")]
            with self.assertRaisesRegex(guard.EvidenceError, "incumbent-check"):
                publisher.preflight(api, release, 12, "Exact squash message")


class ReconciliationTests(unittest.TestCase):
    @patch.object(publisher, "check_state", return_value=check())
    def test_replay_is_noop(self, _):
        api, current = Mock(), Mock()
        self.assertEqual(publisher.reconcile(api, CANDIDATE, publisher.CHECK, MARKER, "success", current), 24)
        current.assert_called_once_with()
        api.repo.assert_not_called()

    @patch.object(publisher, "check_state", side_effect=[None, check()])
    def test_lost_create_response_resolved_without_retry(self, _):
        api = Mock()
        api.repo.side_effect = guard.EvidenceError("github-response-unavailable")
        self.assertEqual(publisher.reconcile(api, CANDIDATE, publisher.CHECK, MARKER, "success", Mock()), 24)
        self.assertEqual(api.repo.call_count, 1)
        self.assertEqual(api.repo.call_args.args[2]["head_sha"], CANDIDATE)

    @patch.object(publisher, "check_state", side_effect=[check(), check(result="failure", marker="new")])
    def test_failure_replaces_prior_green(self, _):
        api = Mock()
        self.assertEqual(publisher.reconcile(api, CANDIDATE, publisher.CHECK, "new", "failure", Mock()), 24)
        self.assertEqual(api.repo.call_args.args[:2], ("PATCH", "check-runs/24"))
        self.assertEqual(api.repo.call_args.args[2]["conclusion"], "failure")

    @patch.object(publisher, "check_state", side_effect=[None, check(), check("invalidated:" + MARKER, "failure")])
    def test_state_change_during_write_invalidates_success(self, _):
        api = Mock()
        current = Mock(side_effect=[None, guard.EvidenceError("changed")])
        with self.assertRaisesRegex(guard.EvidenceError, "success-invalidated-after-write"):
            publisher.reconcile(api, CANDIDATE, publisher.CHECK, MARKER, "success", current)
        self.assertEqual([c.args[2]["conclusion"] for c in api.repo.call_args_list], ["success", "failure"])

    @patch.object(publisher, "check_state", side_effect=[None, None])
    def test_unconfirmed_write_stops_without_retry(self, _):
        api = Mock()
        api.repo.side_effect = guard.EvidenceError("github-response-unavailable")
        with self.assertRaisesRegex(guard.EvidenceError, "unconfirmed-check-write"):
            publisher.reconcile(api, CANDIDATE, publisher.CHECK, MARKER, "success", Mock())
        self.assertEqual(api.repo.call_count, 1)


if __name__ == "__main__":
    unittest.main()
