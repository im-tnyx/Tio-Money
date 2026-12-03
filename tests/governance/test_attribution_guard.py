import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "security"))
import attribution_guard as guard

BASE, HEAD, TREE = "a" * 40, "b" * 40, "c" * 40
HUMAN = {"id": 42, "login": "human-user", "type": "User"}


def commit(oid=HEAD, message="Fix incorrect balance display"):
    return {
        "sha": oid, "author": dict(HUMAN), "committer": dict(HUMAN),
        "parents": [{"sha": BASE}],
        "commit": {
            "message": message, "tree": {"sha": TREE},
            "author": {"name": "Human Contributor", "email": "42+human-user@users.noreply.github.com"},
            "committer": {"name": "Human Contributor", "email": "human@example.test"},
            "verification": {"verified": False, "reason": "unsigned"},
        },
    }


def identity(data, *, platform=False):
    proof = data["commit"]["verification"]
    signature = None
    if proof.get("reason") != "unsigned":
        signature = {"isValid": proof["verified"], "wasSignedByGitHub": platform}
    result = {"oid": data["sha"], "signature": signature}
    for role in ("author", "committer"):
        linked = data.get(role) or {}
        result[role] = {**data["commit"][role], "user": {"databaseId": linked.get("id"), "login": linked.get("login")}}
    return result


def evidence(data, **kwargs):
    return Mock(commit_identity=Mock(return_value=identity(data, **kwargs)))


