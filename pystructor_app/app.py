"""Desktop application composition and entry point."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any
import tkinter as tk
from tkinter import ttk

from pystructor_core import Project, ProjectHistory, load_recent_files
from .code_view import CodeViewMixin
from .documents import DocumentMixin
from .elements import ElementsMixin
from .menu import EditorMenuMixin
from .theme import APP_NAME, COLOR_BG, ThemeMixin
from .welcome import WelcomeMixin


class PystructorApp(
    ThemeMixin,
    WelcomeMixin,
    DocumentMixin,
    EditorMenuMixin,
    ElementsMixin,
    CodeViewMixin,
):
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_NAME)
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        initial_width = min(1380, max(980, screen_width - 40))
        initial_height = min(850, max(680, screen_height - 80))
        self.root.geometry(f"{initial_width}x{initial_height}")
        self.root.minsize(min(1080, initial_width), min(700, initial_height))
        self.root.configure(bg=COLOR_BG)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._configure_styles()

        self.project: Project | None = None
        self.current_path: Path | None = None
        self.current_view = "constructor"
        self.selected_id: str | None = None
        self.dirty = False
        self.history = ProjectHistory()
        self._saved_snapshot: dict[str, Any] | None = None
        self.undo_button: ttk.Button | None = None
        self.redo_button: ttk.Button | None = None
        self.recent_files = load_recent_files()
        self.screen: ttk.Frame | None = None
        self.status_var = tk.StringVar(value="Готово")
        self._drag_id: str | None = None
        self._drag_point: tuple[float, float] | None = None
        self._drag_moved = False
        self._inspector_loading = False
        self.canvas: tk.Canvas | None = None
        self.canvas_preview_scale = 1.0
        self.code_text: tk.Text | None = None

        self.show_welcome()

    def _replace_screen(self) -> ttk.Frame:
        self.undo_button = None
        self.redo_button = None
        if self.screen is not None:
            self.screen.destroy()
        self.screen = ttk.Frame(self.root, style="App.TFrame")
        self.screen.pack(fill="both", expand=True)
        return self.screen


def main() -> int:
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"Не удалось запустить графический интерфейс Tkinter: {exc}", file=sys.stderr)
        return 1
    PystructorApp(root)
    root.mainloop()
    return 0
