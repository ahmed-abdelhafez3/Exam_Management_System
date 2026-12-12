from __future__ import annotations

import time
import uuid
from typing import Any

from contract import (AuthError, BackendError, ExamInfo, ExamResult,
                      ExamSession, Question, ReviewItem, Student)

PASS_PERCENT = 60

BANK: dict[str, tuple] = {}


def _is_correct(kind: str, key: Any, given: Any) -> bool:
    if kind == "single":
        return given == key
    if kind == "multi":
        return sorted(given or []) == sorted(key)
    return (given or "").strip().lower() in [k.lower() for k in key]


def _show(kind: str, options: list[str], value: Any) -> str:
    if kind == "single":
        return options[value] if isinstance(value, int) and 0 <= value < len(options) else "-"
    if kind == "multi":
        return ", ".join(options[i] for i in (value or [])) or "-"
    return (value or "").strip() or "-"


class MockBackend:
    demo_hint = "Demo account: student / 1234"

    def __init__(self, fail_saves: bool = False):
        self.fail_saves = fail_saves
        self._students = {"student": ("1234", Student("s1", "Alex Morgan"))}
        self._sessions: dict[str, dict] = {}
        self._results: dict[tuple[str, str], ExamResult] = {}
        


    def login(self, username: str, password: str) -> Student:
        entry = self._students.get(username.strip().lower())
        if not entry or entry[0] != password:
            raise AuthError("Wrong username or password. Check both and try again.")
        student = entry[1]
        self.last_role = "student"
        return student

    def list_exams(self, student_id: str) -> list[ExamInfo]:
        exams = []
        for exam_id, (title, subject, minutes, rows) in BANK.items():
            result = self._results.get((student_id, exam_id))
            in_progress = any(s["student"] == student_id and s["exam"] == exam_id
                              for s in self._sessions.values())
            status = "done" if result else "in_progress" if in_progress else "available"
            exams.append(ExamInfo(exam_id, title, subject, minutes, len(rows), status,
                                  result.percent if result else None))
        return exams

    def start_exam(self, student_id: str, exam_id: str) -> ExamSession:
        if exam_id not in BANK:
            raise BackendError("This exam no longer exists.")
        if (student_id, exam_id) in self._results:
            raise BackendError("You have already completed this exam.")
        title, subject, minutes, rows = BANK[exam_id]
        info = next(e for e in self.list_exams(student_id) if e.id == exam_id)
        session_id, state = next(
            ((sid, s) for sid, s in self._sessions.items()
             if s["student"] == student_id and s["exam"] == exam_id), (None, None))
        if state is None:
            session_id = uuid.uuid4().hex[:8]
            state = {"student": student_id, "exam": exam_id, "started": time.time(), "answers": {}}
            self._sessions[session_id] = state
        left = int(minutes * 60 - (time.time() - state["started"]))
        questions = [Question(f"{exam_id}-q{n}", text, kind, list(options), pts)
                     for n, (text, kind, options, _key, pts) in enumerate(rows, 1)]
        return ExamSession(session_id, info, questions, max(0, left), dict(state["answers"]))

    def save_answer(self, session_id: str, question_id: str, answer: Any) -> None:
        if self.fail_saves:
            raise BackendError("The server did not accept the answer (mock failure).")
        if session_id not in self._sessions:
            raise BackendError("This exam session has expired.")
        self._sessions[session_id]["answers"][question_id] = answer

    def submit_exam(self, session_id: str, answers: dict[str, Any], auto: bool = False) -> ExamResult:
        state = self._sessions.pop(session_id, None)
        if state is None:
            raise BackendError("This exam session has expired.")
        minutes = BANK[state["exam"]][2]
        used = min(minutes * 60, int(time.time() - state["started"]))
        result = self._grade(state["exam"], answers, used, auto)
        self._results[(state["student"], state["exam"])] = result
        return result

    def get_result(self, student_id: str, exam_id: str) -> ExamResult | None:
        return self._results.get((student_id, exam_id))


    def _grade(self, exam_id: str, answers: dict, seconds_used: int, auto: bool) -> ExamResult:
        title, _subject, _minutes, rows = BANK[exam_id]
        review, score, total = [], 0, 0
        for n, (text, kind, options, key, pts) in enumerate(rows, 1):
            given = answers.get(f"{exam_id}-q{n}")
            ok = _is_correct(kind, key, given)
            shown_key = key[0] if kind == "text" else _show(kind, options, key)
            review.append(ReviewItem(text, _show(kind, options, given), shown_key, ok,
                                     pts if ok else 0, pts))
            score += pts if ok else 0
            total += pts
        percent = round(100 * score / total) if total else 0
        return ExamResult(title, score, total, percent, percent >= PASS_PERCENT,
                          seconds_used, review, auto)
