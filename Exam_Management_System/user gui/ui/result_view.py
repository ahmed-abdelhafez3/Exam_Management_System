"""Result screen: score, review, navigation."""
from __future__ import annotations

import customtkinter as ctk

from student_theme import (FONTS, BG, SURFACE, SURFACE_ALT, TEXT, MUTED, ACCENT, ACCENT_HOVER,
                          ON_ACCENT, BORDER, SUCCESS, WARNING, DANGER, button, card, label, chip,
                          fmt_duration, auto_wrap)
from ui.common import show_error


class ResultView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        header.grid_columnconfigure(0, weight=1)

        self.title_lbl = ctk.CTkLabel(header, text="Result", font=FONTS.title, text_color=TEXT)
        self.title_lbl.grid(row=0, column=0, sticky="w")

        self.exam_lbl = ctk.CTkLabel(header, text="", font=FONTS.body, text_color=MUTED)
        self.exam_lbl.grid(row=1, column=0, sticky="w", pady=(2, 0))

        button(header, text="Back to dashboard", command=self._back, kind="secondary", width=160).grid(row=0, column=1, rowspan=2, sticky="e")

        # scrollable content
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=24, pady=(8, 24))
        self.scroll.grid_columnconfigure(0, weight=1)

        self.summary_card = None
        self.review_frame = None

    def on_show(self):
        res = self.controller.current_result
        if res is None:
            # try loading
            eid = self.controller.current_exam_id
            if eid is not None and self.controller.student is not None:
                try:
                    res = self.controller.backend.get_result(self.controller.student.id, eid)
                except Exception as e:
                    show_error(self, "Could not load result", str(e))
                    return
                self.controller.current_result = res
        if res is None:
            return
        self._render(res)

    def _render(self, res):
        for w in self.scroll.winfo_children():
            w.destroy()

        # summary card
        sc = card(self.scroll)
        sc.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        sc.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(sc, text=res.exam_title, font=FONTS.heading, text_color=TEXT).grid(row=0, column=0, sticky="w", padx=24, pady=(20, 4))

        score_text = f"{res.score:g} / {res.total:g}"
        ctk.CTkLabel(sc, text=score_text, font=FONTS.display, text_color=TEXT).grid(row=1, column=0, sticky="w", padx=24, pady=(4, 0))

        percent_color = SUCCESS if res.passed else DANGER
        ctk.CTkLabel(sc, text=f"{res.percent:.0f}%", font=FONTS.title, text_color=percent_color).grid(row=1, column=1, sticky="e", padx=24, pady=(4, 0))

        # status chip
        status = "PASSED" if res.passed else "FAILED"
        chip(sc, status, "success" if res.passed else "danger").grid(row=2, column=0, sticky="w", padx=24, pady=(8, 4))

        meta = ctk.CTkFrame(sc, fg_color="transparent")
        meta.grid(row=3, column=0, columnspan=2, sticky="w", padx=24, pady=(4, 20))
        chip(meta, f"Time used: {fmt_duration(res.seconds_used)}", "muted").pack(side="left", padx=(0, 6))
        if getattr(res, "auto_submitted", False):
            chip(meta, "Auto-submitted (time up)", "warning").pack(side="left", padx=(0, 6))

        self.exam_lbl.configure(text=res.exam_title)

        # review
        ctk.CTkLabel(self.scroll, text="Review", font=FONTS.heading, text_color=TEXT).grid(row=1, column=0, sticky="w", pady=(8, 8))

        review_container = ctk.CTkFrame(self.scroll, fg_color="transparent")
        review_container.grid(row=2, column=0, sticky="ew")
        review_container.grid_columnconfigure(0, weight=1)

        for i, item in enumerate(res.review):
            self._review_card(review_container, i, item)

    def _review_card(self, parent, idx, item):
        c = card(parent)
        c.grid(row=idx, column=0, sticky="ew", pady=6)
        c.grid_columnconfigure(0, weight=1)

        # question
        q_lbl = ctk.CTkLabel(c, text=f"Q{idx + 1}. {item.question}", font=FONTS.body_bold, text_color=TEXT,
                            wraplength=700, justify="left", anchor="nw")
        q_lbl.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 6))
        auto_wrap(q_lbl, c, padding=40)

        # your answer
        your = item.your_answer if item.your_answer else "-"
        your_color = SUCCESS if item.is_correct else DANGER
        row1 = ctk.CTkFrame(c, fg_color="transparent")
        row1.grid(row=1, column=0, sticky="ew", padx=20, pady=2)
        ctk.CTkLabel(row1, text="Your answer:", font=FONTS.small, text_color=MUTED).pack(side="left")
        ctk.CTkLabel(row1, text=f"  {your}", font=FONTS.body_bold, text_color=your_color).pack(side="left")

        # correct answer
        if item.correct_answer is not None:
            row2 = ctk.CTkFrame(c, fg_color="transparent")
            row2.grid(row=2, column=0, sticky="ew", padx=20, pady=2)
            ctk.CTkLabel(row2, text="Correct answer:", font=FONTS.small, text_color=MUTED).pack(side="left")
            ctk.CTkLabel(row2, text=f"  {item.correct_answer}", font=FONTS.body_bold, text_color=SUCCESS).pack(side="left")

        # points
        pts_text = f"{item.points_earned:g} / {item.points:g} pts"
        chip(c, pts_text, "success" if item.is_correct else "danger").grid(row=3, column=0, sticky="w", padx=20, pady=(6, 14))

    def _back(self):
        self.controller.show("dashboard")
