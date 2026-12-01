# 📋 Task lifecycle and durable checkpoints

[Agent contract](../../AGENTS.md) · [Discussion/RFC gate](../discussions/README.md) · [Task template](TEMPLATE.md) · [Current task index](../current.md)

> **No task enters `IN_PROGRESS` without a reviewable RFC and documented decision to proceed.** Owner implementation approval is **optional** for ordinary scoped work; material restricted decisions still need authority. **Owner merge approval is mandatory for every PR**, distinct from CI, review and implementation.

Each substantial task has exactly one stable task ID and one scoped task file under `.ai/tasks/<area>/<slug>.md`, plus links to its durable [GitHub Task Discussion Issue Form](../../.github/ISSUE_TEMPLATE/task_discussion.yml), GitHub Issue/Discussion/existing PR RFC and canonical decisions. Issue Form submission is **not** a proceed decision or owner merge approval. Do not fabricate sessions, past approval or agent identity.

## Lifecycle and evidence gates

```mermaid
flowchart LR
  P["PROPOSED"] --> D["DISCUSSION"]
  D --> Q["DECISION_PENDING"]
  Q -->|Documented PROCEED decision; owner signoff optional| A["APPROVED"]
  A --> S["ASSIGNED"]
  S --> I["IN_PROGRESS"]
  I --> V["VALIDATING"]
  V --> R["IN_REVIEW"]
  R -->|Separate merge approval and verified terminal state| C["COMPLETED"]
  C --> H["ARCHIVED"]
  Q -->|Changes needed| X["CHANGES_REQUESTED"]
  X --> D
```

| Transition | Minimum verified evidence |
|---|---|
| `PROPOSED → DISCUSSION` | Stable task ID, bounded problem, intended user/product impact and actual repository state |
| `DISCUSSION → DECISION_PENDING` | Persistent RFC URL covering functional architecture, threat/policy review, alternatives, failure paths, test acceptance and open questions |
| `DECISION_PENDING → APPROVED` | Recorded technical `PROCEED` decision (owner `APPROVED_FOR_IMPLEMENTATION` optional) with source, date, scope, exclusions and resolved material risks; status **APPROVED** means proceed gate, not necessarily owner signoff |
| `APPROVED → ASSIGNED` | Verified agent/feature ownership, RFC/proceed decision, working branch/base HEAD and file conflicts resolved |
| `ASSIGNED → IN_PROGRESS` | Reverified RFC/proceed decision, scope/assignee/branch, settled restricted-operation decisions, tests defined |
| `IN_PROGRESS → VALIDATING` | Implementation diff and checked SHA, commands + actual results, known limitations |
| `VALIDATING → IN_REVIEW` | PR URL + inspected SHA, **review disposition** (`PERFORMED / SKIPPED / UNAVAILABLE / DEFERRED`) and rationale; independent review optional by default; known blockers and GitHub-required checks remain in force |
| `IN_REVIEW → COMPLETED` | Actual review disposition (reviewed SHA only if performed), no unresolved blocking findings, all configured required checks/reviews and branch protection satisfied, **explicit action-specific owner merge permission** (repo, PR number, merge action, conditions) and verified GitHub merged status/result SHA; agent may merge only after authorization and safety preflight |
| `COMPLETED → ARCHIVED` | Verified terminal outcome, retained agent/checkpoint/PR history, repaired inbound and outbound links, index reconciled |

**Allowed exceptional transitions:** `PROPOSED → CANCELLED`; `DISCUSSION → DEFERRED/CANCELLED`; `DECISION_PENDING → CHANGES_REQUESTED/DEFERRED/BLOCKED/CANCELLED`; `CHANGES_REQUESTED → DISCUSSION/CANCELLED`; `APPROVED → DISCUSSION/CANCELLED`; `ASSIGNED → BLOCKED/DISCUSSION/CANCELLED`; `IN_PROGRESS → BLOCKED/DISCUSSION/CANCELLED`; `VALIDATING → IN_PROGRESS/BLOCKED`; `IN_REVIEW → IN_PROGRESS/BLOCKED`; `BLOCKED → DISCUSSION/DECISION_PENDING/ASSIGNED/IN_PROGRESS/IN_REVIEW/CANCELLED`; `DEFERRED → DISCUSSION/CANCELLED`. No work may resume from `BLOCKED` without rechecking the prior proceed decision, risk, ownership and branch gates. `CANCELLED` and `ARCHIVED` are terminal.

