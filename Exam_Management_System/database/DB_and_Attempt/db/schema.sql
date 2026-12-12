-- Exam System - SQLite3 schema
-- All timestamps are INTEGER Unix epoch seconds (UTC).
-- Safe to run more than once (IF NOT EXISTS everywhere).

BEGIN;

-- ---------------------------------------------------------------- users
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    full_name     TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL CHECK (role IN ('student', 'instructor'))
);

-- ---------------------------------------------------------------- exams
CREATE TABLE IF NOT EXISTS exams (
    id               INTEGER PRIMARY KEY,
    title            TEXT    NOT NULL,
    description      TEXT    NOT NULL DEFAULT '',
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0),
    is_published     INTEGER NOT NULL DEFAULT 0 CHECK (is_published IN (0, 1)),
    created_by       INTEGER NOT NULL REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS questions (
    id       INTEGER PRIMARY KEY,
    exam_id  INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
    body     TEXT    NOT NULL,
    points   INTEGER NOT NULL DEFAULT 1 CHECK (points > 0),
    position INTEGER NOT NULL,
    UNIQUE (exam_id, position)
);

CREATE TABLE IF NOT EXISTS choices (
    id          INTEGER PRIMARY KEY,
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    body        TEXT    NOT NULL,
    is_correct  INTEGER NOT NULL DEFAULT 0 CHECK (is_correct IN (0, 1)),
    position    INTEGER NOT NULL,
    UNIQUE (question_id, position),
    UNIQUE (id, question_id)
);

-- At most one correct choice per question.
CREATE UNIQUE INDEX IF NOT EXISTS ux_choices_one_correct
    ON choices(question_id) WHERE is_correct = 1;

-- ---------------------------------------------------------------- attempts
CREATE TABLE IF NOT EXISTS attempts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_id      INTEGER NOT NULL REFERENCES exams(id),
    student_id   INTEGER NOT NULL REFERENCES users(id),
    status       TEXT    NOT NULL DEFAULT 'in_progress'
                         CHECK (status IN ('in_progress', 'submitted')),
    started_at   INTEGER NOT NULL,
    expires_at   INTEGER NOT NULL CHECK (expires_at > started_at),
    submitted_at INTEGER,
    score        INTEGER,
    max_score    INTEGER,
    -- ONE attempt per student per exam, enforced by the database itself.
    UNIQUE (exam_id, student_id),
    -- A submitted attempt must be fully graded; an open one must not be.
    CHECK (
        (status = 'in_progress'
            AND submitted_at IS NULL AND score IS NULL AND max_score IS NULL)
        OR
        (status = 'submitted'
            AND submitted_at IS NOT NULL AND score IS NOT NULL
            AND max_score IS NOT NULL AND score BETWEEN 0 AND max_score)
    )
);

CREATE INDEX IF NOT EXISTS ix_attempts_open
    ON attempts(expires_at) WHERE status = 'in_progress';

-- Shuffled question order, fixed at the moment the attempt starts.
-- points is copied so later edits to the exam do not change this attempt.
CREATE TABLE IF NOT EXISTS attempt_questions (
    attempt_id    INTEGER NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
    question_id   INTEGER NOT NULL REFERENCES questions(id),
    display_order INTEGER NOT NULL,
    points        INTEGER NOT NULL CHECK (points > 0),
    PRIMARY KEY (attempt_id, question_id),
    UNIQUE (attempt_id, display_order)
);

-- Shuffled choice order inside each question of an attempt.
CREATE TABLE IF NOT EXISTS attempt_choices (
    attempt_id    INTEGER NOT NULL,
    question_id   INTEGER NOT NULL,
    choice_id     INTEGER NOT NULL,
    display_order INTEGER NOT NULL,
    PRIMARY KEY (attempt_id, question_id, choice_id),
    UNIQUE (attempt_id, question_id, display_order),
    FOREIGN KEY (attempt_id, question_id)
        REFERENCES attempt_questions(attempt_id, question_id) ON DELETE CASCADE,
    FOREIGN KEY (choice_id, question_id)
        REFERENCES choices(id, question_id)
);

