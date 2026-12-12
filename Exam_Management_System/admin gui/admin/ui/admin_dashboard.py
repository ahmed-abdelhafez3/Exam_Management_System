"""Admin dashboard: exam list plus navigation to the builder and inspector."""
from tkinter import messagebox

import customtkinter as ctk

from db.database import ValidationError
from ui.attempt_inspector_view import AttemptInspectorView
from ui.exam_builder_view import ExamBuilderView


class DashboardView(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        try:
            from student_theme import FONTS, ACCENT
            _f, _c = FONTS.title, ACCENT
        except Exception:
            _f, _c = ctk.CTkFont(size=22, weight="bold"), None
        ctk.CTkLabel(header, text="Admin Dashboard", font=_f,
                     text_color=_c if _c else None).pack(side="left")
        ctk.CTkButton(header, text="+ New exam",
                      command=lambda: app.show_builder(None)).pack(side="right")
        ctk.CTkButton(header, text="Students",
                      command=self.manage_users).pack(side="right", padx=8)
        ctk.CTkButton(header, text="Attempts",
                      command=app.show_attempts).pack(side="right", padx=8)

        self.list_frame = ctk.CTkScrollableFrame(self)
        self.list_frame.grid(row=1, column=0, sticky="nsew")
        self.list_frame.grid_columnconfigure(0, weight=1)
        self.refresh()

    def refresh(self):
        for child in self.list_frame.winfo_children():
            child.destroy()
        exams = self.app.db.list_exams()
        if not exams:
            ctk.CTkLabel(self.list_frame, text="No exams yet. Create your first one.").grid(pady=30)
        for row, exam in enumerate(exams):
            card = ctk.CTkFrame(self.list_frame)
            card.grid(row=row, column=0, sticky="ew", pady=4, padx=4)
            card.grid_columnconfigure(0, weight=1)
            status = "Published" if exam["is_published"] else "Draft"
            ctk.CTkLabel(card, text=exam["title"], anchor="w",
                         font=ctk.CTkFont(size=15, weight="bold")).grid(
                row=0, column=0, sticky="ew", padx=12, pady=(8, 0))
            summary = (f"{status}  •  {exam['question_count']} questions  •  "
                       f"{exam['total_points']} points  •  {exam['duration_minutes']} min  •  "
                       f"{exam['attempt_count']} attempts")
            ctk.CTkLabel(card, text=summary, anchor="w").grid(
                row=1, column=0, sticky="ew", padx=12, pady=(0, 8))
            ctk.CTkButton(card, text="Open", width=80,
                          command=lambda i=exam["id"]: self.app.show_builder(i)).grid(
                row=0, column=1, rowspan=2, padx=4)
            ctk.CTkButton(card, text="Delete", width=80, fg_color="#b3261e",
                          hover_color="#8c1d18",
                          command=lambda i=exam["id"]: self.delete(i)).grid(
                row=0, column=2, rowspan=2, padx=(4, 12))

    def delete(self, exam_id):
        exam = self.app.db.get_exam(exam_id)
        has_attempts = self.app.db._has_attempts(exam_id)
        msg = "Delete this exam and its questions?"
        if has_attempts:
            msg = ("This exam has attempts. Deleting it will also remove all "
                   "student attempts and answers.\n\nDelete anyway?")
        if not messagebox.askyesno("Delete exam", msg):
            return
        try:
            self.app.db.delete_exam(exam_id)
        except ValidationError as error:
            messagebox.showerror("Cannot delete", str(error))
        self.refresh()


    def manage_users(self):
        import customtkinter as ctk
        from auth.auth_service import AuthService, ValidationError
        from auth.auth_repo import UserRepository

        db_path = self.app.db_path or "exam.db"
        auth = AuthService(UserRepository(db_path))
        acting = self.app.admin_user

        dlg = ctk.CTkToplevel(self.app.winfo_toplevel())
        dlg.title("Manage Users")
        dlg.geometry("460x720")
        dlg.resizable(True, True)
        dlg.minsize(420, 560)
        try:
            dlg.transient(self.app.winfo_toplevel())
        except Exception:
            pass

        try:
            import sys, os
            root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            if root_dir not in sys.path:
                sys.path.insert(0, root_dir)
            from student_theme import (SURFACE, TEXT, MUTED, ACCENT, BORDER, SUCCESS, DANGER, FONTS)
            _themed = True
        except Exception:
            SURFACE = TEXT = MUTED = ACCENT = BORDER = SUCCESS = DANGER = None
            FONTS = None
            _themed = False
        if _themed:
            frame = ctk.CTkFrame(dlg, fg_color=SURFACE, corner_radius=16, border_width=1, border_color=BORDER)
        else:
            frame = ctk.CTkFrame(dlg)
        frame.pack(padx=20, pady=20, fill="both", expand=True)

        ctk.CTkLabel(frame, text="Manage Users",
                     font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(12, 8))

        if acting is None:
            ctk.CTkLabel(frame, text="Admin email").pack(anchor="w", padx=12)
            ae = ctk.CTkEntry(frame, width=320)
            ae.pack(padx=12, pady=2)
            ctk.CTkLabel(frame, text="Admin password").pack(anchor="w", padx=12)
            ap = ctk.CTkEntry(frame, show="*", width=320)
            ap.pack(padx=12, pady=2)
        else:
            ae = None
            ap = None
            ctk.CTkLabel(frame, text="Logged in as: " + str(getattr(acting, "email", "")),
                         font=ctk.CTkFont(size=12)).pack(pady=4)

        # --- list of existing users with delete buttons ---
        ctk.CTkLabel(frame, text="Existing users", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=12, pady=(12, 4))
        users_frame = ctk.CTkScrollableFrame(frame, height=120)
        users_frame.pack(padx=12, pady=4, fill="x")

        status = ctk.CTkLabel(frame, text="", text_color="#d93025")
        status.pack(pady=4)

        def refresh_users():
            for w in users_frame.winfo_children():
                w.destroy()
            try:
                import sqlite3
                conn = sqlite3.connect(db_path)
                rows = conn.execute("SELECT email, role FROM users ORDER BY id").fetchall()
                conn.close()
            except Exception as e:
                status.configure(text=str(e))
                return
            for email, role in rows:
                rowf = ctk.CTkFrame(users_frame, fg_color="transparent")
                rowf.pack(fill="x", pady=2)
                ctk.CTkLabel(rowf, text=f"{email}  ({role})", anchor="w").pack(side="left")
                def make_delete(e=email):
                    def do():
                        if acting is None:
                            try:
                                acting_local = auth.login(ae.get().strip(), ap.get())
                            except ValidationError as exc:
                                status.configure(text=str(exc))
                                return
                            if getattr(acting_local, "role", None) != "admin":
                                status.configure(text="Not an admin account.")
                                return
                        else:
                            acting_local = acting
                        try:
                            auth.delete_user(acting_local, e)
                        except ValidationError as exc:
                            status.configure(text=str(exc))
                            return
                        status.configure(text="Deleted: " + e, text_color="#188038")
                        refresh_users()
                    return do
                ctk.CTkButton(rowf, text="Delete", width=70, fg_color="#b3261e",
                              hover_color="#8c1d18", command=make_delete(email)).pack(side="right")

        refresh_users()

        # --- create student section ---
        ctk.CTkLabel(frame, text="Create student", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=12, pady=(12, 4))
        ctk.CTkLabel(frame, text="Email").pack(anchor="w", padx=12)
        ne = ctk.CTkEntry(frame, width=320)
        ne.pack(padx=12, pady=2)
        ctk.CTkLabel(frame, text="Password").pack(anchor="w", padx=12)
        np_ = ctk.CTkEntry(frame, show="*", width=320)
        np_.pack(padx=12, pady=2)

        def create():
            email = ne.get().strip()
            pw = np_.get()
            if not email or not pw:
                status.configure(text="Email and password required.")
                return
            if acting is None:
                try:
                    acting_local = auth.login(ae.get().strip(), ap.get())
                except ValidationError as exc:
                    status.configure(text=str(exc))
                    return
                if getattr(acting_local, "role", None) != "admin":
                    status.configure(text="Not an admin account.")
                    return
            else:
                acting_local = acting
            try:
                auth.create_user(acting_local, email, pw, "student")
            except ValidationError as exc:
                status.configure(text=str(exc))
                return
            status.configure(text="Created student: " + email, text_color="#188038")
            ne.delete(0, "end")
            np_.delete(0, "end")
            refresh_users()

        ctk.CTkButton(frame, text="Create student", command=create).pack(pady=8)

        try:
            dlg.lift()
            dlg.focus_force()
        except Exception:
            pass
        self.app.winfo_toplevel().wait_window(dlg)


class AdminApp(ctk.CTk):
    def __init__(self, db, admin_user=None, db_path=None):
        super().__init__()
        self.db = db
        self.admin_user = admin_user
        self.db_path = db_path
        # Apply shared theme if available (cool, comfy palette).
        try:
            import sys, os
            root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            if root_dir not in sys.path:
                sys.path.insert(0, root_dir)
            from student_theme import setup as _setup, FONTS as _F
            _setup(self)
            self._fonts = _F
        except Exception:
            self._fonts = None
            ctk.set_appearance_mode("dark")
        self.title("Exam Admin")
        self.geometry("1100x720")
        self.minsize(900, 600)
        self.view = None
        self.show_dashboard()

    def _show(self, view_class, *args):
        new_view = view_class(self, self, *args)
        if self.view is not None:
            self.view.destroy()
        self.view = new_view
        self.view.pack(fill="both", expand=True, padx=16, pady=16)

    def show_dashboard(self):
        self._show(DashboardView)

    def show_builder(self, exam_id):
        self._show(ExamBuilderView, exam_id)

    def show_attempts(self):
        self._show(AttemptInspectorView)
