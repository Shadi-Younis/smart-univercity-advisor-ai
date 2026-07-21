"""Unit tests for the pure authorize_student_access helper."""

from __future__ import annotations

import unittest

from app.auth.authorization import authorize_student_access


class AuthorizeStudentAccessTests(unittest.TestCase):
    def test_student_accessing_own_id_is_allowed(self) -> None:
        current_user = {"role": "student", "student_id": 5}
        self.assertTrue(authorize_student_access(current_user, 5))

    def test_student_accessing_another_students_id_is_denied(self) -> None:
        current_user = {"role": "student", "student_id": 5}
        self.assertFalse(authorize_student_access(current_user, 6))

    def test_advisor_is_allowed_regardless_of_student_id(self) -> None:
        current_user = {"role": "advisor", "student_id": None}
        self.assertTrue(authorize_student_access(current_user, 999))

    def test_admin_is_allowed_regardless_of_student_id(self) -> None:
        current_user = {"role": "admin", "student_id": None}
        self.assertTrue(authorize_student_access(current_user, 999))

    def test_student_with_null_student_id_is_denied_for_any_id(self) -> None:
        current_user = {"role": "student", "student_id": None}
        self.assertFalse(authorize_student_access(current_user, 1))


if __name__ == "__main__":
    unittest.main()
