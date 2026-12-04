# Commit attribution guard

## Gate 6C.2 source draft: revocation and recovery (production HOLD)

An owner revokes one exact receipt with a PR issue comment whose entire body is
`<!-- rfc92-revoke-authority:v1\n{"repo":1462654174,"pr":NUMBER,"receipt_id":ID,"receipt_sha256":"SHA256","epoch":"EPOCH"}\n-->`.
The digest is SHA-256 over the UTF-8 body returned by GitHub for that receipt comment.
The owner must post a new, unedited comment; editing an older comment into a
revocation is not accepted and cannot backdate revocation. The genuine owner account,
receipt ID, digest, PR, and epoch must agree. Confirmation
requires an App-owned revocation check on the fixed baseline SHA and a version-2 journal
reference. Posting the comment alone is not confirmation. Once acknowledged, its
tombstone remains authoritative after comment edit or deletion. A comment deleted
before observation has no provable tombstone; retain the main HOLD until acknowledgment.

Version-2 journal migration is explicit recovery code, never normal dispatch. It
retains the release-bound check ID, candidate inventory, and acknowledged revocation
IDs. Missing, replaced, truncated, wrong-App, or contradictory evidence blocks new
success. Do not migrate the live journal under this source-only gate. Migration,
successor locked release, and hold release require separate review and authorization.

Receipt validity uses a fresh GitHub HTTPS Date response with a conservative two-second
upper bound. An eligible invocation reconciles expired or revoked candidates to failure
before writing new success. The owner comment event only wakes the protected-main
dispatcher; its body is not executed or accepted as authority. A lost event, API outage,
missing key, or unconfirmed red write can leave an old GitHub green visible. Stop merges
and handle it as an incident. Event reconciliation and fresh CLI preflight do not close
the original protected-path receipt-expiry P1 or make publication and merge atomic.
The actor-path diagnosis remains a separate unresolved investigation.

