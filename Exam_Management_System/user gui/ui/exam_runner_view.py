"""Exam runner: question switcher, answer inputs, timer, autosave badge."""
from __future__ import annotations

import customtkinter as ctk

from student_theme import (FONTS, BG, SURFACE, SURFACE_ALT, TEXT, MUTED, ACCENT, ACCENT_HOVER,
                          ON_ACCENT, BORDER, SUCCESS, WARNING, DANGER, DANGER_HOVER, ON_DANGER,
                          button, card, label, chip, entry, fmt_duration, auto_wrap)
from ui.common import show_error, confirm


class ExamRunnerView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller

        self.questions = []
        self.current_index = 0
        self.answers = {}
        self.timer_seconds = 0
        self.timer_job = None
        self._save_job = None
        self.submitted = False
        self.finished = False
        self.switcher_buttons = []

        # grid layout
        self.grid_rowconfigure(0, weight=0)  # top bar
        self.grid_rowconfigure(1, weight=1)  # body
        self.grid_rowconfigure(2, weight=0)  # bottom bar
        self.grid_columnconfigure(0, weight=1)

        # --- top bar ---
        top = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=0, border_width=0)
        top.grid(row=0, column=0, sticky="ew")
        top.grid_columnconfigure(1, weight=1)

        self.title_lbl = ctk.CTkLabel(top, text="", font=FONTS.heading, text_color=TEXT)
        self.title_lbl.grid(row=0, column=0, sticky="w", padx=20, pady=14)

        self.saved_badge = ctk.CTkLabel(top, text="", font=FONTS.small, text_color=SUCCESS,
                                       fg_color="transparent")
        self.saved_badge.grid(row=0, column=2, sticky="e", padx=(0, 12), pady=14)

        self.timer_lbl = ctk.CTkLabel(top, text="00:00", font=FONTS.timer, text_color=TEXT)
        self.timer_lbl.grid(row=0, column=3, sticky="e", padx=20, pady=14)

        # --- body ---
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=20, pady=16)
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=0)

        # question card
        qcard = card(body)
        qcard.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        qcard.grid_rowconfigure(2, weight=1)
        qcard.grid_columnconfigure(0, weight=1)

        self.progress_lbl = ctk.CTkLabel(qcard, text="", font=FONTS.small, text_color=MUTED)
        self.progress_lbl.grid(row=0, column=0, sticky="w", padx=24, pady=(16, 4))

        self.q_text = ctk.CTkLabel(qcard, text="", font=FONTS.question, text_color=TEXT,
                                   wraplength=600, justify="left", anchor="nw")
        self.q_text.grid(row=1, column=0, sticky="ew", padx=24, pady=(4, 12))
        auto_wrap(self.q_text, qcard, padding=48, min_width=300)

        self.answer_scroll = ctk.CTkScrollableFrame(qcard, fg_color="transparent")
        self.answer_scroll.grid(row=2, column=0, sticky="nsew", padx=24, pady=(0, 20))
        self.answer_container = self.answer_scroll

        # switcher panel
        sw_panel = card(body, width=260)
        sw_panel.grid(row=0, column=1, sticky="n", padx=(0, 0))
        sw_panel.grid_propagate(False)
        ctk.CTkLabel(sw_panel, text="Questions", font=FONTS.heading, text_color=TEXT).pack(padx=16, pady=(14, 8), anchor="w")
        self.switcher_grid = ctk.CTkFrame(sw_panel, fg_color="transparent")
        self.switcher_grid.pack(padx=12, pady=(0, 16), fill="both", expand=True)

        # --- bottom bar ---
        bottom = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=0)
        bottom.grid(row=2, column=0, sticky="ew")
        bottom.grid_columnconfigure(1, weight=1)

        self.prev_btn = button(bottom, text="\u2190 Previous", command=self._prev, kind="secondary", width=120)
        self.prev_btn.grid(row=0, column=0, padx=20, pady=12)

        self.next_btn = button(bottom, text="Next \u2192", command=self._next, kind="primary", width=120)
        self.next_btn.grid(row=0, column=2, padx=20, pady=12)

        self.submit_btn = button(bottom, text="Submit exam", command=self._on_submit_click, kind="danger", width=140)
        self.submit_btn.grid(row=0, column=3, padx=(0, 20), pady=12)

    def on_show(self):
        # cancel any leftover timers from a previous run
        if self.timer_job is not None:
            try:
                self.after_cancel(self.timer_job)
            except Exception:
                pass
            self.timer_job = None
        if self._save_job is not None:
            try:
                self.after_cancel(self._save_job)
            except Exception:
                pass
            self._save_job = None

        session = self.controller.session
        if session is None:
            return
        self.questions = list(session.questions)
        self.answers = dict(session.saved_answers or {})
        self.timer_seconds = max(0, int(session.seconds_left))
        self.current_index = 0
        self.submitted = False
        self.finished = False
        self.saved_badge.configure(text="")

        self.title_lbl.configure(text=session.exam.title)

        # build switcher
        for w in self.switcher_grid.winfo_children():
            w.destroy()
        self.switcher_buttons = []
        cols = 5
        for i in range(len(self.questions)):
            btn = ctk.CTkButton(self.switcher_grid, text=str(i + 1), width=42, height=42,
                                corner_radius=8, font=FONTS.body_bold,
                                fg_color=SURFACE_ALT, text_color=TEXT,
                                hover_color=BORDER, border_width=1, border_color=BORDER,
                                command=lambda idx=i: self._jump(idx))
            btn.grid(row=i // cols, column=i % cols, padx=4, pady=4)
            self.switcher_buttons.append(btn)

        self._render_question()
        self._update_switcher()
        self._update_nav()
        self._start_timer()

    def _start_timer(self):
        if self.timer_job is not None:
            self.after_cancel(self.timer_job)
        self._tick()

    def _tick(self):
        if self.finished or self.submitted:
            return
        if self.timer_seconds <= 0:
            self.timer_lbl.configure(text="00:00", text_color=DANGER)
            self._auto_submit()
            return
        self.timer_lbl.configure(text=fmt_duration(self.timer_seconds))
        if self.timer_seconds <= 30:
            self.timer_lbl.configure(text_color=DANGER)
        elif self.timer_seconds <= 120:
            self.timer_lbl.configure(text_color=WARNING)
        else:
            self.timer_lbl.configure(text_color=TEXT)
        self.timer_seconds -= 1
        self.timer_job = self.after(1000, self._tick)

    def _render_question(self):
        for w in self.answer_container.winfo_children():
            w.destroy()
        if not self.questions:
            return
        q = self.questions[self.current_index]
        self.progress_lbl.configure(text=f"Question {self.current_index + 1} of {len(self.questions)}  •  {q.points} pt")
        self.q_text.configure(text=q.text)

        current_val = self.answers.get(q.id)
        if q.kind == "single":
            self._single_var = ctk.StringVar(value="" if current_val is None else str(current_val))
            for i, opt in enumerate(q.options):
                rb = ctk.CTkRadioButton(self.answer_container, text=opt, variable=self._single_var,
                                        value=str(i), font=FONTS.body, text_color=TEXT,
                                        fg_color=ACCENT, hover_color=ACCENT_HOVER, border_color=BORDER,
                                        command=lambda i=i: self._set_answer(q.id, i))
                rb.pack(anchor="w", pady=6, padx=4)
        elif q.kind == "multi":
            self._multi_vars = {}
            selected = set(current_val or [])
            for i, opt in enumerate(q.options):
                var = ctk.BooleanVar(value=i in selected)
                self._multi_vars[i] = var
                cb = ctk.CTkCheckBox(self.answer_container, text=opt, variable=var, font=FONTS.body,
                                     text_color=TEXT, fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                     border_color=BORDER,
                                     command=lambda i=i: self._on_multi_toggle(q.id, i))
                cb.pack(anchor="w", pady=6, padx=4)
        else:  # text
            self._text_entry = entry(self.answer_container, placeholder="Type your answer here...")
            self._text_entry.pack(fill="x", pady=6)
            if isinstance(current_val, str):
                self._text_entry.insert(0, current_val)
            self._text_entry.bind("<KeyRelease>", lambda _e: self._on_text_change(q.id))

        self._update_switcher()
        self._update_nav()

    def _set_answer(self, qid, value):
        self.answers[qid] = value
        self._update_switcher()
        self._schedule_save(qid, value)

    def _on_multi_toggle(self, qid, idx):
        selected = sorted(i for i, v in self._multi_vars.items() if v.get())
        self.answers[qid] = selected
        self._update_switcher()
        self._schedule_save(qid, selected)

    def _on_text_change(self, qid):
        if hasattr(self, "_text_entry"):
            val = self._text_entry.get()
            self.answers[qid] = val
            self._update_switcher()
            self._schedule_save(qid, val)

    def _schedule_save(self, qid, value):
        if self._save_job is not None:
            self.after_cancel(self._save_job)
        self._pending_qid = qid
        self._pending_val = value
        self._save_job = self.after(400, self._flush_pending_save)

    def _flush_pending_save(self):
        self._save_job = None
        qid = getattr(self, "_pending_qid", None)
        if qid is None:
            return
        value = getattr(self, "_pending_val", None)
        self._do_save(qid, value)

    def _flush_save(self):
        if self._save_job is not None:
            self.after_cancel(self._save_job)
            self._save_job = None
        qid = getattr(self, "_pending_qid", None)
        if qid is not None:
            self._do_save(qid, getattr(self, "_pending_val", None))

    def _do_save(self, qid, value):
        if self.submitted or self.finished:
            return
        self.saved_badge.configure(text="Saving...", text_color=MUTED)
        self.update_idletasks()
        try:
            self.controller.backend.save_answer(self.controller.session.session_id, qid, value)
        except Exception as e:
            self.saved_badge.configure(text="Save failed", text_color=DANGER)
            show_error(self, "Could not save answer", str(e))
            return
        self.saved_badge.configure(text="Saved \u2713", text_color=SUCCESS)

    def _jump(self, idx):
        if self.finished or self.submitted:
            return
        # flush current
        self._flush_save()
        self.current_index = idx
        self._render_question()

    def _prev(self):
        if self.current_index > 0:
            self._jump(self.current_index - 1)

    def _next(self):
        if self.current_index < len(self.questions) - 1:
            self._jump(self.current_index + 1)

    def _update_nav(self):
        self.prev_btn.configure(state="normal" if self.current_index > 0 else "disabled")
        self.next_btn.configure(state="normal" if self.current_index < len(self.questions) - 1 else "disabled")

    def _update_switcher(self):
        for i, btn in enumerate(self.switcher_buttons):
            qid = self.questions[i].id
            val = self.answers.get(qid)
            answered = not (val is None or val == "" or val == [])
            current = i == self.current_index
            if current:
                btn.configure(fg_color=ACCENT, text_color=ON_ACCENT, border_width=2, border_color=ACCENT_HOVER)
            elif answered:
                btn.configure(fg_color=SUCCESS, text_color=("#FFFFFF", "#11262A"), border_width=0)
            else:
                btn.configure(fg_color=SURFACE_ALT, text_color=TEXT, border_width=1, border_color=BORDER)

    def _on_submit_click(self):
        if self.submitted or self.finished:
            return
        ok = confirm(self, "Submit exam?", "Once you submit, you can no longer change your answers.\nAre you sure you want to finish?", ok_text="Submit", danger=True)
        if not ok:
            return
        self._submit(auto=False)

    def _submit(self, auto=False):
        if self.submitted:
            return
        session = self.controller.session
        if session is None:
            show_error(self, "Could not submit exam", "No active exam session.")
            return
        self.submitted = True
        self.finished = True
        if self.timer_job is not None:
            try:
                self.after_cancel(self.timer_job)
            except Exception:
                pass
            self.timer_job = None
        self._flush_save()
        # disable
        try:
            self.submit_btn.configure(state="disabled")
            self.prev_btn.configure(state="disabled")
            self.next_btn.configure(state="disabled")
        except Exception:
            pass

        self.saved_badge.configure(text="Submitting...", text_color=MUTED)
        self.update_idletasks()
        try:
            result = self.controller.backend.submit_exam(session.session_id, dict(self.answers), auto=auto)
        except Exception as e:
            msg = str(e)
            # If the attempt is already submitted (e.g. auto-submitted by timer),
            # just show the result instead of an error.
            if "already submitted" in msg.lower() or "already completed" in msg.lower():
                self.submitted = True
                self.finished = True
                if self.timer_job is not None:
                    try:
                        self.after_cancel(self.timer_job)
                    except Exception:
                        pass
                    self.timer_job = None
                if self.controller.session is not None:
                    self.controller.current_exam_id = self.controller.session.exam.id
                self.controller.show("result")
                return
            # Otherwise try to recover by loading any existing result.
            try:
                if self.controller.session is not None:
                    res = self.controller.backend.get_result(
                        self.controller.student.id, self.controller.session.exam.id)
                    if res is not None:
                        self.controller.current_result = res
                        self.controller.current_exam_id = self.controller.session.exam.id
                        self.controller.show("result")
                        return
            except Exception:
                pass
            self.submitted = False
            self.finished = False
            self.saved_badge.configure(text="Submit failed", text_color=DANGER)
            show_error(self, "Could not submit exam", msg)
            return
        self.controller.current_result = result
        self.controller.current_exam_id = session.exam.id
        self.controller.show("result")

    def _auto_submit(self):
        if self.submitted:
            return
        self.saved_badge.configure(text="Time's up - auto submitting", text_color=DANGER)
        self._submit(auto=True)

    def destroy(self):
        if self.timer_job is not None:
            self.after_cancel(self.timer_job)
        if self._save_job is not None:
            self.after_cancel(self._save_job)
        super().destroy()


# Convenience aliases
ExamRunner = ExamRunnerView
