from __future__ import annotations

from tkinter import font as tkfont

import customtkinter as ctk

#            light        dark
BG =        ("#EEF1F0", "#1A1F27")   # window background
SURFACE =   ("#F8FAF9", "#222934")   # cards
SURFACE_ALT = ("#E1E7E5", "#2C3543") # chips, inactive buttons, selected rows
BORDER =    ("#CBD3D0", "#3A4659")
TEXT =      ("#27303A", "#E2E7ED")
MUTED =     ("#5F6B76", "#9AA6B6")
ACCENT =    ("#3F7C80", "#6FB4B1")
ACCENT_HOVER = ("#33666A", "#86C6C3")
ON_ACCENT = ("#FFFFFF", "#11262A")
SUCCESS =   ("#357455", "#8CCBA2")
WARNING =   ("#9A6A1C", "#E6BA72")
DANGER =    ("#B04E55", "#E8909A")
DANGER_HOVER = ("#97404A", "#EFA7AF")
ON_DANGER = ("#FFFFFF", "#2B1519")


class _Fonts:
    """Created after the window exists (Tk can't make fonts before that)."""

    def setup(self) -> None:
        have = set(tkfont.families())
        
        base = next((f for f in ("Noto Sans Arabic UI", "Noto Sans Arabic", "Noto Kufi Arabic",
                                 "Segoe UI", "Tahoma", "Arial", "Noto Sans", "DejaVu Sans",
                                 "Inter", "SF Pro Text", "Helvetica Neue") if f in have),
                    tkfont.nametofont("TkDefaultFont").actual("family"))
        mono = next((f for f in ("Consolas", "Menlo", "DejaVu Sans Mono") if f in have), base)

        def make(size, weight="normal", family=base):
            return ctk.CTkFont(family=family, size=size, weight=weight)

        self.hero = make(48, "bold")
        self.display = make(30, "bold")
        self.title = make(22, "bold")
        self.heading = make(17, "bold")
        self.question = make(19)
        self.body = make(14)
        self.body_bold = make(14, "bold")
        self.small = make(12)
        self.timer = make(22, "bold", mono)


FONTS = _Fonts()


def setup(root: ctk.CTk) -> None:
    ctk.set_appearance_mode("dark")  
    ctk.set_default_color_theme("blue")
    FONTS.setup()
    root.configure(fg_color=BG)



_BUTTONS = {
    "primary": dict(fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ON_ACCENT),
    "secondary": dict(fg_color=SURFACE_ALT, hover_color=BORDER, text_color=TEXT),
    "ghost": dict(fg_color="transparent", hover_color=SURFACE_ALT, text_color=TEXT,
                  border_width=1, border_color=BORDER),
    "danger": dict(fg_color=DANGER, hover_color=DANGER_HOVER, text_color=ON_DANGER),
}


def button(master, text, command=None, kind="primary", **kw):
    opts = dict(corner_radius=10, height=40, font=FONTS.body_bold, **_BUTTONS[kind])
    opts.update(kw)
    return ctk.CTkButton(master, text=text, command=command, **opts)


def card(master, **kw):
    opts = dict(fg_color=SURFACE, corner_radius=16, border_width=1, border_color=BORDER)
    opts.update(kw)
    return ctk.CTkFrame(master, **opts)


def label(master, text="", style="body", color=TEXT, **kw):
    return ctk.CTkLabel(master, text=text, font=getattr(FONTS, style), text_color=color, **kw)


def chip(master, text, tone="muted"):
    color = {"muted": MUTED, "accent": ACCENT, "success": SUCCESS,
             "warning": WARNING, "danger": DANGER}[tone]
    return ctk.CTkLabel(master, text=f"  {text}  ", font=FONTS.small, text_color=color,
                        fg_color=SURFACE_ALT, corner_radius=10, height=26)


def entry(master, placeholder="", **kw):
    opts = dict(height=42, corner_radius=10, border_width=2, fg_color=BG, border_color=BORDER,
                text_color=TEXT, placeholder_text_color=MUTED, font=FONTS.body,
                placeholder_text=placeholder)
    opts.update(kw)
    box = ctk.CTkEntry(master, **opts)
    box.bind("<FocusIn>", lambda _e: box.configure(border_color=ACCENT))
    box.bind("<FocusOut>", lambda _e: box.configure(border_color=BORDER))
    return box


def mode_switch(master):
    """Light/dark switch. Starts in whatever mode is active."""
    var = ctk.BooleanVar(value=ctk.get_appearance_mode() == "Dark")
    return ctk.CTkSwitch(
        master, text="Dark mode", variable=var, font=FONTS.small, text_color=MUTED,
        command=lambda: ctk.set_appearance_mode("dark" if var.get() else "light"),
        fg_color=BORDER, progress_color=ACCENT, button_color=("#FFFFFF", "#E2E7ED"),
        button_hover_color=("#F0F0F0", "#FFFFFF"))


def auto_wrap(lbl, container, padding=0, min_width=200):
    """Keep a label's wrap width in step with its container so text never clips
    when the window is resized."""
    def on_resize(event):
        scale = getattr(container, "_get_widget_scaling", lambda: 1.0)()
        width = max(min_width, int(event.width / scale) - padding)
        if abs(width - getattr(lbl, "_wrap_width", 0)) > 8:
            lbl._wrap_width = width
            lbl.configure(wraplength=width)

    container.bind("<Configure>", on_resize, add="+")


def fmt_duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
