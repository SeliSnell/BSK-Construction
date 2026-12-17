# EVO-3-01 — Progress Semantics Documentation

**Task:** EVO-3-01 — Document current task, contractor, milestone, and project rollup formulas  
**Status:** Complete  
**Date:** 2026-12-11  
**Scope:** Source-code audit only. No application behavior was changed.

---

## 1. Purpose

This document records exactly how progress is currently calculated and surfaced throughout the application. It is the evidence base for EVO-3-02 through EVO-3-05. Every formula described here comes directly from the code inspected; nothing is assumed or inferred from prior documentation.

---

## 2. The four progress concepts in the codebase today

Before describing formulas, it is important to separate what currently exists:

| Concept | Where it lives | Who sets it | Any verification? |
|---|---|---|---|
| Task entry percentage | `Task.progress_percent` | Any `planning-manage` user via PATCH | No |
| Contractor claimed percentage | `ContractorProgressSubmission.completion_percent` | Contractor user; reviewed by PM | Approval records reviewer/time, but does **not** write back to any task or project |
| Milestone status | `Milestone.status` | Any `planning-manage` user via PATCH | No separate verifier field |
| Project rollup | Computed on demand from task percentages | Not stored | No |

These four concepts currently have no formal relationship to each other. They are independent editable values.

---

## 3. Task progress: `Task.progress_percent`

### Model definition (`apps/projects/models.py`)

```python
progress_percent = models.PositiveSmallIntegerField(default=0)
```

With the constraint:

```python
models.CheckConstraint(
    condition=models.Q(progress_percent__lte=100),
    name="task_progress_percent_lte_100",
)
```

- Type: unsigned integer, range 0–100.
- Default: 0.
- No `updated_by`, `updated_at` for this specific field, no evidence FK, no verification state.

### Serializer behavior (`apps/projects/serializers.py` — `TaskSerializer`)

`progress_percent` is a writable field. The serializer validates range (0–100) but otherwise applies no constraints on who may update it or under what conditions. Any authenticated user with `planning-manage` permission on the project can PATCH `progress_percent` to any value in range.

### What it represents

A manually entered number. There is no mechanism that prevents a task at status `not_started` from having `progress_percent = 80`, or a task at status `completed` from having `progress_percent = 50`. The field has no intrinsic meaning beyond the number a user typed.

---

## 4. Work-package and project rollup: `calculate_task_progress()`

### Implementation (`apps/projects/progress.py`)

```python
def calculate_task_progress(tasks) -> dict:
    active_tasks = list(tasks.filter(is_active=True))
    if not active_tasks:
        return {"progress_percent": 0, "task_count": 0, ...}

    total = sum(task.progress_percent for task in active_tasks)
    average = (
        Decimal(total) / Decimal(len(active_tasks))
    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return {
        "progress_percent": int(average),
        "task_count": len(active_tasks),
        "completed_task_count": ...,
        "in_progress_task_count": ...,
        "blocked_task_count": ...,
    }
```

**Formula:** Unweighted arithmetic mean of `progress_percent` across all active tasks, rounded half-up to the nearest integer.

**Characteristics:**
- Every task contributes equally regardless of scope, duration, cost, or difficulty.
- A five-minute task and a six-month task are weighted identically.
- Inactive tasks (`is_active=False`) are excluded entirely.
- Cancelled tasks are not separately excluded — they are excluded only if also marked `is_active=False`.
- The result is not stored. It is recomputed on every request.

### Where this rollup is called

| Caller | Endpoint | Used for |
|---|---|---|
| `ProjectViewSet.progress` action | `GET /api/projects/{id}/progress/` | Per-project breakdown with work-package sub-rollups |
| `ProjectViewSet.schedule` action | `GET /api/projects/{id}/schedule/` | Frontend `PlanningPage` and `OverviewDashboard` Gantt/schedule view |
| `ExecutiveSummaryView` | `GET /api/reports/executive-summary/` | Portfolio overview metric card |

### How the executive summary computes overall progress