class AttributionTests(unittest.TestCase):
    def test_github_request_binds_api_root_fresh_date_and_rejects_cache(self):
        class Response:
            def __init__(self, headers):
                self.headers = headers

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self, _):
                return b'{}'

        api = guard.GitHub("test-only-token")
        good_date = "Wed, 02 Dec 2026 12:00:00 GMT"
        with patch.object(api.opener, "open", return_value=Response({"Date": good_date})) as open_api:
            self.assertEqual(api.request("GET", "/rate_limit"), ({}, ""))
            self.assertEqual(open_api.call_args.args[0].full_url, "https://api.github.com/rate_limit")
            self.assertEqual(api.last_server_time, datetime(2026, 12, 2, 12, tzinfo=timezone.utc))

        for headers, error in [
            ({"Date": good_date, "Age": "1"}, "cached-server-time"),
            ({"Date": "invalid"}, "invalid-server-time"),
            ({}, "invalid-server-time"),
        ]:
            with self.subTest(headers=headers), patch.object(api.opener, "open", return_value=Response(headers)):
                with self.assertRaisesRegex(guard.EvidenceError, error):
                    api.request("GET", "/rate_limit")

    def test_trusted_time_requires_fresh_api_date(self):
        api = Mock()
        api.last_server_time = datetime(2026, 12, 2, tzinfo=timezone.utc)
        bound = guard.trusted_now(api)
        self.assertGreaterEqual(bound, datetime(2026, 12, 2, 0, 0, 2, tzinfo=timezone.utc))
        self.assertLess(bound, datetime(2026, 12, 2, 0, 0, 3, tzinfo=timezone.utc))
        api.request.assert_called_once_with("GET", "/rate_limit")
        api.last_server_time = None
        with self.assertRaisesRegex(guard.EvidenceError, "missing-server-time"):
            guard.trusted_now(api)

    def test_unsigned_and_signed_human_identity_remain_eligible(self):
        data = commit(message="Explain why mentioning Copilot in documentation is valid prose")
        guard.verify_attribution(data, evidence(data))
        data["commit"]["verification"] = {"verified": True, "reason": "valid"}
        guard.verify_attribution(data, evidence(data))

    def test_known_unresolved_and_conflicting_identity_rejected(self):
        for account in (None, {"type": "Bot", "login": "bot[bot]", "id": 42}, {"type": "User", "login": "ghost", "id": 42}):
            with self.subTest(account=account), self.assertRaisesRegex(guard.EvidenceError, "ineligible-author"):
                data = commit()
                data["author"] = account
                guard.verify_attribution(data, evidence(data))
        data = commit()
        data["commit"]["author"]["email"] = "999+human-user@users.noreply.github.com"
        with self.assertRaisesRegex(guard.EvidenceError, "ineligible-author"):
            guard.verify_attribution(data, evidence(data))
        data = commit()
        data["committer"] = None
        with self.assertRaisesRegex(guard.EvidenceError, "ineligible-committer"):
            guard.verify_attribution(data, evidence(data))

    def test_unknown_signature_and_literal_or_forged_web_flow_rejected(self):
        data = commit()
        data["commit"]["verification"] = {"verified": False, "reason": "unknown_key"}
        with self.assertRaisesRegex(guard.EvidenceError, "signature-evidence"):
            guard.verify_attribution(data, evidence(data))
        data["committer"] = {"type": "User", "login": "web-flow", "id": 99}
        with self.assertRaisesRegex(guard.EvidenceError, "ineligible-committer"):
            guard.verify_attribution(data, evidence(data))
        data["committer"]["id"] = 19864447
        data["commit"]["committer"] = {"name": "GitHub", "email": "noreply@github.com"}
        data["commit"]["verification"] = {"verified": True, "reason": "valid"}
        with self.assertRaisesRegex(guard.EvidenceError, "unverified-web-flow"):
            guard.verify_attribution(data, evidence(data))
        guard.verify_attribution(data, evidence(data, platform=True))
        data["commit"]["committer"]["email"] = "fake@example.test"
        with self.assertRaisesRegex(guard.EvidenceError, "unverified-web-flow"):
            guard.verify_attribution(data, evidence(data, platform=True))

    def test_graphql_identity_binds_exact_oid(self):
        api = guard.GitHub("mock-token")
        with patch.object(api, "request") as request:
            request.return_value = ({
                "data": {"repository": {"object": {
                    "oid": HEAD, "signature": {"isValid": True, "wasSignedByGitHub": True},
                }}},
            }, "")
            self.assertTrue(api.commit_identity(HEAD)["signature"]["wasSignedByGitHub"])
            with self.assertRaisesRegex(guard.EvidenceError, "wrong-commit-identity-evidence"):
                api.commit_identity(BASE)

    def test_raw_and_linked_conflicts_rejected_without_requiring_a_signature(self):
        data = commit()
        raw = identity(data)
        guard.verify_attribution(data, evidence(data))
        with self.assertRaisesRegex(guard.EvidenceError, "unresolved-signature-evidence"):
            conflicting = {**raw, "signature": {"isValid": True, "wasSignedByGitHub": False}}
            guard.verify_attribution(data, Mock(commit_identity=Mock(return_value=conflicting)))
        for altered in (
            {**raw["author"], "email": "different@example.test"},
            {**raw["author"], "name": "Different Git name"},
            {**raw["author"], "user": {"databaseId": 99, "login": HUMAN["login"]}},
        ):
            with self.subTest(altered=altered), self.assertRaisesRegex(guard.EvidenceError, "ineligible-author"):
                guard.verify_attribution(data, Mock(commit_identity=Mock(return_value={**raw, "author": altered})))
        data["commit"]["author"]["name"] = "Codex Agent"
        with self.assertRaisesRegex(guard.EvidenceError, "ineligible-author"):
            guard.verify_attribution(data, evidence(data))
        data = commit()
        data["commit"]["author"]["email"] = "42+another-user@users.noreply.github.com"
        with self.assertRaisesRegex(guard.EvidenceError, "ineligible-author"):
            guard.verify_attribution(data, evidence(data))
        data = commit()
        data["commit"]["author"]["email"] = data["commit"]["committer"]["email"]
        data["committer"] = dict(HUMAN, id=89, login="another-user")
        with self.assertRaisesRegex(guard.EvidenceError, "conflicting-raw-identity"):
            guard.verify_attribution(data, evidence(data))

    def test_coauthor_and_misleading_ai_credits_rejected(self):
        cases = (
            ("Summary\n\nCo-authored-by: Human <human@example.test>", "forbidden-coauthor"),
            ("Summary\n\n CO_AUTHORED_BY : Bot <bot@example.test>", "forbidden-coauthor"),
            ("Summary\n\n Ｃｏ‐authored\u200b‐by： Alice", "forbidden-coauthor"),
            ("Summary\n\nCo written by Codex", "forbidden-ai-attribution"),
            ("Summary\n\n Generated by ChatGPT", "forbidden-ai-attribution"),
            ("Summary\n\nAI attribution: Claude", "forbidden-ai-attribution"),
            ("Summary\n\nSigned-off by: Cursor", "forbidden-ai-attribution"),
            ("Summary\n\n- Co-created-by: GitHub Copilot", "forbidden-ai-attribution"),
            ("Summary\n\nPowered by OpenAI Codex", "forbidden-ai-attribution"),
            ("Summary\n\nCode generated via Google Gemini", "forbidden-ai-attribution"),
            ("Summary\n\nAssistant-Attribution: Claude", "forbidden-ai-attribution"),
            ("Summary\n\nGenerated-by: Grok-4", "forbidden-ai-attribution"),
            ("Summary\n\nAI-assisted by xAI's Grok 4 Fast", "forbidden-ai-attribution"),
            ("Summary\n\n- **Generated with**: Grok 4 (xAI)", "forbidden-ai-attribution"),
            ("Summary\n\nMade with Grok for this patch", "forbidden-ai-attribution"),
            ("Summary\n\nGenerated by GPT-5.2", "forbidden-ai-attribution"),
            ("Invalid \ufffd data", "commit-message-unavailable"),
        )
        for message, error in cases:
            with self.subTest(message=message), self.assertRaisesRegex(guard.EvidenceError, error):
                guard.verify_attribution(commit(message=message), Mock())

    def test_ai_product_identity_is_distinguished_from_human_names_and_prose(self):
        for name in ("Claude", "Claude Dupont", "Grok Patel", "Gemini", "Ai Tanaka"):
            with self.subTest(human_name=name):
                data = commit()
                data["commit"]["author"]["name"] = name
                data["commit"]["committer"]["name"] = name
                guard.verify_attribution(data, evidence(data))
        for name in ("Grok", "xAI Grok 4", "Grok[bot]", "Grok (xAI)", "Claude Code", "Gemini 2.5 Pro"):
            for role in ("author", "committer"):
                with self.subTest(ai_name=name, role=role), self.assertRaisesRegex(guard.EvidenceError, "ineligible-" + role):
                    data = commit()
                    data["commit"][role]["name"] = name
                    guard.verify_attribution(data, evidence(data))
        for text in (
            "Document how Grok works.",
            "Built with Grok fixtures for integration testing",
            "Generated by Grok Labs' test harness",
            "Reviewed by Claude Dupont",
            "Written by Claude",
            "AI attribution: explain which labels to reject",
        ):
            with self.subTest(prose=text):
                guard.verify_message(text)

    def test_coauthor_matcher_matches_incumbent(self):
        incumbent = runpy.run_path(str(ROOT / "scripts" / "ai_context.py"))["COAUTHOR"]
        self.assertEqual((guard.COAUTHOR.pattern, guard.COAUTHOR.flags), (incumbent.pattern, incumbent.flags))


class RangeTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.tmp.name, *args], text=True,
                                       stderr=subprocess.DEVNULL).strip()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Test Fixture")
        self.git("config", "user.email", "test@example.test")
        self.git("config", "commit.gpgSign", "false")
        self.base = self.add("base")

    def add(self, name):
        Path(self.tmp.name, name).write_text(name, encoding="utf-8")
        self.git("add", name)
        self.git("commit", "-m", name)
        return self.git("rev-parse", "HEAD")

    def scan(self, before, after):
        original = os.getcwd()
        try:
            os.chdir(self.tmp.name)
            with patch.object(guard, "BASELINE", self.base):
                return guard.branch_range(before, after)
        finally:
            os.chdir(original)

    def test_normal_and_new_branch_include_every_commit(self):
        first, second = self.add("first"), self.add("second")
        self.assertEqual(set(self.scan(self.base, second)), {first, second})
        self.assertEqual(set(self.scan(guard.ZERO, second)), {first, second})

    def test_divergent_push_and_merge_ancestry(self):
        old = self.add("old")
        self.git("switch", "-c", "rewritten", self.base)
        fresh = self.add("fresh")
        self.git("switch", "-c", "side", self.base)
        side = self.add("side")
        self.git("switch", "rewritten")
        self.git("merge", "--no-ff", "side", "-m", "merge")
        merged = self.git("rev-parse", "HEAD")
        self.assertEqual(set(self.scan(old, merged)), {fresh, side, merged})
        self.assertEqual(self.scan(merged, self.base), [])

    def test_shallow_history_or_wrong_sha_fails_closed(self):
        with patch.object(guard, "git", return_value="true"), self.assertRaisesRegex(
            guard.EvidenceError, "incomplete-local-history"
        ):
            guard.branch_range(self.base, self.add("new"))
        with self.assertRaisesRegex(guard.EvidenceError, "invalid-sha"):
            guard.branch_range(self.base, "refs/heads/main")

    def test_branch_scan_rejects_a_violation_before_the_tip(self):
        first, second = self.add("first"), self.add("second")
        api = Mock()
        make = lambda oid: commit(oid, "Co-authored-by: Alice" if oid == first else "Clean")
        api.get.side_effect = lambda path: make(path.split("/")[-1])
        api.commit_identity.side_effect = lambda oid: identity(make(oid))
        payload = {"repository": {"id": guard.REPOSITORY_ID}, "ref": "refs/heads/x",
                   "before": self.base, "after": second, "created": False, "deleted": False}
        with patch.object(guard, "branch_range", return_value=[second, first]), self.assertRaisesRegex(
            guard.EvidenceError, "forbidden-coauthor"
        ):
            guard.branch_scan(api, payload, "refs/heads/x")
        self.assertEqual(api.get.call_count, 2)

    def test_deletion_has_no_commit_verdict(self):
        api = Mock()
        event = {"repository": {"id": guard.REPOSITORY_ID}, "ref": "refs/heads/feature",
                 "before": self.base, "after": guard.ZERO, "deleted": True}
        self.assertIsNone(guard.branch_scan(api, event, event["ref"]))
        api.get.assert_not_called()


