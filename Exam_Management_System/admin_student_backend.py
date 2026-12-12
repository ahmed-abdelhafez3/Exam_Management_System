from __future__ import annotations

import importlib.util
import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ADMIN_DIR = os.path.join(HERE, "admin gui", "admin")

_spec = importlib.util.spec_from_file_location(
    "_admin_database", os.path.join(ADMIN_DIR, "db", "database.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
Database = _mod.Database

if HERE not in sys.path:
    sys.path.insert(0, HERE)

from contract import (AuthError, BackendError, ExamInfo, ExamResult, ExamSession,
                      Question, ReviewItem, Student)


class AdminStudentBackend:
    def __init__(self, db_path=None):
        self.db = Database(db_path or "exam.db")
        self._students = {}  

    def close(self):
        try:
            self.db.close()
        except Exception:
            pass

    def login(self, username, password):
        name = (username or "").strip()
        if not name:
            raise AuthError("Please enter a username.")

        if not password:
            raise AuthError("Please enter a password.")
        student = Student(id=name, name=name)
        self._students[name.lower()] = student
        self.last_role = "student"
        return student

    def list_exams(self, student_id):
        out = []
        for e in self.db.list_exams():
            if not e.get("is_published"):
                continue
            attempts = [a for a in self.db.list_attempts(e["id"])
                        if a["student_name"] == student_id]
            submitted = [a for a in attempts if a["status"] == "submitted"]
            in_progress = [a for a in attempts if a["status"] == "in_progress"]
            if submitted:
                status = "done"
                last = submitted[-1]
                percent = (100 * last["score"] // last["max_score"]) if last["max_score"] else 0
                score_percent = float(percent)
            elif in_progress:
                status = "in_progress"
                score_percent = None
            else:
                status = "available"
                score_percent = None
            out.append(ExamInfo(
                id=str(e["id"]), title=e["title"], subject=e.get("description", "") or "",
                duration_minutes=e["duration_minutes"], question_count=e["question_count"],
                status=status, score_percent=score_percent))
        return out

    def start_exam(self, student_id, exam_id):
        eid = int(exam_id)
        exam = self.db.get_exam(eid)
        if not exam["is_published"]:
            raise BackendError("This exam is not published yet.")
        questions_db = self.db.list_questions(eid)
        if not questions_db:
            raise BackendError("This exam has no questions.")
    
        attempts = [a for a in self.db.list_attempts(eid)
                    if a["student_name"] == student_id and a["status"] == "in_progress"]
        if attempts:
            attempt_id = attempts[0]["id"]
        else:
            submitted = [a for a in self.db.list_attempts(eid)
                         if a["student_name"] == student_id and a["status"] == "submitted"]
            if submitted:
                raise BackendError("You have already completed this exam.")
            attempt_id = self.db.start_attempt(eid, student_id)

        attempt = self.db.get_attempt(attempt_id)

        started = datetime.fromisoformat(attempt["started_at"])
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        expiry = started + timedelta(minutes=exam["duration_minutes"])
        seconds_left = int((expiry - datetime.now(timezone.utc)).total_seconds())
        if seconds_left < 0:
            seconds_left = 0

        questions = []
        for q in questions_db:
            questions.append(Question(
                id=str(q["id"]), text=q["text"], kind="single",
                options=[o["text"] for o in q["options"]],
                points=q["points"]))


        saved = {}
        ans_map = self.db.get_answers(attempt_id)
        for q in questions_db:
            oid = ans_map.get(q["id"])
            if oid is None:
                continue
            idx = next((i for i, o in enumerate(q["options"]) if o["id"] == oid), None)
            if idx is not None:
                saved[str(q["id"])] = idx


        info = ExamInfo(
            id=str(eid), title=exam["title"], subject=exam.get("description", "") or "",
            duration_minutes=exam["duration_minutes"], question_count=len(questions),
            status="in_progress")

        return ExamSession(session_id=str(attempt_id), exam=info, questions=questions,
                          seconds_left=seconds_left, saved_answers=saved)

    def save_answer(self, session_id, question_id, answer):
        aid = int(session_id)
        attempt = self.db.get_attempt(aid)
        q = next((q for q in self.db.list_questions(attempt["exam_id"])
                  if str(q["id"]) == str(question_id)), None)
        if q is None:
            raise BackendError("Question not found.")
        if not isinstance(answer, int) or answer < 0 or answer >= len(q["options"]):
            raise BackendError("Invalid answer.")
        oid = q["options"][answer]["id"]
        self.db.save_answer(aid, int(question_id), oid)

    def submit_exam(self, session_id, answers, auto=False):
        aid = int(session_id)
        attempt = self.db.get_attempt(aid)
        eid = attempt["exam_id"]
        qs = {str(q["id"]): q for q in self.db.list_questions(eid)}
        ans_map = {}
        for qid, idx in (answers or {}).items():
            q = qs.get(str(qid))
            if q is None:
                continue
            if not isinstance(idx, int) or idx < 0 or idx >= len(q["options"]):
                continue
            ans_map[int(qid)] = q["options"][idx]["id"]
        score = self.db.submit_attempt(aid, ans_map)


        started = datetime.fromisoformat(attempt["started_at"])
        submitted = datetime.fromisoformat(self.db.get_attempt(aid)["submitted_at"])
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        if submitted.tzinfo is None:
            submitted = submitted.replace(tzinfo=timezone.utc)
        seconds_used = int((submitted - started).total_seconds())
        if seconds_used < 0:
            seconds_used = 0

        details = self.db.attempt_details(aid)
        review = []
        for d in details:
            earned = d["earned"] if d["earned"] is not None else 0
            is_correct = (d["earned"] is not None and d["earned"] == d["points"])
            review.append(ReviewItem(
                question=d["question"], your_answer=d["chosen"] or "-",
                correct_answer=d["correct"], is_correct=is_correct,
                points_earned=earned, points=d["points"]))

        att = self.db.get_attempt(aid)
        total = att["max_score"] or 0
        percent = round(100 * score / total) if total else 0
        return ExamResult(
            exam_title=att["exam_title"], score=score, total=total, percent=percent,
            passed=percent >= 60, seconds_used=seconds_used, review=review,
            auto_submitted=bool(auto))

    def get_result(self, student_id, exam_id):
        eid = int(exam_id)
        submitted = [a for a in self.db.list_attempts(eid)
                     if a["student_name"] == student_id and a["status"] == "submitted"]
        if not submitted:
            return None
        aid = submitted[-1]["id"]
        attempt = self.db.get_attempt(aid)
        details = self.db.attempt_details(aid)
        review = []
        score = attempt["score"] or 0
        for d in details:
            earned = d["earned"] if d["earned"] is not None else 0
            is_correct = (d["earned"] is not None and d["earned"] == d["points"])
            review.append(ReviewItem(
                question=d["question"], your_answer=d["chosen"] or "-",
                correct_answer=d["correct"], is_correct=is_correct,
                points_earned=earned, points=d["points"]))
        started = datetime.fromisoformat(attempt["started_at"])
        submitted_at = datetime.fromisoformat(attempt["submitted_at"])
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        if submitted_at.tzinfo is None:
            submitted_at = submitted_at.replace(tzinfo=timezone.utc)
        seconds_used = int((submitted_at - started).total_seconds())
        if seconds_used < 0:
            seconds_used = 0
        total = attempt["max_score"] or 0
        percent = round(100 * score / total) if total else 0
        return ExamResult(
            exam_title=attempt["exam_title"], score=score, total=total, percent=percent,
            passed=percent >= 60, seconds_used=seconds_used, review=review,
            auto_submitted=False)
