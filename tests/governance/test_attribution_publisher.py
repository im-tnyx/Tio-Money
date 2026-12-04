import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "security"))
import attribution_publisher as publisher

guard = publisher.guard
BASE, HEAD, CANDIDATE, TREE = "a" * 40, "b" * 40, "c" * 40, "d" * 40
MANIFEST = {"tag": "attribution-publisher-v1", "epoch": "v1", "dispatcher_blob": "e" * 40,
            "audit_anchor": BASE, "installation_id": 27, "mode": "shadow"}
PR = {"pr": 12, "head": HEAD, "head_repo": guard.REPOSITORY_ID, "base": BASE,
      "sha": CANDIDATE, "parent": BASE, "tree": TREE, "draft": False}
RECORD = {"pr": PR, "result": "success", "evidence": {"commits": [HEAD], "guard_delta": None}}
ACTIVE = ("f" * 40, HEAD, MANIFEST, 24)
MARKER, _ = publisher.wanted(ACTIVE, BASE, CANDIDATE, [RECORD])


def check(marker=MARKER, result="success", source=publisher.APP_ID):
    return {"id": 24, "head_sha": CANDIDATE, "name": publisher.CHECK, "app": {"id": source},
            "status": "completed", "conclusion": result, "external_id": marker}


class ReleaseTests(unittest.TestCase):
    def test_versioned_journal_requires_exact_tombstone_inventory(self):
        item = {"comment_id": 27}
        payload = {"version": 2, "candidates": [CANDIDATE], "revocations": [27]}
        row = {"id": 24, "external_id": "rfc92-journal-v2:" + guard.digest(payload),
               "status": "completed", "conclusion": "success",
               "output": {"text": json.dumps(payload, sort_keys=True, separators=(",", ":"))}}
        api = Mock()
        with patch.object(publisher, "check_state", return_value=row), patch.object(
            guard, "revocation_tombstones", return_value=[item]
        ):
            self.assertEqual(publisher.read_journal(api, publisher.CHECK)[1], {CANDIDATE})
        with patch.object(publisher, "check_state", return_value=row), patch.object(
            guard, "revocation_tombstones", return_value=[]
        ), self.assertRaisesRegex(guard.EvidenceError, "revocation-journal-mismatch"):
            publisher.read_journal(api, publisher.CHECK)

    def test_confirmed_tombstone_survives_changed_comment_without_blocking_publisher(self):
        old = {"repo": guard.REPOSITORY_ID, "pr": 12, "receipt_id": 15,
               "receipt_sha256": "a" * 64, "epoch": "v1", "comment_id": 27,
               "created_at": "2026-12-02T00:00:00Z"}
        changed = dict(old, receipt_sha256="b" * 64)
        raw = {"version": 2, "candidates": [CANDIDATE], "revocations": [27]}
        journal = {"id": ACTIVE[3], "output": {"text": json.dumps(raw)}}
        app = Mock()
        with patch.object(publisher, "check_state", return_value=journal), patch.object(
            guard, "revocation_tombstones", return_value=[old]
        ), patch.object(guard, "owner_revocations", return_value=[changed]):
            publisher.persist_revocations(Mock(), app, ACTIVE, [PR], Mock())
        app.repo.assert_not_called()

    def test_malformed_owner_revocation_does_not_block_red_reconciliation(self):
        raw = {"version": 2, "candidates": [CANDIDATE], "revocations": []}
        journal = {"id": ACTIVE[3], "output": {"text": json.dumps(raw)},
                   "external_id": "rfc92-journal-v2:" + guard.digest(raw)}
        malformed = {"id": 27, "user": {"id": guard.OWNER_ID, "login": "im-tnyx", "type": "User"},
                     "created_at": "2026-12-02T00:00:00Z", "updated_at": "2026-12-02T00:00:00Z",
                     "body": "<!-- rfc92-revoke-authority:v1\ninvalid-json\n-->"}
        read_api, app = Mock(), Mock()
        read_api.pages.return_value = ([malformed], [])
        events = []
        failure = {"pr": PR, "result": "failure", "reason": "malformed-owner-revocation"}
        replacement = "9" * 40
        valid_pr = {**PR, "pr": 13, "sha": replacement}
        success = {**RECORD, "pr": valid_pr}
        state = (BASE, [PR, valid_pr], {CANDIDATE: [failure], replacement: [success]})
        env = {"SOURCE_RUN": "29", "SOURCE_SHA": BASE,
               "VALIDATION_DIGEST": guard.digest([ACTIVE, state])}
        with patch.dict(os.environ, env, clear=True), patch.object(
            guard, "GitHub", return_value=read_api
        ), patch.object(publisher, "require_publisher", return_value=ACTIVE), patch.object(
            publisher, "dispatcher_evidence"
        ), patch.object(guard, "live_release", return_value=ACTIVE), patch.object(
            publisher, "decisions", return_value=state
        ), patch.object(publisher, "app_token", return_value=app), patch.object(
            publisher, "check_state", return_value=journal
        ), patch.object(
            guard, "revocation_tombstones", return_value=[]
        ), patch.object(publisher, "journal_state", return_value=(journal, {CANDIDATE})), patch.object(
            publisher, "reconcile", side_effect=lambda *a, **k: events.append(a[4])
        ), patch.object(publisher, "persist_journal", side_effect=lambda *a, **k: events.append("journal")):
            publisher.run_release(MANIFEST, "publish")
        self.assertEqual(events, ["failure", "journal", "success"])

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
        bodies = re.findall(r"python3 -I -S - <<'PY'\n(.*?)\n          PY", rendered, flags=re.S)
        self.assertEqual(len(bodies), 6)
        for index in (0, 3):
            with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"RUNNER_TEMP": root}):
                for body in bodies[index:index + 3]:
                    source = textwrap.dedent(body)
                    self.assertLess(len(source.encode()), 20_000)
                    compile(source, "publisher-release", "exec")
                    with patch.dict(sys.modules):
                        scope = {}
                        final = "publisher.run_release(" in source
                        program = source.rsplit("\n", 1)[0] if final else source
                        exec(compile(program, "publisher-build", "exec"), scope)
                        if final:
                            self.assertTrue(callable(scope["publisher"].run_release))
                for name in ("attribution_guard.py", "attribution_publisher.py"):
                    self.assertEqual(Path(root, "tio-rfc92-publisher", name).read_bytes(),
                                     (ROOT / "scripts" / "security" / name).read_bytes())

    def test_isolated_entrypoint_ignores_checkout_and_user_import_shadowing(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ("attribution_guard.py", "attribution_publisher.py"):
                Path(root, name).write_bytes((ROOT / "scripts" / "security" / name).read_bytes())
            for name in ("json.py", "sitecustomize.py", "usercustomize.py"):
                Path(root, name).write_text("raise RuntimeError('unexpected repository import')\n", encoding="utf-8")
            result = subprocess.run([sys.executable, "-I", "-S", "attribution_publisher.py", "--help"],
                                    cwd=root, env={**os.environ, "PYTHONPATH": root}, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("preflight", result.stdout)

    def test_main_registration_inert_and_other_workflows_secretless(self):
        main = (ROOT / guard.PUBLISHER_WORKFLOW).read_text(encoding="utf-8")
        self.assertIn("if: ${{ false }}", main)
        self.assertNotIn("secrets.", main)
        self.assertNotIn("environment:", main)
        launch = (ROOT / guard.GUARD_WORKFLOW).read_text(encoding="utf-8")
        push = (ROOT / ".github/workflows/commit-attribution-push.yml").read_text(encoding="utf-8")
        audit = (ROOT / guard.AUDIT_WORKFLOW).read_text(encoding="utf-8")
        self.assertIn("ATTRIBUTION_DISPATCH_ENABLED == 'true'", launch)
        self.assertIn("workflow_run:", launch)
        self.assertIn("github.event.workflow_run.conclusion == 'success'", launch)
        self.assertNotIn("\n  push:", launch)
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
        with patch.dict(os.environ, env, clear=True), patch.object(guard, "live_release", return_value=ACTIVE):
            publisher.require_publisher(api, MANIFEST)
        with patch.dict(os.environ, env, clear=True), patch.object(guard, "live_release", return_value=(BASE, TREE, MANIFEST, 24)):
            api.get.side_effect = [{"object": {"type": "commit", "sha": HEAD}}, {"sha": HEAD, "tree": {"sha": TREE}},
                                   {"truncated": False, "tree": [{"path": guard.PUBLISHER_WORKFLOW,
                                                                 "type": "blob", "mode": "100644"}]}]
            with self.assertRaisesRegex(guard.EvidenceError, "retired-publisher-tag"):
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
        job = {"id": 93, "name": "Attribution / dispatch reviewed publisher", "run_id": 91,
               "head_sha": BASE, "status": "completed", "conclusion": "success"}
        api.pages.return_value = ([job], [{"total_count": 1}])
        api.get.side_effect = [run, registered, branch, {"sha": MANIFEST["dispatcher_blob"]}]
        self.assertEqual(publisher.dispatcher_evidence(api, MANIFEST, 91, BASE), BASE)
        api.pages.assert_called_once_with("actions/runs/91/attempts/1/jobs", key="jobs")
        api.get.side_effect = [dict(run, head_sha=HEAD), registered]
        with self.assertRaisesRegex(guard.EvidenceError, "unverified-dispatcher-run"):
            publisher.dispatcher_evidence(api, MANIFEST, 91, BASE)
        api.get.side_effect = [run, registered, branch, {"sha": HEAD}]
        with self.assertRaisesRegex(guard.EvidenceError, "unexpected-dispatcher-workflow-blob"):
            publisher.dispatcher_evidence(api, MANIFEST, 91, BASE)

        cases = [
            ([], 0, "missing-or-ambiguous-dispatcher-job"),
            ([job, dict(job, id=94)], 2, "missing-or-ambiguous-dispatcher-job"),
            ([job, job], 2, "incomplete-dispatcher-job-evidence"),
            ([job], 2, "incomplete-dispatcher-job-evidence"),
            ([dict(job, name="unrelated job")], 1, "missing-or-ambiguous-dispatcher-job"),
        ]
        for change in ({"conclusion": "skipped"}, {"conclusion": "failure"}, {"conclusion": "neutral"},
                       {"conclusion": "cancelled"}, {"status": "in_progress"},
                       {"run_id": 90}, {"head_sha": HEAD}):
            cases.append(([dict(job, **change)], 1, "failed-or-unconfirmed-dispatcher-job"))
        for jobs, total, reason in cases:
            with self.subTest(jobs=jobs, total=total):
                api.get.side_effect = [run, registered]
                api.pages.return_value = (jobs, [{"total_count": total}])
                with self.assertRaisesRegex(guard.EvidenceError, reason):
                    publisher.dispatcher_evidence(api, MANIFEST, 91, BASE)

        api.get.side_effect = [dict(run, run_attempt=2), registered]
        api.pages.reset_mock()
        with self.assertRaisesRegex(guard.EvidenceError, "unverified-dispatcher-run"):
            publisher.dispatcher_evidence(api, MANIFEST, 91, BASE)
        api.pages.assert_not_called()

    def test_dispatch_normalizes_the_pr_event_and_pins_the_release_for_main_runs(self):
        api = Mock()
        branch = {"protected": True, "commit": {"sha": BASE}}
        env = {"GITHUB_REPOSITORY_ID": str(guard.REPOSITORY_ID), "GITHUB_REF": "refs/heads/main",
               "GITHUB_RUN_ATTEMPT": "1", "GITHUB_EVENT_NAME": "pull_request_target",
               "GITHUB_WORKFLOW_SHA": BASE, "GITHUB_RUN_ID": "29",
               "ATTRIBUTION_PUBLISHER_TAG": MANIFEST["tag"], "ATTRIBUTION_PUBLISHER_SHA": HEAD}
        api.get.return_value = branch
        with patch.dict(os.environ, env, clear=True), patch.object(guard, "live_release", return_value=ACTIVE):
            publisher.dispatch(api)
        api.repo.assert_called_once_with("POST", "actions/workflows/commit-attribution-guard.yml/dispatches", {"ref": "main"})
        api.reset_mock()
        api.get.side_effect = [branch, {"sha": MANIFEST["dispatcher_blob"]}]
        with patch.dict(os.environ, dict(env, GITHUB_EVENT_NAME="workflow_dispatch"), clear=True), patch.object(
            guard, "live_release", return_value=ACTIVE
        ):
            publisher.dispatch(api)
        api.repo.assert_called_once_with("POST", "actions/workflows/commit-attribution-publisher.yml/dispatches", {
            "ref": MANIFEST["tag"], "inputs": {"source_run": "29", "source_sha": BASE},
        })

    def test_owner_pr_comment_wakeup_uses_only_trusted_dispatch(self):
        api = Mock()
        api.get.return_value = {"protected": True, "commit": {"sha": BASE}}
        payload = {"action": "deleted", "repository": {"id": guard.REPOSITORY_ID},
                   "issue": {"number": 12, "pull_request": {}},
                   "comment": {"id": 28, "user": {"id": guard.OWNER_ID}, "body": "untrusted shell text"}}
        with tempfile.TemporaryDirectory() as root:
            event = Path(root, "event.json")
            event.write_text(json.dumps(payload), encoding="utf-8")
            env = {"GITHUB_REPOSITORY_ID": str(guard.REPOSITORY_ID), "GITHUB_REF": "refs/heads/main",
                   "GITHUB_RUN_ATTEMPT": "1", "GITHUB_EVENT_NAME": "issue_comment",
                   "GITHUB_WORKFLOW_SHA": BASE, "GITHUB_EVENT_PATH": str(event)}
            with patch.dict(os.environ, env, clear=True), patch.object(guard, "live_release", return_value=ACTIVE):
                publisher.dispatch(api)
                api.repo.assert_called_once_with("POST", "actions/workflows/commit-attribution-guard.yml/dispatches",
                                                 {"ref": "main"})
                payload["comment"]["user"]["id"] = 3
                event.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaisesRegex(guard.EvidenceError, "ineligible-comment-wakeup"):
                    publisher.dispatch(api)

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

    def test_successful_current_main_audit_wakes_reconciliation(self):
        api = Mock()
        api.get.return_value = {"protected": True, "commit": {"sha": BASE}}
        env = {"GITHUB_REPOSITORY_ID": str(guard.REPOSITORY_ID), "GITHUB_REF": "refs/heads/main",
               "GITHUB_RUN_ATTEMPT": "1", "GITHUB_EVENT_NAME": "workflow_run", "GITHUB_WORKFLOW_SHA": BASE}
        with tempfile.TemporaryDirectory() as root:
            event = Path(root, "event.json")
            event.write_text(json.dumps({"workflow_run": {"id": 55}}), encoding="utf-8")
            with patch.dict(os.environ, dict(env, GITHUB_EVENT_PATH=str(event)), clear=True), patch.object(
                guard, "live_release", return_value=ACTIVE
            ), patch.object(publisher, "audit_proof", return_value=[BASE, 55, 1, 92]) as proof:
                publisher.dispatch(api)
                proof.assert_called_once_with(api, BASE)
                api.repo.assert_called_once_with("POST", "actions/workflows/commit-attribution-guard.yml/dispatches",
                                                 {"ref": "main"})
                api.reset_mock()
                proof.return_value = [BASE, 51, 1, 92]
                with self.assertRaisesRegex(guard.EvidenceError, "unexpected-audit-completion"):
                    publisher.dispatch(api)
                api.repo.assert_not_called()

    def test_active_release_rejects_wrong_epoch_pin_and_frozen_or_disabled_state(self):
        api = Mock()
        record = {"schema": 1, "enabled": True, "frozen": False, "tag_sha": HEAD,
                  "release": MANIFEST, "journal": {"id": ACTIVE[3]}}

        def get(path):
            if path == "branches/" + guard.RELEASE_REF:
                return {"name": guard.RELEASE_REF, "protected": True, "commit": {"sha": ACTIVE[0]}}
            if path == "rules/branches/" + guard.RELEASE_REF:
                return [{"type": t} for t in ("update", "deletion", "non_fast_forward")]
            if path.startswith("git/commits/"):
                return {"sha": ACTIVE[0], "tree": {"sha": TREE}}
            if path.startswith("git/trees/"):
                return {"truncated": False, "tree": [{"path": guard.RELEASE_PATH, "type": "blob",
                                                     "mode": "100644", "sha": CANDIDATE}]}
            if path.startswith("git/blobs/"):
                raw = json.dumps(record).encode()
                return {"sha": CANDIDATE, "size": len(raw), "encoding": "base64",
                        "content": base64.b64encode(raw).decode()}
            return {"object": {"sha": HEAD, "type": "commit"}}
        api.get.side_effect = get
        self.assertEqual(guard.live_release(api, MANIFEST), ACTIVE)
        for invalid in ({}, {"initialize": False}, {"id": 0}, {"id": True}, {"initialize": True, "id": 24}):
            with self.subTest(journal=invalid), self.assertRaisesRegex(guard.EvidenceError, "invalid-journal-authority"):
                record["journal"] = invalid
                guard.live_release(api, MANIFEST)
        record["journal"] = {"initialize": True}
        self.assertEqual(guard.live_release(api, MANIFEST), (*ACTIVE[:3], None))
        record["journal"] = {"id": ACTIVE[3]}
        with self.assertRaisesRegex(guard.EvidenceError, "inactive-release-manifest"):
            guard.live_release(api, dict(MANIFEST, epoch="old"))
        record["tag_sha"] = TREE
        with self.assertRaisesRegex(guard.EvidenceError, "inactive-release-tag"):
            guard.live_release(api, MANIFEST)
        record["tag_sha"] = HEAD
        for field, value in (("frozen", True), ("enabled", False)):
            with self.subTest(field=field), self.assertRaisesRegex(guard.EvidenceError, "release-disabled-or-frozen"):
                record[field] = value
                guard.live_release(api, MANIFEST)
            record.update(enabled=True, frozen=False)


class DecisionTests(unittest.TestCase):
    def test_external_fork_blocks_before_commit_or_authority_evaluation(self):
        api = Mock()
        with patch.object(guard, "compare_range") as scan, patch.object(guard, "merge_receipt") as receipt:
            with self.assertRaisesRegex(guard.EvidenceError, "external-fork-lane-blocked"):
                publisher.candidate_decision(api, MANIFEST, BASE, dict(PR, head_repo=123))
        scan.assert_not_called()
        receipt.assert_not_called()
        api.get.assert_not_called()

    def test_fork_denial_does_not_hide_local_candidate_or_shared_sha_conflict(self):
        api = Mock()
        api.get.return_value = {"sha": HEAD}
        fork = dict(PR, pr=13, head_repo=123, sha=TREE)
        with patch.object(publisher, "active_prs", return_value=(BASE, [PR, fork])), patch.object(
            guard, "compare_range", return_value=[HEAD]
        ), patch.object(guard, "verify_attribution", return_value={"sha": HEAD}), patch.object(
            guard, "guard_delta", return_value=None
        ):
            _, prs, result = publisher.decisions(api, MANIFEST)
            self.assertEqual(prs, [PR, fork])
            self.assertEqual(publisher.conclusion_for(result[CANDIDATE]), "success")
            self.assertEqual(result[TREE][0]["reason"], "external-fork-lane-blocked")
            fork["sha"] = CANDIDATE
            _, _, result = publisher.decisions(api, MANIFEST)
            self.assertEqual(publisher.conclusion_for(result[CANDIDATE]), "failure")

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
        self.assertEqual(publisher.wanted(ACTIVE, BASE, CANDIDATE, [RECORD]), (MARKER, "success"))
        self.assertNotEqual(publisher.wanted((*ACTIVE[:2], dict(MANIFEST, epoch="next"), ACTIVE[3]),
                                                 BASE, CANDIDATE, [RECORD])[0], MARKER)
        self.assertNotEqual(publisher.wanted((ACTIVE[0], TREE, MANIFEST, ACTIVE[3]), BASE, CANDIDATE, [RECORD])[0], MARKER)
        self.assertNotEqual(publisher.wanted(ACTIVE, HEAD, CANDIDATE, [RECORD])[0], MARKER)
        compatible = dict(RECORD, pr=dict(PR, pr=20))
        conflicting = {"pr": dict(PR, pr=20), "result": "failure", "reason": "policy-failed"}
        self.assertEqual(publisher.conclusion_for([RECORD, compatible]), "success")
        self.assertEqual(publisher.conclusion_for([RECORD, conflicting]), "failure")
        self.assertNotEqual(publisher.wanted(ACTIVE, BASE, CANDIDATE, [RECORD, compatible])[0], MARKER)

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
            publisher, "require_publisher", return_value=ACTIVE
        ), patch.object(publisher, "dispatcher_evidence"), patch.object(
            publisher, "decisions", return_value=(BASE, [PR], {CANDIDATE: [RECORD]})
        ), patch.object(guard, "live_release", return_value=ACTIVE), patch.object(
            publisher, "app_token"
        ) as credential, self.assertRaisesRegex(SystemExit, "snapshot-changed"):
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
        api = Mock()
        history = [{"sha": CANDIDATE, "parents": [{"sha": HEAD}]},
                   {"sha": HEAD, "parents": [{"sha": BASE}]}]
        with patch.object(publisher, "audit_proof") as proof:
            self.assertEqual(publisher.audit_is_current(api, release, BASE), [])
            proof.assert_not_called()
            for reason in ("missing-main-audit", "failed-or-unconfirmed-main-audit"):
                proof.reset_mock()
                api.get.side_effect = history
                proof.side_effect = [[CANDIDATE, 22, 1, 71], guard.EvidenceError(reason)]
                with self.assertRaisesRegex(guard.EvidenceError, reason):
                    publisher.audit_is_current(api, release, CANDIDATE)
                self.assertEqual([call.args[1] for call in proof.call_args_list], [CANDIDATE, HEAD])
            api.get.side_effect = history
            proof.side_effect = [[CANDIDATE, 22, 1, 71], [HEAD, 20, 1, 68]]
            self.assertEqual(len(publisher.audit_is_current(api, release, CANDIDATE)), 2)

    def test_audit_evidence_uses_current_registered_attempt_and_exact_job(self):
        api = Mock()
        url = f"https://github.com/{guard.REPOSITORY}/actions/runs/42/job/"
        row = {**check(source=guard.GITHUB_ACTIONS_ID), "details_url": url + "20"}
        prior_attempt = {**row, "id": 67, "details_url": url + "18", "conclusion": "failure"}
        api.pages.return_value = ([{"name": guard.AUDIT_CONTEXT, "id": 20, "run_id": 42, "head_sha": HEAD,
                                   "status": "completed", "conclusion": "success"}], [])
        with patch.object(publisher, "exact_checks", return_value=[prior_attempt, row]), patch.object(
            publisher, "audit_run", return_value=2
        ):
            self.assertEqual(publisher.audit_proof(api, HEAD), [HEAD, 42, 2, row["id"]])
            api.pages.assert_called_with("actions/runs/42/attempts/2/jobs", key="jobs")
            row["conclusion"] = "failure"
            with self.assertRaisesRegex(guard.EvidenceError, "failed-or-unconfirmed-main-audit"):
                publisher.audit_proof(api, HEAD)

    def test_human_preflight_binds_receipt_check_and_incumbent_success(self):
        release = dict(MANIFEST, mode="enforced")
        active_release = (*ACTIVE[:2], release, ACTIVE[3])
        state = (BASE, [PR], {CANDIDATE: [RECORD]})
        marker, _ = publisher.wanted(active_release, BASE, CANDIDATE, [RECORD])
        api = Mock()
        api.get.return_value = {"mergeable": True, "head": {"sha": HEAD}, "base": {"ref": "main"}}
        api.last_server_time = __import__("datetime").datetime(2026, 12, 2, tzinfo=__import__("datetime").timezone.utc)
        api.pages.return_value = ([], [])
        api.request.return_value = ({"id": guard.OWNER_ID, "login": "im-tnyx", "type": "User"}, "")
        with patch.object(guard, "live_release", return_value=active_release) as active, patch.object(
            publisher, "decisions", return_value=state
        ), patch.object(
            publisher, "check_state", return_value=check(marker)
        ) as trusted, patch.object(
            publisher, "journal_state", return_value=(check(), {CANDIDATE})
        ) as journal, patch.object(
            publisher, "exact_checks", return_value=[check(source=guard.GITHUB_ACTIONS_ID)]
        ) as incumbent, \
                patch.object(publisher, "require_resolved_threads"), patch.object(guard, "admin"), \
                patch.object(guard, "guard_delta", return_value=None), patch.object(
                    guard, "merge_receipt", return_value=(73, {})
                ) as receipt:
            result = publisher.preflight(api, release, 12, "Exact squash message")
            self.assertEqual(result, {"pr": 12, "base": BASE, "head": HEAD, "checked_sha": CANDIDATE, "receipt": 73})
            self.assertEqual(receipt.call_args.args[2]["message_sha256"], guard.message_digest("Exact squash message"))
            for observed in (None, check("old-candidate-digest"), check(marker, result="failure")):
                trusted.return_value = observed
                with self.assertRaisesRegex(guard.EvidenceError, "candidate-reconciliation-required"):
                    publisher.preflight(api, release, 12, "Exact squash message")
            trusted.return_value = check(marker)
            incumbent.return_value = [check(source=guard.GITHUB_ACTIONS_ID, result="failure")]
            with self.assertRaisesRegex(guard.EvidenceError, "incumbent-check"):
                publisher.preflight(api, release, 12, "Exact squash message")
            incumbent.return_value = [check(source=guard.GITHUB_ACTIONS_ID)]
            journal.return_value = (check(), {CANDIDATE, HEAD})
            with self.assertRaisesRegex(guard.EvidenceError, "unresolved-publisher-journal"):
                publisher.preflight(api, release, 12, "Exact squash message")
            journal.return_value = (check(), {CANDIDATE})
            active.side_effect = [active_release, (CANDIDATE, *active_release[1:])]
            with self.assertRaisesRegex(guard.EvidenceError, "release-control-changed"):
                publisher.preflight(api, release, 12, "Exact squash message")


class MergeRequestTests(unittest.TestCase):
    def test_exact_payload_has_no_implicit_pr_suffix_and_never_sends(self):
        api = Mock()
        receipt = {"pr": 132, "head": HEAD, "base": BASE, "checked_sha": CANDIDATE, "receipt": 73}
        for message in ("docs: clarify attribution merge-hold recovery", "Title\n\nExact body\n"):
            with self.subTest(message=message), patch.object(publisher, "preflight", return_value=receipt) as preflight:
                prepared = publisher.prepare_merge_request(api, MANIFEST, 132, message)
                preflight.assert_called_once_with(api, MANIFEST, 132, message)
                payload = prepared["request"]["body"]
                reconstructed = payload["commit_title"] + ("\n\n" + payload["commit_message"] if payload["commit_message"] else "")
                self.assertEqual(reconstructed, message)
                self.assertEqual(prepared["message_sha256"], guard.message_digest(message))
                self.assertEqual(payload["sha"], HEAD)
                self.assertEqual(payload["merge_method"], "squash")
                self.assertEqual(prepared["request"]["path"], "repos/im-tnyx/Tio-Money/pulls/132/merge")
        self.assertEqual(api.mock_calls, [])

    def test_preflight_failure_produces_no_merge_request(self):
        api = Mock()
        with patch.object(publisher, "preflight", side_effect=guard.EvidenceError("candidate-reconciliation-required")):
            with self.assertRaisesRegex(guard.EvidenceError, "candidate-reconciliation-required"):
                publisher.prepare_merge_request(api, MANIFEST, 132, "Exact title")
        self.assertEqual(api.mock_calls, [])

    def test_ambiguous_line_endings_fail_before_preflight(self):
        with patch.object(publisher, "preflight") as preflight:
            for message in ("", "Title\n", "Title\r\n\r\nBody", "Title\n\n"):
                with self.subTest(message=message), self.assertRaisesRegex(guard.EvidenceError, "noncanonical-squash-message"):
                    publisher.prepare_merge_request(Mock(), MANIFEST, 132, message)
            preflight.assert_not_called()


class ReconciliationTests(unittest.TestCase):
    def test_regenerated_candidate_gets_a_fresh_digest_after_old_green_is_red(self):
        replacement = "1" * 40
        replacement_pr = dict(PR, sha=replacement)
        replacement_record = dict(RECORD, pr=replacement_pr)
        marker, verdict = publisher.wanted(ACTIVE, BASE, replacement, [replacement_record])
        self.assertNotEqual(marker, MARKER)
        self.assertEqual(verdict, "success")
        calls = Mock()
        with patch.object(publisher, "journal_state", return_value=(check(), {CANDIDATE})), patch.object(
            publisher, "persist_journal", side_effect=lambda *args: calls.journal(args[3])
        ), patch.object(publisher, "reconcile", side_effect=lambda *args, **kwargs: calls.check(args[1], args[3], args[4])):
            publisher.publish_snapshot(Mock(), ACTIVE, (BASE, [replacement_pr], {replacement: [replacement_record]}), Mock(), Mock())
        self.assertEqual([call[0] for call in calls.mock_calls], ["check", "journal", "check"])
        self.assertEqual(calls.check.call_args_list[-1].args, (replacement, marker, "success"))
        self.assertEqual(calls.check.call_args_list[0].args[::2], (CANDIDATE, "failure"))
        calls.journal.assert_called_once_with({replacement})

    def test_missing_or_replaced_established_journal_blocks_all_writes(self):
        api = Mock()
        state = (BASE, [PR], {CANDIDATE: [RECORD]})
        with patch.object(publisher, "read_journal", return_value=(None, set())) as read:
            with self.assertRaisesRegex(guard.EvidenceError, "established-publisher-journal-missing"):
                publisher.publish_snapshot(api, ACTIVE, state, Mock(), Mock())
            read.return_value = (dict(check(), id=99), set())
            with self.assertRaisesRegex(guard.EvidenceError, "established-publisher-journal-id-changed"):
                publisher.publish_snapshot(api, ACTIVE, state, Mock(), Mock())
        api.repo.assert_not_called()

    def test_initialization_only_creates_an_empty_journal_for_current_authority(self):
        api = Mock()
        initial = (*ACTIVE[:3], None)
        name = publisher.SHADOW_CHECK
        marker = publisher.JOURNAL_INIT + guard.digest([name, initial[0], initial[1]])
        initialized = dict(check(marker), output={"text": "[]"})
        still_active = Mock()
        with patch.object(publisher, "check_state", side_effect=[None, initialized, initialized]):
            self.assertEqual(publisher.initialize_journal(api, initial, still_active), 24)
            self.assertEqual(publisher.initialize_journal(api, initial, still_active), 24)
        api.repo.assert_called_once()
        method, route, payload = api.repo.call_args.args
        self.assertEqual((method, route, payload["head_sha"], payload["name"]),
                         ("POST", "check-runs", guard.BASELINE, publisher.journal_name(name)))
        self.assertEqual(payload["output"]["text"], "[]")
        with self.assertRaisesRegex(guard.EvidenceError, "journal-initialization-not-authorized"):
            publisher.initialize_journal(api, ACTIVE, still_active)
        established = dict(check("rfc92-journal:" + guard.digest([])), output={"text": "[]"})
        with patch.object(publisher, "check_state", return_value=established), self.assertRaisesRegex(
            guard.EvidenceError, "publisher-journal-already-exists"
        ):
            publisher.initialize_journal(api, initial, still_active)
        api.repo.assert_called_once()

    def test_initialization_run_never_scans_or_publishes_pr_verdicts(self):
        initial = (*ACTIVE[:3], None)
        env = {"SOURCE_RUN": "29", "SOURCE_SHA": BASE,
               "VALIDATION_DIGEST": guard.digest([initial, None])}
        with patch.dict(os.environ, env, clear=True), patch.object(
            guard, "GitHub"
        ), patch.object(publisher, "require_publisher", return_value=initial), patch.object(
            publisher, "dispatcher_evidence"
        ), patch.object(guard, "live_release", return_value=initial), patch.object(
            guard, "require_first_journal"
        ) as authority, patch.object(
            publisher, "decisions"
        ) as decisions, patch.object(publisher, "app_token") as credential, patch.object(
            publisher, "initialize_journal"
        ) as bootstrap, patch.object(publisher, "publish_snapshot") as publish:
            publisher.run_release(MANIFEST, "publish")
        bootstrap.assert_called_once()
        authority.assert_called_once()
        self.assertIs(bootstrap.call_args.args[0], credential.return_value)
        decisions.assert_not_called()
        publish.assert_not_called()
        enforced = dict(MANIFEST, mode="enforced")
        with patch.object(guard, "live_release", return_value=(*ACTIVE[:2], enforced, None)), \
                self.assertRaisesRegex(guard.EvidenceError, "publisher-journal-initialization-only"):
            publisher.preflight(Mock(), enforced, 12, "Exact squash message")

    def test_protected_control_history_prevents_reinitializing_a_bound_mode(self):
        initial = (*ACTIVE[:3], None)
        api = Mock()
        history = [
            {"sha": initial[0], "parents": [{"sha": BASE}]},
            {"sha": BASE, "parents": [{"sha": TREE}]},
            {"sha": TREE, "parents": []},
        ]
        other_mode = dict(MANIFEST, mode="enforced")
        api.get.side_effect = history
        with patch.object(guard, "release_record", side_effect=[
            ({}, other_mode, HEAD, 17), ({}, MANIFEST, HEAD, 9),
        ]), self.assertRaisesRegex(guard.EvidenceError, "journal-already-bound-in-release-history"):
            guard.require_first_journal(api, initial)
        api.get.side_effect = history
        with patch.object(guard, "release_record", side_effect=[
            ({}, other_mode, HEAD, 17), ({}, MANIFEST, HEAD, None),
        ]):
            guard.require_first_journal(api, initial)
        api.get.side_effect = [{"sha": initial[0], "parents": [{"sha": BASE}, {"sha": TREE}]}]
        with self.assertRaisesRegex(guard.EvidenceError, "unverified-journal-authority-history"):
            guard.require_first_journal(api, initial)

    def test_seal_bound_initial_journal_even_without_active_candidates(self):
        row = check(publisher.JOURNAL_INIT + "1" * 64)
        with patch.object(publisher, "journal_state", return_value=(row, set())) as read, patch.object(
            publisher, "persist_journal"
        ) as seal:
            api, current = Mock(), Mock()
            publisher.publish_snapshot(api, ACTIVE, (BASE, [], {}), current, Mock())
        read.assert_called_once_with(api, publisher.SHADOW_CHECK, ACTIVE[3])
        seal.assert_called_once_with(api, publisher.SHADOW_CHECK, row, set(), current)

    def test_success_is_journaled_before_any_check_write(self):
        calls = Mock()
        with patch.object(publisher, "journal_state", return_value=(check(), set())), patch.object(
            publisher, "persist_journal", side_effect=lambda *args: calls.journal(args[3])
        ), patch.object(publisher, "reconcile", side_effect=lambda *args, **kwargs: calls.check(args[1], args[4])):
            publisher.publish_snapshot(Mock(), ACTIVE, (BASE, [PR], {CANDIDATE: [RECORD]}), Mock(), Mock())
        self.assertEqual([entry[0] for entry in calls.mock_calls], ["journal", "check"])
        calls.journal.assert_called_once_with({CANDIDATE})
        calls.check.assert_called_once_with(CANDIDATE, "success")

    def test_removed_candidate_goes_red_before_journal_prune(self):
        calls = Mock()
        with patch.object(publisher, "journal_state", return_value=(check(), {CANDIDATE})), patch.object(
            publisher, "check_state", return_value=check()
        ), patch.object(publisher, "persist_journal", side_effect=lambda *args: calls.journal(args[3])), patch.object(
            publisher, "reconcile", side_effect=lambda *args, **kwargs: calls.check(args[1], args[4])
        ):
            publisher.publish_snapshot(Mock(), ACTIVE, (BASE, [], {}), Mock(), Mock())
        self.assertEqual([entry[0] for entry in calls.mock_calls], ["check", "journal"])
        calls.check.assert_called_once_with(CANDIDATE, "failure")
        calls.journal.assert_called_once_with(set())

    def test_unconfirmed_removed_candidate_stays_tracked_and_blocks_success(self):
        with patch.object(publisher, "journal_state", return_value=(check(), {HEAD})), patch.object(
            publisher, "check_state", return_value=None
        ), patch.object(publisher, "persist_journal") as journal:
            api = Mock()
            api.repo.side_effect = guard.EvidenceError("github-response-unavailable")
            with self.assertRaisesRegex(guard.EvidenceError, "unconfirmed-removed-candidate"):
                publisher.publish_snapshot(api, ACTIVE, (BASE, [PR], {CANDIDATE: [RECORD]}), Mock(), Mock())
        journal.assert_not_called()
        api.repo.assert_called_once()
        self.assertEqual(api.repo.call_args.args[2]["head_sha"], HEAD)
        self.assertEqual(api.repo.call_args.args[2]["conclusion"], "failure")

    def test_missing_orphan_is_pruned_only_after_one_red_write_and_readback(self):
        api = Mock()
        name = publisher.SHADOW_CHECK
        marker = "rfc92-removed:" + guard.digest([guard.REPOSITORY_ID, name, HEAD])
        red = dict(check(marker, result="failure"), head_sha=HEAD, name=name)
        old_journal = check()
        with patch.object(publisher, "journal_state", return_value=(old_journal, {HEAD})), patch.object(
            publisher, "check_state", side_effect=[None, red]
        ) as read, patch.object(publisher, "persist_journal") as journal:
            current = Mock()
            publisher.publish_snapshot(api, ACTIVE, (BASE, [], {}), current, Mock())
        self.assertEqual([call.args for call in read.call_args_list], [(api, HEAD, name), (api, HEAD, name)])
        api.repo.assert_called_once()
        self.assertEqual(api.repo.call_args.args[2]["conclusion"], "failure")
        journal.assert_called_once_with(api, name, old_journal, set(), current)

    @patch.object(publisher, "check_state", side_effect=[check(), check()])
    def test_uncertain_red_requires_confirmed_readback(self, _):
        api = Mock()
        api.repo.side_effect = guard.EvidenceError("github-response-unavailable")
        with self.assertRaisesRegex(guard.EvidenceError, "unconfirmed-check-write"):
            publisher.reconcile(api, CANDIDATE, publisher.CHECK, "red", "failure", Mock())
        api.repo.assert_called_once()

    @patch.object(publisher, "check_state", side_effect=[None, check()])
    def test_retired_publisher_cannot_issue_a_compensating_write(self, _):
        api = Mock()
        current = Mock(side_effect=[None, guard.EvidenceError("changed-after-write")])
        active = Mock(side_effect=guard.EvidenceError("release-control-changed"))
        with self.assertRaisesRegex(guard.EvidenceError, "release-control-changed"):
            publisher.reconcile(api, CANDIDATE, publisher.CHECK, MARKER, "success", current, still_active=active)
        api.repo.assert_called_once()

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
