# Exam Admin (CustomTkinter)

Admin dashboard, exam builder and attempt inspector, backed by SQLite.

## Setup

Requires Python 3.10+ with Tkinter.

- Windows / macOS (python.org installer): Tkinter is normally included.
- macOS with Homebrew: `brew install python-tk`
- Ubuntu / Debian: `sudo apt install python3-tk`

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python main.py            # uses exam.db
python main.py --demo     # uses demo.db with sample data
python main.py --db path/to/file.db
```

## Test

```bash
python -m pytest
```

The tests cover the data layer only and need no display. Check the screens by hand:

1. Create an exam and save its details.
2. Add, edit and delete a question. Try empty points and no correct answer.
3. Publish, confirm the forms are disabled, then unpublish.
4. Run with `--demo` and open **Attempts** to inspect both sample attempts.

## Rules

- Publishing needs at least one question.
- Published exams must be unpublished before editing.
- Once an exam has attempts, its questions are locked and it cannot be deleted.
  Its title and duration can still be edited while unpublished.
- Questions are multiple choice: 2 to 4 options in the form, one correct.

## Student side

Use `Database.start_attempt(exam_id, name)` and
`Database.submit_attempt(attempt_id, {question_id: option_id})`.
Neither enforces the time limit, so the student screen must do that.
There is also no login: anyone who can run the app has admin access.

`.gitignore` keeps database files out of Git. It does not remove files already
committed; use `git rm --cached exam.db` for that.