`ExecutiveSummaryView` does **not** call `calculate_task_progress()`. It uses a Django ORM aggregate directly:

```python
task_agg = Task.objects.filter(
    project_id__in=planning_project_ids,
    is_active=True,
).aggregate(
    total=Count("pk"),
    completed=Count("pk", filter=Q(status="completed")),
    overdue=Count("pk", filter=Q(status__in=("not_started", "in_progress"),
                                 planned_completion_date__lt=tz.now().date())),
    overall_progress=Avg("progress_percent"),
)
```

**Formula:** `Avg("progress_percent")` across all active tasks in all authorized projects, rounded to 1 decimal place. This is the number shown as `overall_progress_percent` in the portfolio overview card.

### How the frontend computes its own fallback

`OverviewDashboard.tsx` has a client-side fallback when the executive summary is not yet loaded:

```typescript
const averageProgress = allTasks.length
    ? Math.round(allTasks.reduce((sum, task) => sum + task.progress_percent, 0) / allTasks.length)
    : null
const overallProgress = summary?.tasks?.overall_progress_percent ?? averageProgress
```

This is the same unweighted average, computed in JavaScript from the schedule data already fetched for the Gantt view.

---

## 5. Milestone progress

### Model definition (`apps/projects/models.py`)

```python
class Status(models.TextChoices):
    PLANNED = "planned", "Planned"
    AT_RISK = "at_risk", "At risk"
    ACHIEVED = "achieved", "Achieved"
    MISSED = "missed", "Missed"
    CANCELLED = "cancelled", "Cancelled"

target_date = models.DateField()
achieved_date = models.DateField(null=True, blank=True)
status = models.CharField(...)
```

- `status` is writable by any `planning-manage` user.
- `achieved_date` is writable by any `planning-manage` user.
- There is no `verified_by`, `evidence` FK, or separate verifier step.
- Marking a milestone `achieved` requires no evidence; entering an `achieved_date` does not automatically set status to `achieved`.

### How milestones appear in rollups

The `calculate_task_progress()` helper counts milestones whose `status == "achieved"` as a separate metric alongside the task average. That count is surfaced on `GET /api/projects/{id}/progress/` but does not influence the `progress_percent` integer.

The executive summary counts upcoming milestones (target date in next 30 days, `achieved_date` null, status not achieved/cancelled) as the `upcoming_milestones` metric. It does not use milestone counts to derive an overall progress figure.

---

## 6. Contractor progress submissions

### Model (`apps/contractors/models.py` — `ContractorProgressSubmission`)

```python
completion_percent = models.DecimalField(max_digits=5, decimal_places=2)
# Constrained 0–100

status: draft → submitted → approved / returned
submitted_by, submitted_at
reviewed_by, reviewed_at, reviewer_comment
```

- A contractor submits a claimed percentage for a contract period.
- A reviewer (PM or authorized user) can approve or return it with a comment.
- Approval records `reviewed_by` and `reviewed_at`.
- **Approving a submission does not update `Task.progress_percent` or any project rollup.** The two progress systems are entirely independent.
- There is no evidence/attachment FK on `ContractorProgressSubmission`.
- One submission is allowed per contract per period (`unique_progress_submission_per_period` constraint).

---

## 7. Identified semantic gaps

The following gaps are recorded here as findings for EVO-3-02 through EVO-3-05 to address. No code is changed by this task.

### Gap 1: Claimed progress presented as actual progress

`Task.progress_percent` is set by a supervisor or PM manually. It is displayed in the frontend as "Task progress" and "Progress" in charts and metric cards. There is no distinction between a supervisor's initial estimate, a midpoint claim, and a PM-verified completion figure. A task can be manually set to 100% with status `not_started`.

### Gap 2: Contractor claims do not connect to project metrics

A contractor's approved submission — which has gone through a review/approval cycle — does not feed into any task or project rollup. The reviewer's decision is audited but has no downstream effect on the progress figures shown in dashboards or reports.

