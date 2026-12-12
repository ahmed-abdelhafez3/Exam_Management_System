# Exam Management System

## Folder layout
- `user gui/`   -> student GUI + entry point (`user gui/main.py`)
- `admin gui/`  -> admin GUI + entry point (`admin gui/main.py`) 
- `database/`   -> exam.db + DB_and_Attempt backend
- root          -> shared modules (contract, student_theme, auth, backends)

## Run
```bash
cd /home/zombie/Downloads/Exam_Management_System
python3 "user gui/main.py"            # student
python3 "admin gui/main.py"           # admin (login gate)
```

## Tests
```bash
python3 -m unittest auth.test_auth -v
cd "admin gui/admin" && python3 -m pytest -q
cd "database/DB_and_Attempt" && python3 -m unittest discover -q
```
