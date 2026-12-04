"""Read-only attribution policy and GitHub evidence collection for RFC #92."""

import argparse
import base64
import hashlib
from email.utils import parsedate_to_datetime
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPOSITORY = "im-tnyx/Tio-Money"
REPOSITORY_ID = 1462654174
OWNER_ID = 271889561
BASELINE = "6077e0d8d210060c020319066f021aab23eb3ff1"
REVOCATION_CONTEXT = "Attribution / receipt revocation"
APP_ID = 5032971
GITHUB_ACTIONS_ID = 15368
AUDIT_WORKFLOW = ".github/workflows/commit-attribution-main-audit.yml"
AUDIT_CONTEXT = "Attribution / main audit"
INCUMBENT_CHECKS = ("static", "Governance / Python, links and commit attribution")
GUARD_WORKFLOW = ".github/workflows/commit-attribution-guard.yml"
PUBLISHER_WORKFLOW = ".github/workflows/commit-attribution-publisher.yml"
RELEASE_REF = "attribution-release"
RELEASE_PATH = "attribution-release.json"
TAG = re.compile(r"attribution-publisher-v[1-9][0-9]{0,8}\Z")
EPOCH = re.compile(r"[a-z0-9.-]{1,50}\Z")
ZERO = "0" * 40
SHA = re.compile(r"[0-9a-f]{40}\Z")
LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,99}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
RECEIPT = re.compile(r"<!-- rfc92-merge-authority:v1\n([^\n]{1,4096})\n-->\Z")
REVOCATION = re.compile(r"<!-- rfc92-revoke-authority:v1\n([^\n]{1,4096})\n-->\Z")
# Keep the incumbent matcher's behavior under regression tests.
COAUTHOR = re.compile(r"^\s*co[\s_-]*authored[\s_-]*by\s*:", re.IGNORECASE | re.MULTILINE)
MODEL_VERSION = r"[0-9]+(?:\.[0-9]+)*(?:[ -]+(?:mini|fast|preview|thinking|sonnet|opus|haiku|pro|flash|ultra))?"
AMBIGUOUS_AI_LABEL = re.compile(r"ai|claude|gemini|aider", re.IGNORECASE)
AI_AUTHOR = re.compile(
    rf"(?:chatgpt(?:[ -]+(?:{MODEL_VERSION}|4o))?|gpt[ -]+(?:{MODEL_VERSION}|4o)|"
    rf"openai(?:[ /-]+codex)?|codex|anthropic(?:[ /-]+claude)?|"
    rf"claude[ -]+(?:code|(?:sonnet|opus|haiku)(?:[ -]+{MODEL_VERSION})?|{MODEL_VERSION})|"
    rf"(?:github[ /-]+)?copilot(?:[ -]+chat)?|cursor|"
    rf"google[ /-]+gemini(?:[ -]+{MODEL_VERSION})?|gemini[ -]+{MODEL_VERSION}|"
    rf"windsurf|x[ -]?ai|(?:x[ -]?ai(?:['’]s)?[ /-]+)?grok(?:[ -]+(?:{MODEL_VERSION}|beta|code fast 1))?|"
    rf"artificial intelligence|(?:ai|claude|gemini|aider)[ -]+(?:bot|agent|assistant|ai|cli))"
    r"(?:[ -]+(?:ai|bot|agent|assistant|cli)|[ \t]*\[bot\])?",
    re.IGNORECASE,
)
AI_CREDIT = re.compile(
    r"^[ \t]*(?:[-*•][ \t]+)?[*_]{0,3}(?P<label>(?:(?:co|ai)[ \t_-]+)?(?:code[ \t_-]+)?"
    r"(?:written|developed|generated|authored|implemented|assisted|created|reviewed|"
    r"built|made|powered|produced|contributed|signed[ \t_-]*off)[ \t_-]+"
    r"(?:by|with|via)[ \t]*:?|"
    r"(?:(?:ai|assistant|agent)[\s_-]+(?:credit|attribution|assistance|author|tool)|assistant|agent)"
    r"[ \t]*:)[ \t]*[*_]{0,3}:?[ \t]*(?P<value>[^\r\n]+)",
    re.IGNORECASE | re.MULTILINE,
)
CREDIT_SUFFIX = re.compile(
    r"(?:[ \t]+(?:\((?:ai|ai assistant|ai agent|x[ -]?ai|openai|anthropic|google|github)\)"
    r"|<[^<>\s]+@[^<>\s]+>|for this (?:change|commit|patch|pr|pull request)))+$",
    re.IGNORECASE,
)
PROTECTED_FILES = frozenset({"AGENTS.md", ".gitattributes", ".gitmodules", "scripts/ai_context.py"})
PROTECTED_PREFIXES = (".github", "scripts/security")


