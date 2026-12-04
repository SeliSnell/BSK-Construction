from decimal import Decimal, ROUND_HALF_UP

from .models import Task


def calculate_task_progress(tasks) -> dict:
    active_tasks = list(tasks.filter(is_active=True))
    if not active_tasks:
        return {
            "progress_percent": 0,
            "task_count": 0,
            "completed_task_count": 0,
            "in_progress_task_count": 0,
            "blocked_task_count": 0,
        }

    total = sum(task.progress_percent for task in active_tasks)
    average = (
        Decimal(total) / Decimal(len(active_tasks))
    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return {
        "progress_percent": int(average),
        "task_count": len(active_tasks),
        "completed_task_count": sum(
            task.status == Task.Status.COMPLETED
            for task in active_tasks
        ),
        "in_progress_task_count": sum(
            task.status == Task.Status.IN_PROGRESS
            for task in active_tasks
        ),
        "blocked_task_count": sum(
            task.status == Task.Status.BLOCKED
            for task in active_tasks
        ),
    }