Return to **DISCUSSION** if a new feature, meaningful scope expansion, financial/accounting semantic change, material security/policy risk or architecture direction change appears. Routine subtasks under an already decided *bounded* scope need not solicit owner implementation approval.

**Decision vocabulary** (distinct from lifecycle): `PROCEED` (technical decision; not owner authorization), optional owner `APPROVED_FOR_IMPLEMENTATION`, `CHANGES_REQUESTED`, `DEFERRED`, `REJECTED`, `BLOCKED_PENDING_DECISION`. A rejected task remains non-implementable/cancelled as appropriate; never treat a negative decision as `APPROVED`.

## GitHub Project Status mapping

[Project #4](https://github.com/users/im-tnyx/projects/4) is the repository planning board. A single canonical issue/item represents a managed task (use the RFC issue if it is the task's canonical issue); link PRs through the actual GitHub relationship where applicable, not duplicate PR cards. Read-only audit tasks need not create or modify tracking items. Keep the durable task lifecycle and decisions authoritative, with native issue/PR references and verified evidence. See [Project field contract](../../.github/PROJECTS.md) and [workflow synchronization](../core/workflow-rules.md#github-project-synchronization).

| Verified task lifecycle | Project Status | Condition / evidence |
|---|---|---|
| `PROPOSED`, `DISCUSSION` | Backlog | RFC/task exists; no implementation permission |
| `DECISION_PENDING` | Backlog or Blocked | Blocked only if an unresolved decision actually prevents work |
| `APPROVED`, `ASSIGNED` | Ready | Recorded bounded PROCEED, dependencies/entry gates, ownership and branch verified; otherwise Backlog or Blocked as evidence dictates |
| `IN_PROGRESS`, `VALIDATING` | In Progress | Active bounded implementation or validation at actual SHA |
| `IN_REVIEW` | Review | PR and reviewed/inspected SHA, recorded review disposition; acceptance/CI/merge gates may still be pending |
| `CHANGES_REQUESTED` | Backlog or Blocked | Return to discussion; Blocked if an unresolved prerequisite prevents progress. Do not project In Progress until the canonical state and entry gates permit it. |
| `BLOCKED` | Blocked | Record actual blocker, scoped gate and required recovery evidence |
| `DEFERRED` | Backlog | Decision Deferred, reason/dependency retained; not active implementation |
| `COMPLETED` | Done | Verified terminal outcome and applicable completion gates; for PR work separate owner authorization and actual merge SHA required |
| `ARCHIVED` | Preserve verified terminal projection | Archive is retention of history, not new acceptance or automatic issue close |
| `CANCELLED` / rejected decision | Backlog (not active), or existing Blocked if that is the actual unresolved disposition | Explicit cancelled/rejected disposition in checkpoint/Evidence; never Done as successful completion; no automatic close or removal |

Status fields are projections and never change the lifecycle state or authorize implementation. `Decision: Approved` can represent a recorded technical PROCEED, **not** owner approval to merge. `Gate: PROCEED` is not PASS; record scoped HOLD/FAIL/PASS only with source evidence (no blanket project release assertion). `Stage` is the actual Project field; milestones and Stage are distinct. Maintain Priority, Stage, Gate, Decision, blockers and linked Issue/PR as applicable; leave unknown fields unset. No safe board-access path: `PROJECT_SYNC_PENDING` is a sync condition, not a new lifecycle state; report and reconcile using the [task template](TEMPLATE.md) without fabricating an update. Do not declare full Project synchronization while it is pending.

## Recovery from BLOCKED — explicit evidence gate

The `check-transition` CLI rejects `BLOCKED → ASSIGNED / IN_PROGRESS / IN_REVIEW` without **all** applicable self-attested evidence: prior RFC, recorded `PROCEED`, verified branch, blocker disposition/evidence, risk/approval clearance and coherent last active task state. Entering `IN_REVIEW` also requires a recorded PR **and review disposition**, **not** a completed independent review. A direct `VALIDATING → IN_REVIEW` requires the same PR/disposition evidence. Record `--review-disposition PERFORMED` (with `--review-recorded`), or `SKIPPED / UNAVAILABLE / DEFERRED` plus `--review-evidence` containing a reason/source. These flags are operator assertions and cannot waive actual required GitHub reviews or checks.

For supported self-attestation, supply `--rfc-recorded --proceed-recorded --branch-verified`; for PR review status also `--pr-recorded --review-disposition SKIPPED --review-evidence "recorded task rationale"` (or a supported other status). Recovery additionally requires `--recovery-record FILE` with:

```json
{
  "blocker_disposition": "RESOLVED",
  "blocker_evidence": "Persistent issue/PR comment URL with explanation",
  "risk_clearance_evidence": "Reviewed policy/architecture decision or applicability rationale",
  "last_active_state": "IN_REVIEW"
}
```

For `EXPLICITLY_ACCEPTED`, include an `acceptance_authority` reference, not only a checkbox. The tool checks **presence and consistency of operator-asserted evidence**, not GitHub identity or actual decision authority. A reviewer must inspect the linked evidence. Do not bypass an unresolved security/product restriction through an invented JSON record.

## Create, hand off and archive safely

1. Inspect actual repository PR/branch state, then copy the [template](TEMPLATE.md) to a scoped folder with **recalculated relative links**. The original template's links are relative to `.ai/tasks/`; copying verbatim to `.ai/tasks/<area>/` breaks them.
2. Prefer the approved stdlib helper (default **dry-run**): `python3 scripts/ai_context.py create-task --scope governance --slug my-task`; after inspection add `--apply`. It rebases links and validates local targets before writing. Use `--repo-root PATH` when not in repository root. Manually fill fields and index the task.
3. Before archival, verify terminal PR/owner status; inspect the dry run: `python3 scripts/ai_context.py archive-task --task .ai/tasks/governance/my-task.md --year 2026`. After independent verification, `--apply --verified-terminal` rewrites outgoing links in the moved task and incoming links from indexed docs/registry/decisions. The flag is only an **operator assertion**, **not** a GitHub approval check.
4. Review the diff, validate local links (`python3 scripts/ai_context.py check-links`, optional `--anchors` for conventional heading IDs), update status/text in the task index and agent registry without overwriting historical checkpoints, and record tested SHA and final disposition. The helper does not edit status text or create owner authorizations.
5. **Manual fallback:** calculate link paths from the destination folder; update every incoming reference using repository-wide search; validate link destinations and anchors; then review a diff. Use fixtures to prove path changes before applying to real tasks.

**Merge policy:** Explicit owner merge authorization must name repository, PR number, permission to merge and conditions; agent execution is permitted only after current HEAD/base/protections/known-blocker checks. A skipped independent review is not permission to bypass actual GitHub-required reviewers. Auto-merge requires separate express authorization. See [authorized merge preflight](../../.github/POST-MERGE-SYNC.md#authorized-agent-merge-preflight-before-any-merge).

**Commit attribution policy:** No `Co-authored-by:` trailers in *any* new commits, including Claude/Codex/Cursor/ChatGPT. Verify actual commit messages before PR review via `python3 scripts/ai_context.py check-commits --base <base> --head <head>`. Record the checked range and result; do not infer agent identity from commit metadata. This helper is not a configured branch-protection check.

No chat transcripts, secrets, OTPs, personal finance data, fabricated CI results or gigantic code dumps in task records. `.ai/current.md` is a **multi-task index**, never an exclusive agent lock. Multiple agents must coordinate shared-file writes and reread live refs first.
