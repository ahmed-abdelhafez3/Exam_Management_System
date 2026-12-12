"""Automated tests for the authentication system (standard library only)."""
import os
import tempfile
import unittest
from unittest.mock import patch

from .auth_repo import UserRepository
from .auth_service import (
    AuthService,
    AuthorizationError,
    ValidationError,
)


class AuthTests(unittest.TestCase):
    def setUp(self):
        handle, self.db = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        self.service = AuthService(UserRepository(self.db))
        self.service.create_initial_admin("admin@example.com", "adminpass123")
        self.admin = self.service.login("admin@example.com", "adminpass123")

    def tearDown(self):
        for suffix in ("", "-wal", "-shm"):
            path = self.db + suffix
            if os.path.exists(path):
                os.remove(path)

    def assertValidationError(self, fn, *args):
        with self.assertRaises(ValidationError):
            fn(*args)

    def test_student_registration_and_login(self):
        self.service.register("student@example.com", "studentpass123")
        user = self.service.login("STUDENT@example.com", "studentpass123")
        self.assertEqual(user.role, "student")

    def test_invalid_inputs_and_password_length(self):
        for email, password in [
            ("not-an-email", "longpassword"),
            ("person@example.com", "short"),
            (None, None),
            ("   ", "          "),
        ]:
            self.assertValidationError(self.service.register, email, password)
        self.assertValidationError(self.service.register, "x@y.com", 12345678)

    def test_duplicate_email_is_case_insensitive(self):
        self.service.register("person@example.com", "password123")
        self.assertValidationError(
            self.service.register, "PERSON@example.com", "password123"
        )

    def test_only_admin_can_create_privileged_users(self):
        self.service.register("student@example.com", "studentpass123")
        student = self.service.login("student@example.com", "studentpass123")
        self.assertValidationError(
            self.service.create_user,
            student,
            "teacher@example.com",
            "teacherpass123",
            "teacher",
        )
        self.assertValidationError(
            self.service.create_user,
            None,
            "teacher@example.com",
            "teacherpass123",
            "teacher",
        )

    def test_admin_can_create_teacher_and_admin(self):
        self.service.create_user(
            self.admin, "teacher@example.com", "teacherpass123", "teacher"
        )
        teacher = self.service.login("teacher@example.com", "teacherpass123")
        self.assertEqual(teacher.role, "teacher")
        with self.assertRaises(AuthorizationError):
            self.service.require_role(teacher, "admin")
        self.service.require_role(teacher, "teacher")

    def test_initial_admin_can_only_be_created_once(self):
        self.assertValidationError(
            self.service.create_initial_admin,
            "second@example.com",
            "secondpass123",
        )

    def test_wrong_password_locks_account_and_admin_can_unlock(self):
        self.service.register("student@example.com", "studentpass123")
        for _ in range(self.service.MAX_FAILED):
            self.assertValidationError(
                self.service.login, "student@example.com", "wrongpass"
            )
        self.assertValidationError(
            self.service.login, "student@example.com", "studentpass123"
        )
        self.service.unlock_user(self.admin, "student@example.com")
        user = self.service.login("student@example.com", "studentpass123")
        self.assertEqual(user.email, "student@example.com")

    def test_expired_lock_is_reset(self):
        self.service.register("student@example.com", "studentpass123")
        self.service.repo.record_failed_attempt(
            "student@example.com", self.service.MAX_FAILED, 1
        )
        with patch("auth.auth_service.time.time", return_value=10):
            user = self.service.login("student@example.com", "studentpass123")
        self.assertEqual(user.role, "student")
        row = self.service.repo.get("student@example.com")
        self.assertEqual(row[3], 0)
        self.assertEqual(row[4], 0)

    def test_unknown_user_and_bad_login_password(self):
        self.assertValidationError(self.service.login, "missing@example.com", "password")
        self.assertValidationError(self.service.login, "admin@example.com", None)

    def test_unlock_requires_admin_and_existing_user(self):
        self.service.register("student@example.com", "studentpass123")
        student = self.service.login("student@example.com", "studentpass123")
        self.assertValidationError(
            self.service.unlock_user, student, "admin@example.com"
        )
        self.assertValidationError(
            self.service.unlock_user, self.admin, "missing@example.com"
        )

    def test_admin_can_delete_user_but_not_last_admin(self):
        self.service.register("student@example.com", "studentpass123")
        self.service.delete_user(self.admin, "student@example.com")
        self.assertValidationError(
            self.service.login, "student@example.com", "studentpass123"
        )
        self.assertValidationError(
            self.service.delete_user, self.admin, "missing@example.com"
        )
        # cannot delete the last remaining admin
        self.assertValidationError(
            self.service.delete_user, self.admin, "admin@example.com"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