class EvidenceError(Exception):
    """A fixed, public-safe reason code."""


def require(condition, code):
    if not condition:
        raise EvidenceError(code)


def sha(value):
    require(isinstance(value, str) and SHA.fullmatch(value) and value != ZERO, "invalid-sha")
    return value


def positive(value):
    require(type(value) is int and value > 0, "invalid-numeric-identity")
    return value


def digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate-authorization-field")
        result[key] = value
    return result


def message_digest(message):
    return hashlib.sha256(message.encode("utf-8")).hexdigest()


def checked_release(release):
    require(isinstance(release, dict) and set(release) == {
        "tag", "epoch", "dispatcher_blob", "audit_anchor", "installation_id", "mode",
    }, "incomplete-release-manifest")
    require(isinstance(release["tag"], str) and TAG.fullmatch(release["tag"])
            and isinstance(release["epoch"], str) and EPOCH.fullmatch(release["epoch"]), "invalid-release")
    require(release["mode"] in {"shadow", "enforced"}, "invalid-release-mode")
    sha(release["dispatcher_blob"])
    sha(release["audit_anchor"])
    positive(release["installation_id"])
    return dict(sorted(release.items()))


def release_record(api, revision):
    tree = api.get("git/trees/" + tree_at(api, revision))
    require(tree.get("truncated") is False and len(tree.get("tree", [])) == 1, "unexpected-release-control-tree")
    entry = tree["tree"][0]
    require((entry.get("path"), entry.get("type"), entry.get("mode")) == (RELEASE_PATH, "blob", "100644"),
            "unexpected-release-control-tree")
    blob = api.get("git/blobs/" + sha(entry.get("sha")))
    require(blob.get("sha") == entry["sha"] and blob.get("encoding") == "base64"
            and type(blob.get("size")) is int and 0 < blob["size"] <= 4096, "invalid-release-control-blob")
    try:
        data = base64.b64decode("".join(blob["content"].split()), validate=True)
        require(len(data) == blob["size"], "invalid-release-control-blob")
        record = json.loads(data, object_pairs_hook=unique_object)
    except (KeyError, TypeError, ValueError):
        raise EvidenceError("invalid-release-control-blob") from None
    require(isinstance(record, dict) and set(record) == {"schema", "enabled", "frozen", "tag_sha", "release", "journal"}
            and type(record.get("schema")) is int and record["schema"] == 1
            and type(record.get("enabled")) is bool and type(record.get("frozen")) is bool, "invalid-release-control")
    release = checked_release(record["release"])
    journal = record["journal"]
    require(isinstance(journal, dict), "invalid-journal-authority")
    if set(journal) == {"initialize"} and journal["initialize"] is True:
        journal_id = None
    else:
        require(set(journal) == {"id"} and type(journal["id"]) is int and journal["id"] > 0,
                "invalid-journal-authority")
        journal_id = journal["id"]
    pinned = sha(record.get("tag_sha"))
    return record, release, pinned, journal_id


