"""Authentication and authorization business logic."""
import hashlib
import hmac
import math
import os
import re
import time

from .auth_repo import (
    AdminAlreadyExistsError,
    DuplicateUserError,
    UserRepository,
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ValidationError(Exception):
    """Raised when user input or an authentication operation is invalid."""


class AuthorizationError(ValidationError):
    """Raised when the current user is not allowed to perform an action."""


class User:
    def __init__(self, email, role):
        self.email = email
        self.role = role


class AuthService:
    ROLES = ("student", "teacher", "admin")
    MAX_FAILED = 3
    LOCK_SECONDS = 5 * 60
    MIN_PASSWORD = 8
    ITERATIONS = 600_000

    def __init__(self, repo=None):
        self.repo = repo or UserRepository()

    @classmethod
    def _hash(cls, password, salt):
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt),
            cls.ITERATIONS,
        ).hex()

    @staticmethod
    def _clean_email(email):
        if not isinstance(email, str):
            raise ValidationError("Email must be text")
        email = email.strip().lower()
        if not EMAIL_RE.fullmatch(email):
            raise ValidationError("Invalid email")
        return email

    @classmethod
    def _validate_password(cls, password):
        if not isinstance(password, str):
            raise ValidationError("Password must be text")
        if len(password) < cls.MIN_PASSWORD:
            raise ValidationError(
                f"Password must be at least {cls.MIN_PASSWORD} characters"
            )

    def _prepare_user(self, email, password, role):
        email = self._clean_email(email)
        self._validate_password(password)
        if role not in self.ROLES:
            raise ValidationError("Invalid role")
        salt = os.urandom(16).hex()
        return email, salt, self._hash(password, salt)

    def _save_user(self, email, salt, pw_hash, role):
        try:
            self.repo.add(email, salt, pw_hash, role)
        except DuplicateUserError as exc:
            raise ValidationError("Email already registered") from exc

    def register(self, email, password):
        """Public registration always creates a student account."""
        email, salt, pw_hash = self._prepare_user(email, password, "student")
        self._save_user(email, salt, pw_hash, "student")

    def create_user(self, acting_user, email, password, role):
        """Only an authenticated admin can create accounts with selected roles."""
        self.require_role(acting_user, "admin")
        email, salt, pw_hash = self._prepare_user(email, password, role)
        self._save_user(email, salt, pw_hash, role)

    def create_initial_admin(self, email, password):
        """One-time bootstrap operation; refuses if any admin already exists."""
        email, salt, pw_hash = self._prepare_user(email, password, "admin")
        try:
            self.repo.add_initial_admin(email, salt, pw_hash)
        except (DuplicateUserError, AdminAlreadyExistsError) as exc:
            raise ValidationError(str(exc)) from exc

    def login(self, email, password):
        email = self._clean_email(email)
        if not isinstance(password, str):
            raise ValidationError("Wrong email or password")

        row = self.repo.get(email)
        if not row:
            raise ValidationError("Wrong email or password")

        salt, stored_hash, role, failed, locked_until = row
        now = time.time()

        if locked_until and locked_until > now:
            minutes = math.ceil((locked_until - now) / 60)
            raise ValidationError(
                f"Too many failed attempts. Try again in {minutes} minute(s)"
            )

        if locked_until and locked_until <= now:
            self.repo.reset_failed(email)

        candidate_hash = self._hash(password, salt)
        if not hmac.compare_digest(stored_hash, candidate_hash):
            self.repo.record_failed_attempt(
                email, self.MAX_FAILED, now + self.LOCK_SECONDS
            )
            raise ValidationError("Wrong email or password")

        # A successful login clears both the counter and any expired lock.
        self.repo.reset_failed(email)
        return User(email, role)

    def unlock_user(self, acting_user, email):
        self.require_role(acting_user, "admin")
        email = self._clean_email(email)
        if self.repo.get(email) is None:
            raise ValidationError("User not found")
        self.repo.reset_failed(email)

    def delete_user(self, acting_user, email):
        """Admin-only: remove a user account."""
        self.require_role(acting_user, "admin")
        email = self._clean_email(email)
        if self.repo.get(email) is None:
            raise ValidationError("User not found")
        row = self.repo.get(email)
        if row[2] == "admin" and self.repo.count_by_role("admin") <= 1:
            raise ValidationError("Cannot delete the last admin account.")
        self.repo.delete(email)

    @staticmethod
    def require_role(user, *roles):
        if user is None or getattr(user, "role", None) not in roles:
            raise AuthorizationError("Not allowed")
