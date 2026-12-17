"""
Progress calculation helpers for the projects app.

Three progress states are tracked per task (see EVO-3-02 design):

  claimed_progress_percent   — manually entered by a planning-manage user
                               (the former `progress_percent`; model field unchanged).
  reviewed_progress_percent  — derived from PM-accepted site-report activities;
                               null when no such evidence exists.
  schedule_condition         — computed from plan dates and milestone states.

The project/work-package rollup (`calculate_task_progress`) exposes all three
metrics.  When every work package in a project carries a non-null `weight` the
project-level rollup uses a normalised weighted average; otherwise it falls back
to an unweighted arithmetic mean and sets `weights_configured = False`.
"""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from django.db.models import Q, Sum

from .models import Milestone, Task


# ---------------------------------------------------------------------------
# Reviewed progress per task
# ---------------------------------------------------------------------------

def reviewed_progress_for_task(task) -> Optional[int]:
    """
    Return the reviewed-progress percentage for a single task, or None when
    there is no PM-accepted evidence.

    Rules (EVO-3-02):
      - Evidence = SiteReportActivity rows whose parent SiteReport has
        status 'approved', linked to this task via the task FK.
      - If the task has a planned_quantity and unit, the percentage is:
            min(100, round( sum(approved activity quantities) / planned_quantity * 100 ))
      - If the task has no planned_quantity, we cannot derive a percentage
        from quantities.  Return None — the task does not yet have
        quantity-based evidence (the caller may choose to show the claimed
        value instead with appropriate labelling).
    """
    # Avoid circular import — site_operations references projects, not the other way.
    from apps.site_operations.models import SiteReportActivity

    approved_activities = SiteReportActivity.objects.filter(
        task=task,
        report__status="approved",
        report__project_id=task.project_id,
    )

    if not approved_activities.exists():
        return None

    if task.planned_quantity is None or task.planned_quantity <= 0:
        # Evidence exists but no measurable scope → cannot compute a percentage.
        return None

    total_quantity = (
        approved_activities
        .filter(unit=task.planned_unit, quantity__isnull=False)
        .aggregate(total=Sum("quantity"))["total"]
    ) or Decimal("0")

    if total_quantity <= 0:
        # Activities exist but carry no matching quantity.
        return None

    pct = (
        Decimal(total_quantity) / Decimal(task.planned_quantity) * 100
    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    return min(100, int(pct))


# ---------------------------------------------------------------------------
# Schedule condition
# ---------------------------------------------------------------------------

def schedule_condition_for_project(project, today: Optional[date] = None) -> str:
    """
    Compute a schedule condition string for a project.

    Returns one of: 'on_track', 'at_risk', 'delayed'.

    Rules (EVO-3-02):
      - delayed  : project.planned_completion_date is in the past and the
                   project is not completed/cancelled; OR any active milestone
                   has target_date < today and is not achieved/cancelled.
      - at_risk  : any active milestone has target_date within the next 7 days
                   and is not yet achieved; OR any active task has
                   planned_completion_date < today with status not completed/cancelled.
      - on_track : neither of the above.

    The condition is computed, not stored.  It supplements the manual `status`
    field on Project; it does not replace it.
    """
    if today is None:
        today = date.today()

    at_risk_window = today  # tasks overdue
    near_window_days = 7
    near_window_end = date.fromordinal(today.toordinal() + near_window_days)

    # --- delayed ---
    if project.planned_completion_date and project.planned_completion_date < today:
        if project.status not in ("completed", "cancelled"):
            return "delayed"

    overdue_milestone = (
        project.milestones
        .filter(is_active=True, target_date__lt=today)
        .exclude(status__in=("achieved", "cancelled"))
        .exists()
    )
    if overdue_milestone:
        return "delayed"

    # --- at_risk ---
    near_milestone = (
        project.milestones
        .filter(
            is_active=True,
            target_date__gte=today,
            target_date__lte=near_window_end,
        )
        .exclude(status__in=("achieved", "cancelled"))
        .exists()
    )
    if near_milestone:
        return "at_risk"

    overdue_task = (
        project.tasks
        .filter(
            is_active=True,
            planned_completion_date__lt=today,
        )
        .exclude(status__in=("completed", "cancelled"))
        .exists()
    )
    if overdue_task:
        return "at_risk"

    return "on_track"


# ---------------------------------------------------------------------------
# Main rollup helper
# ---------------------------------------------------------------------------

def calculate_task_progress(tasks) -> dict:
    """
    Compute claimed-progress rollup for a queryset of tasks.

    Returns a dict with:
      - claimed_progress_percent  : unweighted mean of task.progress_percent
                                    (rounded half-up).  Formerly 'progress_percent';
                                    that key is kept as an alias for compatibility.
      - progress_percent          : alias for claimed_progress_percent.
      - task_count                : active task count.
      - completed_task_count      : tasks with status 'completed'.
      - in_progress_task_count    : tasks with status 'in_progress'.
      - blocked_task_count        : tasks with status 'blocked'.
      - has_reviewed_evidence     : True when at least one task has reviewed
                                    evidence (PM-accepted activity).
    """
    active_tasks = list(tasks.filter(is_active=True))
    if not active_tasks:
        return {
            "claimed_progress_percent": 0,
            "progress_percent": 0,          # backwards-compat alias
            "task_count": 0,
            "completed_task_count": 0,
            "in_progress_task_count": 0,
            "blocked_task_count": 0,
            "has_reviewed_evidence": False,
        }

    total = sum(task.progress_percent for task in active_tasks)
    average = (
        Decimal(total) / Decimal(len(active_tasks))
    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    claimed = int(average)

    # Check whether any task has PM-accepted activity evidence in the same project.
    from apps.site_operations.models import SiteReportActivity
    has_reviewed = any(
        SiteReportActivity.objects.filter(
            task_id=task.pk,
            report__status="approved",
            report__project_id=task.project_id,
        ).exists()
        for task in active_tasks
    )

    return {
        "claimed_progress_percent": claimed,
        "progress_percent": claimed,            # backwards-compat alias
        "task_count": len(active_tasks),
        "completed_task_count": sum(
            task.status == Task.Status.COMPLETED for task in active_tasks
        ),
        "in_progress_task_count": sum(
            task.status == Task.Status.IN_PROGRESS for task in active_tasks
        ),
        "blocked_task_count": sum(
            task.status == Task.Status.BLOCKED for task in active_tasks
        ),
        "has_reviewed_evidence": has_reviewed,
    }


def calculate_project_progress(project) -> dict:
    """
    Full project-level progress rollup including:
      - claimed rollup from calculate_task_progress()
      - weighted rollup when all work packages have a non-null weight
      - schedule_condition computed from dates/milestones

    Used by the project `progress` and `schedule` API actions.
    """
    today = date.today()
    base = calculate_task_progress(project.tasks.all())
    base["schedule_condition"] = schedule_condition_for_project(project, today)

    # Weighted rollup across work packages
    packages = list(
        project.work_packages.filter(is_active=True).order_by("sequence", "name")
    )
    weights_configured = all(
        p.weight is not None and p.weight > 0 for p in packages
    ) and len(packages) > 0

    work_packages_data = []
    for wp in packages:
        pkg_summary = calculate_task_progress(wp.tasks.all())
        entry = {
            "id": str(wp.pk),
            "name": wp.name,
            "code": wp.code,
            "status": wp.status,
            "weight": str(wp.weight) if wp.weight is not None else None,
            **pkg_summary,
        }
        work_packages_data.append(entry)

    if weights_configured:
        total_weight = sum(Decimal(str(p.weight)) for p in packages)
        weighted_sum = Decimal("0")
        for wp, pkg_data in zip(packages, work_packages_data):
            weighted_sum += (
                Decimal(str(wp.weight)) / total_weight
                * Decimal(pkg_data["claimed_progress_percent"])
            )
        weighted_avg = weighted_sum.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        base["weighted_progress_percent"] = int(weighted_avg)
        base["weights_configured"] = True
    else:
        base["weighted_progress_percent"] = None
        base["weights_configured"] = False

    base["work_packages"] = work_packages_data
    return base