### Gap 3: Milestone achievement has no evidence requirement

A milestone can be marked `achieved` with an `achieved_date` by any `planning-manage` user. There is no field for who verified achievement, what evidence was reviewed, or when verification occurred separately from the status change.

### Gap 4: Unweighted average is not labeled as such

The `progress_percent` shown on the Overview dashboard, in the executive summary, and on project cards is the unweighted arithmetic mean of manually entered task values. This is currently labeled "Task progress" or "Progress" with no explanation of the formula or its limitations. A project with 50 tiny tasks all at 100% and one major task at 0% would show approximately 98% progress.

### Gap 5: No distinction between physical, schedule, and financial progress

Physical progress (how much construction work is done), schedule progress (whether the plan is on track vs the calendar), and financial progress (budget spent) are three distinct metrics. Currently:
- The task percentage average is physically presented as construction progress but is actually an unweighted manual entry average.
- Schedule condition (`on schedule` / `at risk` / `delayed`) is derived only from project-level `status` and `planned_completion_date`, not from milestone and task date comparisons.
- Financial progress (expenditure vs budget) is a separate `finance_data` block in the executive summary and is not labeled in relation to physical progress.

### Gap 6: No progress history on tasks

`Task.progress_percent` is a single overwritable integer. There is no record of what it was last week, who changed it, or whether it has ever decreased. The audit log records field-level changes on model saves (via `record_model_change`), so the raw change history exists in `AuditLog` records, but there is no structured progress history query or display.

---

## 8. What is safe to rely on today

Before EVO-3-02 defines changes, it is important to document what does work reliably:

| Capability | Assessment |
|---|---|
| Task status transitions (not_started / in_progress / blocked / completed / cancelled) | Reliable; set by authorized user; persisted |
| Milestone target dates and achieved dates | Reliable; dates are validated (no achieved before target is not enforced, but dates are stored correctly) |
| Contractor submission review lifecycle | Reliable; reviewer/timestamp/comment recorded; status transitions enforced |
| Financial progress (budget vs expenditure) | Separate system; reliable within its own scope |
| Overdue task detection | Reliable; `planned_completion_date < today` with status not completed/cancelled |
| Upcoming milestone count | Reliable; date-range filter on target_date |

None of these should be disrupted by EVO-3 changes.

---

## 9. Decisions required before EVO-3-03 through EVO-3-05 (D-05)

These are open items recorded in the tracker as D-05. They must be resolved with BSK before any progress formula is changed.

1. **What constitutes verified physical progress?** Options include: PM acceptance of a site report activity with a measured quantity; milestone achievement with attached evidence; a separate verification action on a task. BSK must choose.

2. **Should task percentages remain manually editable, or should they be derived from site report activities?** Currently manual. If derived, the derivation rule must be agreed (e.g. sum of approved activity quantities against a planned quantity on the task).

3. **Are weighted task percentages required?** If yes: who sets the weights, and are they set per-task, per-work-package, or per-project? Weights must be explicitly approved; they should not be inferred from budget or duration without agreement.

4. **What is the minimum evidence for a milestone to be marked achieved?** Options: none required (current state); at least one approved site report activity linked to the task/work package; a specific evidence document attached.

5. **Should contractor claimed percentages feed into task/project progress?** If yes: does approval of a contractor submission update a task percentage, or is it a separate read-only metric alongside task progress?

6. **What schedule classifications are meaningful to BSK?** At minimum: on track, at risk, delayed. The classification rule must be agreed (e.g. all milestones in the current period on schedule = on track; any overdue milestone = delayed).

---

## 10. Conclusion

The current progress system is a single manually editable integer per task, averaged without weights into a project rollup. It is internally consistent and functional for a simple tracking view but does not distinguish claimed from verified progress, physical from schedule from financial progress, or weighted from unweighted contribution. No existing behavior is broken or needs to be removed. EVO-3-02 through EVO-3-05 will refine semantics, not replace the foundation. All changes must wait for D-05 decisions from BSK.
