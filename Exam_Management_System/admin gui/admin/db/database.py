"""SQLite data layer. All business rules live here so the UI stays thin."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone


class ValidationError(ValueError):
    """Raised for bad input or a disallowed action. The message is user-facing."""


SCHEMA = """
CREATE TABLE IF NOT EXISTS exams (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0),
    is_published INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY,
    exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    points INTEGER NOT NULL CHECK (points > 0)
);
CREATE TABLE IF NOT EXISTS options (
    id INTEGER PRIMARY KEY,
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    is_correct INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY,
    exam_id INTEGER NOT NULL REFERENCES exams(id),
    student_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'in_progress'
        CHECK (status IN ('in_progress', 'submitted')),
    started_at TEXT NOT NULL,
    submitted_at TEXT,
    score INTEGER,
    max_score INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS answers (
    attempt_id INTEGER NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES questions(id),
    option_id INTEGER NOT NULL REFERENCES options(id),
    PRIMARY KEY (attempt_id, question_id)
);
"""


def _positive_int(value, name):
    try:
        number = int(str(value).strip())
    except ValueError:
        raise ValidationError(f"{name} must be a whole number.") from None
    if number <= 0:
        raise ValidationError(f"{name} must be greater than zero.")
    return number


def _required(value, name):
    value = (value or "").strip()
    if not value:
        raise ValidationError(f"{name} is required.")
    return value


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path="exam.db"):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def close(self):
        self.conn.close()

    @contextmanager
    def _tx(self):
        with self.conn:
            yield self.conn

    def _all(self, sql, *args):
        return [dict(r) for r in self.conn.execute(sql, args)]

    def _one(self, sql, args, missing):
        row = self.conn.execute(sql, args).fetchone()
        if row is None:
            raise ValidationError(missing)
        return dict(row)

    # ----- exams -----
    def list_exams(self):
        return self._all(
            """SELECT e.*,
                 (SELECT COUNT(*) FROM questions q WHERE q.exam_id = e.id) AS question_count,
                 (SELECT COALESCE(SUM(points), 0) FROM questions q WHERE q.exam_id = e.id) AS total_points,
                 (SELECT COUNT(*) FROM attempts a WHERE a.exam_id = e.id) AS attempt_count
               FROM exams e ORDER BY e.id DESC""")

    def get_exam(self, exam_id):
        return self._one("SELECT * FROM exams WHERE id = ?", (exam_id,), "Exam not found.")

    def create_exam(self, title, description, duration_minutes):
        values = (_required(title, "Title"), (description or "").strip(),
                  _positive_int(duration_minutes, "Duration"))
        with self._tx() as c:
            return c.execute(
                "INSERT INTO exams (title, description, duration_minutes) VALUES (?, ?, ?)",
                values).lastrowid

    def update_exam(self, exam_id, title, description, duration_minutes):
        self._require_draft(exam_id)
        values = (_required(title, "Title"), (description or "").strip(),
                  _positive_int(duration_minutes, "Duration"), exam_id)
        with self._tx() as c:
            c.execute("UPDATE exams SET title=?, description=?, duration_minutes=? WHERE id=?",
                      values)

    def delete_exam(self, exam_id):
        self.get_exam(exam_id)
        with self._tx() as c:
            # Admin may delete an exam at any time; remove dependents explicitly
            # (works even if PRAGMA foreign_keys is off).
            c.execute("DELETE FROM answers WHERE attempt_id IN "
                      "(SELECT id FROM attempts WHERE exam_id = ?)", (exam_id,))
            c.execute("DELETE FROM attempts WHERE exam_id = ?", (exam_id,))
            c.execute("DELETE FROM options WHERE question_id IN "
                      "(SELECT id FROM questions WHERE exam_id = ?)", (exam_id,))
            c.execute("DELETE FROM questions WHERE exam_id = ?", (exam_id,))
            c.execute("DELETE FROM exams WHERE id = ?", (exam_id,))

    def set_published(self, exam_id, published):
        self.get_exam(exam_id)
        if published and not self.list_questions(exam_id):
            raise ValidationError("Add at least one question before publishing.")
        with self._tx() as c:
            c.execute("UPDATE exams SET is_published = ? WHERE id = ?",
                      (int(bool(published)), exam_id))

    def _has_attempts(self, exam_id):
        return bool(self._all("SELECT 1 FROM attempts WHERE exam_id = ? LIMIT 1", exam_id))

    def _require_draft(self, exam_id):
        if self.get_exam(exam_id)["is_published"]:
            raise ValidationError("Unpublish the exam before editing it.")

    def _require_questions_editable(self, exam_id):
        self._require_draft(exam_id)
        if self._has_attempts(exam_id):
            raise ValidationError("Questions are locked because students have attempted this exam.")

    # ----- questions -----
    def list_questions(self, exam_id):
        questions = self._all("SELECT * FROM questions WHERE exam_id = ? ORDER BY id", exam_id)
        for q in questions:
            q["options"] = self._all(
                "SELECT * FROM options WHERE question_id = ? ORDER BY id", q["id"])
        return questions

    def save_question(self, exam_id, text, points, options, correct_index, question_id=None):
        """Create a question, or replace it when question_id is given.

        options is a list of strings; blank entries are ignored. correct_index
        refers to a position in that original list.
        """
        self._require_questions_editable(exam_id)
        text = _required(text, "Question text")
        points = _positive_int(points, "Points")
        cleaned = [(i, o.strip()) for i, o in enumerate(options) if o.strip()]
        if len(cleaned) < 2:
            raise ValidationError("Enter at least two answer options.")
        if correct_index not in [i for i, _ in cleaned]:
            raise ValidationError("Mark a non-empty option as the correct answer.")
        if len({o.casefold() for _, o in cleaned}) != len(cleaned):
            raise ValidationError("Answer options must be different from each other.")

        with self._tx() as c:
            if question_id is None:
                question_id = c.execute(
                    "INSERT INTO questions (exam_id, text, points) VALUES (?, ?, ?)",
                    (exam_id, text, points)).lastrowid
            else:
                changed = c.execute(
                    "UPDATE questions SET text=?, points=? WHERE id=? AND exam_id=?",
                    (text, points, question_id, exam_id)).rowcount
                if not changed:
                    raise ValidationError("Question not found.")
                c.execute("DELETE FROM options WHERE question_id = ?", (question_id,))
            c.executemany(
                "INSERT INTO options (question_id, text, is_correct) VALUES (?, ?, ?)",
                [(question_id, o, int(i == correct_index)) for i, o in cleaned])
        return question_id

    def delete_question(self, exam_id, question_id):
        self._require_questions_editable(exam_id)
        with self._tx() as c:
            if not c.execute("DELETE FROM questions WHERE id=? AND exam_id=?",
                             (question_id, exam_id)).rowcount:
                raise ValidationError("Question not found.")

    # ----- attempts (the student side calls the first two) -----
    def start_attempt(self, exam_id, student_name):
        if not self.get_exam(exam_id)["is_published"]:
            raise ValidationError("Exam is not published.")
        name = _required(student_name, "Student name")
        total = sum(q["points"] for q in self.list_questions(exam_id))
        with self._tx() as c:
            return c.execute(
                "INSERT INTO attempts (exam_id, student_name, started_at, max_score) "
                "VALUES (?, ?, ?, ?)", (exam_id, name, _now(), total)).lastrowid

    def submit_attempt(self, attempt_id, answers):
        """answers maps question_id -> option_id; unanswered questions are omitted.

        The time limit is not enforced here; the student side must do that.
        """
        attempt = self.get_attempt(attempt_id)
        if attempt["status"] != "in_progress":
            raise ValidationError("Attempt was already submitted.")
        questions = {q["id"]: q for q in self.list_questions(attempt["exam_id"])}
        score = 0
        for qid, oid in answers.items():
            question = questions.get(qid)
            option = next((o for o in question["options"] if o["id"] == oid), None) if question else None
            if option is None:
                raise ValidationError("Answer does not belong to this exam.")
            if option["is_correct"]:
                score += question["points"]
        with self._tx() as c:
            for q, o in answers.items():
                c.execute(
                    "INSERT INTO answers (attempt_id, question_id, option_id) VALUES (?, ?, ?) "
                    "ON CONFLICT (attempt_id, question_id) DO UPDATE SET option_id = excluded.option_id",
                    (attempt_id, q, o))
            c.execute("UPDATE attempts SET status='submitted', submitted_at=?, score=? WHERE id=?",
                      (_now(), score, attempt_id))
        return score

    def get_attempt(self, attempt_id):
        return self._one(
            "SELECT a.*, e.title AS exam_title FROM attempts a JOIN exams e ON e.id=a.exam_id "
            "WHERE a.id = ?", (attempt_id,), "Attempt not found.")

    # ----- per-question autosave (student side) -----
    def save_answer(self, attempt_id, question_id, option_id):
        with self._tx() as c:
            c.execute(
                "INSERT INTO answers (attempt_id, question_id, option_id) VALUES (?, ?, ?) "
                "ON CONFLICT (attempt_id, question_id) DO UPDATE SET option_id = excluded.option_id",
                (attempt_id, question_id, option_id))

    def get_answers(self, attempt_id):
        return {r["question_id"]: r["option_id"] for r in self._all(
            "SELECT question_id, option_id FROM answers WHERE attempt_id = ?", attempt_id)}

    def list_attempts(self, exam_id=None):
        sql = ("SELECT a.*, e.title AS exam_title FROM attempts a "
               "JOIN exams e ON e.id = a.exam_id ")
        if exam_id is None:
            return self._all(sql + "ORDER BY a.id DESC")
        return self._all(sql + "WHERE a.exam_id = ? ORDER BY a.id DESC", exam_id)

    def attempt_details(self, attempt_id):
        """One entry per question: chosen text, correct text and points earned."""
        attempt = self.get_attempt(attempt_id)
        chosen = {r["question_id"]: r["option_id"] for r in self._all(
            "SELECT * FROM answers WHERE attempt_id = ?", attempt_id)}
        details = []
        for q in self.list_questions(attempt["exam_id"]):
            picked = next((o for o in q["options"] if o["id"] == chosen.get(q["id"])), None)
            correct = next(o for o in q["options"] if o["is_correct"])
            earned = None
            if attempt["status"] == "submitted":
                earned = q["points"] if picked and picked["is_correct"] else 0
            details.append({"question": q["text"], "points": q["points"], "earned": earned,
                            "chosen": picked["text"] if picked else None,
                            "correct": correct["text"]})
        return details


def format_duration(started_at, submitted_at):
    if not submitted_at:
        return "—"
    seconds = int((datetime.fromisoformat(submitted_at)
                   - datetime.fromisoformat(started_at)).total_seconds())
    minutes, seconds = divmod(max(seconds, 0), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:d}:{minutes:02d}:{seconds:02d}"


def format_local_time(iso_text):
    if not iso_text:
        return "—"
    return datetime.fromisoformat(iso_text).astimezone().strftime("%Y-%m-%d %H:%M")