def live_release(api, expected=None, *, operational=True):
    """Resolve the owner-controlled, data-only release ref without trusting workflow variables."""
    branch = api.get("branches/" + RELEASE_REF)
    require(branch.get("name") == RELEASE_REF and branch.get("protected") is True, "unprotected-release-control")
    rules = api.get("rules/branches/" + RELEASE_REF)
    require({"update", "deletion", "non_fast_forward"}.issubset({rule.get("type") for rule in rules}),
            "incomplete-release-control-protection")
    revision = sha(branch["commit"].get("sha"))
    record, release, pinned, journal_id = release_record(api, revision)
    require(expected is None or release == checked_release(expected), "inactive-release-manifest")
    obj = api.get("git/ref/tags/" + release["tag"]).get("object") or {}
    require(obj.get("type") == "commit" and obj.get("sha") == pinned, "inactive-release-tag")
    if operational:
        require(record["enabled"] and not record["frozen"], "release-disabled-or-frozen")
    require(api.get("branches/" + RELEASE_REF)["commit"]["sha"] == revision, "release-control-changed")
    return revision, pinned, release, journal_id


def require_first_journal(api, active):
    """Refuse an initialization request if the protected history already bound this journal."""
    revision, _, release, journal_id = active
    require(journal_id is None, "journal-initialization-not-authorized")
    seen = set()
    while True:
        require(revision not in seen and len(seen) < 1000, "unverified-journal-authority-history")
        seen.add(revision)
        commit = api.get("git/commits/" + revision)
        parents = commit.get("parents")
        require(commit.get("sha") == revision and isinstance(parents, list) and len(parents) <= 1,
                "unverified-journal-authority-history")
        if not parents:
            return
        revision = sha(parents[0].get("sha"))
        _, previous, _, previous_id = release_record(api, revision)
        require(previous["mode"] != release["mode"] or previous_id is None, "journal-already-bound-in-release-history")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


class GitHub:
    """Use one fixed API origin and reject redirects and incomplete pagination."""

    def __init__(self, token):
        require(isinstance(token, str) and bool(token), "missing-github-token")
        self.token = token
        self.opener = build_opener(NoRedirect)
        self.last_server_time = None

    def request(self, method, path, data=None):
        require(path.startswith("/") and not path.startswith("//"), "invalid-api-path")
        payload = None if data is None else json.dumps(data).encode("utf-8")
        request = Request(
            "https://api.github.com" + path, data=payload, method=method,
            headers={
                "Authorization": "Bearer " + self.token,
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "Tio-Money-Attribution-Guard",
                "Cache-Control": "no-cache",
            },
        )
        try:
            with self.opener.open(request, timeout=20) as response:
                body = response.read(16 * 1024 * 1024 + 1)
                require(len(body) <= 16 * 1024 * 1024, "api-response-too-large")
                date = response.headers.get("Date")
                require(response.headers.get("Age") in (None, "0"), "cached-server-time")
                try:
                    stamp = parsedate_to_datetime(date)
                except (TypeError, ValueError):
                    raise EvidenceError("invalid-server-time") from None
                require(stamp.tzinfo is not None, "invalid-server-time")
                self.last_server_time = stamp.astimezone(timezone.utc)
                return (json.loads(body) if body else None), response.headers.get("Link", "")
        except HTTPError as exc:
            raise EvidenceError(f"github-http-{exc.code}") from None
        except (URLError, OSError, ValueError):
            raise EvidenceError("github-response-unavailable") from None

    def repo(self, method, path="", data=None):
        suffix = "/" + path if path else ""
        return self.request(method, f"/repos/{REPOSITORY}{suffix}", data)

    def get(self, path=""):
        return self.repo("GET", path)[0]

    def pages(self, path, *, key=None, params=None):
        """Return complete pages, including envelopes needed to validate totals."""
        query = dict(params or {}, per_page=100)
        rows, envelopes = [], []
        for page in range(1, 101):
            query["page"] = page
            body, links = self.repo("GET", f"{path}?{urlencode(query)}")
            chunk = body.get(key) if key and isinstance(body, dict) else body
            require(isinstance(chunk, list), "invalid-api-page")
            rows.extend(chunk)
            envelopes.append(body)
            next_links = re.findall(r'<([^>]+)>;\s*rel="next"', links)
            if not next_links:
                return rows, envelopes
            require(len(next_links) == 1, "ambiguous-api-pagination")
            next_url = urlsplit(next_links[0])
            require(
                next_url.scheme == "https" and next_url.netloc == "api.github.com"
                and parse_qs(next_url.query).get("page") == [str(page + 1)],
                "unexpected-api-pagination",
            )
        raise EvidenceError("incomplete-api-pagination")

    def commit_identity(self, value):
        value = sha(value)
        query = (
            "query($oid: GitObjectID!) { repository(owner:\"im-tnyx\", name:\"Tio-Money\") "
            "{ object(oid:$oid) { ... on Commit { oid signature { isValid wasSignedByGitHub } "
            "author { name email user { databaseId login } } "
            "committer { name email user { databaseId login } } } } } }"
        )
        body, _ = self.request("POST", "/graphql", {"query": query, "variables": {"oid": value}})
        require(isinstance(body, dict) and not body.get("errors"), "platform-signature-unavailable")
        obj = ((body.get("data") or {}).get("repository") or {}).get("object") or {}
        require(obj.get("oid") == value, "wrong-commit-identity-evidence")
        return obj