class TrustedEvidenceTests(unittest.TestCase):
    def test_complete_paginated_compare_and_consistency(self):
        first = "e" * 40
        page = {"base_commit": {"sha": BASE}, "merge_base_commit": {"sha": BASE}, "behind_by": 0,
                "ahead_by": 2, "total_commits": 2}
        api = Mock()
        api.pages.return_value = ([{"sha": first}, {"sha": HEAD}], [dict(page), dict(page)])
        self.assertEqual(guard.compare_range(api, BASE, HEAD), [first, HEAD])
        api.pages.return_value = ([{"sha": HEAD}], [page])
        with self.assertRaisesRegex(guard.EvidenceError, "incomplete-pr-range"):
            guard.compare_range(api, BASE, HEAD)
        api.pages.return_value = ([{"sha": HEAD}, {"sha": HEAD}], [page])
        with self.assertRaisesRegex(guard.EvidenceError, "ambiguous-pr-range"):
            guard.compare_range(api, BASE, HEAD)
        api.pages.return_value = ([{"sha": first}, {"sha": HEAD}], [dict(page, behind_by=1)])
        with self.assertRaisesRegex(guard.EvidenceError, "stale-pr-base"):
            guard.compare_range(api, BASE, HEAD)

    def test_protected_closure_handles_ancestors_and_renames(self):
        self.assertTrue(guard.protected_path(".github"))
        self.assertTrue(guard.protected_path("scripts/security"))
        self.assertTrue(guard.protected_path(".github/actions/new/action.yml"))
        self.assertTrue(guard.protected_path("scripts/security/json.py"))
        self.assertTrue(guard.protected_path(".github/CODEOWNERS"))
        self.assertTrue(guard.protected_path("scripts/.gitattributes"))
        self.assertFalse(guard.protected_path("scripts/another-area/unrelated.py"))
        with patch.object(guard, "protected_tree", side_effect=[
            {".github/workflows/old.yml": ["100644", "blob", HEAD]},
            {".github/workflows/new.yml": ["120000", "blob", HEAD]},
        ]):
            delta = guard.guard_delta(Mock(), BASE, HEAD)
        self.assertRegex(delta, r"^[a-f0-9]{64}$")
        with patch.object(guard, "protected_tree", return_value={}):
            self.assertIsNone(guard.guard_delta(Mock(), BASE, HEAD))

    def test_truncated_tree_rejected(self):
        api = Mock()
        api.get.return_value = {"truncated": True, "tree": []}
        with patch.object(guard, "tree_at", return_value=TREE), self.assertRaisesRegex(
            guard.EvidenceError, "incomplete-guard-tree"
        ):
            guard.protected_tree(api, BASE)

    def test_pagination_rejects_foreign_next_origin(self):
        api = guard.GitHub("mock-token")
        with patch.object(api, "repo", return_value=([], '<https://example.test/?page=2>; rel="next"')):
            with self.assertRaisesRegex(guard.EvidenceError, "unexpected-api-pagination"):
                api.pages("pulls")


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tombstones = patch.object(guard, "revocation_tombstones", return_value=[])
        self.tombstones.start()
        self.addCleanup(self.tombstones.stop)
        self.actor = {"id": guard.OWNER_ID, "login": "im-tnyx", "type": "User"}
        self.event = {"repository": {"id": guard.REPOSITORY_ID}, "ref": "refs/heads/main",
                      "forced": False, "deleted": False, "created": False, "before": BASE, "after": HEAD}
        self.record = {
            "repo": guard.REPOSITORY_ID, "pr": 7, "base": BASE, "head": "d" * 40, "tree": TREE,
            "actor": self.actor["id"], "method": "squash", "epoch": "v1",
            "message_sha256": guard.message_digest(commit()["commit"]["message"]), "guard_delta": None,
            "expires_at": "2026-11-29T13:00:00Z",
        }
        self.comment = {
            "id": 15, "user": self.actor, "created_at": "2026-11-29T11:00:00Z",
            "updated_at": "2026-11-29T11:00:00Z", "performed_via_github_app": None,
            "body": "<!-- rfc92-merge-authority:v1\n" + json.dumps(self.record) + "\n-->",
        }
        self.pr = {"number": 7, "merged": True, "merge_commit_sha": HEAD, "merged_by": self.actor,
                   "merged_at": "2026-11-29T12:00:00Z", "head": {"sha": self.record["head"]},
                   "base": {"ref": "main", "repo": {"id": guard.REPOSITORY_ID}}}
        self.when = datetime(2026, 11, 29, 12, tzinfo=timezone.utc)

    def test_owner_receipt_expiry_digest_and_edit_controls(self):
        api = Mock()
        api.pages.return_value = ([self.comment], [])
        self.assertEqual(guard.merge_receipt(api, 7, self.record, self.when)[0], 15)
        for field, value in (("updated_at", "2026-11-29T11:10:00Z"),
                             ("performed_via_github_app", {"id": 13}), ("user", HUMAN)):
            with self.subTest(field=field), self.assertRaisesRegex(guard.EvidenceError, "owner-authorization"):
                api.pages.return_value = ([dict(self.comment, **{field: value})], [])
                guard.merge_receipt(api, 7, self.record, self.when)
        api.pages.return_value = ([self.comment], [])
        with self.assertRaisesRegex(guard.EvidenceError, "owner-authorization"):
            guard.merge_receipt(api, 7, dict(self.record, message_sha256="e" * 64), self.when)
        with self.assertRaisesRegex(guard.EvidenceError, "owner-authorization"):
            guard.merge_receipt(api, 7, self.record, datetime(2026, 11, 29, 14, tzinfo=timezone.utc))
        api.pages.return_value = ([self.comment, dict(self.comment, id=28)], [])
        with self.assertRaisesRegex(guard.EvidenceError, "owner-authorization"):
            guard.merge_receipt(api, 7, self.record, self.when)

    def test_exact_revocation_and_persisted_tombstone_block_receipt(self):
        api = Mock()
        revoked = {"repo": guard.REPOSITORY_ID, "pr": 7, "receipt_id": 15,
                   "receipt_sha256": guard.message_digest(self.comment["body"]), "epoch": "v1"}
        comment = {**self.comment, "id": 27, "body": "<!-- rfc92-revoke-authority:v1\n"
                   + json.dumps(revoked) + "\n-->"}
        api.pages.return_value = ([self.comment, comment], [])
        with self.assertRaisesRegex(guard.EvidenceError, "revoked-owner-authorization"):
            guard.merge_receipt(api, 7, self.record, self.when)
        api.pages.return_value = ([self.comment], [])
        with patch.object(guard, "revocation_tombstones", return_value=[{
            **revoked, "comment_id": 27, "created_at": comment["created_at"]}]):
            with self.assertRaisesRegex(guard.EvidenceError, "revoked-owner-authorization"):
                guard.merge_receipt(api, 7, self.record, self.when)
        edited = {**comment, "updated_at": "2026-11-29T12:30:00Z"}
        api.pages.return_value = ([self.comment, edited], [])
        self.assertEqual(guard.merge_receipt(api, 7, self.record, self.when)[0], 15)
        self.assertEqual(guard.owner_revocations(api, 7), [])
        with patch.object(guard, "revocation_tombstones", return_value=[{
            **revoked, "comment_id": 27, "created_at": comment["created_at"]}]):
            with self.assertRaisesRegex(guard.EvidenceError, "revoked-owner-authorization"):
                guard.merge_receipt(api, 7, self.record, self.when)
        revoked["receipt_sha256"] = "e" * 64
        api.pages.return_value = ([self.comment, {**comment, "body": "<!-- rfc92-revoke-authority:v1\n"
                                  + json.dumps(revoked) + "\n-->"}], [])
        self.assertEqual(guard.merge_receipt(api, 7, self.record, self.when)[0], 15)

    def test_later_malformed_revocation_does_not_retroactively_fail_audit(self):
        later = {**self.comment, "id": 31, "created_at": "2026-11-29T12:30:00Z",
                 "updated_at": "2026-11-29T12:30:00Z",
                 "body": "<!-- rfc92-revoke-authority:v1\ninvalid-json\n-->"}
        api = Mock()
        api.pages.return_value = ([self.comment, later], [])
        self.assertEqual(guard.merge_receipt(api, 7, self.record, self.when)[0], 15)
        with self.assertRaisesRegex(guard.EvidenceError, "malformed-owner-revocation"):
            guard.merge_receipt(api, 7, self.record, datetime(2026, 11, 29, 12, 31, tzinfo=timezone.utc))

    def test_tombstone_integrity_rejects_wrong_app_and_digest(self):
        self.tombstones.stop()
        item = {"repo": guard.REPOSITORY_ID, "pr": 7, "receipt_id": 15,
                "receipt_sha256": "e" * 64, "epoch": "v1", "comment_id": 27,
                "created_at": "2026-11-29T11:00:00Z"}
        row = {"id": 42, "head_sha": guard.BASELINE, "name": guard.REVOCATION_CONTEXT,
               "app": {"id": guard.APP_ID}, "status": "completed", "conclusion": "success",
               "external_id": "rfc92-revocation:" + guard.digest(item),
               "output": {"text": json.dumps(item)}}
        api = Mock()
        api.pages.return_value = ([row], [{"total_count": 1}])
        self.assertEqual(guard.revocation_tombstones(api), [item])
        for change in ({"app": {"id": 1}}, {"external_id": "wrong"}):
            api.pages.return_value = ([{**row, **change}], [{"total_count": 1}])
            with self.assertRaisesRegex(guard.EvidenceError, "invalid-revocation-journal"):
                guard.revocation_tombstones(api)

    def api(self, pr, landed=None):
        api = Mock()
        item = commit() if landed is None else landed
        data = {"commits/" + HEAD: item,
                "pulls/7": pr, "collaborators/im-tnyx/permission": {"user": self.actor, "permission": "admin"}}
        api.get.side_effect = data.__getitem__
        api.pages.side_effect = lambda path: ([{"number": 7}], []) if path.endswith("/pulls") else ([self.comment], [])
        api.commit_identity.return_value = identity(item)
        return api

    @patch.object(guard, "guard_delta", return_value=None)
    def test_audit_requires_correct_unique_pr_actor_message_and_parent(self, _):
        self.assertEqual(guard.audit(self.api(self.pr), self.event, "v1"), 1)
        with self.assertRaisesRegex(guard.EvidenceError, "merged-pr"):
            guard.audit(self.api(dict(self.pr, merge_commit_sha=TREE)), self.event, "v1")
        with self.assertRaisesRegex(guard.EvidenceError, "merge-actor"):
            guard.audit(self.api(dict(self.pr, merged_by={"type": "Bot", "login": "bot[bot]", "id": 50})), self.event, "v1")
        with self.assertRaisesRegex(guard.EvidenceError, "owner-authorization"):
            guard.audit(self.api(self.pr, commit(message="Different allowed text")), self.event, "v1")
        landing = commit()
        landing["parents"].append({"sha": TREE})
        with self.assertRaisesRegex(guard.EvidenceError, "non-squash"):
            guard.audit(self.api(self.pr, landing), self.event, "v1")


if __name__ == "__main__":
    unittest.main()
