# Tio-Money GitHub Project tracking

[Project #4](https://github.com/users/im-tnyx/projects/4) · [Delivery Board](https://github.com/users/im-tnyx/projects/4/views/2) · [Built-in workflows](https://github.com/users/im-tnyx/projects/4/workflows) · [Agent contract](../AGENTS.md) · [Task lifecycle mapping](../.ai/tasks/README.md#github-project-status-mapping) · [Workflow synchronization](../.ai/core/workflow-rules.md#github-project-synchronization) · [Post-merge sync](POST-MERGE-SYNC.md)

## Authority and scope

Project #4 is the account-owned planning board for `im-tnyx/Tio-Money`. Maintain projection of exactly one canonical tracked issue per managed task, linked to durable RFC, decision, scoped task checkpoint and actual PR when applicable. Reuse the existing item; an authorized RFC issue may act as task issue. Draft planning items may represent unscheduled work; reconcile to the canonical issue once created without duplicates. Do not create issues or mutate the board for explicitly read-only audits. Board status is never a grant of tool permissions or owner implementation/merge authorization. Live GitHub refs, the current evidence-backed checkpoint, decisions and applicable protection/security gates control actions. Existing RFC #92 HOLD is unaffected.

## Field contract

Actual fields observed on Project #4 (verify option names and current values before using; do not create or rename fields as part of a task):

| Field | Interpretation |
|---|---|
| Status | Backlog, Ready, In Progress, Review, Blocked, Done. Translate through the task lifecycle mapping, never through issue/PR state alone. |
| Priority | P0–P3; scoped planning priority, preserve owner-assigned value; if unknown/disputed leave unchanged or unset. |
| Stage | Governance, Stage 1, Stage 2, Stage 3; not a field called Phase and not the repository milestone. |
| Gate | HOLD, PROCEED, PASS, FAIL, Not applicable; evidence for the exact applicable gate. Technical PROCEED is not PASS or merge permission. |
| Decision | Pending, Approved, Rejected, Deferred, Not applicable; a technical PROCEED can project as Approved, not owner merge approval. Link exact decision and scope. |
| Work Type | RFC, Feature, Bug, Security, QA, Documentation, DevOps. |
| Module | Use existing module options, e.g. Governance & Identity, DevOps & CI; do not invent. |
| Effort / Iteration / Milestone | Estimate and planning assignment only when supported by the scoped plan; do not invent or overwrite. Milestone is native repository metadata. |
| Evidence | Stable task ID, current RFC/checkpoint or PR/check URLs, exact inspected SHA and UTC observations, relevant blocker reference and residual acceptance gaps. Use sanitized metadata only; never paste secrets, private data or raw sensitive logs. |
| Linked pull requests / Repository | Native GitHub relationship and source identity; verify actual link, never add a duplicate PR item merely to project status. If native linking is unavailable record the actual PR reference in checkpoint/Evidence. |

A status of Blocked requires a real scope-blocking dependency, failure or unresolved decision; record criteria to resume and its owner. A release-only HOLD must remain visible without pretending it blocks independent permitted engineering work. Cancelled/rejected work retains disposition, never successful Done. No new workflow or board configuration change is authorized by documentation.

## Built-in automation baseline

Observed on Project #4 during the 2026-12-02 IST read-only verification (reverify live configuration before trusting it). Three enabled workflows:

| Workflow | Expected configuration |
|---|---|
| Auto-add to project | Enabled; Tio-Money, filter `is:issue is:open` |
| Auto-add sub-issues | Enabled |
| Item added | Enabled; set Status Backlog |
| Sync with issue status | Disabled |
| Auto-close issue | Disabled |
| Item closed → Done | Disabled |
| Pull request linked to issue → In Progress | Disabled |
| Pull request merged → Done | Disabled |

Other state-changing workflows must not be enabled casually. The default Backlog placement is triage, not permission to implement. An RFC may receive a new item automatically; verify it exists exactly once before any add. The Project should not close issues based on Done, move unapproved work into In Progress merely on linkage, or mark merged work accepted without actual completion checks. Configuration drift is a reportable finding; do not silently correct settings without authorization.

## Agent-driven reconciliation procedure

1. Read [AGENTS.md](../AGENTS.md), current task/RFC, verify live repo/branch, exact HEAD, unique matching Project #4 issue/item and actual fields. Respect scope, existing manual decisions and parallel ownership.
2. Establish durable documented technical PROCEED plus assignment/entry gates; record pending decisions and scope blockers. Map lifecycle to Status using the canonical table. Set fields only when known, keeping technical decisions distinct from owner permission.
3. At each actual transition and before handoff: read current item and relevant GitHub evidence; compare expected old and desired fields; change only authorized task fields using existing permitted access; reread and record result. Concurrent conflict or ambiguous evidence means pause/reconcile, not overwrite. Idempotent retry must not create a duplicate item.
4. Keep issue/PR references, blockers, evidence and existing planning values consistent. If PR/CI is not verified yet, report that honestly. Review is not Done. Before Done, verify acceptance criteria, applicable security/review/CI/owner gates and actual merge SHA for a merge task; follow post-merge sync. Never auto-close an issue or perform merge from a status transition.
5. If item/field/access is unavailable or readback fails, record `PROJECT_SYNC_PENDING` in the authorized task checkpoint or RFC/PR handoff: UTC, item/project and task identity, expected/current values (UNKNOWN if inaccessible), exact source evidence, sanitized failure and next retry owner/action. Explicitly read-only means report read-only limitation without writes. Do not invent tool permissions or successes. Retry only with authorized access; clear pending in a new verified checkpoint without erasing history. Project sync failure is not a new task state, does not itself permit or prohibit a merge, and does not validate a task; no claim of completed synchronization until readback succeeds.

## Deferred advanced automation

Existing safe built-ins + authorized agent reconciliation are sufficient for this documentation-first slice. No `project-sync.yml`, PAT, App, new secret, privileged event, or setting is included. GitHub's repository-scoped `GITHUB_TOKEN` cannot grant account-level Project write access; see [GitHub Actions Project automation guidance](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/automating-projects-using-actions). Any advanced event-based reconciliation needs a separate approved Security RFC and scoped owner authorization: verify account-owned Project credential feasibility, least privilege and credential custody/rotation, trusted event/branch identity, metadata-only reconciliation, idempotency/concurrency, dry-run and negative fixtures, fail-closed authorization, no untrusted PR code with credentials, no auto-close/auto-merge/automatic Done, revocation and audit trail. Never reuse or weaken RFC #92 attribution publisher trust boundary.

## Operator checks

- New canonical issue: auto-add and Backlog; no duplicate.
- Scoped PROCEED and assigned branch: Ready/In Progress only with entry evidence.
- PR and actual review disposition: Review; pending checks and owner merge permission remain pending.
- Actual scoped HOLD/FAIL: Blocked with linked evidence; recovery follows task lifecycle rules.
- Confirmed merge alone: not necessarily Done; verify all applicable gates and actual merge SHA.
- Missing Project access or conflict: PROJECT_SYNC_PENDING with retry; no fabricated result.
- A status change must never close an issue, merge a PR, deploy, or alter security settings.
