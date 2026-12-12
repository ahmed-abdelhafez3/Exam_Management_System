"""Shared helpers for the student GUI: dialogs, error popups, layout helpers."""
from __future__ import annotations

import customtkinter as ctk

from student_theme import FONTS, BG, SURFACE, TEXT, MUTED, DANGER, DANGER_HOVER, ON_DANGER, BORDER, ACCENT

def _ensure_fonts():
    if not hasattr(FONTS, "heading"):
        try:
            FONTS.setup()
        except Exception:
            pass


def center_window(win, width=None, height=None):
    win.update_idletasks()
    if width is None:
        width = win.winfo_width()
    if height is None:
        height = win.winfo_height()
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    x = max(0, (sw - width) // 2)
    y = max(0, (sh - height) // 2)
    win.geometry(f"{width}x{height}+{x}+{y}")


def show_error(parent, title="Something went wrong", message=""):
    _ensure_fonts()
    """Modal error popup themed to match the app."""
    try:
        master = parent.winfo_toplevel()
    except Exception:
        master = parent
    dlg = ctk.CTkToplevel(master)
    dlg.title(title)
    try:
        dlg.transient(parent.winfo_toplevel())
    except Exception:
        dlg.transient(parent)
    dlg.resizable(False, False)
    dlg.configure(fg_color=BG)

    frame = ctk.CTkFrame(dlg, fg_color=SURFACE, corner_radius=16, border_width=1, border_color=BORDER)
    frame.pack(padx=24, pady=24, fill="both", expand=True)

    ctk.CTkLabel(frame, text=title, font=FONTS.heading, text_color=DANGER).pack(padx=24, pady=(20, 6), anchor="w")
    lbl = ctk.CTkLabel(frame, text=message, font=FONTS.body, text_color=TEXT, wraplength=360, justify="left")
    lbl.pack(padx=24, pady=(0, 16), anchor="w")

    btn = ctk.CTkButton(frame, text="OK", command=dlg.destroy, fg_color=DANGER, hover_color=DANGER_HOVER,
                        text_color=ON_DANGER, corner_radius=10, height=38, font=FONTS.body_bold, width=120)
    btn.pack(padx=24, pady=(0, 20), anchor="e")
    btn.focus_set()

    dlg.bind("<Return>", lambda _e: dlg.destroy())
    dlg.bind("<Escape>", lambda _e: dlg.destroy())
    center_window(dlg, 420, 200)
    try:
        dlg.lift()
        dlg.focus_force()
    except Exception:
        pass
    try:
        parent.winfo_toplevel().wait_window(dlg)
    except Exception:
        parent.wait_window(dlg)


def confirm(parent, title="Please confirm", message="", ok_text="Confirm", cancel_text="Cancel", danger=False):
    """Modal yes/no dialog. Returns True if confirmed."""
    _ensure_fonts()
    result = {"value": False}

    try:
        master = parent.winfo_toplevel()
    except Exception:
        master = parent
    dlg = ctk.CTkToplevel(master)
    dlg.title(title)
    try:
        dlg.transient(parent.winfo_toplevel())
    except Exception:
        dlg.transient(parent)
    dlg.resizable(False, False)
    dlg.configure(fg_color=BG)

    frame = ctk.CTkFrame(dlg, fg_color=SURFACE, corner_radius=16, border_width=1, border_color=BORDER)
    frame.pack(padx=24, pady=24, fill="both", expand=True)

    ctk.CTkLabel(frame, text=title, font=FONTS.heading, text_color=TEXT).pack(padx=24, pady=(20, 6), anchor="w")
    lbl = ctk.CTkLabel(frame, text=message, font=FONTS.body, text_color=MUTED, wraplength=380, justify="left")
    lbl.pack(padx=24, pady=(0, 20), anchor="w")

    btn_row = ctk.CTkFrame(frame, fg_color="transparent")
    btn_row.pack(padx=24, pady=(0, 20), fill="x")

    def do_ok():
        result["value"] = True
        dlg.destroy()

    def do_cancel():
        dlg.destroy()

    cancel_btn = ctk.CTkButton(btn_row, text=cancel_text, command=do_cancel,
                               fg_color="transparent", hover_color=SURFACE, text_color=TEXT,
                               border_width=1, border_color=BORDER, corner_radius=10, height=38,
                               font=FONTS.body_bold)
    cancel_btn.pack(side="left", expand=True, fill="x", padx=(0, 6))

    color = DANGER if danger else None
    # primary accent
    from student_theme import ACCENT, ACCENT_HOVER, ON_ACCENT
    ok_btn = ctk.CTkButton(btn_row, text=ok_text, command=do_ok,
                           fg_color=(DANGER if danger else ACCENT),
                           hover_color=(DANGER_HOVER if danger else ACCENT_HOVER),
                           text_color=ON_DANGER if danger else ON_ACCENT,
                           corner_radius=10, height=38, font=FONTS.body_bold)
    ok_btn.pack(side="right", expand=True, fill="x", padx=(6, 0))

    dlg.bind("<Escape>", lambda _e: do_cancel())
    center_window(dlg, 440, 220)
    try:
        dlg.lift()
        dlg.focus_force()
    except Exception:
        pass
    # grab_set can block event processing in some Tk builds; use a safer
    # grab that is released automatically and does not stall after() callbacks.
    try:
        dlg.grab_set()
    except Exception:
        pass
    try:
        parent.winfo_toplevel().wait_window(dlg)
    except Exception:
        parent.wait_window(dlg)
    try:
        dlg.grab_release()
    except Exception:
        pass
    return result["value"]


def disable_children(widget):
    for child in widget.winfo_children():
        try:
            child.configure(state="disabled")
        except Exception:
            pass
        disable_children(child)
