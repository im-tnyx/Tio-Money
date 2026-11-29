# Commit attribution guard

Gate 3 covers credential-free review. Repository settings, secret placement, bootstrap merges and activation each require separate authority. [RFC #92 Gate 2B decision](https://github.com/im-tnyx/Tio-Money/issues/92#issuecomment-7259954482) · [Task record](../../.ai/tasks/governance/attribution-guard-20261123.md)

## Execution boundaries

| Layer | Inputs and outputs |
|---|---|
| Branch attribution CI | Scan all introduced commits on branch pushes using after-tip reachability minus before-tip reachability. A new branch excludes only ancestry of the approved `6077e0d8d210060c020319066f021aab23eb3ff1` baseline. Deleted refs get an explicit notice. Missing history fails closed. Branch ownership and GitHub event-delivery limits make this a detection layer. |
| Dispatcher | A main-target PR event sends an input-free dispatch to the protected-main workflow. This gives GitHub an unambiguous protected-main run identity for verification. Protected-main pushes and recovery dispatches select the pinned release directly. The trusted dispatch job holds Actions write. |
| Publisher | Main contains the inert registration. The locked release contains one workflow. Its validation job has read-only permissions and no environment. Its separate publish job requires a validated digest, repeats live verification and authenticates as App 5032971 only after validation. The publisher targets the verified GitHub test-merge SHA, with a distinct shadow context. |
| Merge and audit | Require current source-bound checks and PR-specific owner authority for one squash through an eligible human administrator. Audit actual landed commits, PRs, actors and owner records. |

Commit eligibility uses linked numeric GitHub identities and the repository's attribution policy. Unknown evidence and bot identities fail closed. GitHub `web-flow` requires platform signature evidence. An unsigned account association cannot authenticate who created the commit.

## Release and credentials

Review an owner-controlled manifest with `tag` (`attribution-publisher-vN`), `epoch`, `dispatcher_blob` (protected workflow blob SHA), `audit_anchor` (reviewed cutover base), numeric `installation_id`, and `mode` (`shadow` or `enforced`).

```bash
python3 -m unittest discover -s tests/governance -v
python3 scripts/security/attribution_publisher.py render --manifest /path/to/reviewed-manifest.json > /path/to/reviewed-publisher.yml
```

Compare two renders byte for byte. Review embedded source against the implementation commit. The release tag tree contains one regular file at `.github/workflows/commit-attribution-publisher.yml`. Before provisioning, verify the lightweight tag, exact create/update/delete restrictions with an empty bypass list, and a versioned environment restricted to that exact tag with administrator deployment bypass disabled and zero required reviewers. Only that publisher step receives `ATTRIBUTION_APP_PEM`. The token is short-lived, Money scoped, with Checks write and Metadata read. GitHub App permission covers multiple check names. Reviewed publisher code fixes the context. The raw key retains authority across the App's installations.

During draft review the dispatcher and main audit are disabled by default. Separately authorized rollout verifies `ATTRIBUTION_DISPATCH_ENABLED`, `ATTRIBUTION_PUBLISHER_TAG`, `ATTRIBUTION_PUBLISHER_SHA`, `ATTRIBUTION_AUDIT_ENABLED` and `ATTRIBUTION_POLICY_EPOCH` against the reviewed release.

## Guard changes and owner authorization

The guarded closure covers workflows, local actions, the policy, publisher and release template. Assess additions, deletions, moves, modes and symlinks. A new runtime dependency requires an update to the protected dependency set and release review. Approve protected changes with a digest of the exact diff. The currently trusted policy still scans all PR commits.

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
python3 scripts/security/attribution_publisher.py preflight \
  --manifest /path/to/reviewed-manifest.json --pr 123 --message /path/to/squash-message.txt
```

Check the actual GitHub merge box. Use the expected head SHA in the normal squash operation. The post-merge audit checks the actual source PR, administrator identity, landed tree, sole parent, metadata and final message. A missing or failed audit stops subsequent authorized merge preflights.

## Proposed production rulesets

Both target exactly `refs/heads/main`. Keep every rule and the empty bypass list of ruleset 27567187. [Incumbent ruleset](https://github.com/im-tnyx/Tio-Money/rules/27567187)

| Proposed ruleset | Rules | Bypass |
|---|---|---|
| `main-actor-protection` | `update` only. | Repository administrator role 5 in `pull_request` mode. |
| `main-attribution-enforcement` | `required_status_checks` for `Commit attribution guard`, integration 5032971, strict freshness true. `pull_request` with `allowed_merge_methods` containing only `squash`, zero ordinary approvals, conversation resolution and extra approval for unattributed changes. | Empty. |

Prove effective layering, squash-only, incumbent checks, and App-source and SHA precedence on approved disposable fixtures. Ordinary App and external-fork remain BLOCKED — UNTESTED pending distinct activation dispositions. Retained Administration-write Apps retain authority to change settings.

## Replay, failure and recovery

Treat dispatch as a wake-up. Resolve live PR membership, current base, head, test-merge parents, policy release and complete evidence. Serialize publications across versions and reconcile by App, context, SHA and digest. A replay of a confirmed current verdict is a no-op. Read back uncertain API writes. Same-SHA conflicts, wrong source, duplicates and incomplete evidence block new success. If state changes during a write, try to invalidate the canonical success and verify red read-back. GitHub publication and merge are separate operations. If an old green remains visible, hold affected merges pending reconciliation.

Use protected recovery dispatch for missed events. During upgrades, freeze merges, review the next exact tag and environment, drain the prior publisher and verify removal of its online secret. Move to the separately authorized successor and resume only after current candidates reconcile. Preserve old tag and run evidence. The owner coordinates key rotation and revokes retired keys. After suspected exposure, revoke first, audit all affected App installations and restore with separately authorized replacement credentials. Production activation requires the live event, source, token scope, check precedence, supersession, layered rules and audit evidence.
