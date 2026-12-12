import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ADMIN_GUI = os.path.dirname(HERE)
USER_GUI = os.path.join(ROOT, "user gui")
DATABASE = os.path.join(ROOT, "database")
DBA = os.path.join(DATABASE, "DB_and_Attempt")

for p in (HERE, ROOT, ADMIN_GUI):
    if os.path.isdir(p) and p not in sys.path:
        sys.path.insert(0, p)

try:
    import customtkinter 
except ImportError:
    for candidate in (
        "/home/zombie/.local/lib/python3.14/site-packages",
        "/home/zombie/.venvs/main/lib/python3.14/site-packages",
    ):
        if os.path.isdir(candidate) and candidate not in sys.path:
            sys.path.insert(0, candidate)
            try:
                import customtkinter  
                break
            except ImportError:
                pass

import customtkinter as ctk

from db.database import Database
from ui.admin_dashboard import AdminApp


def main():
    parser = argparse.ArgumentParser(description="Exam admin app")
    parser.add_argument("--db", help="database file (default: database/exam.db)")
    args = parser.parse_args()
    db_path = args.db or os.path.join(DATABASE, "exam.db")
    db = Database(db_path)

    sys.path.insert(0, ROOT)
    from auth.auth_service import AuthService, ValidationError
    from auth.auth_repo import UserRepository
    auth = AuthService(UserRepository(db_path))

    gate = {"user": None}
    win = ctk.CTk()
    win.title("Admin Login")
    win.geometry("380x300")
    win.resizable(False, False)
    # Apply the shared student theme (cool, comfy palette).
    try:
        sys.path.insert(0, ROOT)
        from student_theme import setup as _setup_theme, FONTS
        _setup_theme(win)
        _FONTS = FONTS
    except Exception:
        _FONTS = None
        ctk.set_appearance_mode("dark")
    ctk.CTkLabel(win, text="Admin Login",
                 font=(_FONTS.title if _FONTS else ctk.CTkFont(size=20, weight="bold")),
                 text_color=("#27303A", "#E2E7ED")).pack(pady=(30, 12))
    email_e = ctk.CTkEntry(win, placeholder_text="Email", width=280)
    email_e.pack(pady=6)
    pw_frame = ctk.CTkFrame(win, fg_color="transparent")
    pw_frame.pack(pady=6)
    pw_e = ctk.CTkEntry(pw_frame, placeholder_text="Password", show="*", width=240)
    pw_e.pack(side="left")
    pw_eye = ctk.CTkButton(pw_frame, text="\U0001f441", width=36, command=lambda: _toggle(pw_e, pw_eye))
    pw_eye.pack(side="right", padx=(4, 0))
    status = ctk.CTkLabel(win, text="", text_color="#d93025")
    status.pack(pady=6)

    def _toggle(entry_widget, btn):
        if entry_widget.cget("show") == "*":
            entry_widget.configure(show="")
            btn.configure(text="\U0001f648")
        else:
            entry_widget.configure(show="*")
            btn.configure(text="\U0001f441")

    def attempt():
        try:
            u = auth.login(email_e.get().strip(), pw_e.get())
        except ValidationError as exc:
            status.configure(text=str(exc))
            return
        if u.role != "admin":
            status.configure(text="Not an admin account.")
            return
        gate["user"] = u
        win.destroy()

    ctk.CTkButton(win, text="Sign in", width=280, command=attempt).pack(pady=12)
    win.bind("<Return>", lambda _e: attempt())
    try:
        win.lift()
        win.focus_force()
    except Exception:
        pass
    win.mainloop()

    if gate["user"] is None:
        print("Login cancelled or failed.")
        db.close()
        return
    print("Welcome", gate["user"].email)

    ctk.set_appearance_mode("system")
    try:
        AdminApp(db, admin_user=gate["user"], db_path=db_path).mainloop()
    finally:
        db.close()


if __name__ == "__main__":
    main()
