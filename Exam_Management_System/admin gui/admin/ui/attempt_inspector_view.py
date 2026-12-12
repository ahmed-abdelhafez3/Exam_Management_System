"""Read-only inspector for attempt scores, status, time and answers."""
from tkinter import ttk

import customtkinter as ctk

from db.database import format_duration, format_local_time

STATUS_TEXT = {"in_progress": "In progress", "submitted": "Submitted"}


def score_text(attempt):
    if attempt["score"] is None:
        return "—"
    return f"{attempt['score']} / {attempt['max_score']}"


class AttemptInspectorView(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.db = app.db
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkButton(header, text="← Dashboard", width=110,
                      command=app.show_dashboard).pack(side="left")
        ctk.CTkLabel(header, text="Attempt Inspector",
                     font=ctk.CTkFont(size=22, weight="bold")).pack(side="left", padx=14)
        ctk.CTkButton(header, text="Refresh", width=90, command=self.refresh).pack(side="right")
        # Keys include the ID so exams with the same title stay distinct.
        self.exam_filter = {"All exams": None}
        for exam in self.db.list_exams():
            self.exam_filter[f"{exam['title']} (#{exam['id']})"] = exam["id"]
        self.filter_menu = ctk.CTkOptionMenu(header, values=list(self.exam_filter),
                                             command=lambda _: self.refresh())
        self.filter_menu.pack(side="right", padx=8)

        style = ttk.Style(self)
        style.configure("Treeview", rowheight=26)
        columns = {"student": ("Student", 160), "exam": ("Exam", 220),
                   "status": ("Status", 100), "score": ("Score", 80),
                   "started": ("Started", 140), "taken": ("Time taken", 90)}
        table = ctk.CTkFrame(self)
        table.grid(row=1, column=0, sticky="nsew")
        self.tree = ttk.Treeview(table, columns=list(columns), show="headings",
                                 selectmode="browse", height=8)
        for key, (label, width) in columns.items():
            self.tree.heading(key, text=label, anchor="w")
            self.tree.column(key, width=width, anchor="w")
        scrollbar = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.show_details)

        self.details_box = ctk.CTkTextbox(self, wrap="word")
        self.details_box.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        attempts = self.db.list_attempts(self.exam_filter[self.filter_menu.get()])
        for a in attempts:
            self.tree.insert("", "end", iid=str(a["id"]), values=(
                a["student_name"], a["exam_title"], STATUS_TEXT[a["status"]], score_text(a),
                format_local_time(a["started_at"]),
                format_duration(a["started_at"], a["submitted_at"])))
        self._set_details("Select an attempt to see its answers." if attempts
                          else "No attempts to show.")

    def show_details(self, _event=None):
        selected = self.tree.selection()
        if not selected:
            return
        attempt = self.db.get_attempt(int(selected[0]))
        lines = [f"{attempt['student_name']} — {attempt['exam_title']}",
                 f"Status: {STATUS_TEXT[attempt['status']]}    Score: {score_text(attempt)}",
                 f"Started: {format_local_time(attempt['started_at'])}    "
                 f"Submitted: {format_local_time(attempt['submitted_at'])}    "
                 f"Time taken: {format_duration(attempt['started_at'], attempt['submitted_at'])}",
                 ""]
        for number, item in enumerate(self.db.attempt_details(attempt["id"]), 1):
            if item["earned"] is None:
                result = "not submitted yet"
            else:
                result = f"{item['earned']} / {item['points']} points"
            missing = "No answer" if attempt["status"] == "submitted" else "—"
            lines += [f"{number}. {item['question']}  [{result}]",
                      f"    Student answer: {item['chosen'] or missing}",
                      f"    Correct answer: {item['correct']}", ""]
        self._set_details("\n".join(lines))

    def _set_details(self, text):
        self.details_box.configure(state="normal")
        self.details_box.delete("1.0", "end")
        self.details_box.insert("1.0", text)
        self.details_box.configure(state="disabled")
