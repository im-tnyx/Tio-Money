# TM-SEC-NPM-ROOTSIG-DIAG-20261202-001 — first-attempt npm signature diagnostic

| Field | Value |
| --- | --- |
| Repository / RFC | `im-tnyx/Tio-Money` / [#139](https://github.com/im-tnyx/Tio-Money/issues/139) |
| Technical decision | [Gate 6C.3B.2C.2 PROCEED](https://github.com/im-tnyx/Tio-Money/issues/139#issuecomment-7349613000), owner instruction transcribed by Codex, 2026-12-02 |
| Agent / model | Codex / GPT-6 |
| Branch / starting HEAD | `security/npm-root-signature-diagnostic-20261202` / `919716045d05d6e386888dbe30ea4ec8bd15cb4a` |
| Stacked base | Draft PR [#140](https://github.com/im-tnyx/Tio-Money/pull/140), unchanged |
| Review | Independent exact-HEAD security review REQUIRED; pending |
| Merge / production | NOT AUTHORIZED / HOLD |

## Scope

An isolated Draft PR compares npm 10.9.2 and 11.19.1 under Node 22.16.0
using the same immutable root package manifest and lock. Each unprivileged
GitHub-hosted job has a fresh HOME, npmrc, npm cache and TUF data directory,
does one clean install and exactly one first signature audit. npm 11 is
obtained from an official tarball whose SHA-512 is pinned. The original
[failed job](https://github.com/im-tnyx/Tio-Money/actions/runs/46905004200/job/143544652899)
remains preserved, and a later green sample does not explain its original
registry responses.

Owned paths: new `.github/workflows/npm-root-signature-diagnostic.yml`,
`scripts/security/npm-root-signature-diagnostic.mjs`,
`tests/security/npm-root-signature-diagnostic.test.mjs`, this task record and
an append-only `.ai/current.md` entry. No dependency or existing workflow
change is authorized. PR #138, Issue #71, App 5032971 and publisher v2 stay
separate; production HOLD remains mandatory.

## Security boundary and evidence limits

The diagnostic preload observes only an exact official-registry endpoint's
already-parsed JSON value returned by npm's original JSON reader. It returns
the identical value and propagates the original reader error. It never
replaces a stream, parser, signing key, TUF root, verification input or exit
result. Observation failures are ignored by the verifier and recorded only as
missing diagnostic evidence. The SHA-256 field is explicitly a **canonical
parsed-JSON digest, not a wire-response digest**; instrumentation can change
timing, so no run here replays the historical HTTP response. Reports contain
only allowlisted key IDs, predicate types, bounded hashes, sizes and
categories. Raw responses, CLI output, signed URLs, credentials, certificate
bodies and TUF contents are neither logged nor uploaded. TUF cache files are
reported as cache observations; trust authentication remains the CLI's
responsibility and cannot be inferred from a cache hash alone.

The workflow is `pull_request` only on its stacked base, with pinned actions,
read-only permissions, exact-head checkout, no persisted credentials, secrets,
OIDC, privileged trigger or production access. Audit failures stay red;
`fail-fast: false` preserves both independent results. Independent review
must inspect the permissions, npm tarball integrity, module hook and redaction
at the exact published HEAD. Any material new scope or unverifiable
noninterference returns to RFC #139 before implementation.

## Acceptance and rollback

- Exact five-path diff and verified `im-tnyx` GitHub-linked author/committer.
- Fixture tests preserve exact parsed-value and error identity and reject raw
  fields; workflow lint, source syntax and repo checks pass.
- Both GitHub-hosted jobs prove Node/npm versions, same manifest/lock digests,
  clean installs, normal TLS/authenticated TUF and a single first audit attempt.
  Record every red or green result, missing observation and evidence limit.
- Independent security reviewer who did not implement the commit records a
  separate exact-HEAD verdict. A passing sample is not historical root-cause
  proof; root P1 and advisory thresholds remain open until their own gates.
- Rollback: leave the Draft PR unmerged or use a normal reviewed revert. No
  force push, merge, trust override, suppression, Stage 2 or publisher change.

**Local checkpoint, 2026-12-02 UTC, before publication:**
`node --test tests/security/npm-root-signature-diagnostic.test.mjs` passed
6/6; `node --check scripts/security/npm-root-signature-diagnostic.mjs`,
`actionlint .github/workflows/npm-root-signature-diagnostic.yml`,
`git diff --check` and `python3 scripts/ai_context.py check-links` passed.
`npm run check` passed typecheck, lint, formatting, app tests and preview
tests (149 preview tests: 145 pass, 4 existing skips). Official
`npm@11.19.1` tarball SHA-512 matched the reviewed value, and its temporary
installed CLI reported 11.19.1. The official package engine range admits
Node 22.16.0; hosted first-attempt execution was pending at this checkpoint.
This local checkpoint is not signature acceptance or a historical root-cause
finding.

**First hosted checkpoint, HEAD `e010bf6dfc0980d944c8fd4ab15eed4b889c8f25`:**
[run 46911325271](https://github.com/im-tnyx/Tio-Money/actions/runs/46911325271)
is preserved. Both Node 22.16.0 jobs completed clean installs and their one
first audit each exited 0 under npm 10.9.2 and 11.19.1. Their parsed package
metadata and attestation hashes matched, and both observed the same keyed
attestation ID. Diagnostic jobs nevertheless failed closed with
`FIRST_ATTEMPT_PASS_EVIDENCE_INCOMPLETE`: the TUF cache scanner missed the
exact URL-encoded target basename `registry.npmjs.org%2Fkeys.json`. This is
a capture defect, not a verifier failure. [RFC evidence](https://github.com/im-tnyx/Tio-Money/issues/139#issuecomment-7349922495).
The bounded follow-up recognizes only that official target and adds a fixture
and strict sanitizer assertions. The first red run remains visible. Existing
static CI still fails on the separate 4-High EAS threshold. Independent
exact-HEAD re-review is required after the follow-up commit.

[Task protocol](../README.md) · [Agent contract](../../../AGENTS.md)