-- One saved answer per question per attempt.
CREATE TABLE IF NOT EXISTS answers (
    attempt_id     INTEGER NOT NULL,
    question_id    INTEGER NOT NULL,
    choice_id      INTEGER NOT NULL,
    saved_at       INTEGER NOT NULL,
    is_correct     INTEGER CHECK (is_correct IN (0, 1)),   -- set by grading
    awarded_points INTEGER CHECK (awarded_points >= 0),    -- set by grading
    PRIMARY KEY (attempt_id, question_id),
    -- The chosen option must belong to this question in this attempt.
    FOREIGN KEY (attempt_id, question_id, choice_id)
        REFERENCES attempt_choices(attempt_id, question_id, choice_id)
        ON DELETE CASCADE
);

-- ---------------------------------------------------------------- locks
-- Submitted attempts are read-only, even against direct SQL.

CREATE TRIGGER IF NOT EXISTS trg_attempts_lock_update
BEFORE UPDATE ON attempts WHEN OLD.status = 'submitted'
BEGIN SELECT RAISE(ABORT, 'attempt is locked'); END;

CREATE TRIGGER IF NOT EXISTS trg_attempts_lock_delete
BEFORE DELETE ON attempts WHEN OLD.status = 'submitted'
BEGIN SELECT RAISE(ABORT, 'attempt is locked'); END;

CREATE TRIGGER IF NOT EXISTS trg_answers_lock_insert
BEFORE INSERT ON answers
WHEN (SELECT status FROM attempts WHERE id = NEW.attempt_id) = 'submitted'
BEGIN SELECT RAISE(ABORT, 'attempt is locked'); END;

CREATE TRIGGER IF NOT EXISTS trg_answers_lock_update
BEFORE UPDATE ON answers
WHEN EXISTS (SELECT 1 FROM attempts
             WHERE id IN (OLD.attempt_id, NEW.attempt_id) AND status = 'submitted')
BEGIN SELECT RAISE(ABORT, 'attempt is locked'); END;

CREATE TRIGGER IF NOT EXISTS trg_answers_lock_delete
BEFORE DELETE ON answers
WHEN (SELECT status FROM attempts WHERE id = OLD.attempt_id) = 'submitted'
BEGIN SELECT RAISE(ABORT, 'attempt is locked'); END;

-- The shuffled order never changes once written.
CREATE TRIGGER IF NOT EXISTS trg_aq_no_update
BEFORE UPDATE ON attempt_questions
BEGIN SELECT RAISE(ABORT, 'attempt order is fixed'); END;

CREATE TRIGGER IF NOT EXISTS trg_aq_lock_insert
BEFORE INSERT ON attempt_questions
WHEN (SELECT status FROM attempts WHERE id = NEW.attempt_id) = 'submitted'
BEGIN SELECT RAISE(ABORT, 'attempt is locked'); END;

CREATE TRIGGER IF NOT EXISTS trg_aq_lock_delete
BEFORE DELETE ON attempt_questions
WHEN (SELECT status FROM attempts WHERE id = OLD.attempt_id) = 'submitted'
BEGIN SELECT RAISE(ABORT, 'attempt is locked'); END;

CREATE TRIGGER IF NOT EXISTS trg_ac_no_update
BEFORE UPDATE ON attempt_choices
BEGIN SELECT RAISE(ABORT, 'attempt order is fixed'); END;

CREATE TRIGGER IF NOT EXISTS trg_ac_lock_insert
BEFORE INSERT ON attempt_choices
WHEN (SELECT status FROM attempts WHERE id = NEW.attempt_id) = 'submitted'
BEGIN SELECT RAISE(ABORT, 'attempt is locked'); END;

CREATE TRIGGER IF NOT EXISTS trg_ac_lock_delete
BEFORE DELETE ON attempt_choices
WHEN (SELECT status FROM attempts WHERE id = OLD.attempt_id) = 'submitted'
BEGIN SELECT RAISE(ABORT, 'attempt is locked'); END;

COMMIT;
