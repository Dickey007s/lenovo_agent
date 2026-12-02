"""Experimental OfficeVal review policy; does not invoke agents or the official grader."""

from dataclasses import dataclass
from math import isfinite
from typing import Literal


Check = Literal["cross_source", "preservation"]
CHECKS = {"cross_source", "preservation"}


@dataclass(frozen=True)
class Pair:
    task_id: str
    check: Check
    single: float
    reviewed: float


def choose_review(task_id: str, check: Check | None, independent_source: bool,
                  development: tuple[Pair, ...]) -> tuple[str, float | None]:
    """Select one review for one unresolved, source-bound check, or keep self-review.

    Scores are normalized to [0, 1]. The development set is fixed before test.
    Use one row per task, not one row per attachment or successful agent call.
    """
    seen = set()
    deltas = []
    for row in development:
        if not row.task_id or row.task_id == task_id or row.task_id in seen:
            raise ValueError("overlapping, empty or repeated task ID")
        if row.check not in CHECKS or not all(isfinite(x) and 0 <= x <= 1
                                              for x in (row.single, row.reviewed)):
            raise ValueError("invalid paired score or check")
        seen.add(row.task_id)
        if check == row.check:
            deltas.append(row.reviewed - row.single)
    if not independent_source or check not in CHECKS or len(deltas) < 3:
        return "self_review", None
    # Stress test, not a confidence interval: drop the single most favorable task.
    gain = (sum(deltas) - max(deltas)) / (len(deltas) - 1)
    return ("independent_review" if gain > 1e-12 else "self_review"), gain
