from __future__ import annotations

from typing import Any

STAFF_ROLES = ("advisor", "admin")


def authorize_student_access(
    current_user: dict[str, Any],
    requested_student_id: int,
) -> bool:
    """Return True if current_user may access data for requested_student_id.

    Staff (advisor/admin) may access any student's data. A student may only
    access their own data (current_user["student_id"] must equal the
    requested id).
    """
    if current_user.get("role") in STAFF_ROLES:
        return True

    return current_user.get("student_id") == requested_student_id
