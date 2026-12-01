# TM-GOV-PROJECT-20261202-001 — mandatory Project tracking governance

## Task identity and decisions

| Required field | Verified value |
|---|---|
| Repository / Task ID | `im-tnyx/Tio-Money` / `TM-GOV-PROJECT-20261202-001` |
| Lifecycle state | `IN_PROGRESS` (pre-commit snapshot; live PR and checks must be verified) |
| RFC and technical decision | [Issue #136](https://github.com/im-tnyx/Tio-Money/issues/136) · [PROCEED](https://github.com/im-tnyx/Tio-Money/issues/136#issuecomment-7322290988) |
| Decision evidence | Working agent documented technical PROCEED on 2026-12-02 IST after owner-requested chat implementation; agent-transcribed, not independently owner-authored merge permission |
| Current agent / model | ChatGPT using GitHub connector and authorized Project UI / `UNKNOWN_NOT_VERIFIED` |
| Previous verified agent | `UNKNOWN_NOT_VERIFIED` (new task) |
| Git commit / PR author | Separate from working agent; verify GitHub actual metadata after publishing |
| Review disposition | DEFERRED; no independent review performed; draft PR review pending |
| Merge authorization | `NOT_GRANTED`; no merge executor authorized |
| Working branch | `docs/project-tracking-governance-20261202` |
| Base / inspected HEAD | `6e4f226117e08a72a2e3049ca622b49c0df6257f` (verified newly created branch and main before implementation) |
| Started | 2026-12-01T19:09:16Z (RFC creation); checkpoint 2026-12-01T19:13:42.334Z |
| PR | Not opened at this pre-commit checkpoint; see live RFC and append follow-up |
| Project / item | [Project #4](https://github.com/users/im-tnyx/projects/4) · [Issue #136 item 325149849](https://github.com/users/im-tnyx/projects/4/views/2?filterQuery=Mandatory+GitHub+Project+tracking&pane=issue&itemId=325149849&issue=im-tnyx%7CTio-Money%7C136) |
| Next agent | Unassigned |

## Discussion, scope and acceptance

[Root contract](../../../AGENTS.md) · [Task guide](../README.md) · [RFC](https://github.com/im-tnyx/Tio-Money/issues/136) · [Project configuration](../../../.github/PROJECTS.md). The board is planning projection; evidence, RFC, security gates and owner permission remain authoritative. Use existing built-ins + manual/agent verified synchronization; alternative credential-bearing Actions deferred. No application/financial data/schema changes, credentials, security settings, attribution control, issue closure, merge or deployment. RFC #92 HOLD remains intact. Failure handling and rollback are documented in RFC; ordinary scoped revert PR if necessary.

Allowed paths: AGENTS.md, .ai/core/workflow-rules.md, .ai/tasks/README.md, .ai/tasks/TEMPLATE.md, .github/POST-MERGE-SYNC.md, .github/PROJECTS.md, this task file, .ai/current.md, .ai/agents/registry.md. PR #134 edits shared current index; #101/#65 carry older overlapping governance diffs. All isolated additions preserve base text and do not touch parallel branches. Reconcile conflicts and reverify actual refs before any future merge, never overwrite another agent's history.

Acceptance before review: exact scoped diff, consistent actual field names and conditional task mapping, documented read-only exception and sync failure, no automatic Done/closure, intact RFC/owner/security gates, link and commit audit, actual CI/check disposition. No local checkout claimed; existing governance workflow to be observed at the published PR HEAD.

## Immutable session checkpoints

### 2026-12-01T19:13:42.334Z — ChatGPT / UNKNOWN_NOT_VERIFIED

- **Prior verified agent:** UNKNOWN_NOT_VERIFIED.
- **Discussion / proceed:** [RFC #136](https://github.com/im-tnyx/Tio-Money/issues/136) · [bounded technical PROCEED](https://github.com/im-tnyx/Tio-Money/issues/136#issuecomment-7322290988); owner directed new branch in chat, no separate merge approval.
- **Base / inspected HEAD:** `6e4f226117e08a72a2e3049ca622b49c0df6257f`; branch `docs/project-tracking-governance-20261202` created, verified at base. No PR yet.
- **Project sync:** SYNCED at this transition. Auto-add created one issue item 325149849 and initial Backlog; verified Project UI reflects Status In Progress, Priority P2 (agent planning classification, owner may adjust), Stage Governance, Gate PROCEED, Decision Approved (technical only), Work Type Documentation, Module Governance & Identity, Evidence task ID/decision/base and unchanged #92 HOLD. Effort, iteration and milestone not assigned. No separate PR item. Project item URL above. UTC checkpoint 2026-12-01T19:13:42.334Z; later transitions must reverify and append.
- **Attempted/limitations:** GitHub connector has no Project write operation; authorized UI fallback worked. No full local Git checkout; do not claim a clean local worktree or full-checkout test coverage.
- **Exact changed files:** scoped paths listed above; docs only. Before handoff verify published SHA, actual diff and commit messages, run proportionate checks; log observed output separately in RFC and next checkpoint.
- **Validation (pre-publish):** Python 3.12.16, isolated sparse validation snapshot of exact base helper/tests, candidate docs and verified base tree path inventory (other files represented only by path placeholders, not a full checkout). `python3 -m py_compile scripts/ai_context.py tests/governance/test_ai_context.py` PASS; `python3 -m unittest discover -s tests/governance -p test_ai_context.py -v` 29/29 PASS; `python3 scripts/ai_context.py check-links` PASS for candidate/changed docs against the path inventory. New heading anchors reviewed. Full repository link/CI, actual published commit range and app/device checks not run here; no app changes. Verify exact published SHA/diff and remote checks separately.
- **Review:** DEFERRED; draft PR to be opened, no fabricated independent review or passing CI.
- **Owner merge authorization:** NOT_GRANTED.
- **Next safe action:** Validate and publish scoped branch commit; open draft PR, link actual evidence, reconcile board to Review only after applicable entry evidence. Hold merge pending separate owner permission and actual preflight.
