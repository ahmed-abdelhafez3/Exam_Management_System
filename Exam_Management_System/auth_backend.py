from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from contract import AuthError, BackendError, Student

from auth.auth_service import AuthService, ValidationError


class AuthStudentBackend:
    def __init__(self, data_backend, db=None):
        self.data = data_backend
        self.auth = AuthService.__new__(AuthService)

        if db is not None:
            from auth.auth_repo import UserRepository
            self.auth = AuthService(UserRepository(db))
        else:
            self.auth = AuthService()


    def login(self, username, password):
        email = (username or "").strip()
        try:
            user = self.auth.login(email, password)
        except ValidationError as exc:
            raise AuthError(str(exc))
        if user.role != "student":
            raise AuthError("This account is not a student account.")
        self.last_role = user.role
        return Student(id=user.email, name=user.email)


    def list_exams(self, student_id):
        return self.data.list_exams(student_id)

    def start_exam(self, student_id, exam_id):
        return self.data.start_exam(student_id, exam_id)

    def save_answer(self, session_id, question_id, answer):
        return self.data.save_answer(session_id, question_id, answer)

    def submit_exam(self, session_id, answers, auto=False):
        return self.data.submit_exam(session_id, answers, auto=auto)

    def get_result(self, student_id, exam_id):
        return self.data.get_result(student_id, exam_id)

    def close(self):
        if hasattr(self.data, "close"):
            self.data.close()

