# TM-SEC-NPM-CROSSSPAWN-20261202-001 — Stage 1 Critical advisory

| Field | Verified value |
| --- | --- |
| Repository | `im-tnyx/Tio-Money` |
| Lifecycle | IN_REVIEW; Draft PR #140, Gate 6C.3B.2C verification implementation underway |
| RFC / decision | [Issue #139](https://github.com/im-tnyx/Tio-Money/issues/139) · [Stage 1 PROCEED](https://github.com/im-tnyx/Tio-Money/issues/139#issuecomment-7334956462) · [Gate 6C.3B.2C PROCEED](https://github.com/im-tnyx/Tio-Money/issues/139#issuecomment-7348673940) |
| Decision source | Owner instruction in project chat, 2026-12-02; transcribed by Codex |
| Agent / model | Codex / GPT-6 |
| Branch / base | `security/npm-crossspawn-eas-20261202` / `6e4f226117e08a72a2e3049ca622b49c0df6257f` |
| Commit author / committer | Local Git configuration matches an email verified on authenticated `im-tnyx`; identity recheck required before commit |
| Reviewer | DEFERRED: partial independent inventory finding, no exact-HEAD verdict |
| Merge authorization | NOT_GRANTED; production HOLD |

## Scope and decision

Official npm resolution of `cross-spawn` in the root and isolated EAS CLI
lockfiles to compatible patched 7.x (minimum 7.1.0). Preserve EAS CLI 27.4.1,
Expo SDK and existing security thresholds. This Stage 1 decision does not
authorize tar, diff or root minimatch major upgrades, other advisory
remediation, workflow changes, publisher changes or attribution work.

Owned paths: `package-lock.json`,
`.github/preview-eas-cli/package-lock.json`,
`tests/preview/cross-spawn-stage1.test.mjs`, this task record,
`docs/security/SECURITY-BASELINE-SETUP.md` and `.ai/current.md`.
Open Dependabot PRs #128 and #129 also touch the root lock and manifest;
reconcile current main and ownership before any later shared-file write.

## Acceptance and open gates

- Clean `npm ci --ignore-scripts` for both graphs; verify installed copies,
  registry SHA-512 integrity, npm signatures and fresh advisory inventory.
- Benign Windows `.cmd` forwarding regression, root check suite, isolated
  EAS version/help and functional checks.
- Separate Draft PR and independent security review of exact HEAD.
- Record remaining advisories without claiming the isolated zero
  High/Moderate CI threshold passes.

**2026-12-02 04:31 UTC checkpoint:** npm selected `cross-spawn@7.1.2`
for both lockfiles with only its version, resolved tarball and integrity
fields changed. Clean installs passed on Linux; root and isolated fresh
audits each report zero Critical. Isolated remains 4 High, 1 Moderate,
2 Low; root remains 4 Moderate, 1 Low. Local npm 11.19.1 signature
verification failed while fetching Sigstore TUF metadata (HTTP 403);
this is an unverified gate, not a pass. Windows execution and independent
review are pending. No merge or production change is authorized.

**2026-12-02 04:39 UTC review checkpoint:** Draft PR
[#140](https://github.com/im-tnyx/Tio-Money/pull/140) published at
`41158ebdf4699fa8f5ec89c2753b05adb95af515`, whose tree exactly
matched the locally checked tree. Authenticated GitHub-linked author
and committer are both `im-tnyx`. CI isolated signature verification
passed, then static failed on the existing High threshold (4 versus
0). A later local official-registry audit of the same isolated clean
install returned 0 Critical, 6 High, 5 Moderate and 5 Low, including
additional inherited package records. Root remains 0 Critical,
4 Moderate and 1 Low in its 04:30 UTC snapshot. These changing
counts require timestamped refresh, not security acceptance. Local
signature verification remained blocked by Sigstore TUF HTTP 403;
Windows and independent review are still pending.

Rollback: keep the Draft PR unmerged, then use a normal reviewed
revert commit on the branch if this candidate fails. Main's prior
lockfiles remain intact. App 5032971, publisher v2 and production HOLD
remain in force.

## Gate 6C.3B.2C — bounded security verification

Owner instruction in project chat on 2026-12-02, transcribed in RFC #139 by
Codex before editing. Codex owns the existing PR #140 branch at starting HEAD
`9a7d0f0ea18edaadfcaf49b0576b5b46e6f42e48`. This gate owns only
`tests/preview/cross-spawn-stage1.test.mjs`,
`.github/workflows/cross-spawn-stage1-security.yml`, this task record and
`.ai/current.md`. This later PROCEED supersedes the earlier exclusion of new
workflows for these exact four paths. Existing workflows and dependencies stay
outside scope.

The new workflow uses `pull_request` only, with pinned actions, read-only
contents permission, exact-HEAD checkout and no persisted credentials. Root
and isolated EAS `npm ci --ignore-scripts` use separate fresh caches. Real
Windows executes all six cases against each graph's own installed package,
checks resolved paths and versions, and rejects any skip. Independent Linux
jobs verify npm registry signatures for each graph with normal TLS/TUF trust.
The audit job reports all findings separately while retaining existing
thresholds. No secrets, OIDC, production access or dependency changes are
authorized.

The threat boundary is untrusted PR code running on unprivileged ephemeral
runners. A compromised package or changed PR code could affect that runner;
read-only token permissions, no stored checkout credential, ignored lifecycle
scripts and no secret/production exposure limit the consequence. Signature
verification still depends on registry and Sigstore availability; failure
must stay visible. Existing advisory failure must not be mistaken for a
Windows or signature failure.

Acceptance requires actual Windows execution with six passes and zero skips,
successful independent root and isolated npm signatures, exact-HEAD path and
version assertions, a complete timestamped advisory inventory and independent
security review of the published exact HEAD. P1 remains open if any required
execution is skipped, unavailable or failed. Rollback is a normal reviewed
revert commit to this branch; PR #140 remains Draft and unmerged. Stage 2,
static CI threshold changes, publisher activation and production access stay
out of scope. Production HOLD continues.

**2026-12-02 Gate 6C.3B.2C local checkpoint (starting HEAD
`9a7d0f0ea18edaadfcaf49b0576b5b46e6f42e48`):** `npm run check`
passed (typecheck, lint, formatting, 149 preview tests: 145 pass, 4 existing
skips); the standalone cross-spawn TAP run recorded 6 tests, 3 pass, 3 skips
on Linux, so Windows acceptance remains pending. `actionlint` v1.7.11,
`node --check`, `git diff --check`, `scripts/ai_context.py check-links` and
`check-commits --base 6e4f226117e08a72a2e3049ca622b49c0df6257f --head HEAD`
passed (three existing PR commits, no forbidden trailers). Local isolated
`npm ci` was interrupted after registry tarball corruption retries and a
restricted default npm cache error; CI must supply the clean-install evidence.
Authenticated account `im-tnyx` (ID 271889561) owns the verified configured
Git email and a verified GitHub noreply address. Actual Windows and both
signature jobs, fresh audit inventory and independent exact-HEAD review are
pending. This is not P1 closure.

[Task protocol](../README.md) · [Agent contract](../../../AGENTS.md)

## Execution-mode remediation — 2026-12-02

[Technical PROCEED](https://github.com/im-tnyx/Tio-Money/issues/139#issuecomment-7353050093), transcribed from the owner's current execution-mode instruction. Existing #140 branch reused; no new RFC or branch. Codex implemented ordinary compatibility decisions; independent review SKIPPED (optional), not represented as a security acceptance.

Updated root fingerprint's scoped minimatch override to 11.0.10, terser to 5.51.4 and node-forge to 1.4.4. Isolated EAS remains 27.4.1 with glob 14.0.7, its scoped minimatch 11.0.10, ws 8.23.1, diff 8.0.3, forge 1.4.4 and tar 7.5.24. Exact signed Babel pins and all existing audit thresholds remain. Updated candidate preparation and curated floors together; these floors are not a complete security verdict. Tooling runtime now explicitly matches the root Node range; no Node 20 promise. Official npm resolution and SHA-512 clean installs were used.

Rejected tar 8.0.5 after a real compatibility failure: `tar.extract({cwd})` returns a Promise instead of a writable stream (`extract needs input or file`). EAS 27.4.1 `build/commandUtils/new/commands.js` pipes the downloaded template into that API. No broken tar-8 override is committed. Tar 7.5.24 fixes the additional nonfinite-PAX issue but retains other High advisories. A fresh final audit reports root **0 advisories**, isolated **2 High package records** (tar and inherited eas-cli), no other severity. This is not security acceptance or a waiver; required hosted static CI must remain red until tar is safely remediated.

Local validation on Node 24.22.3/npm 11.19.1: both clean installs PASS; `npm run check` PASS (174 app tests, preview 151 pass / 3 skipped); 7 targeted archive/matcher/glob/WebSocket/diff tests PASS with no skips; isolated CLI version/build-help/update-help PASS; `EXPO_OFFLINE=1 EXPO_NO_TELEMETRY=1 npx expo install --check` reports compatible bundled SDK data, with its offline reliability warning; `CI=1 EXPO_OFFLINE=1 EXPO_NO_TELEMETRY=1 npx expo export --platform all --output-dir dist/security-remediation --max-workers 2` PASS for Android and iOS. Local governance suite and Markdown links PASS. Windows and hosted signature validation require current-HEAD CI; earlier #140 results are not recycled as current evidence. No physical-device QA or privileged EAS action performed.

Historical root signature cause remains unresolved due to unavailable original response evidence. No external contact, signature/TLS bypass, suppression, risk acceptance, publisher change, merge, settings change, deletion or HOLD release. App development remains HOLD.

Current-branch security CI now also triggers on security/** pushes, with exact github.sha checkout/assertion when PR context is absent. This read-only path has no secrets, deployment or elevated permissions. It makes Windows, signature and audit checks run on the candidate even when PR event delivery is absent; original failing runs remain retained.

Exact-HEAD security push run 46933218304 exposed npm 10.9.2 EAS clean-install failure and a root signature failure; both original red results are retained. Local npm 10.9.2 reproduced EUSAGE: ts-node's diff@4.0.4 was absent from the npm-11-generated lock. Regenerating with CI's npm 10 added only that in-range, advisory-unaffected nested record; frozen installs under both npm 10 and 11 then passed. Signature capture now emits only a sanitized error code annotation and preserves the underlying npm exit. Signature/TUF policy is unchanged. No current signature success is inferred from earlier jobs. The nested diff 4 line lies outside GHSA-73rr-hh4g-fpgx's >=6.0.0 range. Hosted log download is currently blocked by the environment's outbound policy; job steps/annotations remain readable.

Run 46933397632 verified root and isolated npm signatures and root advisory inventory at e93f46a. Both Windows clean installs and all six cross-spawn batch tests passed. The new glob compatibility test failed on Windows: glob returns native path separators while the fixture expected POSIX strings. The test now normalizes separators before comparing the same exact selected paths; ignore/dotfile/brace assertions remain. Prior failure is retained (also reproduced with annotations in run 46933492122). No runtime matching behavior or security assertion is disabled. Current signature successes do not explain historical failed registry responses.

## Owner-approved tar 8 compatibility adaptation — 2026-12-03

[Scoped owner approval and technical assignment](https://github.com/im-tnyx/Tio-Money/issues/139#issuecomment-7370673987) extends the existing #140 branch from exact HEAD
`78e8f84efce741fc85397b8aa872d672073738d8`. Codex owns this bounded
implementation. The earlier tar 7.5.24 checkpoint and failed High CI remain
historical evidence. No new branch, RFC, App, credential, threshold or
publisher activation is authorized.

Official npm resolution locks `tar@8.1.0` for the exact EAS 27.4.1 parent.
The reviewed tarball SHA-512 is
`sha512-0QsCa04wk0hddEWM4hSNMtgewhgvFTW+KzMKJzsSIGO2/snEWyaD9s72p9Is8SXHvbd6sxjInzzT39/yxOWTTw==`.
`verified-eas.cjs` runs only from the isolated locked CLI root, verifies
both installed versions and that EAS resolves that same tar package, and
adapts only EAS new's old `tar.extract({cwd,strip:1})` writable-stream call
to tar 8's input/promise API. File-based tar APIs remain native. Strict
extraction rejects malformed, traversal and escaping symlink templates;
EAS removes the partial output. The launcher changes no installed npm
package bytes or lifecycle scripts.

The manual owner-gated EAS preview workflow obtains the launcher from the
trusted `GITHUB_SHA` dispatch revision, not the PR checkout, checks its
regular-file mode, and copies it to the isolated CLI root before npm
signature verification and any `EXPO_TOKEN` step. Its `eas` invocation now
uses that reviewed executable. Existing PR source-only scope excludes
`.github/preview-eas-cli`, so an untrusted PR cannot supply a replacement
launcher. The unprivileged security workflow runs real Windows and Linux
acceptance tests after separate clean graph installs, with seven tar/glob/
WebSocket/diff and launcher tests and zero skips required on Windows. All
existing permissions, credentials, pins, TLS/TUF and audit thresholds remain.

Local pre-publication evidence: copied official tar 8.1.0 package/lock
integrity matched npm registry metadata; clean `npm ci --ignore-scripts`
passed in the isolated graph on Node 24.22.3/npm 11.19.1; fresh isolated
`npm audit --json` returned zero findings; targeted 28/28 tests and workflow
lint passed. A first local temporary package-only `npm audit signatures`
failed `Failed to download` and was not retried for a green result. Exact-
HEAD hosted signatures, real Windows and the full required static gate are
pending until publication; no security acceptance is claimed. A new
independent reviewer must assess the final HEAD, particularly the trusted
workflow copy and adapter's stream errors, containment and CLI scope.

Rollback before merge: keep this Draft PR unmerged and revert the bounded
adapter/lock/workflow source through a normal reviewed commit if acceptance
fails. After any later authorized merge, a normal reviewed revert is needed;
never delete or rewrite historical failed CI evidence. Production and app
development HOLD remain.

## 2026-12-03 — Expo SDK 58 alignment and Windows archive verification

Codex continued [RFC #139](https://github.com/im-tnyx/Tio-Money/issues/139#issuecomment-7372407454) on existing PR #140 from `1f022450c913815629f4941e51055a4132212b8a`. Independent inspection verified both official tarball digests, registry signatures and keyed publish attestations for expo 58.1.1 and expo-router 58.0.34. npm 10.9.2 resolved the root lock including the required Expo CLI, Metro and build-tool updates. Local clean install, zero root audit findings and npm run check passed (174 app passes, 154 preview passes and three platform skips). Windows EAS now requires Node 22.23.5 for consistent path and open-handle identity. The Windows gate checks distinct-file and same-file identities before exercising strict archive operations. Linux uses the prior verifier toolchain. A failure-only step reads bounded public signer IDs and hashes from that attempt's cache. Exact-HEAD hosted results and review are recorded in RFC #139. Production HOLD.

## Root verifier correction — 2026-12-03

PR #140 uses pinned npm 11.19.1 for root signature verification under the [RFC #139 decision](https://github.com/im-tnyx/Tio-Money/issues/139#issuecomment-7380886842). The official verifier validates signatures and attestations. A report check requires signed SLSA subjects for the three named packages. Exact-HEAD results and review belong in the RFC. Production HOLD continues.
