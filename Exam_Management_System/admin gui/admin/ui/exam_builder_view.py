"""Create/edit an exam, manage its questions, and publish it."""
from tkinter import messagebox

import customtkinter as ctk

from db.database import ValidationError

MAX_OPTIONS = 4


class ExamBuilderView(ctk.CTkFrame):
    def __init__(self, master, app, exam_id=None):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.db = app.db
        self.exam_id = exam_id
        self.question_id = None  # None means "adding a new question"
        self.saved_details = ("", "", "30")
        self.clean_question = None

        self.grid_columnconfigure((0, 1), weight=1, uniform="col")
        self.grid_rowconfigure(1, weight=1)
        self._build_header()
        self._build_left()
        self._build_question_form()

        if exam_id is not None:
            exam = self.db.get_exam(exam_id)
            self.title_entry.insert(0, exam["title"])
            self.description_box.insert("1.0", exam["description"])
            self.duration_entry.delete(0, "end")
            self.duration_entry.insert(0, str(exam["duration_minutes"]))
            self.saved_details = self.read_details()
        self.clear_question_form()
        self.refresh()

    # ----- layout -----
    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ctk.CTkButton(header, text="← Dashboard", width=110, command=self.go_back).pack(side="left")
        ctk.CTkLabel(header, text="Exam Builder",
                     font=ctk.CTkFont(size=22, weight="bold")).pack(side="left", padx=14)
        self.publish_button = ctk.CTkButton(header, text="Publish", command=self.toggle_publish)
        self.publish_button.pack(side="right")
        self.state_label = ctk.CTkLabel(header, text="")
        self.state_label.pack(side="right", padx=12)
        self.message_label = ctk.CTkLabel(self, text="", anchor="w", wraplength=1000)
        self.message_label.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))

    def _build_left(self):
        left = ctk.CTkFrame(self)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(7, weight=1)

        ctk.CTkLabel(left, text="Title").grid(row=0, column=0, sticky="w", padx=12, pady=(10, 0))
        self.title_entry = ctk.CTkEntry(left)
        self.title_entry.grid(row=1, column=0, sticky="ew", padx=12)
        ctk.CTkLabel(left, text="Description").grid(row=2, column=0, sticky="w", padx=12)
        self.description_box = ctk.CTkTextbox(left, height=60, border_width=2)
        self.description_box.grid(row=3, column=0, sticky="ew", padx=12)
        ctk.CTkLabel(left, text="Duration (minutes)").grid(row=4, column=0, sticky="w", padx=12)
        self.duration_entry = ctk.CTkEntry(left)
        self.duration_entry.insert(0, "30")
        self.duration_entry.grid(row=5, column=0, sticky="ew", padx=12)
        self.save_exam_button = ctk.CTkButton(left, text="Save exam details",
                                              command=self.save_exam)
        self.save_exam_button.grid(row=6, column=0, sticky="e", padx=12, pady=10)
        self.question_list = ctk.CTkScrollableFrame(left, label_text="Questions")
        self.question_list.grid(row=7, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.question_list.grid_columnconfigure(0, weight=1)

    def _build_question_form(self):
        form = ctk.CTkScrollableFrame(self)
        form.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        form.grid_columnconfigure(1, weight=1)

        self.form_title = ctk.CTkLabel(form, text="", font=ctk.CTkFont(size=16, weight="bold"))
        self.form_title.grid(row=0, column=0, columnspan=2, sticky="w", pady=(4, 6))
        ctk.CTkLabel(form, text="Question text").grid(row=1, column=0, columnspan=2, sticky="w")
        self.question_box = ctk.CTkTextbox(form, height=80, border_width=2)
        self.question_box.grid(row=2, column=0, columnspan=2, sticky="ew")
        ctk.CTkLabel(form, text="Points").grid(row=3, column=0, columnspan=2, sticky="w")
        self.points_entry = ctk.CTkEntry(form, width=100)
        self.points_entry.grid(row=4, column=0, columnspan=2, sticky="w")
        ctk.CTkLabel(form, text="Answers (select the correct one)").grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))

        self.correct_var = ctk.IntVar(value=-1)
        self.option_entries, self.radios = [], []
        for i in range(MAX_OPTIONS):
            radio = ctk.CTkRadioButton(form, text="", width=30,
                                       variable=self.correct_var, value=i)
            radio.grid(row=6 + i, column=0, pady=3)
            entry = ctk.CTkEntry(form, placeholder_text=f"Option {i + 1}")
            entry.grid(row=6 + i, column=1, sticky="ew", pady=3)
            self.radios.append(radio)
            self.option_entries.append(entry)

        buttons = ctk.CTkFrame(form, fg_color="transparent")
        buttons.grid(row=6 + MAX_OPTIONS, column=0, columnspan=2, sticky="e", pady=10)
        self.new_button = ctk.CTkButton(buttons, text="New question", width=120,
                                        command=self.new_question)
        self.new_button.pack(side="left", padx=6)
        self.save_question_button = ctk.CTkButton(buttons, text="Save question", width=120,
                                                  command=self.save_question)
        self.save_question_button.pack(side="left")

    # ----- reading and filling forms -----
    def read_details(self):
        return (self.title_entry.get(),
                self.description_box.get("1.0", "end-1c"),
                self.duration_entry.get())

    def read_question(self):
        return (self.question_box.get("1.0", "end-1c"), self.points_entry.get(),
                tuple(e.get() for e in self.option_entries), self.correct_var.get())

    def _fill_question(self, text, points, options, correct):
        # Disabled widgets silently ignore edits, so enable them first.
        self._set_question_state("normal")
        self.question_box.delete("1.0", "end")
        self.question_box.insert("1.0", text)
        self.points_entry.delete(0, "end")
        self.points_entry.insert(0, points)
        for i, entry in enumerate(self.option_entries):
            entry.delete(0, "end")
            if i < len(options) and options[i]:
                entry.insert(0, options[i])
        self.correct_var.set(correct)
        self.clean_question = self.read_question()

    def clear_question_form(self):
        self.question_id = None
        self.form_title.configure(text="New question")
        self._fill_question("", "1", [], -1)

    def _confirm_discard_question(self):
        return (self.read_question() == self.clean_question
                or messagebox.askyesno("Unsaved question", "Discard your unsaved question changes?"))

    def new_question(self):
        if self._confirm_discard_question():
            self.clear_question_form()
            self.refresh()

    def edit_question(self, question_id):
        if not self._confirm_discard_question():
            return
        questions = self.db.list_questions(self.exam_id)
        question = next(q for q in questions if q["id"] == question_id)
        self.question_id = question_id
        self.form_title.configure(text="Edit question")
        # Questions made elsewhere could have more options than the form shows.
        if len(question["options"]) > MAX_OPTIONS:
            self.show_message(f"This question has more than {MAX_OPTIONS} options "
                              "and cannot be edited here.", error=True)
            self.clear_question_form()
        else:
            correct = next((i for i, o in enumerate(question["options"]) if o["is_correct"]), -1)
            self._fill_question(question["text"], str(question["points"]),
                                [o["text"] for o in question["options"]], correct)
        self.refresh()

    # ----- actions -----
    def show_message(self, text, error=False):
        self.message_label.configure(text=text, text_color="#d93025" if error else "#188038")

    def _run(self, action, success):
        try:
            action()
        except ValidationError as error:
            self.show_message(str(error), error=True)
            return False
        self.show_message(success)
        return True

    def save_exam(self):
        def action():
            details = self.read_details()
            if self.exam_id is None:
                self.exam_id = self.db.create_exam(*details)
            else:
                self.db.update_exam(self.exam_id, *details)
            self.saved_details = details
        saved = self._run(action, "Exam details saved.")
        self.refresh()
        return saved

    def save_question(self):
        if self.exam_id is None:
            self.show_message("Save the exam details before adding questions.", error=True)
            return False

        def action():
            text, points, options, correct = self.read_question()
            self.db.save_question(self.exam_id, text, points, list(options), correct,
                                  self.question_id)
        saved = self._run(action, "Question saved.")
        if saved:
            self.clear_question_form()
        self.refresh()
        return saved

    def delete_question(self, question_id):
        if not messagebox.askyesno("Delete question", "Delete this question?"):
            return
        if self._run(lambda: self.db.delete_question(self.exam_id, question_id),
                     "Question deleted."):
            if question_id == self.question_id:
                self.clear_question_form()
        self.refresh()

    def toggle_publish(self):
        if self.exam_id is None:
            self.show_message("Save the exam details before publishing.", error=True)
            return
        publish = not self.db.get_exam(self.exam_id)["is_published"]
        if publish and (self.read_details() != self.saved_details
                        or self.read_question() != self.clean_question):
            self.show_message("Save or discard your changes before publishing.", error=True)
            return
        self._run(lambda: self.db.set_published(self.exam_id, publish),
                  "Exam published." if publish else "Exam unpublished.")
        self.refresh()

    def go_back(self):
        dirty = (self.read_details() != self.saved_details
                 or self.read_question() != self.clean_question)
        if not dirty or messagebox.askyesno("Unsaved changes", "Leave and discard unsaved changes?"):
            self.app.show_dashboard()

    # ----- state -----
    def _set_question_state(self, state):
        for widget in [self.question_box, self.points_entry, *self.option_entries, *self.radios]:
            widget.configure(state=state)

    def refresh(self):
        exam = self.db.get_exam(self.exam_id) if self.exam_id is not None else None
        published = bool(exam and exam["is_published"])
        has_attempts = bool(exam and self.db.list_attempts(self.exam_id))
        locked = published or has_attempts

        self.state_label.configure(
            text="Not saved" if exam is None else "Published" if published else "Draft")
        self.publish_button.configure(text="Unpublish" if published else "Publish")
        details_state = "disabled" if published else "normal"
        for widget in (self.title_entry, self.description_box, self.duration_entry,
                       self.save_exam_button):
            widget.configure(state=details_state)
        question_state = "disabled" if locked else "normal"
        self._set_question_state(question_state)
        self.save_question_button.configure(state=question_state)
        self.new_button.configure(state=question_state)

        for child in self.question_list.winfo_children():
            child.destroy()
        questions = self.db.list_questions(self.exam_id) if exam else []
        total = sum(q["points"] for q in questions)
        self.question_list.configure(label_text=f"Questions ({len(questions)}, {total} points)")
        for row, q in enumerate(questions):
            preview = " ".join(q["text"].split())
            preview = preview if len(preview) <= 40 else preview[:39] + "…"
            ctk.CTkLabel(self.question_list, anchor="w",
                         text=f"{row + 1}. {preview} ({q['points']} pt)").grid(
                row=row, column=0, sticky="ew")
            ctk.CTkButton(self.question_list, text="View" if locked else "Edit", width=55,
                          command=lambda i=q["id"]: self.edit_question(i)).grid(
                row=row, column=1, padx=3, pady=2)
            ctk.CTkButton(self.question_list, text="✕", width=32, state=question_state,
                          command=lambda i=q["id"]: self.delete_question(i)).grid(
                row=row, column=2, pady=2)
        if has_attempts and not published:
            self.state_label.configure(text="Draft (questions locked: has attempts)")