def utc(value):
    require(isinstance(value, str) and value.endswith("Z"), "invalid-github-timestamp")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise EvidenceError("invalid-github-timestamp") from None


def human(account):
    return (
        isinstance(account, dict) and account.get("type") == "User"
        and type(account.get("id")) is int and account["id"] > 0
        and isinstance(account.get("login"), str) and LOGIN.fullmatch(account["login"])
        and account["login"].lower() not in {"ghost", "github", "web-flow"}
        and account["id"] != 19864447
    )


def consistent_actor(raw, actor):
    if not isinstance(raw, dict) or not isinstance(actor, dict):
        return False
    name, email = raw.get("name"), raw.get("email")
    return (
        isinstance(name, str) and bool(name.strip()) and isinstance(email, str)
        and bool(re.fullmatch(r"[^@\s<>]+@[^@\s<>]+", email))
        and not any(unicodedata.category(c).startswith("C") for c in name + email)
        and name == actor.get("name") and email == actor.get("email")
    )


def normalized_attribution(value):
    return "".join("-" if unicodedata.category(char) == "Pd" else char
                   for char in unicodedata.normalize("NFKC", value) if unicodedata.category(char) != "Cf")


def linked_human(account, raw, actor):
    if not human(account) or not consistent_actor(raw, actor):
        return False
    user = actor.get("user") or {}
    if user.get("databaseId") != account["id"] or user.get("login", "").lower() != account["login"].lower():
        return False
    name = normalized_attribution(raw["name"]).strip()
    if AI_AUTHOR.fullmatch(CREDIT_SUFFIX.sub("", name)):
        return False
    local, domain = raw["email"].lower().split("@")
    if domain == "users.noreply.github.com":
        prefix, separator, login = local.partition("+")
        if separator:
            return prefix == str(account["id"]) and login == account["login"].lower()
        return local == account["login"].lower()
    return True


def verify_message(message):
    require(isinstance(message, str) and "\0" not in message and "\ufffd" not in message, "commit-message-unavailable")
    normalized = normalized_attribution(message)
    require(not COAUTHOR.search(normalized), "forbidden-coauthor")
    for credit in AI_CREDIT.finditer(normalized):
        value = credit["value"].strip(" \t*_\"\x60.!").lstrip("@")
        value = CREDIT_SUFFIX.sub("", value).strip(" \t*_\"\x60")
        explicit = re.match(r"(?:ai|assistant|agent)\b", credit["label"], re.IGNORECASE)
        require(
            not (AI_AUTHOR.fullmatch(value) or value == "AI" or (explicit and AMBIGUOUS_AI_LABEL.fullmatch(value))),
            "forbidden-ai-attribution",
        )


