"""Main application controller: owns the backend, student session, and view switching."""
from __future__ import annotations

import customtkinter as ctk

from student_theme import setup, FONTS, BG, SURFACE, TEXT, MUTED, ACCENT
from ui.common import show_error


class App(ctk.CTk):
    def __init__(self, backend):
        super().__init__()
        self.backend = backend
        self.student = None
        self.session = None  # current ExamSession
        self.current_result = None
        self.current_exam_id = None

        setup(self)
        self.title("Exam Management System - Student")
        self.geometry("1080x720")
        self.minsize(820, 560)

        # container for views
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(fill="both", expand=True)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self.views = {}
        # lazy imports to avoid circular
        from ui.login_view import LoginView
        from ui.student_dashboard import StudentDashboard
        from ui.exam_runner_view import ExamRunnerView
        from ui.result_view import ResultView

        self.views["login"] = LoginView(self.container, self)
        self.views["dashboard"] = StudentDashboard(self.container, self)
        self.views["exam"] = ExamRunnerView(self.container, self)
        self.views["result"] = ResultView(self.container, self)

        for v in self.views.values():
            v.grid(row=0, column=0, sticky="nsew")

        self.show("login")

    def show(self, name):
        self.current_view = name
        view = self.views[name]
        view.tkraise()
        if hasattr(view, "on_show"):
            view.on_show()

    def rebuild_current(self):
        # recreate the current view so translated strings take effect
        name = getattr(self, "current_view", "login")
        old = self.views.get(name)
        if old is not None:
            old.destroy()
        # re-import
        if name == "login":
            from ui.login_view import LoginView
            new = LoginView(self.container, self)
        elif name == "dashboard":
            from ui.student_dashboard import StudentDashboard
            new = StudentDashboard(self.container, self)
        elif name == "exam":
            from ui.exam_runner_view import ExamRunnerView
            new = ExamRunnerView(self.container, self)
        elif name == "result":
            from ui.result_view import ResultView
            new = ResultView(self.container, self)
        else:
            return
        new.grid(row=0, column=0, sticky="nsew")
        self.views[name] = new
        new.tkraise()
        if hasattr(new, "on_show"):
            new.on_show()

    def on_login(self, student):
        self.student = student
        self.session = None
        self.show("dashboard")

    def logout(self):
        self.student = None
        self.session = None
        self.show("login")

    def start_exam(self, exam_id):
        try:
            self.session = self.backend.start_exam(self.student.id, exam_id)
        except Exception as e:
            self.session = None
            msg = getattr(e, "message", str(e))
            # If the student already completed this exam, just show the result.
            if "already completed" in msg.lower() or "already submitted" in msg.lower():
                self.view_result(exam_id)
                return
            show_error(self, "Could not start exam", msg)
            return
        self.current_exam_id = exam_id
        self.show("exam")

    def resume_exam(self, exam_id):
        # start_exam resumes if in progress per contract (mock does). For safety call start_exam.
        self.start_exam(exam_id)

    def view_result(self, exam_id):
        try:
            res = self.backend.get_result(self.student.id, exam_id)
        except Exception as e:
            show_error(self, "Could not load result", getattr(e, "message", str(e)))
            return
        if res is None:
            # maybe exam not done; try start? no
            show_error(self, "No result yet", "This exam has no submitted result.")
            return
        self.current_result = res
        self.current_exam_id = exam_id
        self.show("result")

    def handle_backend_error(self, exc, title="Error"):
        show_error(self, title, getattr(exc, "message", str(exc)))
