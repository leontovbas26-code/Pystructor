"""Dialogs for creating documents and configuring canvas dimensions."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from pystructor_core import (
    CANVAS_PRESETS,
    MAX_CANVAS_DIMENSION,
    MIN_CANVAS_DIMENSION,
    validate_name,
)
from .theme import COLOR_BG


class NewDocumentDialog(tk.Toplevel):
    """Small first-run dialog for making either a file or project."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.result: tuple[str, ...] | None = None
        self.title("Новый файл или проект")
        self.transient(parent)
        self.resizable(False, False)
        self.configure(bg=COLOR_BG)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        outer = ttk.Frame(self, style="App.TFrame", padding=26)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="С чего начнём?", style="DialogTitle.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="Выберите, что создать. Проект может содержать несколько файлов интерфейса.",
            style="Muted.TLabel",
            wraplength=450,
        ).pack(anchor="w", pady=(5, 18))

        self.mode = tk.StringVar(value="file")
        choices = ttk.Frame(outer, style="App.TFrame")
        choices.pack(fill="x", pady=(0, 16))
        ttk.Radiobutton(
            choices,
            text="Один файл",
            value="file",
            variable=self.mode,
            command=self._update_mode,
        ).pack(side="left", padx=(0, 22))
        ttk.Radiobutton(
            choices,
            text="Проект",
            value="project",
            variable=self.mode,
            command=self._update_mode,
        ).pack(side="left")

        self.project_name_var = tk.StringVar(value="Мой проект")
        self.file_name_var = tk.StringVar(value="main.py")
        self.project_row = ttk.Frame(outer, style="App.TFrame")
        ttk.Label(self.project_row, text="Название проекта", style="DialogField.TLabel").pack(anchor="w")
        self.project_entry = ttk.Entry(self.project_row, textvariable=self.project_name_var, width=48)
        self.project_entry.pack(fill="x", pady=(5, 13))

        self.file_row = ttk.Frame(outer, style="App.TFrame")
        self.file_label = ttk.Label(self.file_row, text="Имя файла", style="DialogField.TLabel")
        self.file_entry = ttk.Entry(self.file_row, textvariable=self.file_name_var, width=48)
        self.file_label.pack(anchor="w")
        self.file_entry.pack(fill="x", pady=(5, 0))
        self.file_row.pack(fill="x")
        self.error_var = tk.StringVar(value="")
        self.error_label = ttk.Label(outer, textvariable=self.error_var, style="Error.TLabel", wraplength=450)
        self.error_label.pack(anchor="w", pady=(10, 0))

        actions = ttk.Frame(outer, style="App.TFrame")
        actions.pack(fill="x", pady=(19, 0))
        ttk.Button(actions, text="Отмена", style="Quiet.TButton", command=self.destroy).pack(side="right")
        ttk.Button(actions, text="Создать", style="Primary.TButton", command=self._create).pack(
            side="right", padx=(0, 8)
        )

        self.bind("<Return>", lambda _event: self._create())
        self.bind("<Escape>", lambda _event: self.destroy())
        self._update_mode()
        self.update_idletasks()
        self._center_on_parent(parent)
        self.grab_set()
        self.file_entry.focus_set()
        self.file_entry.selection_range(0, "end")

    def _center_on_parent(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        width = self.winfo_reqwidth()
        height = self.winfo_reqheight()
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - width) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _update_mode(self) -> None:
        is_project = self.mode.get() == "project"
        if is_project:
            self.project_row.pack(fill="x", before=self.file_row)
            self.file_label.configure(text="Имя первого файла")
        else:
            self.project_row.pack_forget()
            self.file_label.configure(text="Имя файла")

    def _create(self) -> None:
        self.error_var.set("")
        try:
            file_name = validate_name(self.file_name_var.get(), "Имя файла")
            if self.mode.get() == "project":
                project_name = validate_name(self.project_name_var.get(), "Название проекта")
                self.result = ("project", project_name, file_name)
            else:
                self.result = ("file", file_name)
        except ValueError as exc:
            self.error_var.set(str(exc))
            return
        self.destroy()


