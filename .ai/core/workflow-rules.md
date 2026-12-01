# 🔄 Discussion-first task, review and agent handoff workflow

**Canonical:** [Root agent contract](../../AGENTS.md) · [RFC guide](../discussions/README.md) · [Task state machine](../tasks/README.md) · [Task template](../tasks/TEMPLATE.md) · [Current multi-task index](../current.md) · [GitHub review and CI](../../.github/README.md).

```mermaid
flowchart LR
  A["Owner requirement"] --> B["Inspect repo and context"]
  B --> C["Technical RFC: architecture, threat, policy, tests"]
  C --> D{"Documented PROCEED decision?"}
  D -->|No| C
  D -->|Yes| E["Finalize task, assignee and branch"]
  E --> F["Implement only bounded scope"]
  F --> G["Validate at SHA; record optional review disposition and blockers"]
  G --> H{"Owner separately approves merge?"}
  H -->|No| G
  H -->|Yes| I["Recheck current SHA, scope, required checks/reviews and blockers"]
  I --> J["Agent may use allowed non-force merge method"]
  J --> K["Verify merged SHA; post-merge sync and handoff"]
```

1. Read `AGENTS.md`, `.ai/current.md`, assigned task and **linked durable RFC/decisions**; inspect live repo/branch/PR and actual source. No blanket task creation or code writes merely because a plan exists.
2. Record product purpose, error paths, module ownership, dependency directions, applicable security/OS policy, alternatives/trade-offs, testable acceptance, rollback and outstanding decisions in GitHub Issue/Discussion/existing PR. Use [discussion template](../discussions/TEMPLATE.md).
3. No `IN_PROGRESS` until the durable RFC contains a documented decision to **PROCEED** with date, source, scope and conditions, and confirmed agent/feature ownership, branch, non-goals and tests. **Owner implementation signoff is optional**, but unresolved material restricted-operation risks block progress. New scope/risk returns to discussion; routine bounded subtasks may continue.
4. Work only on the verified, scoped feature branch after the documented proceed decision. No direct `main` commits, editing concurrent PR branches, unapproved schema/permissions/security changes or force-push. Merge and auto-merge remain forbidden without **separate action-specific owner authorization**.
5. Record exact commands/results, tested SHA, review disposition `PERFORMED / SKIPPED / UNAVAILABLE / DEFERRED` and rationale. **Independent review is optional by default**, strongly recommended for ledger, migration, security/privacy, authentication and sensitive platform work. If performed, record reviewer, type/verdict and reviewed SHA. Never fabricate passing review; preserve known blocking findings and comply with actual GitHub-required reviewers/checks. Material changes invalidate stale review/authorization.
6. Require **distinct express owner merge authorization naming repository, specific PR, permission to merge and conditions**. An agent may perform a **non-force merge only after** authenticating the instruction, re-fetching base `main` and HEAD, confirming configured checks/protections and no unresolved blocking findings, and verifying authorized scope is unchanged. Renew permission for material changes or unclear conditions; **separate explicit permission** to enable auto-merge. After confirmed GitHub merge/merge SHA, use the [post-merge procedure](../../.github/POST-MERGE-SYNC.md), then update provenance/index and archive only after verified terminal status.
7. Before PR/merge review, inspect the actual commit message range and **reject every `Co-authored-by:` trailer** (Claude, Codex, Cursor, ChatGPT or any contributor). Use `python3 scripts/ai_context.py check-commits --base <base> --head <head>` in a real local Git checkout. Never spoof commit author; agent/model attribution belongs **only** in task provenance. A [read-only governance workflow](../../.github/workflows/ai-governance-checks.yml) **was merged in PR #2** and runs on pull requests to `main`, but it is **not** a tamper-proof required branch-protection check or proof of merge authorization; actual ruleset configuration requires separate verified access.
8. Append handoff checkpoints; current/previous verified working agents, Git commit author, PR author, reviewer and owner remain distinct. Do not overwrite old records or infer model from commit metadata.

## GitHub Project synchronization

Use [Project #4](https://github.com/users/im-tnyx/projects/4) and [the Project field and automation contract](../../.github/PROJECTS.md). The board projects verified task lifecycle; it does not authorize task execution or merge. The [task mapping](../tasks/README.md#github-project-status-mapping) is authoritative for translating states.

1. Verify the repository, selected task/RFC, unique existing Project item anchored to its issue, current fields and live evidence. For explicit read-only tasks, inspect only; do not create or mutate items, issues or checkpoints outside that scope. For managed implementation, link the existing canonical issue or use the authorized RFC issue. If automatic inclusion has not occurred, recheck before an authorized item add; do not create a duplicate issue or a parallel PR card.
2. At the verified lifecycle transition, record the task decision and evidence first (or in an authorized durable RFC/PR record before the checkpoint commit), then reconcile only the applicable Project fields. Verify current item and branch/PR SHA immediately before mutation. Preserve existing Priority, Stage, iteration/milestone, manual decisions and unrelated fields unless the scoped plan requires an authorized change. Use existing field names and options, not invented values. Changes to Gate/Decision represent the exact scoped technical decision, never owner merge approval.
3. Use stable task ID, issue/PR URLs, exact inspected SHA, actual test/check links, UTC checkpoint and relevant blocker references as Evidence; native Issue/PR links remain native. Do not duplicate or misrepresent PR linkage, and never infer PASS from PROCEED, a green unrelated check or a status label. Record actual blocker and recovery criteria in the checkpoint/RFC; board Evidence may link it without exposing sensitive information.
4. For concurrency and repeat operations, read current fields, compare expected old value and intended state against current evidence, write only changed fields and verify readback. If another editor changed the same field or evidence/gates are ambiguous, do not overwrite blindly; coordinate, re-fetch and reconcile. A scoped HOLD/FAIL that prevents the task means Blocked; release-only or unrelated HOLD remains documented without falsely blocking permitted work.
5. Verify/update before handoff, including post-merge reconciliation only after the [authorized preflight and terminal verification](../../.github/POST-MERGE-SYNC.md). Review may have pending checks; Done requires applicable acceptance, configured required checks/reviews and no unresolved blocking findings. No auto-close or status-triggered merge, no automatic Done merely from issue closed/PR merged.
6. On denied, missing, ambiguous or unverified write access, record `PROJECT_SYNC_PENDING` with UTC time, Project URL/item ID, intended and observed fields or UNKNOWN, source (task/RFC/PR SHA), redacted failure reason and next retry/assignee. Do not claim synced or invent values. Record failure in the checkpoint or authorized durable handoff (explicit read-only: report without writes). Continue otherwise permitted work safely unless an actual prerequisite is blocked; verify and clear the pending marker in a new checkpoint after reconciliation, preserving history.
7. Existing safe built-in workflows are the automation baseline; advanced credential-bearing workflows are deferred. Never change settings or credentials to bypass limited access. A board update is not owner authorization, proof of review, or bypass of a restricted-operation gate.

No template checkbox or Python helper verifies the owner's identity, reviews or GitHub status by itself. Concurrency requires live source verification on every shared-file write. Product/language/financial contracts remain under their canonical owner documents.
