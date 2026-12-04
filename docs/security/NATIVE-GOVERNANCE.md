# Native governance and fixture 133

Owner approval on 2026-12-04 supersedes the receipt-as-merge-gate proposal.
[Approval and assignment](https://github.com/im-tnyx/Tio-Money/issues/92#issuecomment-7401675156).
Production and app development remain HOLD.

GitHub rulesets enforce required source-bound CI, App 5032971 attribution,
protected refs and the configured PR-only actor route. Human-only acceptance
requires the actor fixture. Ordinary human reviews remain optional. Branch
attribution CI continues on every branch push.

The owner must expressly permit each merge, naming repository, PR, exact head
and conditions. The instruction has a procedural maximum lifetime of 24 hours.
Withdrawal stops the operator. Fresh preflight records base, head, tree, message,
CI and withdrawal evidence. Post-merge verification checks actor, resulting
SHA/tree/message and required audits. A violation triggers incident handling and
blocks subsequent merges. These procedures cannot make a human merge atomic.

`native_attribution.py --pr NUMBER` evaluates linked identities and current
candidate facts without an owner receipt. It never merges. Historical receipts,
tombstones and journals remain in the existing modules for reproduction.
Historical workflow rendering requires the explicit `legacy-render` command.
Do not activate its output as the native publisher. Live v2 remains unchanged.
Automatic expiry, instantaneous withdrawal, atomic authorization and single-use
replay prevention are explicitly outside the new guarantees. Original P1 remains
OPEN pending independent implementation acceptance. A later disposition must be
SUPERSEDED_BY_APPROVED_POLICY, never an expiry-enforcement fix.

## Isolated executable

Render with `python3 scripts/security/render_fixture133.py`. Output is committed
at `artifacts/fixture133-publisher.yml`. Deployment requires the reviewed output
as the single file `.github/workflows/gate-2a3-publisher-poc.yml` on a new immutable
`attribution-fixture-133-v1` tag, reusing registered workflow 433494883.
Preserve all historical tags and fixture evidence.

PR 133 head is 3073465fc1f51ebed397a9b58295ed7bce368265, base is
9462b7528908e0ee97dac2a7bb9f533c67f2b7b9, synthetic merge is
322ffc51a9383122584293d740763fd806c5bfa1 and candidate tree is
87deae1df9a2aa796a66fa36054879bd72c9ca0e.
Dispatch inputs are fixture_pr=133 and source_run_id=46375479400.
Actual source runs 46375479400 and 46375479383 and their jobs are verified.
Read-only live evaluation passed these facts on 2026-12-04 with both linked
identities equal to 271889561.

Admission holds no App key. The publication job uses an isolated exact-tag
environment and revalidates before acquiring the token. The token has repository
checks:write; GitHub cannot scope it to a ref. Reviewed code restricts writes to
this head/check. Checks attach to a SHA, not a PR or ref. The other-PR and main
SHA-alias refusal is a point-in-time check, not atomic isolation. Retain the
production no-bypass HOLD and prohibit fixture SHA reuse throughout acceptance.
No PR code is executed. The check is created as failure, changed
to success after revalidation, read back with App identity, and failed after a
60-second observation. The token is revoked. A green required check can make the
fixture technically mergeable. A human squash requires separate permission.

Runner loss, cancellation or ambiguous network completion can prevent cleanup.
Deployment requires an authorized operator with a prepared way to fail the
identified fixture check through App 5032971. Stop on uncertain writes and retain
the check/run IDs, logs and final readback. No cleanup guarantee is claimed.

## Exact deployment authority

Approve only the reviewed source commit and artifact SHA-256, the single-file
tag, its immutable protection, dedicated exact-tag environment, secure existing
App key placement, one first-attempt dispatch and retirement of its own check.
Existing environment secret inventory returns HTTP 403 to this integration.
Confirm the repository-wide token privilege and temporary green window before
dispatch. Main rules, production activation, live journal migration, fixture
squash and evidence deletion require separate authorization.
