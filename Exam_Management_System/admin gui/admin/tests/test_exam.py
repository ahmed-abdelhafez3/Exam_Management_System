import pytest

from db.database import Database, ValidationError, format_duration


@pytest.fixture
def db():
    database = Database(":memory:")
    yield database
    database.close()


@pytest.fixture
def exam(db):
    return db.create_exam("Maths", "Basics", "30")


def add_question(db, exam, points=2, text="1 + 1?"):
    return db.save_question(exam, text, points, ["1", "2"], 1)


def test_create_and_update_exam(db, exam):
    db.update_exam(exam, " Algebra ", "New", 45)
    saved = db.get_exam(exam)
    assert (saved["title"], saved["duration_minutes"], saved["is_published"]) == ("Algebra", 45, 0)


@pytest.mark.parametrize("title,duration", [("", 30), ("   ", 30), ("X", 0), ("X", -1),
                                            ("X", "abc"), ("X", "1.5")])
def test_invalid_exam_rejected(db, title, duration):
    with pytest.raises(ValidationError):
        db.create_exam(title, "", duration)


@pytest.mark.parametrize("text,points,options,correct", [
    ("", 1, ["a", "b"], 0),
    ("Q", 0, ["a", "b"], 0),
    ("Q", "x", ["a", "b"], 0),
    ("Q", 1, ["a", ""], 0),
    ("Q", 1, ["a", "b"], -1),
    ("Q", 1, ["a", "", "b"], 1),
    ("Q", 1, ["a", "A "], 0),
])
def test_invalid_question_rejected(db, exam, text, points, options, correct):
    with pytest.raises(ValidationError):
        db.save_question(exam, text, points, options, correct)
    assert db.list_questions(exam) == []


def test_blank_options_keep_correct_answer(db, exam):
    db.save_question(exam, "Q", 1, ["a", "", "b", ""], 2)
    options = db.list_questions(exam)[0]["options"]
    assert [(o["text"], o["is_correct"]) for o in options] == [("a", 0), ("b", 1)]


def test_edit_and_delete_question(db, exam):
    qid = add_question(db, exam)
    db.save_question(exam, "2 + 2?", 5, ["4", "5"], 0, qid)
    [question] = db.list_questions(exam)
    assert (question["id"], question["text"], question["points"]) == (qid, "2 + 2?", 5)
    db.delete_question(exam, qid)
    assert db.list_questions(exam) == []


def test_cannot_edit_another_exams_question(db, exam):
    qid = add_question(db, exam)
    other = db.create_exam("Other", "", 10)
    with pytest.raises(ValidationError):
        db.save_question(other, "Hijack", 1, ["a", "b"], 0, qid)
    with pytest.raises(ValidationError):
        db.delete_question(other, qid)


def test_publish_requires_question_and_locks_editing(db, exam):
    with pytest.raises(ValidationError):
        db.set_published(exam, True)
    add_question(db, exam)
    db.set_published(exam, True)
    with pytest.raises(ValidationError):
        db.update_exam(exam, "X", "", 10)
    with pytest.raises(ValidationError):
        add_question(db, exam, text="Another")
    db.set_published(exam, False)
    add_question(db, exam, text="Another")


def test_scoring_and_details(db, exam):
    add_question(db, exam, points=2, text="A")
    add_question(db, exam, points=3, text="B")
    add_question(db, exam, points=4, text="C")
    db.set_published(exam, True)
    a, b, _ = db.list_questions(exam)
    attempt = db.start_attempt(exam, "Sam")
    assert db.get_attempt(attempt)["status"] == "in_progress"
    assert db.attempt_details(attempt)[0]["earned"] is None
    score = db.submit_attempt(attempt, {a["id"]: a["options"][1]["id"],
                                        b["id"]: b["options"][0]["id"]})
    saved = db.get_attempt(attempt)
    assert (score, saved["score"], saved["max_score"], saved["status"]) == (2, 2, 9, "submitted")
    details = db.attempt_details(attempt)
    assert [d["earned"] for d in details] == [2, 0, 0]
    assert details[2]["chosen"] is None
    with pytest.raises(ValidationError):
        db.submit_attempt(attempt, {})


def test_foreign_answer_rejected(db, exam):
    add_question(db, exam, text="A")
    add_question(db, exam, text="B")
    db.set_published(exam, True)
    a, b = db.list_questions(exam)
    attempt = db.start_attempt(exam, "Sam")
    with pytest.raises(ValidationError):
        db.submit_attempt(attempt, {a["id"]: b["options"][0]["id"]})
    assert db.get_attempt(attempt)["status"] == "in_progress"


def test_draft_cannot_be_attempted(db, exam):
    add_question(db, exam)
    with pytest.raises(ValidationError):
        db.start_attempt(exam, "Sam")


def test_attempts_protect_exam_history(db, exam):
    qid = add_question(db, exam)
    db.set_published(exam, True)
    db.start_attempt(exam, "Sam")
    db.set_published(exam, False)
    with pytest.raises(ValidationError):
        db.delete_question(exam, qid)
    # Exams may be deleted by an admin even after attempts; attempts go with it.
    db.delete_exam(exam)
    assert db.list_exams() == []


def test_delete_unused_exam(db, exam):
    add_question(db, exam)
    db.delete_exam(exam)
    assert db.list_exams() == []


def test_data_persists_on_disk(tmp_path):
    path = tmp_path / "exam.db"
    first = Database(path)
    first.create_exam("Kept", "", 5)
    first.close()
    second = Database(path)
    assert second.list_exams()[0]["title"] == "Kept"
    second.close()


def test_format_duration():
    assert format_duration("2026-01-01T10:00:00+00:00", "2026-01-01T11:02:03+00:00") == "1:02:03"
    assert format_duration("2026-01-01T10:00:00+00:00", None) == "—"
