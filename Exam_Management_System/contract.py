from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

QuestionKind = Literal["single", "multi", "text"]
ExamStatus = Literal["available", "in_progress", "done"]


class AuthError(Exception):
    """Wrong username or password. The message is shown to the student as-is."""


class BackendError(Exception):
    """Anything else that goes wrong. The message is shown in an error popup."""


@dataclass
class Student:
    id: str
    name: str


@dataclass
class ExamInfo:
    id: str
    title: str
    subject: str
    duration_minutes: int
    question_count: int
    status: ExamStatus = "available"
    score_percent: float | None = None  


@dataclass
class Question:
    id: str
    text: str
    kind: QuestionKind
    options: list[str] = field(default_factory=list)  
    points: int = 1


@dataclass
class ExamSession:
    session_id: str
    exam: ExamInfo
    questions: list[Question]
    seconds_left: int  
    saved_answers: dict[str, Any] = field(default_factory=dict)  


@dataclass
class ReviewItem:
    question: str
    your_answer: str  
    correct_answer: str | None  
    is_correct: bool
    points_earned: float
    points: float


@dataclass
class ExamResult:
    exam_title: str
    score: float
    total: float
    percent: float
    passed: bool
    seconds_used: int
    review: list[ReviewItem]
    auto_submitted: bool = False


class StudentBackend(Protocol):
    def login(self, username: str, password: str) -> Student:
        """Raise AuthError on bad credentials."""

    def list_exams(self, student_id: str) -> list[ExamInfo]: ...

    def start_exam(self, student_id: str, exam_id: str) -> ExamSession:
        """Start a new attempt, or resume one that is in progress (with the
        remaining time). Raise BackendError if the exam can't be started."""

    def save_answer(self, session_id: str, question_id: str, answer: Any) -> None:
        """Autosave a single answer. Raise BackendError if it fails."""

    def submit_exam(
        self, session_id: str, answers: dict[str, Any], auto: bool = False
    ) -> ExamResult:
        """Grade and close the attempt. `answers` is everything the GUI holds,
        treat it as the final truth. auto=True means the timer hit 00:00."""

    def get_result(self, student_id: str, exam_id: str) -> ExamResult | None: ...