def verify_attribution(commit, api):
    oid = sha(commit.get("sha"))
    raw = commit.get("commit") or {}
    verify_message(raw.get("message"))
    evidence = api.commit_identity(oid)
    require(linked_human(commit.get("author"), raw.get("author"), evidence.get("author")),
            "unresolved-or-ineligible-author")
    committer = commit.get("committer") or {}
    proof = raw.get("verification") or {}
    signature = evidence.get("signature")
    if committer.get("login") == "web-flow" and committer.get("id") == 19864447:
        signature = signature or {}
        require(proof.get("verified") is True and proof.get("reason") == "valid"
                and signature.get("isValid") is True and signature.get("wasSignedByGitHub") is True
                and consistent_actor(raw.get("committer"), evidence.get("committer"))
                and raw["committer"]["email"].lower() == "noreply@github.com",
                "unverified-web-flow")
    else:
        require(linked_human(committer, raw.get("committer"), evidence.get("committer")),
                "unresolved-or-ineligible-committer")
        require(commit["author"]["id"] == committer["id"]
                or raw["author"]["email"].lower() != raw["committer"]["email"].lower(),
                "conflicting-raw-identity")
        require(
            (proof.get("verified") is True and proof.get("reason") == "valid" and (signature or {}).get("isValid") is True)
            or (proof.get("verified") is False and proof.get("reason") == "unsigned" and signature is None),
            "unresolved-signature-evidence",
        )
    return [oid, commit["author"]["id"], committer["id"], proof.get("reason")]


def git(*args):
    env = {
        "PATH": os.environ.get("PATH", ""), "LANG": "C.UTF-8",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_NO_REPLACE_OBJECTS": "1", "GIT_TERMINAL_PROMPT": "0",
    }
    result = subprocess.run(["git", *args], env=env, capture_output=True, text=True, timeout=120)
    require(result.returncode == 0, "git-history-unavailable")
    return result.stdout.strip()


def branch_range(before, after):
    after = sha(after)
    anchor = BASELINE if before == ZERO else sha(before)
    require(git("rev-parse", "--is-shallow-repository") == "false", "incomplete-local-history")
    require(git("rev-parse", "--verify", after + "^{commit}") == after, "push-head-unavailable")
    # Direct fetch handles the previous tip of a divergent push if GitHub still serves it.
    try:
        require(git("rev-parse", "--verify", anchor + "^{commit}") == anchor, "push-base-unavailable")
    except EvidenceError:
        git("fetch", "--no-tags", "https://github.com/" + REPOSITORY + ".git", anchor)
        require(git("rev-parse", "--verify", anchor + "^{commit}") == anchor, "push-base-unavailable")
    return [sha(line) for line in git("rev-list", after, "^" + anchor, "--").splitlines()]


def branch_scan(api, event, ref):
    require(isinstance(ref, str) and ref.startswith("refs/heads/") and event.get("ref") == ref, "invalid-branch-event")
    require((event.get("repository") or {}).get("id") == REPOSITORY_ID, "wrong-repository")
    if event.get("deleted") is True:
        require(event.get("after") == ZERO, "inconsistent-branch-deletion")
        sha(event.get("before"))
        return None
    require(event.get("created") is (event.get("before") == ZERO), "inconsistent-branch-creation")
    commits = branch_range(event.get("before"), event.get("after"))
    for oid in commits:
        commit = api.get("commits/" + oid)
        require(commit.get("sha") == oid, "wrong-commit-evidence")
        verify_attribution(commit, api)
    return len(commits)


def compare_range(api, base, head):
    base, head = sha(base), sha(head)
    commits, pages = api.pages(f"compare/{base}...{head}", key="commits")
    require(bool(pages), "missing-comparison")
    for page in pages:
        require((page.get("base_commit") or {}).get("sha") == base, "wrong-comparison-base")
        require((page.get("merge_base_commit") or {}).get("sha") == base and page.get("behind_by") == 0,
                "stale-pr-base")
        require(page.get("ahead_by") == page.get("total_commits") == len(commits), "incomplete-pr-range")
    ids = [sha(commit.get("sha")) for commit in commits]
    require(len(ids) == len(set(ids)) and (not ids or ids[-1] == head), "ambiguous-pr-range")
    require(bool(ids) and head != base, "empty-pr-range")
    return ids


