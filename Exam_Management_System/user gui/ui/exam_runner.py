"""Exam runner window/layout.

The detailed view (question switcher, answer inputs, timer, autosave) lives in
``exam_runner_view``; this module re-exports it under the names other parts of
the app (and the team's integration code) may use.
"""
from __future__ import annotations

from ui.exam_runner_view import ExamRunnerView

# Aliases for compatibility with different naming conventions used by the team.
ExamRunner = ExamRunnerView
ExamRunnerScreen = ExamRunnerView
ExamView = ExamRunnerView

__all__ = ["ExamRunner", "ExamRunnerView", "ExamRunnerScreen", "ExamView"]
