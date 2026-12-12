"""Login screen."""
from __future__ import annotations

import customtkinter as ctk

from student_theme import (setup, FONTS, BG, SURFACE, SURFACE_ALT, TEXT, MUTED, ACCENT, ACCENT_HOVER,
                          ON_ACCENT, BORDER, DANGER, SUCCESS, entry, button, card, label, mode_switch, auto_wrap)
from ui.common import show_error


class LoginView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller

        # centered card
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        wrapper = ctk.CTkFrame(self, fg_color="transparent")
        wrapper.grid(row=0, column=0)

        self.card = card(wrapper, width=420)
        self.card.pack(padx=24, pady=24)

        _title = ctk.CTkLabel(self.card, text="Exam System", font=FONTS.hero, text_color=ACCENT)
        _title.pack(padx=40, pady=(36, 0))
        sub = ctk.CTkLabel(self.card, text="Sign in to take your exams", font=FONTS.body, text_color=MUTED)
        sub.pack(padx=40, pady=(4, 24))
        auto_wrap(sub, self.card, padding=80)

        self.user_entry = entry(self.card, placeholder="Email or username")
        self.user_entry.pack(padx=40, pady=(0, 12), fill="x")

        pw_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        pw_frame.pack(padx=40, pady=(0, 8), fill="x")
        self.pass_entry = entry(pw_frame, placeholder="Password", show="*")
        self.pass_entry.pack(side="left", fill="x", expand=True)
        self._pw_eye = ctk.CTkButton(pw_frame, text="👁", width=36, height=42,
                                     fg_color="transparent", hover_color=SURFACE_ALT,
                                     text_color=TEXT, corner_radius=10,
                                     command=lambda: self._toggle_pw(self.pass_entry, self._pw_eye))
        self._pw_eye.pack(side="right", padx=(4, 0))

        self.error_lbl = ctk.CTkLabel(self.card, text="", font=FONTS.small, text_color=DANGER)
        self.error_lbl.pack(padx=40, pady=(0, 8), anchor="w")

        self.login_btn = button(self.card, text="Sign in", command=self._login, kind="primary")
        self.login_btn.pack(padx=40, pady=(4, 8), fill="x")

        # Public self-registration is disabled: only admins create accounts.
        #

        hint = ctk.CTkLabel(self.card, text=getattr(self.controller.backend, "demo_hint", ""),
                            font=FONTS.small, text_color=MUTED)
        hint.pack(padx=40, pady=(0, 12))
        auto_wrap(hint, self.card, padding=80)

        switch_row = ctk.CTkFrame(self.card, fg_color="transparent")
        switch_row.pack(padx=40, pady=(0, 24), fill="x")
        mode_switch(switch_row).pack(side="right")

        self.user_entry.bind("<Return>", lambda _e: self.pass_entry.focus())
        self.pass_entry.bind("<Return>", lambda _e: self._login())

    def on_show(self):
        self.error_lbl.configure(text="")
        try:
            self.user_entry.delete(0, "end")
            self.pass_entry.delete(0, "end")
        except Exception:
            pass

    def _login(self):
        username = self.user_entry.get().strip()
        password = self.pass_entry.get()
        if not username or not password:
            self.error_lbl.configure(text="Please enter both username and password.")
            return
        self.login_btn.configure(state="disabled", text="Signing in...")
        self.update_idletasks()
        try:
            student = self.controller.backend.login(username, password)
        except Exception as e:
            msg = getattr(e, "message", None) or str(e)
            self.error_lbl.configure(text=msg)
            try:
                from contract import BackendError
                if isinstance(e, BackendError):
                    show_error(self, "Login failed", msg)
            except Exception:
                pass
        else:
            self.controller.on_login(student)
        finally:
            self.login_btn.configure(state="normal", text="Sign in")

    def _toggle_pw(self, entry_widget, btn):
        if entry_widget.cget("show") == "*":
            entry_widget.configure(show="")
            btn.configure(text="🙈")
        else:
            entry_widget.configure(show="*")
            btn.configure(text="👁")