def protected_path(path):
    return (
        path in PROTECTED_FILES or path.endswith("/.gitattributes")
        or any(path == p or path.startswith(p + "/") for p in PROTECTED_PREFIXES)
        or any(p.startswith(path + "/") for p in (*PROTECTED_FILES, *PROTECTED_PREFIXES))
    )


def tree_at(api, oid):
    obj = api.get("git/commits/" + sha(oid))
    require(obj.get("sha") == oid, "wrong-git-commit")
    return sha((obj.get("tree") or {}).get("sha"))


def protected_tree(api, commit):
    tree = api.get("git/trees/" + tree_at(api, commit) + "?recursive=1")
    require(tree.get("truncated") is False and isinstance(tree.get("tree"), list), "incomplete-guard-tree")
    result = {}
    for entry in tree["tree"]:
        path = entry["path"]
        if entry["type"] != "tree" and protected_path(path):
            require(path not in result, "ambiguous-guard-tree")
            result[path] = [entry["mode"], entry["type"], sha(entry.get("sha"))]
    return result


def guard_delta(api, base, head):
    before, after = protected_tree(api, base), protected_tree(api, head)
    changed = [[path, before.get(path), after.get(path)] for path in sorted(before.keys() | after.keys())
               if before.get(path) != after.get(path)]
    return digest(changed) if changed else None


def merge_receipt(api, pr, expected, when):
    """Verify an exact, unedited owner-issued merge authorization by GitHub identity."""
    comments, _ = api.pages(f"issues/{positive(pr)}/comments")
    matching = []
    revocations = []
    for comment in comments:
        owner = comment.get("user") or {}
        if owner.get("id") != OWNER_ID or not human(owner):
            continue
        body = comment.get("body") or ""
        if body.startswith("<!-- rfc92-revoke-authority:v1"):
            created_revocation = utc(comment.get("created_at"))
            if created_revocation > when:
                continue  # Historical audit must ignore authority changes after merge.
            if comment.get("updated_at") != comment.get("created_at"):
                continue  # Only an unedited comment can introduce a revocation.
            match_revocation = REVOCATION.fullmatch(body)
            require(match_revocation is not None and comment.get("performed_via_github_app") is None,
                    "malformed-owner-revocation")
            try:
                revoked = json.loads(match_revocation[1], object_pairs_hook=unique_object)
            except (ValueError, EvidenceError):
                raise EvidenceError("malformed-owner-revocation") from None
            require(isinstance(revoked, dict) and set(revoked) == {
                "repo", "pr", "receipt_id", "receipt_sha256", "epoch",
            } and revoked["repo"] == REPOSITORY_ID and revoked["pr"] == pr
                    and type(revoked["receipt_id"]) is int and revoked["receipt_id"] > 0
                    and isinstance(revoked["receipt_sha256"], str)
                    and DIGEST.fullmatch(revoked["receipt_sha256"])
                    and isinstance(revoked["epoch"], str) and EPOCH.fullmatch(revoked["epoch"]),
                    "malformed-owner-revocation")
            revocations.append((positive(comment.get("id")), revoked, created_revocation))
            continue
        match = RECEIPT.fullmatch(comment.get("body") or "")
        if not match or comment.get("performed_via_github_app") is not None:
            continue
        try:
            record = json.loads(match[1], object_pairs_hook=unique_object)
        except (ValueError, EvidenceError):
            continue
        if not isinstance(record, dict) or any(record.get(k) != v for k, v in expected.items()):
            continue
        created = utc(comment.get("created_at"))
        expires = utc(record.get("expires_at"))
        valid_shape = set(record) == {
            "repo", "pr", "base", "head", "tree", "actor", "method",
            "message_sha256", "epoch", "guard_delta", "expires_at",
        }
        if (
            valid_shape and comment.get("updated_at") == comment.get("created_at")
            and created <= when < expires and 0 < (expires - created).total_seconds() <= 86400
            and type(record.get("actor")) is int and record["actor"] > 0
            and DIGEST.fullmatch(str(record.get("message_sha256", "")))
        ):
            matching.append((positive(comment.get("id")), record, message_digest(body)))
    require(len(matching) == 1, "missing-or-ambiguous-owner-authorization")
    receipt_id, record, receipt_digest = matching[0]
    persisted = revocation_tombstones(api)
    require(not any(revoked["receipt_id"] == receipt_id and revoked["receipt_sha256"] == receipt_digest
                    and revoked["epoch"] == record["epoch"] and created <= when
                    for _, revoked, created in revocations), "revoked-owner-authorization")
    require(not any(item["pr"] == pr and item["receipt_id"] == receipt_id
                    and item["receipt_sha256"] == receipt_digest and item["epoch"] == record["epoch"]
                    and utc(item["created_at"]) <= when for item in persisted),
            "revoked-owner-authorization")
    return receipt_id, record


