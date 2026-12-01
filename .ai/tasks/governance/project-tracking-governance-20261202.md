# TM-GOV-PROJECT-20261202-001 — mandatory Project tracking governance

## Task identity and decisions

| Required field | Verified value |
|---|---|
| Repository / Task ID | `im-tnyx/Tio-Money` / `TM-GOV-PROJECT-20261202-001` |
| Lifecycle state | `IN_REVIEW` (draft PR; CI and owner merge permission pending) |
| RFC and technical decision | [Issue #136](https://github.com/im-tnyx/Tio-Money/issues/136) · [PROCEED](https://github.com/im-tnyx/Tio-Money/issues/136#issuecomment-7322290988) |
| Decision evidence | Working agent documented technical PROCEED on 2026-12-02 IST after owner-requested chat implementation; agent-transcribed, not independently owner-authored merge permission |
| Current agent / model | ChatGPT using GitHub connector and authorized Project UI / `UNKNOWN_NOT_VERIFIED` |
| Previous verified agent | `UNKNOWN_NOT_VERIFIED` (new task) |
| Git commit / PR author | GitHub reports authenticated account im-tnyx (Santosh Jangid); working agent remains separate. Initial commit signature not verified; no signing-control bypass. |
| Review disposition | DEFERRED; no independent review performed; draft PR review pending |
| Merge authorization | `NOT_GRANTED`; no merge executor authorized |
| Working branch | `docs/project-tracking-governance-20261202` |
| Base / inspected implementation HEAD | `6e4f226117e08a72a2e3049ca622b49c0df6257f` / `900ae1090f3a3ba73b8533155be29b5dfd58b519` (before checkpoint commit; live PR HEAD must be reverified) |
| Started | 2026-12-01T19:09:16Z (RFC creation); checkpoint 2026-12-01T19:13:42.334Z |
| PR | [Draft #137](https://github.com/im-tnyx/Tio-Money/pull/137); OPEN, unmerged; exact current HEAD/checks in live GitHub |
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

### 2026-12-01T19:16:09.432Z — Published implementation and draft review handoff

- **Lifecycle:** IN_REVIEW (draft candidate, not ready-to-merge). [PR #137](https://github.com/im-tnyx/Tio-Money/pull/137) open/unmerged/draft, checked implementation HEAD `900ae1090f3a3ba73b8533155be29b5dfd58b519`, base `6e4f226117e08a72a2e3049ca622b49c0df6257f`; GitHub compare one ahead, zero behind, nine scoped Markdown paths, 176 additions, zero deletions. GitHub reports mergeable=true, mergeable_state=blocked at inspection; not clearance for merge.
- **Exact changed paths:** AGENTS.md, .ai/core/workflow-rules.md, .ai/tasks/README.md, .ai/tasks/TEMPLATE.md, .github/POST-MERGE-SYNC.md, .github/PROJECTS.md, .ai/current.md, .ai/agents/registry.md and this task. All original lines retained in implementation commit. No app/CI/security-setting workflow changes.
- **Validation:** pre-publish Python tests 29/29, syntax PASS and scoped path-link PASS as recorded above; actual GitHub compare and commit message inspected (zero forbidden co-author trailers in implementation commit; exact base/head range); no full local Git or independent review. Existing [governance run](https://github.com/im-tnyx/Tio-Money/actions/runs/46724205029), [Phase 0](https://github.com/im-tnyx/Tio-Money/actions/runs/46724204898), [trusted dispatcher](https://github.com/im-tnyx/Tio-Money/actions/runs/46724204355) were in progress; CodeQL queued/running. Initial branch attribution and push signal reported success; these observations are only for implementation HEAD and do not certify this checkpoint's future HEAD. Re-fetch live checks on final PR HEAD. No app/device tests claimed.
- **Review disposition:** DEFERRED; no independent review performed; draft PR and self scope inspection only, outstanding CI/required review. No owner merge authorization (NOT_GRANTED); current signature verification false for first commit, must assess applicable requirements. No issue close or merge. No additional attribution/publisher authorization; #92 HOLD unchanged.
- **Shared ownership:** #134, #101 and #65 HEADs reverified unchanged; #101/#65 based on older base, reported dirty; #134 touches current index. Isolated branch additive updates preserve their changes; future integration must revalidate and coordinate.
- **Project sync:** previous verified In Progress; expected Review with PR/evidence. `PROJECT_SYNC_PENDING` until updated/read back after checkpoint commit. Current item 325149849; link in task identity. Retry owner: current working agent, use permitted Project UI; record actual final HEAD/readback in [RFC #136](https://github.com/im-tnyx/Tio-Money/issues/136) as durable handoff, not a third commit solely chasing changing SHA. No assumption of actual native PR linkage; reference PR in evidence/body without closing keyword.
- **Next safe action:** re-fetch exact draft PR HEAD, check actual CI/review status, verify Project item readback; keep draft/Review, no merge pending separate owner instruction and preflight. Advanced automation still DEFERRED.

- **Documentation consistency re-check (2026-12-01T19:17:15.178Z):** GitHub published all nine candidate files exactly as prepared at checkpoint commit `2cb7886b385286212d0ad655cacfdade562fde44`. Clarified that CHANGES_REQUESTED returns to discussion (cannot bypass entry gates) and Done needs applicable acceptance/required checks rather than every unrelated optional CI run. These are wording corrections within the original RFC scope. No change to existing lifecycle or authorization. Final current HEAD and Project readback recorded in RFC #136.
