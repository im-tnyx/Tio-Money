# Repository governance acceptance and protected merge sequence

Task: TM-GOV-ATTR-20261123-001. [Execution authority and technical PROCEED](https://github.com/im-tnyx/Tio-Money/issues/92#issuecomment-7353051000). Observed 2026-12-02; this is an execution handoff, not merge/settings/deletion authority. Production and app development remain **HOLD**.

## Verified state

| Component | Actual observation |
|---|---|
| Main | `6e4f226117e08a72a2e3049ca622b49c0df6257f` |
| Incumbent | Ruleset 27567187 active; deletion/non-fast-forward protection; PR conversation resolution; zero required ordinary approvals; source-bound Actions `static` and `Governance / Python, links and commit attribution`; empty bypass list |
| Human actor layer | 28374107 active, exact main target; update restriction; administrator role 5 bypass only in `pull_request` mode |
| Attribution layer | 28374258 active, exact main target; squash-only PRs; `Commit attribution guard` bound to App 5032971; strict checks; empty bypass list |
| Merge hold | 28370911 active, exact main target; update restriction, **empty bypass list**. It must remain active |
| Release control | `attribution-release` at `237a4d6cbada25b8ec6b598f45a9fe0bc5958157`; enabled, not frozen; enforced publisher v2 |
| Locked publisher | `attribution-publisher-v2`, SHA `613f15eedb9a53be55a246a2ce990c4758ea57d6`, epoch `gate6-enforced-v2`; audit anchor is current main; existing installation 163766339 of App 5032971 |
| Journal | Check 141689810660, App 5032971, baseline `6077e0d8d210060c020319066f021aab23eb3ff1`; existing **v1** candidate-list format. Source v2-journal support is not a live migration |

The live configuration is layered correctly on read-back; this does not prove actor-path, deadline, event or source-precedence acceptance. Historical `GET /repos/im-tnyx/Tio-Money/rulesets/rule-suites` returns **403 Resource not accessible by integration**. Do not infer a passed historical rule evaluation from a green check or a successful Git read.

## Source and finding disposition

Existing PR ancestry is #134 → #135 → #138. #127 is already merged. #134 rejects external forks and verifies the actual successful dispatcher job. #135 prepares the exact squash request without merge transport. #138 retains acknowledged tombstones, accepts only unedited new revocations, uses the API-root `/rate_limit` Date evidence and excludes later revocations from historical authorization.

The five #138 source findings have corresponding fixes and regressions at `d2f3131`; this update strengthens the malformed-comment regression through **run_release**, preserving actual revocation processing and red-before-green ordering. Full offline governance suite: **97 passed**. This is implementer verification; independent review is optional and **SKIPPED for this increment**. Earlier review evidence is not represented as approval of a new HEAD.

The original protected-path expiry P1 on #127 remains **OPEN**. Persistent GitHub checks have no configured deadline event or atomic receipt check. Event-driven reconciliation and fresh preflight mitigate this but do not satisfy the stated deadline requirement. Existing constraints prohibit silently introducing a mandatory scheduler, external service, bot merges or a risk waiver. The no-bypass main hold is the current fail-closed protection; do not remove it to obtain a green acceptance result.

Security work stays in existing #140. Root audit was cleared by the execution-mode dependency changes at `a8db062ab2241e9276877daf81b2f460908435fc`. The compatible isolated tar 7.5.24 graph retains High advisories. Tar 8 was rejected because EAS 27.4.1 pipes into `tar.extract({cwd, strip})`, whereas tar 8 returns a Promise and requires explicit input/file. CLI help alone would not detect this. Existing severity thresholds remain enforced. Historical npm signature failure remains unresolved; later signature passes cannot reconstruct its missing response evidence. #141 retains the diagnostic evidence separately.

## Prepared successor, not deployed

The reviewed source can render a candidate `attribution-publisher-v3` manifest with epoch `execution-remediation-v3`, the unchanged installation and cutover anchor, and the exact dispatcher blob from the final source tree. Two local renders are byte-identical; actionlint passes both dispatcher and rendered workflow. No tag, environment, secret placement, release-control write or migration is performed by rendering. Re-render after any source change; retain the exact manifest, source SHA, rendered SHA-256 and test evidence with the authorized release.

## Protected merge and rollout order

These are ordered operations for a future **separately authorized** execution, not permission to perform them. Do not manufacture fixed receipt hashes for future bases: every landed squash changes the next base, test-merge tree, protected delta and authorization message.

1. Finish tar remediation with a compatible upstream/backport or a reviewed adaptation and passing archive/stream/containment tests. Obtain current-HEAD root and isolated signature, Windows, audit and static results without relaxing thresholds. Preserve the original failed signature evidence.
2. Close the protected-path expiry requirement with an enforceable design compatible with owner policy; obtain accessible historical actor Rule Insights/rule-suite evidence. Complete the existing source/SHA precedence, negative CI, human-versus-App, ordinary-App and fork-lane dispositions. Keep the hold throughout investigation; do not infer activation permission from source approval.
3. Prepare exact PR #140 first, then #134, #135 and #138 in ancestry order. After each separately authorized merge, refresh the next existing branch from actual main using a non-force merge, retarget the stacked PR to main where necessary, resolve conflicts, and revalidate the new HEAD. Preserve #132's independent recovery wording rather than overwriting its file. #137 and Dependabot updates are separate changes, not implicit members of this merge batch.
4. For each final candidate, use the actual authorized human administrator's session. Read live base/head/test-merge tree and source-bound checks. Prepare the exact UTF-8 squash title/body file, message digest and protected delta. Obtain the owner-authored, unedited, PR-specific receipt binding repo 1462654174, candidate, actor, epoch, delta, message digest and expiry. This chat is not such a receipt. Then run fresh preflight and the existing `prepare-merge-request` command against that exact message file and receipt. The command itself requires successful preflight; a request payload alone does not authorize or send the merge.
5. Under separately authorized rollout/settings actions, hold main, freeze release control, drain the prior publisher, verify removal of the old online secret, create/review the immutable successor tag and exact-tag environment, and retain old tags/locks. App 5032971 and owner key custody remain. The current draft contains a tested `migrate_journal_v2` helper but no deployed migration job or operator CLI; that operational path remains required before release acceptance. Migrate the **existing** bound v1 journal through a separately authorized reviewed App-owned operation only; do not initialize a replacement journal or replace its ID. Read back tombstones, journal, tag, environment restrictions, source and token scope before resuming publication.
6. Bootstrap source merges and publisher replacement are an interdependent transition: the active v2 cannot inherit source fixes by itself. No bypass or temporary unprotected merge window is acceptable. An owner-authorized controlled transition must specify the exact settings operations, human merges and recovery while maintaining effective enforcement. If that cannot be demonstrated, stop with the hold intact.
7. Only after all required acceptance is recorded and the owner explicitly authorizes the specific main-hold change may that change execute. Re-read all effective rules immediately afterwards. Perform each separately authorized human squash with expected HEAD, reverify landed SHA/tree/message/actor, and require a successful exact-SHA registered main audit before the next merge. Incident handling blocks further merges after a violation. Keep ordinary approvals optional; do not fabricate reviewer approvals or actor evidence.

## Cleanup inventory prepared, nothing deleted

| Retain permanently | Reason |
|---|---|
| 27567187, 28374107, 28374258 | Incumbent security, human actor, attribution layers |
| 28370051, 28370023 | Release-control integrity and owner update authority |
| 28369834, 28372839 and historical immutable tag locks | Preserve v1/v2 publisher evidence and immutability |
| #127 and #92/#139/#71 evidence; release tags/journal/run receipts | Audit history, incident recovery and unresolved security evidence |

After acceptance, evidence archival and **specific owner deletion/settings authority**, candidate disposable branch rules are 28306743/28306744 (actor fixtures), 28298062/28298029 (driver), 28293178/28293147 (tag-probe driver), and 28375147 (source verification). Read each live target before proposing removal; do not delete a rule protecting a retained active or immutable ref. Rule 28370911 is a safety hold, not obsolete fixture clutter.

Candidate fixture PRs are #123/#124/#125/#126/#130/#131/#133, with their corresponding `test/` branches. Their failed and successful evidence must first be retained and linked; some are still required to resolve actor/source acceptance. Diagnostic #141 and #101 may be closed only after preserving their findings and separately resolving the ongoing investigations. #134/#135/#138/#140 become cleanup candidates only after verified terminal disposition. Do not delete #128/#129/#65/#132/#137 as "obsolete" without scope-specific disposition. Archive branch tips, unique commits, PR diffs, review threads, run/job IDs and relevant rule evaluations before any approved deletion; verify the archive and absence of active references.

## Remaining external prerequisites

- Read permission for historical Rule Insights/rule suites, or an authenticated owner export with the exact rule/actor/ref/SHA/request result. A GitHub token must be supplied securely through supported settings if needed, never chat.
- A compatible tar security patch/adaptation. The current registry's latest EAS 28.0.0 still declares tar 7.5.22, so simply upgrading EAS does not establish security acceptance.
- A real resolution of protected-path receipt deadline enforcement within the owner's constraints. No technical choice may silently waive the existing P1.
- Action-specific owner authorization for eventual merges, live release/journal/settings operations and deletions. No such operation has been performed here.