def revocation_tombstones(api):
    rows, pages = api.pages(f"commits/{BASELINE}/check-runs", key="check_runs",
                            params={"filter": "all", "check_name": REVOCATION_CONTEXT})
    require(bool(pages) and all(page.get("total_count") == len(rows) for page in pages),
            "incomplete-revocation-journal")
    ids = [positive(row.get("id")) for row in rows]
    require(len(ids) == len(set(ids)), "duplicate-revocation-journal")
    result = []
    for row in rows:
        require(row.get("head_sha") == BASELINE and row.get("name") == REVOCATION_CONTEXT
                and (row.get("app") or {}).get("id") == APP_ID
                and row.get("status") == "completed" and row.get("conclusion") == "success",
                "invalid-revocation-journal")
        try:
            item = json.loads((row.get("output") or {})["text"], object_pairs_hook=unique_object)
        except (KeyError, TypeError, ValueError):
            raise EvidenceError("invalid-revocation-journal") from None
        require(isinstance(item, dict) and set(item) == {
            "repo", "pr", "receipt_id", "receipt_sha256", "epoch", "comment_id", "created_at",
        } and item["repo"] == REPOSITORY_ID and type(item["comment_id"]) is int
                and item["comment_id"] > 0 and row.get("external_id") == "rfc92-revocation:" + digest(item),
                "invalid-revocation-journal")
        result.append(item)
    return result


def owner_revocations(api, pr):
    comments, _ = api.pages(f"issues/{positive(pr)}/comments")
    result = []
    for comment in comments:
        owner = comment.get("user") or {}
        if owner.get("id") != OWNER_ID or not human(owner):
            continue
        body = comment.get("body") or ""
        if not body.startswith("<!-- rfc92-revoke-authority:v1"):
            continue
        if comment.get("updated_at") != comment.get("created_at"):
            continue
        match = REVOCATION.fullmatch(body)
        if match is None or comment.get("performed_via_github_app") is not None:
            continue  # Candidate evaluation rejects it; do not block unrelated red writes.
        try:
            item = json.loads(match[1], object_pairs_hook=unique_object)
        except (ValueError, EvidenceError):
            continue
        valid = isinstance(item, dict) and set(item) == {
            "repo", "pr", "receipt_id", "receipt_sha256", "epoch",
        } and item["repo"] == REPOSITORY_ID and item["pr"] == pr
        if not valid or type(item["receipt_id"]) is not int or item["receipt_id"] <= 0 \
                or not isinstance(item["receipt_sha256"], str) \
                or not DIGEST.fullmatch(item["receipt_sha256"]) \
                or not isinstance(item["epoch"], str) or not EPOCH.fullmatch(item["epoch"]):
            continue
        try:
            entry = {**item, "comment_id": positive(comment.get("id")),
                     "created_at": comment.get("created_at")}
            utc(entry["created_at"])
        except EvidenceError:
            continue
        result.append(entry)
    return result


def trusted_now(api):
    """Return a conservative upper bound from a fresh GitHub HTTPS Date header."""
    started = time.monotonic()
    api.request("GET", "/rate_limit")
    elapsed = time.monotonic() - started
    require(0 <= elapsed <= 10, "stale-server-time")
    stamp = getattr(api, "last_server_time", None)
    require(isinstance(stamp, datetime) and stamp.tzinfo is not None, "missing-server-time")
    from datetime import timedelta
    return stamp + timedelta(seconds=elapsed + 2)


