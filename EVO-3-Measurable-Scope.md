# EVO-3-02 — Measurable Scope, Evidence Approach, and Weighting Policy

**Task:** EVO-3-02 — Confirm measurable scope/evidence and any approved weighting policy  
**Status:** Complete — policy defined for implementation; BSK confirmation items listed separately  
**Date:** 2026-12-11  
**Scope:** Design and policy definition. No application code changed.

---

## 1. Purpose

EVO-3-01 documented what the codebase currently does. This document defines the approach
for EVO-3-03 through EVO-3-05 to implement. It establishes:

- What "measurable progress" means in BSK's construction context.
- What constitutes evidence of work done.
- Whether and how weighting applies.
- What can be implemented now vs what requires BSK confirmation.

The design principle from `MASTER-EVOLUTION-PROMPT.md` is firm: do not use an arbitrary
unverified percentage as verified project progress. The design principle from
`MASTER-EVOLUTION-Convo.md` is equally firm: measurable progress is preferred wherever
it makes physical sense — metres of road, bags of cement consumed, sections completed.

---

## 2. What "progress" means in a BSK construction context

The conversation established that BSK constructs roads, drainage, buildings, and
infrastructure. Physical progress is naturally measured in real quantities:

| Work type | Natural unit |
|---|---|
| Road clearing / preparation | Metres or sections |
| Earthworks / laterite spreading | Metres, cubic metres, or sections |
| Drainage excavation / concrete | Metres or sections |
| Building (floors, rooms) | Defined scope units |
| Fencing | Metres |
| Painting | Square metres |

A task should therefore have an optional **planned quantity** and **unit**, and progress
activities against that task can record an **achieved quantity** in the same unit.
Percentage progress is then derivable from actual vs planned, not from a manually typed number.

However, not every task has a cleanly measurable quantity. Administrative tasks,
procurement activities, approval processes, and design work do not reduce to metres
or cubic metres. The system must support both:

- **Quantity-based tasks:** planned quantity + unit defined; progress derived from
  approved activity quantities.
- **Percentage-based tasks:** no planned quantity; progress remains manually entered
  (current behaviour preserved).

This is additive — no existing task or workflow breaks.

---

## 3. The three-state progress model

EVO-3-01 identified that the current system conflates "someone typed a number" with
"progress has been verified." The evolution introduces three explicit states, without
removing the ability to operate simply:

### State 1 — Reported (supervisor claim)

A supervisor records a `SiteReportActivity` against a task. It has:
- `description` — what was done.
- `quantity` / `unit` — measurable output (optional but preferred).
- Link to the `SiteReport` it belongs to.
- Report status: draft or submitted.

This is a **claim**. It is not yet verified. No `Task.progress_percent` is changed
automatically at this stage.

### State 2 — Reviewed (PM acceptance)

The PM reviews the submitted site report and accepts it (`status = approved`).
Acceptance of the report is the signal that the activities within it are verified as
having occurred.

This is the **minimum verification** step the system enforces. It requires a named
reviewer and a timestamp — both of which already exist on `SiteReport.reviewed_by`
and `SiteReport.reviewed_at`.

After PM acceptance:
- Activity quantities against a quantity-based task contribute to that task's
  **reviewed progress**.
- `Task.progress_percent` is NOT automatically overwritten. Reviewed progress is
  surfaced as a separate read field alongside the manually editable percentage.

### State 3 — Verified (optional technical sign-off)

