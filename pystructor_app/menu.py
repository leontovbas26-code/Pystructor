"""Top navigation, project-file tabs, and view switching."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from .theme import APP_NAME, COLOR_ACCENT, UI_FONT


class EditorMenuMixin:
    def _show_editor(self) -> None:
        if self.project is None:
            self.show_welcome()
            return
        self._update_window_title()
        screen = self._replace_screen()
        header = ttk.Frame(screen, style="App.TFrame", padding=(18, 13, 18, 12))
        header.pack(fill="x")
        brand = ttk.Frame(header, style="App.TFrame")
        brand.pack(side="left")
        tk.Label(
            brand,
            text="P",
            width=2,
            height=1,
            bg=COLOR_ACCENT,
            fg="#FFFFFF",
            font=(UI_FONT, 14, "bold"),
            padx=4,
            pady=2,
        ).pack(side="left")
        title_frame = ttk.Frame(brand, style="App.TFrame")
        title_frame.pack(side="left", padx=(9, 0))
        ttk.Label(title_frame, text=APP_NAME, font=(UI_FONT, 11, "bold")).pack(anchor="w")
        current_name = self.project.active_canvas.name
        subtitle = self.project.name if self.project.is_project else current_name
        ttk.Label(title_frame, text=f"{subtitle}  ·  {current_name}", style="Muted.TLabel").pack(anchor="w")

        navigation = ttk.Frame(header, style="App.TFrame")
        navigation.pack(side="left", expand=True)
        nav_holder = ttk.Frame(navigation, style="App.TFrame")
        nav_holder.pack(anchor="center")
        self.constructor_button = ttk.Button(
            nav_holder,
            text="Конструктор",
            style="NavActive.TButton" if self.current_view == "constructor" else "Nav.TButton",
            command=lambda: self._switch_view("constructor"),
        )
        self.code_button = ttk.Button(
            nav_holder,
            text="Код",
            style="NavActive.TButton" if self.current_view == "code" else "Nav.TButton",
            command=lambda: self._switch_view("code"),
        )
        self.constructor_button.pack(side="left", padx=(0, 5))
        self.code_button.pack(side="left", padx=(5, 0))

        ttk.Button(header, text="Сохранить", style="Primary.TButton", command=self.save_current).pack(side="right")
        self.redo_button = ttk.Button(
            header,
            text="Повторить",
            style="Quiet.TButton",
            command=self._redo,
        )
        self.redo_button.pack(side="right", padx=(0, 6))
        self.undo_button = ttk.Button(
            header,
            text="Отменить",
            style="Quiet.TButton",
            command=self._undo,
        )
        self.undo_button.pack(side="right", padx=(0, 6))
        self._update_history_buttons()
        ttk.Separator(screen, orient="horizontal").pack(fill="x")

        if self.project.is_project:
            self._build_file_tabs(screen)

        self.content = ttk.Frame(screen, style="App.TFrame")
        self.content.pack(fill="both", expand=True)
        if self.current_view == "constructor":
            self._build_constructor()
        else:
            self._build_code_view()
        ttk.Separator(screen, orient="horizontal").pack(fill="x", side="bottom")
        ttk.Label(screen, textvariable=self.status_var, style="Status.TLabel", padding=(18, 6)).pack(
            side="bottom", fill="x"
        )

    def _build_file_tabs(self, parent: ttk.Frame) -> None:
        strip = ttk.Frame(parent, style="App.TFrame", padding=(18, 8, 18, 7))
        strip.pack(fill="x")
        ttk.Label(strip, text="ФАЙЛЫ ПРОЕКТА", style="Muted.TLabel").pack(side="left", padx=(0, 11))
        for canvas in self.project.files:
            active = canvas.name.casefold() == self.project.active_file.casefold()
            ttk.Button(
                strip,
                text=canvas.name,
                style="NavActive.TButton" if active else "Quiet.TButton",
                command=lambda file_name=canvas.name: self._select_file(file_name),
            ).pack(side="left", padx=(0, 5))
        ttk.Button(
            strip,
            text="＋ Новый файл",
            style="Quiet.TButton",
            command=self._add_project_file,
        ).pack(side="left", padx=(6, 0))
        ttk.Separator(parent, orient="horizontal").pack(fill="x")

    def _select_file(self, file_name: str) -> None:
        if self.project is None or file_name == self.project.active_file:
            return
        self.project.select_file(file_name)
        self.selected_id = None
        self._mark_dirty("Выбран файл проекта: " + file_name)
        self._show_editor()

    def _add_project_file(self) -> None:
        if self.project is None:
            return
        suggested = f"screen{len(self.project.files) + 1}.py"
        name = simpledialog.askstring(
            "Новый файл проекта",
            "Введите имя нового файла:",
            initialvalue=suggested,
            parent=self.root,
        )
        if name is None:
            return
        try:
            canvas = self.project.add_file(name)
        except ValueError as exc:
            messagebox.showerror("Не удалось добавить файл", str(exc), parent=self.root)
            return
        self.selected_id = None
        self._mark_dirty("Добавлен файл проекта: " + canvas.name)
        self._show_editor()

    def _switch_view(self, view: str) -> None:
        if self.project is None or view not in {"constructor", "code"}:
            return
        self.current_view = view
        self._show_editor()
