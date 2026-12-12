# Exam Management System

A desktop exam-management application built with CustomTkinter and SQLite.

## Project layout

- `user gui/`: student application and entry point (`user gui/main.py`)
- `admin gui/`: administrator application and entry point (`admin gui/main.py`)
- `auth/`: authentication service and tests
- `database/`: database layers and exam-attempt backend
- Root-level Python files: shared models, themes, and backends

## Setup

Use Python 3.10 or newer. Install the dependencies from the project directory:

```bash
python3 -m pip install -r requirements.txt
```

Tkinter must also be installed for your operating system.

## Run

After cloning this repository, enter the project folder, then launch either interface:

```bash
cd Exam_Management_System
python3 "user gui/main.py"   # student app
python3 "admin gui/main.py"  # admin app (login gate)
```

## Demo account

The `database/DB_and_Attempt/db/seed.py` script defines demo users. After seeding that database, sign in with username `student1` and password `pass123`. This seed login is a local demo account, not an email login. The separate admin GUI prompts you to create an initial administrator.

## Screenshots

- Login screen: [docs/login.png](docs/login.png)
- Exam result: [docs/result.png](docs/result.png)

## Tests

Run these from the `Exam_Management_System` project directory:

```bash
python3 -m unittest auth.test_auth -v
cd "admin gui/admin" && python3 -m pytest -q
cd ../../database/DB_and_Attempt && python3 -m unittest discover -q
```