def admin(api, actor):
    require(human(actor), "ineligible-merge-actor")
    answer = api.get("collaborators/" + quote(actor["login"], safe="") + "/permission")
    account = answer.get("user") or {}
    require(account.get("id") == actor["id"] and answer.get("permission") == "admin", "unverified-merge-administrator")


def audit(api, event, epoch):
    require((event.get("repository") or {}).get("id") == REPOSITORY_ID
            and event.get("ref") == "refs/heads/main" and event.get("forced") is False
            and event.get("created") is False and event.get("deleted") is False, "invalid-main-push")
    base, head = sha(event.get("before")), sha(event.get("after"))
    require(base != head, "empty-main-update")
    current = head
    landed = []
    visited = set()
    while current != base:
        require(len(landed) < 1000 and current not in visited, "incomplete-main-update")
        visited.add(current)
        commit = api.get("commits/" + current)
        require(commit.get("sha") == current and len(commit.get("parents", [])) == 1, "non-squash-main-update")
        landed.append(commit)
        current = sha(commit["parents"][0].get("sha"))
    for commit in reversed(landed):
        oid = commit["sha"]
        verify_attribution(commit, api)
        records, _ = api.pages(f"commits/{oid}/pulls")
        prs = [api.get(f"pulls/{positive(pr['number'])}") for pr in records]
        matches = [
            pr for pr in prs if pr.get("merged") is True and pr.get("merge_commit_sha") == oid
            and pr.get("base", {}).get("ref") == "main"
            and (pr.get("base", {}).get("repo") or {}).get("id") == REPOSITORY_ID
        ]
        require(len(matches) == 1, "missing-or-ambiguous-merged-pr")
        pr = matches[0]
        actor = pr.get("merged_by")
        admin(api, actor)
        parent = sha(commit["parents"][0]["sha"])
        pr_head = sha(pr["head"]["sha"])
        tree = sha(commit["commit"]["tree"]["sha"])
        when = utc(pr.get("merged_at"))
        receipt = {
            "repo": REPOSITORY_ID, "pr": pr["number"], "base": parent, "head": pr_head,
            "tree": tree, "actor": actor["id"], "epoch": epoch, "method": "squash",
            "message_sha256": message_digest(commit["commit"]["message"]),
            "guard_delta": guard_delta(api, parent, oid),
        }
        receipt_id, _ = merge_receipt(api, pr["number"], receipt, when)
        print(f"Audited {oid} PR #{pr['number']} actor {actor['id']} receipt {receipt_id}")
    return len(landed)


def entry():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["branch", "audit"])
    args = parser.parse_args()
    api = GitHub(os.environ.get("GH_TOKEN"))
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as stream:
        event = json.load(stream)
    if args.mode == "branch":
        require(os.environ.get("GITHUB_EVENT_NAME") == "push", "invalid-branch-trigger")
        count = branch_scan(api, event, os.environ["GITHUB_REF"])
        if count is None:
            print("Branch deletion recorded. No commit verdict issued.")
        elif count == 0:
            print("No introduced commits relative to the verified baseline.")
        else:
            print(f"Scanned {count} introduced commit(s)")
    else:
        require(os.environ.get("GITHUB_EVENT_NAME") == "push" and os.environ.get("GITHUB_REF") == "refs/heads/main",
                "invalid-audit-trigger")
        active = live_release(api, operational=False)
        release = active[2]
        epoch = release["epoch"]
        count = audit(api, event, epoch)
        require(live_release(api, operational=False) == active, "release-control-changed-during-audit")
        print(f"Audited {count} first-parent commit(s)")


if __name__ == "__main__":
    try:
        entry()
    except EvidenceError as exc:
        sys.exit(f"Attribution blocked ({exc})")
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        sys.exit("Attribution blocked (incomplete-evidence)")