class CanvasSettingsDialog(tk.Toplevel):
    """Modal editor for true canvas dimensions, ratio preset, and orientation."""

    def __init__(self, parent: tk.Misc, width: int, height: int) -> None:
        super().__init__(parent)
        self.result: tuple[int, int] | None = None
        self.title("Настройки холста")
        self.transient(parent)
        self.resizable(False, False)
        self.configure(bg=COLOR_BG)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        outer = ttk.Frame(self, style="App.TFrame", padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Размеры холста", style="DialogTitle.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="Это реальные размеры макета. Предпросмотр масштабируется отдельно; уменьшение холста обрезает видимую область, не сдвигая элементы.",
            style="Muted.TLabel",
            wraplength=400,
            justify="left",
        ).pack(anchor="w", pady=(5, 16))

        self.width_var = tk.StringVar(value=str(width))
        self.height_var = tk.StringVar(value=str(height))
        self.orientation_var = tk.StringVar(value="Альбомная" if width >= height else "Книжная")
        self.preset_var = tk.StringVar(value=self._preset_for(width, height))

        ttk.Label(outer, text="Пропорции", style="DialogField.TLabel").pack(anchor="w")
        self.preset_combo = ttk.Combobox(
            outer,
            textvariable=self.preset_var,
            values=("Настраиваемый", *CANVAS_PRESETS.keys()),
            state="readonly",
            width=38,
        )
        self.preset_combo.pack(fill="x", pady=(5, 13))
        self.preset_combo.bind("<<ComboboxSelected>>", self._apply_preset)

        ttk.Label(outer, text="Ориентация", style="DialogField.TLabel").pack(anchor="w")
        self.orientation_combo = ttk.Combobox(
            outer,
            textvariable=self.orientation_var,
            values=("Альбомная", "Книжная"),
            state="readonly",
            width=38,
        )
        self.orientation_combo.pack(fill="x", pady=(5, 13))
        self.orientation_combo.bind("<<ComboboxSelected>>", self._apply_orientation)

        dimensions = ttk.Frame(outer, style="App.TFrame")
        dimensions.pack(fill="x")
        width_column = ttk.Frame(dimensions, style="App.TFrame")
        width_column.pack(side="left", fill="x", expand=True, padx=(0, 7))
        height_column = ttk.Frame(dimensions, style="App.TFrame")
        height_column.pack(side="left", fill="x", expand=True, padx=(7, 0))
        ttk.Label(width_column, text="Ширина · px", style="DialogField.TLabel").pack(anchor="w")
        ttk.Label(height_column, text="Высота · px", style="DialogField.TLabel").pack(anchor="w")
        self.width_entry = ttk.Spinbox(
            width_column,
            from_=MIN_CANVAS_DIMENSION,
            to=MAX_CANVAS_DIMENSION,
            textvariable=self.width_var,
            width=12,
            command=self._sync_preset,
        )
        self.height_entry = ttk.Spinbox(
            height_column,
            from_=MIN_CANVAS_DIMENSION,
            to=MAX_CANVAS_DIMENSION,
            textvariable=self.height_var,
            width=12,
            command=self._sync_preset,
        )
        self.width_entry.pack(fill="x", pady=(5, 0))
        self.height_entry.pack(fill="x", pady=(5, 0))
        self.width_entry.bind("<KeyRelease>", self._sync_preset)
        self.height_entry.bind("<KeyRelease>", self._sync_preset)
        self.width_entry.bind("<FocusOut>", self._sync_preset)
        self.height_entry.bind("<FocusOut>", self._sync_preset)

        ttk.Label(
            outer,
            text=f"Диапазон: {MIN_CANVAS_DIMENSION}–{MAX_CANVAS_DIMENSION} px на сторону.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(8, 0))
        self.error_var = tk.StringVar(value="")
        ttk.Label(outer, textvariable=self.error_var, style="Error.TLabel", wraplength=400).pack(anchor="w", pady=(6, 0))

        actions = ttk.Frame(outer, style="App.TFrame")
        actions.pack(fill="x", pady=(16, 0))
        ttk.Button(actions, text="Отмена", style="Quiet.TButton", command=self.destroy).pack(side="right")
        ttk.Button(actions, text="Применить", style="Primary.TButton", command=self._apply).pack(
            side="right", padx=(0, 8)
        )
        self.bind("<Return>", lambda _event: self._apply())
        self.bind("<Escape>", lambda _event: self.destroy())
        self.update_idletasks()
        self._center_on_parent(parent)
        self.grab_set()
        self.width_entry.focus_set()
        self.width_entry.selection_range(0, "end")

    @staticmethod
    def _preset_for(width: int, height: int) -> str:
        for name, (preset_width, preset_height) in CANVAS_PRESETS.items():
            if (width, height) in {(preset_width, preset_height), (preset_height, preset_width)}:
                return name
        return "Настраиваемый"

    def _center_on_parent(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        width = self.winfo_reqwidth()
        height = self.winfo_reqheight()
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - width) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _apply_preset(self, _event: Any = None) -> None:
        preset = self.preset_var.get()
        if preset not in CANVAS_PRESETS:
            return
        width, height = CANVAS_PRESETS[preset]
        if self.orientation_var.get() == "Книжная" and width > height:
            width, height = height, width
        elif self.orientation_var.get() == "Альбомная" and height > width:
            width, height = height, width
        self.width_var.set(str(width))
        self.height_var.set(str(height))

    def _apply_orientation(self, _event: Any = None) -> None:
        try:
            width = int(self.width_var.get())
            height = int(self.height_var.get())
        except ValueError:
            return
        if width == height:
            return
        if self.orientation_var.get() == "Книжная" and width > height:
            width, height = height, width
        elif self.orientation_var.get() == "Альбомная" and height > width:
            width, height = height, width
        self.width_var.set(str(width))
        self.height_var.set(str(height))
        self._sync_preset()

    def _sync_preset(self, _event: Any = None) -> None:
        try:
            width = int(self.width_var.get())
            height = int(self.height_var.get())
        except ValueError:
            self.preset_var.set("Настраиваемый")
            return
        self.preset_var.set(self._preset_for(width, height))
        if width != height:
            self.orientation_var.set("Альбомная" if width > height else "Книжная")

    def _apply(self) -> None:
        self.error_var.set("")
        try:
            width = int(self.width_var.get())
            height = int(self.height_var.get())
            if not MIN_CANVAS_DIMENSION <= width <= MAX_CANVAS_DIMENSION:
                raise ValueError(f"Ширина должна быть от {MIN_CANVAS_DIMENSION} до {MAX_CANVAS_DIMENSION} px.")
            if not MIN_CANVAS_DIMENSION <= height <= MAX_CANVAS_DIMENSION:
                raise ValueError(f"Высота должна быть от {MIN_CANVAS_DIMENSION} до {MAX_CANVAS_DIMENSION} px.")
        except ValueError as exc:
            self.error_var.set(str(exc) or "Введите целые значения ширины и высоты.")
            return
        self.result = (width, height)
        self.destroy()
