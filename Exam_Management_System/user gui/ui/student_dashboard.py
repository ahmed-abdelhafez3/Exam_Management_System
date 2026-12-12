"""Student dashboard: list of available exams."""
from __future__ import annotations

import customtkinter as ctk

from student_theme import (FONTS, BG, SURFACE, SURFACE_ALT, TEXT, MUTED, ACCENT, ACCENT_HOVER,
                          ON_ACCENT, BORDER, SUCCESS, WARNING, DANGER, button, card, label, chip,
                          auto_wrap)
from ui.common import show_error


STATUS_COLORS = {
    "available": "accent",
    "in_progress": "warning",
    "done": "success",
}

STATUS_TEXT = {
    "available": "Available",
    "in_progress": "In progress",
    "done": "Completed",
}


class StudentDashboard(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        header.grid_columnconfigure(0, weight=1)

        self.greeting = ctk.CTkLabel(header, text="Your exams", font=FONTS.title, text_color=TEXT)
        self.greeting.grid(row=0, column=0, sticky="w")

        self.subtitle = ctk.CTkLabel(header, text="Pick an exam to start or resume.", font=FONTS.small, text_color=MUTED)
        self.subtitle.grid(row=1, column=0, sticky="w", pady=(2, 0))

        btn_row = ctk.CTkFrame(header, fg_color="transparent")
        btn_row.grid(row=0, column=1, rowspan=2, sticky="e")
        button(btn_row, text="Refresh", command=self.refresh, kind="ghost", width=100).pack(side="left", padx=(0, 8))
        button(btn_row, text="Log out", command=self.controller.logout, kind="secondary", width=100).pack(side="left")

        # scrollable list
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=24, pady=(8, 24))
        self.scroll.grid_columnconfigure(0, weight=1)

        self.empty_lbl = None

    def on_show(self):
        if self.controller.student:
            self.greeting.configure(text=f"Hi, {self.controller.student.name}")
            self.subtitle.configure(text="Pick an exam to start or resume.")
        self.refresh()

    def refresh(self):
        for w in self.scroll.winfo_children():
            w.destroy()
        try:
            exams = self.controller.backend.list_exams(self.controller.student.id)
        except Exception as e:
            show_error(self, "Could not load exams", str(e))
            return
        if not exams:
            lbl = ctk.CTkLabel(self.scroll, text="No exams available yet.", font=FONTS.body, text_color=MUTED)
            lbl.grid(row=0, column=0, pady=40)
            return
        for i, exam in enumerate(exams):
            self._exam_card(i, exam)

    def _exam_card(self, row, exam):
        c = card(self.scroll)
        c.grid(row=row, column=0, sticky="ew", pady=8)
        c.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(c, text=exam.title, font=FONTS.heading, text_color=TEXT)
        title.grid(row=0, column=0, sticky="w", padx=20, pady=(16, 2))

        subject = ctk.CTkLabel(c, text=exam.subject, font=FONTS.small, text_color=MUTED)
        subject.grid(row=1, column=0, sticky="w", padx=20)

        chips = ctk.CTkFrame(c, fg_color="transparent")
        chips.grid(row=2, column=0, sticky="w", padx=20, pady=(10, 12))
        chip(chips, f"{exam.duration_minutes} min", "muted").pack(side="left", padx=(0, 6))
        chip(chips, f"{exam.question_count} questions", "muted").pack(side="left", padx=(0, 6))
        chip(chips, STATUS_TEXT.get(exam.status, exam.status), STATUS_COLORS.get(exam.status, "muted")).pack(side="left")

        if exam.status == "done" and exam.score_percent is not None:
            score_chip = chip(chips, f"Score: {exam.score_percent:.0f}%", "success" if exam.score_percent >= 60 else "danger")
            score_chip.pack(side="left", padx=(6, 0))

        # action button
        if exam.status == "available":
            btn = button(c, text="Start exam", command=lambda eid=exam.id: self.controller.start_exam(eid), kind="primary")
        elif exam.status == "in_progress":
            btn = button(c, text="Resume", command=lambda eid=exam.id: self.controller.start_exam(eid), kind="primary")
        else:
            btn = button(c, text="View result", command=lambda eid=exam.id: self.controller.view_result(eid), kind="secondary")
        btn.grid(row=0, column=1, rowspan=3, padx=20, pady=16, sticky="e")