For milestone-critical activities (e.g. "drainage section complete", "road base
compacted to specification"), a technical officer or engineer can mark a task as
**technically verified**. This is a future-ready field — not enforced for the
initial implementation, but the model should carry the hook so it can be activated
when BSK has an engineering oversight role in place.

The D-05 decision (Section 7) gates whether this state is required from day one.

---

## 4. Evidence definition

Evidence in this context means: **an approved site report activity linked to the task,
with a quantity where the task has a planned quantity.**

Specifically, a task has credible progress evidence when:
1. At least one `SiteReportActivity` is linked to it (`task` FK set).
2. That activity's report has been accepted by the PM (`status = approved`).
3. If the task has a `planned_quantity`, the activity carries a `quantity` in the
   same unit.

For milestones, evidence means:
1. At least one approved site report activity is linked to the milestone's
   associated work package, AND the report date is on or before the achieved date.
2. OR a site report attachment (photo/document) is associated with a report on the
   same project/date.

The minimum bar (item 1 above) can be enforced immediately. The attachment check
(item 2) is an enhancement for EVO-3-03.

---

## 5. Weighting policy

### Why weighting is deferred

Weighted progress requires BSK to assign a contribution weight to each task or
work package before it can be used. If BSK does not set weights, any weight-based
formula either invents weights (which the EVO plan prohibits) or falls back to
the unweighted average (which is what we have now).

The practical risk: introducing a weight field that nobody fills in produces the
same unweighted average as before, but now with a misleading appearance of
sophistication.

### Conservative decision: weights optional and per-work-package only

- A `weight` field (positive decimal, default null) is added to `WorkPackage`.
- If all work packages in a project have non-null weights, the project rollup uses
  weighted average of work-package progress.
- If any weight is null, the project rollup falls back to the unweighted task
  average with an explicit label indicating weights are not fully configured.
- Task-level weights are **not** introduced. The granularity adds complexity without
  corresponding value at BSK's current operational scale.
- Weights are set by a user with `planning-manage` permission and are not required
  to sum to any particular total — the system normalizes them.

This keeps the door open without forcing BSK to configure weights before the
platform is usable.

### BSK confirmation needed (D-05-3)

Whether weights are used at all, and if so who sets and approves them, must be
confirmed by BSK before weighted rollup is surfaced in any report or investor view.
Until confirmed, weighted progress is computed but labeled as "not yet configured"
and not shown as the primary metric.

---

## 6. Contractor claims: integration approach

Currently, an approved `ContractorProgressSubmission` does not affect any task or
project metric. The approach for EVO-3-03:

- Contractor claims remain their own metric: `contractor_claimed_percent` appears
  alongside internal task progress on the work-package/project view, clearly labeled
  as "Contractor claimed (approved)".
- An approved contractor claim does **not** automatically update `Task.progress_percent`.
  That would allow a contractor to self-report 100% completion without an independent
  site-based verification.
- If BSK later decides that an approved claim should update a task, that is a
  configurable rule addition (D-05-5), not a default.

---

## 7. Schedule condition classification

Three schedule states are introduced, derivable from existing data without BSK input:

| Condition | Rule |
|---|---|
| `on_track` | No active task with `planned_completion_date < today` and no unachieved milestone with `target_date < today` |
| `at_risk` | At least one active task with `planned_completion_date < today` or one milestone with `target_date` within 7 days and not achieved |
| `delayed` | At least one unachieved milestone with `target_date < today`, or project `planned_completion_date < today` with status not completed/cancelled |

This is computed, not stored. It replaces nothing — it supplements the existing
project `status` field, which remains manually set by the PM.

The schedule condition is surfaced on the project detail API as a read-only
`schedule_condition` field, clearly separate from the manual `status` field.

---

## 8. What EVO-3-03 through EVO-3-05 will implement, given this policy

| Change | Needs BSK confirmation? | Implementation gate |
|---|---|---|
| Add `planned_quantity` / `planned_unit` to `Task` | No — additive, optional fields | EVO-3-03 |
| Add `weight` (nullable) to `WorkPackage` | No — additive, optional | EVO-3-03 |
| Surface `reviewed_progress_percent` read-only field on Task, derived from PM-accepted report activities | No | EVO-3-03 |
| Label `progress_percent` in API as `claimed_progress_percent` with note it is manually entered | No — API rename with backwards-compat alias | EVO-3-03 |
| Add `schedule_condition` computed field to project API | No | EVO-3-04 |
| Label executive summary `overall_progress_percent` with formula description | No | EVO-3-04 |
| Separate physical / schedule / financial metrics in API responses | No | EVO-3-04 |
| Weighted rollup when all work-package weights present | BSK to confirm weights (D-05-3) | EVO-3-03 (compute) / EVO-3-04 (surface) |
| Require evidence for milestone achievement | BSK to confirm minimum bar (D-05-4) | EVO-3-03 (optional enforcement) |
| Contractor claim writeback to task | BSK decision D-05-5 | Not in EVO-3 without confirmation |
| Technical verification step (State 3) | BSK to confirm role and requirement (D-05-1) | EVO-3-03 (field only, not enforced) |

---

## 9. What stays exactly as it is

The following must not be changed by EVO-3:

- `Task.progress_percent` remains writable by `planning-manage` users. It is renamed
  in the API response to `claimed_progress_percent` but the model field name does not
  change (a migration rename would break existing tests and clients). The serializer
  exposes both names during a transition window.
- `ContractorProgressSubmission` lifecycle (draft → submitted → approved/returned)
  is untouched.
- `Milestone.status` and `Milestone.achieved_date` remain manually settable.
- `calculate_task_progress()` remains the rollup function; it is extended, not replaced.
- All existing API response shapes remain valid; new fields are additions.

---

## 10. Decisions still open (D-05 items)

These are the same six items from EVO-3-01, now restated as specific questions for BSK:

| ID | Question | Blocks |
|---|---|---|
| D-05-1 | Is technical/engineer verification of tasks required from day one, or is PM acceptance enough? | Whether `technically_verified` is enforced or just present |
| D-05-2 | Should `Task.progress_percent` remain manually editable after `reviewed_progress_percent` is available, or become read-only? | Model change in EVO-3-03 |
| D-05-3 | Does BSK want to configure work-package weights? If yes, who sets and approves them? | Whether weighted rollup is surfaced as primary metric |
| D-05-4 | Must a milestone have at least one PM-accepted activity before it can be marked achieved? | Enforcement in EVO-3-03 serializer |
| D-05-5 | Should an approved contractor claim update the associated task's progress? | Contractor claim writeback |
| D-05-6 | Which schedule condition formula is preferred? The one in Section 7 is a reasonable default — does BSK want different thresholds? | Schedule condition display |

**Conservative default:** where a question is unanswered, the implementation defaults
to the least restrictive option (fields present but not enforced). This keeps the
platform fully functional without waiting for every decision.

---

## 11. Conclusion and readiness for EVO-3-03

This document defines:

1. A three-state progress model (reported / reviewed / verified) that can be
   implemented additively without breaking existing workflows.
2. The evidence definition (PM-accepted report activity linked to task).
3. A conservative weighting approach (optional per-work-package, normalized).
4. The contractor claim position (independent metric, no automatic writeback).
5. A computable schedule condition classification.
6. Exactly what EVO-3-03 will implement and what waits for BSK confirmation.

EVO-3-03 can proceed on the basis of this document. The six D-05 items do not block
the additive schema work; they only gate enforcement and investor-facing surfaces.
