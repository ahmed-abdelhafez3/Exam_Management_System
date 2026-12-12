
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
USER_GUI = HERE
DATABASE = os.path.join(ROOT, "database")
ADMIN_GUI = os.path.join(ROOT, "admin gui")

# user gui must come first so 'ui' resolves to student UI.
for p in (os.path.join(DATABASE, "DB_and_Attempt"), os.path.join(DATABASE), ROOT, USER_GUI):
    if os.path.isdir(p) and p not in sys.path:
        sys.path.insert(0, p)

try:
    import customtkinter  # noqa: F401
except ImportError:
    for candidate in (
        "/home/zombie/.local/lib/python3.14/site-packages",
        "/home/zombie/.venvs/main/lib/python3.14/site-packages",
    ):
        if os.path.isdir(candidate) and candidate not in sys.path:
            sys.path.insert(0, candidate)
            try:
                import customtkinter  # noqa: F401
                break
            except ImportError:
                pass

import customtkinter as ctk
from admin_student_backend import AdminStudentBackend
from auth_backend import AuthStudentBackend
from ui.app import App

db_path = os.path.join(DATABASE, "exam.db")

data_backend = AdminStudentBackend(db_path)
backend = AuthStudentBackend(data_backend, db=db_path)

app = App(backend)
def _on_close():
    try:
        backend.close()
    except Exception:
        pass
    app.destroy()
app.protocol("WM_DELETE_WINDOW", _on_close)
app.mainloop()
