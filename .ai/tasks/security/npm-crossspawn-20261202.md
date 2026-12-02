# TM-SEC-NPM-CROSSSPAWN-20261202-001 — Stage 1 Critical advisory

| Field | Verified value |
| --- | --- |
| Repository | `im-tnyx/Tio-Money` |
| Lifecycle | IN_REVIEW; Draft PR #140, independent review DEFERRED |
| RFC / decision | [Issue #139](https://github.com/im-tnyx/Tio-Money/issues/139) · [Stage 1 PROCEED](https://github.com/im-tnyx/Tio-Money/issues/139#issuecomment-7334956462) |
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

[Task protocol](../README.md) · [Agent contract](../../../AGENTS.md)
