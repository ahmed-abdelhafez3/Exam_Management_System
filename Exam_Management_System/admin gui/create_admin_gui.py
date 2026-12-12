"""GUI to create admin accounts (CustomTkinter, themed).
Run in VS Code (Run button) or: python create_admin_gui.py
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
# admin gui subfolder
admin_dir = os.path.join(HERE, "admin")
if os.path.isdir(admin_dir) and admin_dir not in sys.path:
    sys.path.insert(0, admin_dir)
# user gui (for student_theme, ui)
user_gui = os.path.join(ROOT, "user gui")
if os.path.isdir(user_gui) and user_gui not in sys.path:
    sys.path.insert(0, user_gui)

# Make sure common package locations are on the path (helps when running
# from VS Code with a different interpreter).
for _p in (
    "/home/zombie/.local/lib/python3.14/site-packages",
    "/home/zombie/.venvs/main/lib/python3.14/site-packages",
):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

try:
    import customtkinter  # noqa: F401
except ImportError:
    print("ERROR: 'customtkinter' is not installed for this Python.")
    print("Install it with:  python -m pip install customtkinter")
    print("Or use:  /home/zombie/.venvs/main/bin/python create_admin_gui.py")
    sys.exit(1)

import customtkinter as ctk

from student_theme import setup, FONTS, BG, SURFACE, SURFACE_ALT, TEXT, MUTED, ACCENT, ACCENT_HOVER
from student_theme import ON_ACCENT, BORDER, SUCCESS, DANGER, DANGER_HOVER, ON_DANGER
from student_theme import button, card, entry, label
from ui.common import show_error, center_window

from auth.auth_service import AuthService, ValidationError
from auth.auth_repo import UserRepository


class CreateAdminApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        setup(self)
        self.title("Create Admin Account")
        self.geometry("460x560")
        self.minsize(420, 520)

        self.db_path = os.path.join(ROOT, "database", "exam.db")
        self.auth = AuthService(UserRepository(self.db_path))

        self._build()

    def _build(self):
        frame = card(self)
        frame.pack(padx=28, pady=28, fill="both", expand=True)

        ctk.CTkLabel(frame, text="Create Admin", font=FONTS.title, text_color=ACCENT).pack(
            padx=28, pady=(24, 4), anchor="w")
        sub = ctk.CTkLabel(frame, text="Create an administrator account.",
                           font=FONTS.small, text_color=MUTED)
        sub.pack(padx=28, pady=(0, 16), anchor="w")

        self.info = ctk.CTkLabel(frame, text="", font=FONTS.small, text_color=ACCENT)
        self.info.pack(padx=28, pady=(0, 8), anchor="w")
        self._update_info()

        # --- new admin fields ---
        ctk.CTkLabel(frame, text="New admin email", font=FONTS.small, text_color=MUTED).pack(
            padx=28, anchor="w")
        self.email_e = entry(frame, placeholder="admin@example.com")
        self.email_e.pack(padx=28, pady=(2, 10), fill="x")

        ctk.CTkLabel(frame, text="Password", font=FONTS.small, text_color=MUTED).pack(
            padx=28, anchor="w")
        pw_row = ctk.CTkFrame(frame, fg_color="transparent")
        pw_row.pack(padx=28, pady=(2, 10), fill="x")
        self.pw_e = entry(pw_row, placeholder="Password", show="*")
        self.pw_e.pack(side="left", fill="x", expand=True)
        self._pw_eye = ctk.CTkButton(pw_row, text="👁", width=36, height=42,
                                     fg_color="transparent", hover_color=SURFACE_ALT,
                                     text_color=TEXT, corner_radius=10,
                                     command=lambda: self._toggle_pw(self.pw_e, self._pw_eye))
        self._pw_eye.pack(side="right", padx=(4, 0))

        ctk.CTkLabel(frame, text="Confirm password", font=FONTS.small, text_color=MUTED).pack(
            padx=28, anchor="w")
        pw2_row = ctk.CTkFrame(frame, fg_color="transparent")
        pw2_row.pack(padx=28, pady=(2, 16), fill="x")
        self.pw2_e = entry(pw2_row, placeholder="Confirm", show="*")
        self.pw2_e.pack(side="left", fill="x", expand=True)
        self._pw2_eye = ctk.CTkButton(pw2_row, text="👁", width=36, height=42,
                                      fg_color="transparent", hover_color=SURFACE_ALT,
                                      text_color=TEXT, corner_radius=10,
                                      command=lambda: self._toggle_pw(self.pw2_e, self._pw2_eye))
        self._pw2_eye.pack(side="right", padx=(4, 0))

        # --- existing admin (shown only when an admin already exists) ---
        self.existing_box = ctk.CTkFrame(frame, fg_color="transparent")
        self.existing_box.pack(padx=28, pady=(0, 8), fill="x")

        ctk.CTkLabel(self.existing_box, text="Existing admin email (to authorize)",
                     font=FONTS.small, text_color=MUTED).pack(anchor="w")
        self.exist_email_e = entry(self.existing_box, placeholder="existing admin email")
        self.exist_email_e.pack(pady=(2, 6), fill="x")

        ctk.CTkLabel(self.existing_box, text="Existing admin password",
                     font=FONTS.small, text_color=MUTED).pack(anchor="w")
        exist_pw_row = ctk.CTkFrame(self.existing_box, fg_color="transparent")
        exist_pw_row.pack(pady=(2, 12), fill="x")
        self.exist_pw_e = entry(exist_pw_row, placeholder="password", show="*")
        self.exist_pw_e.pack(side="left", fill="x", expand=True)
        self._exist_pw_eye = ctk.CTkButton(exist_pw_row, text="👁", width=36, height=42,
                                           fg_color="transparent", hover_color=SURFACE_ALT,
                                           text_color=TEXT, corner_radius=10,
                                           command=lambda: self._toggle_pw(self.exist_pw_e, self._exist_pw_eye))
        self._exist_pw_eye.pack(side="right", padx=(4, 0))

        self._refresh_existing_visibility()

        self.status = ctk.CTkLabel(frame, text="", font=FONTS.small, text_color=MUTED)
        self.status.pack(padx=28, pady=(0, 8), anchor="w")

        btn_row = ctk.CTkFrame(frame, fg_color="transparent")
        btn_row.pack(padx=28, pady=(4, 24), fill="x")
        button(btn_row, text="Create user", command=self._create, kind="primary").pack(
            side="left", expand=True, fill="x", padx=(0, 6))

    pass

    def _has_admin(self):
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            row = conn.execute("SELECT 1 FROM users WHERE role='admin' LIMIT 1").fetchone()
            conn.close()
            return bool(row)
        except Exception:
            return False

    def _toggle_pw(self, entry_widget, btn):
        if entry_widget.cget("show") == "*":
            entry_widget.configure(show="")
            btn.configure(text="🙈")
        else:
            entry_widget.configure(show="*")
            btn.configure(text="👁")

    def _update_info(self):
        if self._has_admin():
            self.info.configure(
                text="An admin already exists. To create another, enter an existing admin's credentials below.")
        else:
            self.info.configure(text="No admin exists yet. This will create the FIRST admin.")

    def _refresh_existing_visibility(self):
        if self._has_admin():
            self.existing_box.pack(padx=28, pady=(0, 8), fill="x")
        else:
            self.existing_box.pack_forget()

    def _create(self):
        email = self.email_e.get().strip()
        pw = self.pw_e.get()
        pw2 = self.pw2_e.get()
        role = "admin"

        if not email or not pw:
            self.status.configure(text="Email and password are required.", text_color=DANGER)
            return
        if pw != pw2:
            self.status.configure(text="Passwords do not match.", text_color=DANGER)
            return

        # Bootstrap path: no admin exists yet.
        if not self._has_admin():
            try:
                self.auth.create_initial_admin(email, pw)
            except ValidationError as exc:
                self.status.configure(text=str(exc), text_color=DANGER)
                return
            self.status.configure(text="Initial admin created: " + email, text_color=SUCCESS)
            self._refresh_existing_visibility()
            self._update_info()
            return

        # Otherwise authorize via an existing admin.
        exist_email = self.exist_email_e.get().strip()
        exist_pw = self.exist_pw_e.get()
        if not exist_email or not exist_pw:
            self.status.configure(text="Existing admin credentials required.", text_color=DANGER)
            return
        try:
            acting = self.auth.login(exist_email, exist_pw)
        except ValidationError as exc:
            self.status.configure(text=str(exc), text_color=DANGER)
            return
        if acting.role != "admin":
            self.status.configure(text="That account is not an admin.", text_color=DANGER)
            return
        try:
            self.auth.create_user(acting, email, pw, role)
        except ValidationError as exc:
            self.status.configure(text=str(exc), text_color=DANGER)
            return
        self.status.configure(text="New admin created: " + email, text_color=SUCCESS)
        self._update_info()
        # clear fields
        self.email_e.delete(0, "end")
        self.pw_e.delete(0, "end")
        self.pw2_e.delete(0, "end")


def main():
    app = CreateAdminApp()
    app.mainloop()


if __name__ == "__main__":
    main()
