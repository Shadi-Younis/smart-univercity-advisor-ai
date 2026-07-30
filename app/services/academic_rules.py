"""Pure academic rules shared across the service layer.

Functions here take plain data and return plain data. They import no
repository, no database driver, and no web framework, so two services can
share one definition of a rule without either of them reaching outside its
own layer.
"""

from __future__ import annotations

from typing import Any


def find_unsatisfied_prerequisites(
    prerequisites: list[dict[str, Any]],
    passed_grades_by_course_id: dict[int, Any],
) -> list[dict[str, Any]]:
    """Return the prerequisites the student has not satisfied.

    ``prerequisites`` are rows carrying at least ``prerequisite_course_id`` and
    ``minimum_grade``. ``passed_grades_by_course_id`` maps a course id to the
    grade the student earned on a *passed* course.

    A prerequisite counts as satisfied only when such a grade exists and
    reaches ``minimum_grade``. An absent grade and a grade below the minimum
    are both unsatisfied, which is what stops a failed attempt or a merely
    planned course from unlocking anything.

    The matching input rows are returned unchanged, so each caller keeps its
    own response shape.
    """
    unsatisfied = []

    for prerequisite in prerequisites:
        grade = passed_grades_by_course_id.get(
            prerequisite["prerequisite_course_id"]
        )
        if grade is None or grade < prerequisite["minimum_grade"]:
            unsatisfied.append(prerequisite)

    return unsatisfied
