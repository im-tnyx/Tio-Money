# TM-GOV-ATTR-20261123-001 — Strict commit identity and attribution

| Item | Recorded value |
|---|---|
| RFC and technical authority | Bounded Gate 2B PROCEED after independent architecture review, recorded 29 November 2026 IST. [RFC #92](https://github.com/im-tnyx/Tio-Money/issues/92) · [PROCEED decision](https://github.com/im-tnyx/Tio-Money/issues/92#issuecomment-7259954482) |
| Assignment | Codex, `feat/rfc92-attribution-guard`, verified base `6077e0d8d210060c020319066f021aab23eb3ff1`. |
| Scope | Gate 3 credential-free implementation in the approved 12 paths. Branch CI, trusted dispatcher and immutable publisher, enforcement proposal and post-merge audit. [Runbook](../../../docs/security/COMMIT-ATTRIBUTION-GUARD.md) |
| Evidence | Existing tag, marker and actor PoC evidence retained. [Publisher fixture](https://github.com/im-tnyx/Tio-Money/actions/runs/46176953911) · [Actor fixture](https://github.com/im-tnyx/Tio-Money/actions/runs/46230911120) |
| Review | Independent architecture review completed by owner confirmation. Gate 4 code review requested changes at `bc59dd125e9df00b6ae2a032dcb3a59b43ce6185`. Focused re-review pending on draft PR #127. |
| Gates | Gate 2A.3 residual verification and Gate 6 activation remain HOLD. Ordinary App and external-fork lanes are BLOCKED — UNTESTED under D4. |

D1-A/B/C govern identity evidence. D2 preserves the existing App and owner custody and recovery. D3 adopts administrator-only squash eligibility, PR-specific owner authority and preflight, a versioned publisher and a release freeze. D4 defers two lanes during implementation and requires separate dispositions before activation.

Credential-free acceptance uses the local governance regressions, workflow lint including the rendered release, and Git history and link checks. The draft PR records the exact review HEAD and CI. Key provisioning, settings, merges and activation have separate authority.

Gate 4 remediation covers the trusted dependency and Python import closure, dispatch after successful main audit, authoritative release admission, first-parent audit continuity, and conflicting raw attribution evidence. The publisher journal tracks removed candidates and uncertain check writes. [Draft PR #127](https://github.com/im-tnyx/Tio-Money/pull/127)