Gate 3 covers credential-free review. Repository settings, secret placement, bootstrap merges and activation each require separate authority. [RFC #92 Gate 2B decision](https://github.com/im-tnyx/Tio-Money/issues/92#issuecomment-7259954482) · [Task record](../../.ai/tasks/governance/attribution-guard-20261123.md)

## Execution boundaries

| Layer | Inputs and outputs |
|---|---|
| Branch attribution CI | Scan all introduced commits on branch pushes using after-tip reachability minus before-tip reachability. A new branch excludes only ancestry of the approved `6077e0d8d210060c020319066f021aab23eb3ff1` baseline. Deleted refs get an explicit notice. Missing history fails closed. Branch ownership and GitHub event-delivery limits make this a detection layer. |
| Dispatcher | Main-target PR events and verified successful main audit completions send an input-free dispatch to the protected-main workflow. The audit event must correspond to the registered push audit and its successful current job for the live main SHA. A main push starts audit first. Protected-main dispatch selects the active release. The trusted dispatch job holds Actions write. |
| Publisher | Main contains the inert registration. The locked release contains one workflow. Its validation job has read-only permissions and no environment. Its separate publish job requires a validated digest, repeats live verification and authenticates as App 5032971 only after validation. The publisher targets the verified GitHub test-merge SHA, with a distinct shadow context. |
| Merge and audit | Require current source-bound checks and PR-specific owner authority for one squash through an eligible human administrator. Audit actual landed commits, PRs, actors and owner records. |

Commit eligibility checks the exact SHA and raw author and committer names and emails across REST and GraphQL, alongside linked numeric accounts, noreply attribution and signature evidence. Conflicting or unresolved claims, known AI identities such as Grok and xAI Grok, and explicit alternate AI credits fail closed. Match tool identities and explicit credit lines as complete labels. A bare human name such as Claude or prose mentioning a tool remains eligible when the other evidence passes. GitHub `web-flow` requires platform signature evidence. Unsigned commits remain eligible with consistent evidence. Association with a GitHub account cannot authenticate who created an unsigned commit or establish authorization to merge it.

## Release and credentials (historical receipt publisher)

This section preserves the historical implementation and immutable publisher
evidence. The approved replacement policy and preparation-only fixture are in
[Native governance](NATIVE-GOVERNANCE.md). Do not deploy this historical render
as the native publisher; live v2 remains unchanged pending separate authority.

Review an owner-controlled manifest with `tag` (`attribution-publisher-vN`), `epoch`, `dispatcher_blob` (protected workflow blob SHA), `audit_anchor` (reviewed cutover base), numeric `installation_id`, and `mode` (`shadow` or `enforced`). Keep the cutover anchor across ordinary upgrades. An unresolved audit gap holds merges.

```bash
python3 -m unittest discover -s tests/governance -v
python3 -I -S scripts/security/attribution_publisher.py legacy-render --manifest /path/to/reviewed-manifest.json > /path/to/reviewed-publisher.yml
```

Compare two renders byte for byte. Review embedded source against the implementation commit. The release tag tree contains one regular file at `.github/workflows/commit-attribution-publisher.yml`. Before provisioning, verify the lightweight tag, exact create/update/delete restrictions with an empty bypass list, and a versioned environment restricted to that exact tag with administrator deployment bypass disabled and zero required reviewers. Only that publisher step receives `ATTRIBUTION_APP_PEM`. The token is short-lived, Money scoped, with Checks write and Metadata read. GitHub App permission covers multiple check names. Reviewed publisher code fixes the context. The raw key retains authority across the App's installations.

During draft review the dispatcher and audit are disabled by default. Separately authorized rollout configures the workflow admission flags `ATTRIBUTION_DISPATCH_ENABLED` and `ATTRIBUTION_AUDIT_ENABLED` and the owner-controlled `refs/heads/attribution-release` ref. The ref starts with a data-only root and retains linear history. It contains exactly one regular `attribution-release.json` blob. Its JSON object has `schema` 1, boolean `enabled` and `frozen`, the exact lightweight `tag_sha`, the reviewed manifest object under `release`, and `journal` authority. Protect this ref with separate update, deletion and non-fast-forward rules and confine update authority to the owner. The dispatcher, validation, publisher and preflight read this authority by GitHub commit. A missing ref, retired manifest, tag mismatch, freeze, or disabled release blocks dispatch, publication and merge preflight. Audit reads the current epoch even during a freeze to detect unexpected main updates. Freeze changes, owner authority, and the effective rules need authenticated read-back before use.

With the separately verified main merge hold in place, first-time journal setup for each mode requires an owner-approved release-control commit with `"journal":{"initialize":true}`. The protected history must contain no earlier journal binding for that mode. This state permits only the empty App-owned journal check and its read-back. It cannot publish a PR verdict or pass merge preflight. Bind the verified check ID using `"journal":{"id":12345}`, substituting the actual ID, before normal reconciliation. Retain that binding for the same mode across upgrades. A missing or replaced established journal holds publication and merge preflight. Recovery requires separate security disposition and reconstruction from verified evidence.

## Guard changes and owner authorization

The guarded closure covers `.github/`, `scripts/security/`, the attribution policy inputs and checkout attributes. Assess additions, deletions, moves, modes and symlinks. Trusted Python runs in isolated mode with site initialization disabled. It compiles only the reviewed source files at fixed paths, excluding checkout import paths, ambient Python configuration, and cached bytecode. The locked tag embeds the two reviewed modules and materializes them in the job's private temporary directory. A new runtime dependency requires an update to the protected closure and release review. Approve protected changes with a digest of the exact diff. The currently trusted policy still scans all PR commits.

For a separately authorized merge, an unedited owner-authored PR comment uses the envelope `<!-- rfc92-merge-authority:v1`, one JSON line, and `-->` on separate lines. The JSON fields are:

| Field | Expected value |
|---|---|
| `repo`, `pr` | Numeric repository ID 1462654174 and exact PR number. |
| `base`, `head`, `tree` | Live protected base, reviewed head and verified test-merge tree. |
| `actor`, `method` | Numeric eligible merge administrator and `squash`. |
| `message_sha256` | SHA-256 of the exact final UTF-8 squash title and body, including intended line breaks. |
| `epoch`, `guard_delta` | Reviewed policy epoch and protected-path delta digest, or JSON `null` for an ordinary change. |
| `expires_at` | UTC timestamp ending in `Z` and within 24 hours of issuance. |

Use only separately authorized sanitized fields in future public receipts. Run preflight with the actual authorized human's session and exact message file.

```bash
python3 -I -S scripts/security/attribution_publisher.py preflight \
  --manifest /path/to/reviewed-manifest.json --pr 123 --message /path/to/squash-message.txt
```

Check the actual GitHub merge box. Use the expected head SHA in the normal squash operation. The post-merge audit checks the actual source PR, administrator identity, landed tree, sole parent, metadata and final message. The enforced publisher and preflight walk every first-parent commit back to the pinned cutover anchor and require a successful registered main-push audit for each exact SHA. The current trusted attempt must have a matching successful job and check. A latest green audit cannot fill a historical gap. Missing or expired proof and a batched update without exact per-commit evidence hold merges pending separate disposition.

## Proposed production rulesets

Both target exactly `refs/heads/main`. Keep every rule and the empty bypass list of ruleset 27567187. [Incumbent ruleset](https://github.com/im-tnyx/Tio-Money/rules/27567187)

| Proposed ruleset | Rules | Bypass |
|---|---|---|
| `main-actor-protection` | `update` only. | Repository administrator role 5 in `pull_request` mode. |
| `main-attribution-enforcement` | `required_status_checks` for `Commit attribution guard`, integration 5032971, strict freshness true. `pull_request` with `allowed_merge_methods` containing only `squash`, zero ordinary approvals, conversation resolution and extra approval for unattributed changes. | Empty. |

Prove effective layering, squash-only, incumbent checks, and App-source and SHA precedence on approved disposable fixtures. Ordinary App and external-fork remain BLOCKED — UNTESTED pending distinct activation dispositions. Retained Administration-write Apps retain authority to change settings.

## Replay, failure and recovery

Treat dispatch as a wake-up. Resolve live PR membership, current base, head, test-merge parents, audit chain and complete evidence. Serialize across versions and bind the check digest to the authoritative release commit and pinned tag SHA. A replay of a confirmed current verdict is a no-op. The App-owned publisher journal at the fixed repository baseline tracks prospective successes before any green write. Its context is distinct from the required guard. For an orphaned SHA already recorded in the journal, reconcile the exact App context with at most one red write in the run. If successful read-back shows no check, that write may create the red record. Prune only after canonical red read-back. A lost response or ambiguous record leaves the SHA tracked and holds new successes. A later verified event or protected recovery dispatch re-resolves the evidence before any new write. Wrong-source and duplicate records fail closed. A state change during a green write attempts compensation only while the release remains active. GitHub publication and merge are separate operations. If an old green remains visible or the journal is unexpectedly missing, hold affected merges pending separate recovery.

Use protected recovery dispatch for missed events. During upgrades, hold main merges separately, freeze the release control, drain the prior publisher and verify removal of its online secret. Review the next exact tag and environment. Resume publication on the separately authorized active successor while the merge hold remains in place. Resume merges after current candidates and the journal reconcile and the merge box reflects current evidence. Preserve old tags and run evidence. The owner coordinates key rotation and revokes retired keys. After suspected exposure, revoke first, audit all affected App installations and restore with separately authorized replacement credentials. Production activation requires the live event, release control, source, token scope, check precedence, supersession, layered rules and audit evidence.
