#!/usr/bin/env python3
"""Pystructor — a small visual Tkinter interface builder."""

from __future__ import annotations

import os
import sys
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
except ImportError as exc:
    if getattr(exc, "name", None) in {"tkinter", "_tkinter"}:
        raise SystemExit(
            "Pystructor requires Tkinter. On Windows, install Python from python.org and include the Tcl/Tk support."
        ) from exc
    raise

from pystructor_core import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    DEFAULT_BUTTON_BACKGROUND,
    DEFAULT_TEXT_COLOR,
    Element,
    Project,
    ProjectFormatError,
    export_python,
    generate_python,
    load_project,
    load_recent_files,
    remember_recent_file,
    save_project,
    validate_name,
)

APP_NAME = "Pystructor"
UI_FONT = "Segoe UI"
CODE_FONT = "Consolas"

COLOR_BG = "#F4F6FA"
COLOR_SURFACE = "#FFFFFF"
COLOR_TEXT = "#1E2533"
COLOR_MUTED = "#687386"
COLOR_ACCENT = "#6558D3"
COLOR_ACCENT_HOVER = "#5145BB"
COLOR_BORDER = "#E2E7F0"
COLOR_CANVAS_OUTSIDE = "#E9EDF4"
COLOR_DANGER = "#B42318"

BOARD_X = 32
BOARD_Y = 30
BOARD_WIDTH = CANVAS_WIDTH
BOARD_HEIGHT = CANVAS_HEIGHT


class NewDocumentDialog(tk.Toplevel):
    """Small first-run dialog for making either a file or a project."""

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


class PystructorApp:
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
        self.recent_files = load_recent_files()
        self.screen: ttk.Frame | None = None
        self.status_var = tk.StringVar(value="Готово")
        self._drag_id: str | None = None
        self._drag_point: tuple[float, float] | None = None
        self._drag_moved = False
        self._inspector_loading = False
        self.canvas: tk.Canvas | None = None
        self.code_text: tk.Text | None = None

        self.show_welcome()

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("App.TFrame", background=COLOR_BG)
        style.configure("Panel.TFrame", background=COLOR_SURFACE)
        style.configure("TLabel", background=COLOR_BG, foreground=COLOR_TEXT, font=(UI_FONT, 10))
        style.configure("Panel.TLabel", background=COLOR_SURFACE, foreground=COLOR_TEXT, font=(UI_FONT, 10))
        style.configure("Muted.TLabel", background=COLOR_BG, foreground=COLOR_MUTED, font=(UI_FONT, 9))
        style.configure("PanelMuted.TLabel", background=COLOR_SURFACE, foreground=COLOR_MUTED, font=(UI_FONT, 9))
        style.configure("Title.TLabel", background=COLOR_BG, foreground=COLOR_TEXT, font=(UI_FONT, 22, "bold"))
        style.configure("DialogTitle.TLabel", background=COLOR_BG, foreground=COLOR_TEXT, font=(UI_FONT, 17, "bold"))
        style.configure("Section.TLabel", background=COLOR_SURFACE, foreground=COLOR_MUTED, font=(UI_FONT, 8, "bold"))
        style.configure("Field.TLabel", background=COLOR_SURFACE, foreground=COLOR_TEXT, font=(UI_FONT, 9, "bold"))
        style.configure("DialogField.TLabel", background=COLOR_BG, foreground=COLOR_TEXT, font=(UI_FONT, 9, "bold"))
        style.configure("Error.TLabel", background=COLOR_BG, foreground=COLOR_DANGER, font=(UI_FONT, 9))
        style.configure("Status.TLabel", background=COLOR_BG, foreground=COLOR_MUTED, font=(UI_FONT, 9))

        style.configure(
            "Primary.TButton",
            background=COLOR_ACCENT,
            foreground="#FFFFFF",
            borderwidth=0,
            focusthickness=0,
            padding=(15, 10),
            font=(UI_FONT, 10, "bold"),
        )
        style.map(
            "Primary.TButton",
            background=[("disabled", "#B8B2E8"), ("pressed", COLOR_ACCENT_HOVER), ("active", COLOR_ACCENT_HOVER)],
            foreground=[("disabled", "#F6F5FC")],
        )
        style.configure(
            "Nav.TButton",
            background=COLOR_SURFACE,
            foreground=COLOR_MUTED,
            borderwidth=1,
            relief="flat",
            padding=(18, 11),
            font=(UI_FONT, 10, "bold"),
        )
        style.map("Nav.TButton", background=[("active", "#F1F0FC")], foreground=[("active", COLOR_ACCENT)])
        style.configure(
            "NavActive.TButton",
            background=COLOR_ACCENT,
            foreground="#FFFFFF",
            borderwidth=0,
            padding=(18, 11),
            font=(UI_FONT, 10, "bold"),
        )
        style.map("NavActive.TButton", background=[("active", COLOR_ACCENT_HOVER)])
        style.configure(
            "Quiet.TButton",
            background=COLOR_SURFACE,
            foreground=COLOR_TEXT,
            borderwidth=1,
            relief="flat",
            padding=(12, 8),
            font=(UI_FONT, 9, "bold"),
        )
        style.map("Quiet.TButton", background=[("active", "#F0F2F7")])
        style.configure(
            "Card.TButton",
            background=COLOR_SURFACE,
            foreground=COLOR_TEXT,
            borderwidth=1,
            relief="solid",
            padding=(22, 20),
            anchor="w",
            justify="left",
            font=(UI_FONT, 11, "bold"),
        )
        style.map("Card.TButton", background=[("active", "#FAFAFF")])
        style.configure("TEntry", padding=(9, 7), fieldbackground=COLOR_SURFACE, font=(UI_FONT, 10))
        style.configure("TSpinbox", padding=(6, 5), fieldbackground=COLOR_SURFACE, font=(UI_FONT, 10))
        style.configure(
            "Treeview",
            background=COLOR_SURFACE,
            fieldbackground=COLOR_SURFACE,
            foreground=COLOR_TEXT,
            rowheight=33,
            font=(UI_FONT, 9),
            borderwidth=0,
        )
        style.configure("Treeview.Heading", background="#F2F4F8", foreground=COLOR_MUTED, font=(UI_FONT, 9, "bold"))
        style.map("Treeview", background=[("selected", "#E9E6FF")], foreground=[("selected", COLOR_TEXT)])

    def _replace_screen(self) -> ttk.Frame:
        if self.screen is not None:
            self.screen.destroy()
        self.screen = ttk.Frame(self.root, style="App.TFrame")
        self.screen.pack(fill="both", expand=True)
        return self.screen

    def show_welcome(self) -> None:
        self.root.title(APP_NAME)
        screen = self._replace_screen()
        page = ttk.Frame(screen, style="App.TFrame", padding=(42, 28, 42, 32))
        page.pack(fill="both", expand=True)

        brand = ttk.Frame(page, style="App.TFrame")
        brand.pack(fill="x")
        tk.Label(
            brand,
            text="P",
            width=2,
            height=1,
            bg=COLOR_ACCENT,
            fg="#FFFFFF",
            font=(UI_FONT, 17, "bold"),
            padx=6,
            pady=3,
        ).pack(side="left")
        ttk.Label(brand, text="Pystructor", font=(UI_FONT, 13, "bold")).pack(side="left", padx=(10, 0))
        ttk.Label(brand, text="ВИЗУАЛЬНЫЙ КОНСТРУКТОР НА PYTHON", style="Muted.TLabel").pack(
            side="right", anchor="center"
        )

        ttk.Label(page, text="Собирайте интерфейсы визуально", style="Title.TLabel").pack(anchor="w", pady=(43, 7))
        ttk.Label(
            page,
            text="Добавляйте кнопки и текст, меняйте цвета и сразу смотрите готовый Tkinter-код.",
            style="Muted.TLabel",
        ).pack(anchor="w")

        actions = ttk.Frame(page, style="App.TFrame")
        actions.pack(fill="x", pady=(28, 33))
        actions.columnconfigure(0, weight=1)
        actions.columnconfigure(1, weight=1)
        ttk.Button(
            actions,
            text="✚  Новый файл / проект\n\nСоздать чистый холст и начать конструировать",
            style="Card.TButton",
            command=self._new_document,
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 10), ipady=8)
        ttk.Button(
            actions,
            text="↗  Открыть существующий\n\nПродолжить работу с файлом из истории или с диска",
            style="Card.TButton",
            command=self._open_dialog,
        ).grid(row=0, column=1, sticky="nsew", padx=(10, 0), ipady=8)

        recent_header = ttk.Frame(page, style="App.TFrame")
        recent_header.pack(fill="x", pady=(0, 10))
        ttk.Label(recent_header, text="Недавние файлы и проекты", font=(UI_FONT, 13, "bold")).pack(side="left")
        ttk.Label(recent_header, text="История хранится на этом компьютере", style="Muted.TLabel").pack(side="right")

        recent_area = ttk.Frame(page, style="App.TFrame")
        recent_area.pack(fill="both", expand=True)
        columns = ("kind", "location")
        self.recent_tree = ttk.Treeview(recent_area, columns=columns, show="tree headings", selectmode="browse")
        self.recent_tree.heading("#0", text="Название")
        self.recent_tree.heading("kind", text="Тип")
        self.recent_tree.heading("location", text="Файл")
        self.recent_tree.column("#0", width=230, minwidth=150, stretch=False)
        self.recent_tree.column("kind", width=110, minwidth=90, stretch=False, anchor="center")
        self.recent_tree.column("location", width=540, minwidth=250, stretch=True)
        recent_scroll = ttk.Scrollbar(recent_area, orient="vertical", command=self.recent_tree.yview)
        self.recent_tree.configure(yscrollcommand=recent_scroll.set)
        self.recent_tree.pack(side="left", fill="both", expand=True)
        recent_scroll.pack(side="right", fill="y")
        self.recent_tree.bind("<Double-1>", lambda _event: self._open_selected_recent())
        self._populate_recent_tree()

        recent_actions = ttk.Frame(page, style="App.TFrame")
        recent_actions.pack(fill="x", pady=(12, 0))
        ttk.Label(
            recent_actions,
            text="Формат проекта .pystructor · приложение использует только стандартную библиотеку Python",
            style="Muted.TLabel",
        ).pack(side="left")
        ttk.Button(
            recent_actions,
            text="Открыть выбранное",
            style="Quiet.TButton",
            command=self._open_selected_recent,
        ).pack(side="right")

    def _populate_recent_tree(self) -> None:
        self.recent_files = load_recent_files()
        for child in self.recent_tree.get_children(""):
            self.recent_tree.delete(child)
        for index, item in enumerate(self.recent_files):
            kind = "Проект" if item.get("kind") == "project" else "Файл"
            self.recent_tree.insert(
                "",
                "end",
                iid=str(index),
                text=item.get("name", Path(item["path"]).stem),
                values=(kind, item["path"]),
            )

    def _new_document(self) -> None:
        if not self._confirm_replace():
            return
        dialog = NewDocumentDialog(self.root)
        self.root.wait_window(dialog)
        if dialog.result is None:
            return
        if dialog.result[0] == "project":
            _, project_name, first_file = dialog.result
            self.project = Project.new_project(project_name, first_file)
        else:
            _, file_name = dialog.result
            self.project = Project.new_file(file_name)
        self.current_path = None
        self.selected_id = None
        self.current_view = "constructor"
        self.dirty = True
        self._update_window_title()
        self._show_editor()
        self._set_status("Новый холст готов — добавьте элементы и сохраните проект")

    def _open_dialog(self) -> None:
        if not self._confirm_replace():
            return
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Открыть файл Pystructor",
            filetypes=[
                ("Pystructor projects", "*.pystructor"),
                ("JSON projects", "*.json"),
            ],
        )
        if path:
            self._open_path(path)

    def _open_selected_recent(self) -> None:
        selection = self.recent_tree.selection()
        if not selection:
            messagebox.showinfo("История файлов", "Сначала выберите файл или проект в списке.", parent=self.root)
            return
        index = int(selection[0])
        if index >= len(self.recent_files):
            return
        if not self._confirm_replace():
            return
        self._open_path(self.recent_files[index]["path"])

    def _open_path(self, path: str | os.PathLike[str]) -> None:
        try:
            loaded = load_project(path)
        except (ProjectFormatError, OSError, ValueError) as exc:
            messagebox.showerror("Не удалось открыть файл", str(exc), parent=self.root)
            return
        self.project = loaded
        self.current_path = Path(path).expanduser().resolve()
        self.current_view = "constructor"
        self.selected_id = None
        self.dirty = False
        self._remember_current()
        self._update_window_title()
        self._show_editor()
        self._set_status(f"Открыт файл: {self.current_path}")

    def _confirm_replace(self) -> bool:
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel(
            "Несохранённые изменения",
            "Сохранить изменения перед продолжением?",
            parent=self.root,
        )
        if answer is None:
            return False
        if answer:
            return self.save_current()
        return True

    def _on_close(self) -> None:
        if self.dirty:
            answer = messagebox.askyesnocancel(
                "Несохранённые изменения",
                "Сохранить изменения перед выходом?",
                parent=self.root,
            )
            if answer is None:
                return
            if answer and not self.save_current():
                return
        self.root.destroy()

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

    def _build_constructor(self) -> None:
        if self.project is None:
            return
        layout = ttk.Frame(self.content, style="App.TFrame", padding=(16, 14, 16, 12))
        layout.pack(fill="both", expand=True)

        sidebar = ttk.Frame(layout, style="Panel.TFrame", padding=16, width=196)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        ttk.Label(sidebar, text="ЭЛЕМЕНТЫ", style="Section.TLabel").pack(anchor="w", pady=(1, 12))
        ttk.Button(sidebar, text="＋  Добавить кнопку", style="Quiet.TButton", command=lambda: self._add_element("button")).pack(
            fill="x", pady=(0, 8)
        )
        ttk.Button(sidebar, text="＋  Добавить текст", style="Quiet.TButton", command=lambda: self._add_element("text")).pack(
            fill="x"
        )
        ttk.Separator(sidebar, orient="horizontal").pack(fill="x", pady=18)
        ttk.Label(sidebar, text="ХОЛСТ", style="Section.TLabel").pack(anchor="w", pady=(0, 11))
        ttk.Label(sidebar, text="Цвет фона", style="PanelMuted.TLabel").pack(anchor="w")
        background_row = ttk.Frame(sidebar, style="Panel.TFrame")
        background_row.pack(fill="x", pady=(7, 0))
        self.canvas_color_swatch = tk.Label(
            background_row,
            width=3,
            height=1,
            bg=self.project.active_canvas.background,
            relief="solid",
            bd=1,
        )
        self.canvas_color_swatch.pack(side="left", padx=(0, 7))
        ttk.Button(background_row, text="Изменить", style="Quiet.TButton", command=self._choose_canvas_color).pack(
            side="left", fill="x", expand=True
        )
        ttk.Label(sidebar, text=f"Размер: {CANVAS_WIDTH} × {CANVAS_HEIGHT}", style="PanelMuted.TLabel").pack(
            anchor="w", pady=(17, 0)
        )
        ttk.Label(
            sidebar,
            text="Перетащите элемент мышью, чтобы переместить его по холсту.",
            style="PanelMuted.TLabel",
            wraplength=160,
            justify="left",
        ).pack(anchor="w", pady=(18, 0))

        center = ttk.Frame(layout, style="App.TFrame")
        center.pack(side="left", fill="both", expand=True, padx=14)
        center_header = ttk.Frame(center, style="App.TFrame")
        center_header.pack(fill="x", pady=(0, 8))
        ttk.Label(center_header, text="Рабочая область", font=(UI_FONT, 12, "bold")).pack(side="left")
        ttk.Label(center_header, text="Предпросмотр интерфейса", style="Muted.TLabel").pack(side="right")

        canvas_frame = ttk.Frame(center, style="App.TFrame")
        canvas_frame.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(
            canvas_frame,
            width=BOARD_WIDTH + 2 * BOARD_X,
            height=BOARD_HEIGHT + 2 * BOARD_Y,
            bg=COLOR_CANVAS_OUTSIDE,
            highlightthickness=0,
            bd=0,
            scrollregion=(0, 0, BOARD_WIDTH + 2 * BOARD_X, BOARD_HEIGHT + 2 * BOARD_Y),
        )
        vertical = ttk.Scrollbar(canvas_frame, orient="vertical", command=self.canvas.yview)
        horizontal = ttk.Scrollbar(canvas_frame, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        canvas_frame.rowconfigure(0, weight=1)
        canvas_frame.columnconfigure(0, weight=1)
        self.canvas.tag_bind("element", "<ButtonPress-1>", self._begin_drag)
        # Motion/release are bound to the canvas itself so dragging still works
        # after the pointer leaves the original item's painted area.
        self.canvas.bind("<B1-Motion>", self._drag_element)
        self.canvas.bind("<ButtonRelease-1>", self._finish_drag)
        self.canvas.bind("<ButtonPress-1>", self._background_click, add="+")
        self._render_canvas()

        inspector = ttk.Frame(layout, style="Panel.TFrame", padding=16, width=244)
        inspector.pack(side="right", fill="y")
        inspector.pack_propagate(False)
        self._build_inspector(inspector)

    def _build_inspector(self, inspector: ttk.Frame) -> None:
        ttk.Label(inspector, text="СВОЙСТВА", style="Section.TLabel").pack(anchor="w", pady=(1, 11))
        self.selected_title_var = tk.StringVar(value="Ничего не выбрано")
        ttk.Label(inspector, textvariable=self.selected_title_var, style="Panel.TLabel", font=(UI_FONT, 11, "bold")).pack(
            anchor="w"
        )
        self.selected_kind_var = tk.StringVar(value="Выберите элемент на холсте")
        ttk.Label(inspector, textvariable=self.selected_kind_var, style="PanelMuted.TLabel").pack(
            anchor="w", pady=(3, 15)
        )

        self.inspector_controls = ttk.Frame(inspector, style="Panel.TFrame")
        self.inspector_controls.pack(fill="both", expand=True)

        ttk.Label(self.inspector_controls, text="Текст", style="Field.TLabel").pack(anchor="w")
        self.element_text_var = tk.StringVar()
        self.element_text_entry = ttk.Entry(self.inspector_controls, textvariable=self.element_text_var)
        self.element_text_entry.pack(fill="x", pady=(5, 14))
        self.element_text_entry.bind("<Return>", self._commit_inspector)
        self.element_text_entry.bind("<FocusOut>", self._commit_inspector)

        ttk.Label(self.inspector_controls, text="Заливка", style="Field.TLabel").pack(anchor="w")
        fill_row = ttk.Frame(self.inspector_controls, style="Panel.TFrame")
        fill_row.pack(fill="x", pady=(5, 5))
        self.fill_swatch = tk.Label(fill_row, width=3, height=1, bg="#FFFFFF", relief="solid", bd=1)
        self.fill_swatch.pack(side="left", padx=(0, 7))
        self.fill_button = ttk.Button(fill_row, text="Выбрать цвет", style="Quiet.TButton", command=self._choose_element_fill)
        self.fill_button.pack(side="left", fill="x", expand=True)
        self.clear_fill_button = ttk.Button(
            self.inspector_controls,
            text="Сделать прозрачной",
            style="Quiet.TButton",
            command=self._clear_element_fill,
        )
        self.clear_fill_button.pack(fill="x", pady=(0, 14))

        ttk.Label(self.inspector_controls, text="Цвет текста", style="Field.TLabel").pack(anchor="w")
        text_color_row = ttk.Frame(self.inspector_controls, style="Panel.TFrame")
        text_color_row.pack(fill="x", pady=(5, 14))
        self.text_color_swatch = tk.Label(text_color_row, width=3, height=1, bg=DEFAULT_TEXT_COLOR, relief="solid", bd=1)
        self.text_color_swatch.pack(side="left", padx=(0, 7))
        self.text_color_button = ttk.Button(
            text_color_row,
            text="Выбрать цвет",
            style="Quiet.TButton",
            command=self._choose_element_text_color,
        )
        self.text_color_button.pack(side="left", fill="x", expand=True)

        ttk.Separator(self.inspector_controls, orient="horizontal").pack(fill="x", pady=(0, 13))
        ttk.Label(self.inspector_controls, text="Положение и размер текста", style="Field.TLabel").pack(anchor="w")
        position = ttk.Frame(self.inspector_controls, style="Panel.TFrame")
        position.pack(fill="x", pady=(8, 13))
        ttk.Label(position, text="X", style="PanelMuted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(position, text="Y", style="PanelMuted.TLabel").grid(row=0, column=1, sticky="w", padx=(9, 0))
        self.x_var = tk.StringVar()
        self.y_var = tk.StringVar()
        self.x_entry = ttk.Spinbox(position, from_=0, to=CANVAS_WIDTH, textvariable=self.x_var, width=7)
        self.y_entry = ttk.Spinbox(position, from_=0, to=CANVAS_HEIGHT, textvariable=self.y_var, width=7)
        self.x_entry.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.y_entry.grid(row=1, column=1, sticky="ew", padx=(9, 0), pady=(4, 0))
        position.columnconfigure(0, weight=1)
        position.columnconfigure(1, weight=1)

        ttk.Label(self.inspector_controls, text="Размер шрифта", style="Field.TLabel").pack(anchor="w")
        self.font_size_var = tk.StringVar()
        self.font_size_entry = ttk.Spinbox(
            self.inspector_controls,
            from_=8,
            to=72,
            textvariable=self.font_size_var,
            width=8,
        )
        self.font_size_entry.pack(anchor="w", fill="x", pady=(5, 14))

        for widget in (self.x_entry, self.y_entry, self.font_size_entry):
            widget.bind("<Return>", self._commit_inspector)
            widget.bind("<FocusOut>", self._commit_inspector)

        ttk.Separator(self.inspector_controls, orient="horizontal").pack(fill="x", pady=(0, 13))
        self.delete_button = ttk.Button(
            self.inspector_controls,
            text="Удалить элемент",
            style="Quiet.TButton",
            command=self._delete_selected,
        )
        self.delete_button.pack(fill="x")
        self.inspector_hint = ttk.Label(
            inspector,
            text="Изменения автоматически отражаются во вкладке «Код».",
            style="PanelMuted.TLabel",
            wraplength=200,
            justify="left",
        )
        self.inspector_hint.pack(anchor="w", pady=(12, 0))
        self._populate_inspector()

    def _build_code_view(self) -> None:
        if self.project is None:
            return
        container = ttk.Frame(self.content, style="App.TFrame", padding=(22, 18, 22, 14))
        container.pack(fill="both", expand=True)
        header = ttk.Frame(container, style="App.TFrame")
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="Сгенерированный Python-код", font=(UI_FONT, 14, "bold")).pack(side="left")
        ttk.Label(header, text="Tkinter  ·  стандартная библиотека", style="Muted.TLabel").pack(
            side="left", padx=(14, 0)
        )
        code_actions = ttk.Frame(header, style="App.TFrame")
        code_actions.pack(side="right")
        ttk.Button(code_actions, text="Скопировать всё", style="Primary.TButton", command=self._copy_code).pack(
            side="right"
        )
        ttk.Button(
            code_actions,
            text="Экспортировать .py",
            style="Quiet.TButton",
            command=self._export_code,
        ).pack(side="right", padx=(0, 8))

        code_frame = ttk.Frame(container, style="Panel.TFrame")
        code_frame.pack(fill="both", expand=True)
        self.code_text = tk.Text(
            code_frame,
            wrap="none",
            undo=False,
            font=(CODE_FONT, 10),
            bg="#FBFCFE",
            fg="#273044",
            insertbackground=COLOR_ACCENT,
            selectbackground="#DCD8FF",
            selectforeground=COLOR_TEXT,
            relief="flat",
            padx=18,
            pady=15,
            borderwidth=0,
            tabs=(32,),
        )
        vertical = ttk.Scrollbar(code_frame, orient="vertical", command=self.code_text.yview)
        horizontal = ttk.Scrollbar(code_frame, orient="horizontal", command=self.code_text.xview)
        self.code_text.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.code_text.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        code_frame.rowconfigure(0, weight=1)
        code_frame.columnconfigure(0, weight=1)
        self.code_text.insert("1.0", self._generated_code())
        self.code_text.configure(state="disabled")
        ttk.Label(
            container,
            text="Код обновляется автоматически при изменении элементов в конструкторе.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(9, 0))

    def _generated_code(self) -> str:
        if self.project is None:
            return ""
        title = self.project.name if self.project.is_project else self.project.active_canvas.name
        return generate_python(self.project.active_canvas, title)

    def _copy_code(self) -> None:
        code = self._generated_code()
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(code)
            self.root.update_idletasks()
        except tk.TclError as exc:
            messagebox.showerror("Буфер обмена", f"Не удалось скопировать код: {exc}", parent=self.root)
            return
        self._set_status("Весь сгенерированный код скопирован в буфер обмена")

    def _export_code(self) -> None:
        if self.project is None:
            return
        suggested_name = f"{Path(self.project.active_canvas.name).stem}.py"
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Экспортировать Python-код",
            initialfile=suggested_name,
            defaultextension=".py",
            filetypes=[("Python source", "*.py")],
        )
        if not path:
            return
        destination = Path(path).expanduser()
        if destination.suffix.lower() != ".py":
            messagebox.showerror("Неподдерживаемое расширение", "Файл с кодом должен иметь расширение .py.", parent=self.root)
            return
        title = self.project.name if self.project.is_project else self.project.active_canvas.name
        try:
            exported_path = export_python(self.project.active_canvas, destination, title)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Не удалось экспортировать код", str(exc), parent=self.root)
            return
        self._set_status(f"Python-код экспортирован: {exported_path}")

    def _add_element(self, kind: str) -> None:
        if self.project is None:
            return
        try:
            element = self.project.active_canvas.add_element(kind)
        except ValueError as exc:
            messagebox.showerror("Не удалось добавить элемент", str(exc), parent=self.root)
            return
        self.selected_id = element.id
        self._render_canvas()
        self._populate_inspector()
        self._mark_dirty("Добавлен элемент: " + element.text)
        if hasattr(self, "element_text_entry"):
            self.element_text_entry.focus_set()
            self.element_text_entry.selection_range(0, "end")

    def _render_canvas(self) -> None:
        if self.canvas is None or self.project is None:
            return
        canvas = self.canvas
        canvas.delete("all")
        document = self.project.active_canvas
        right = BOARD_X + BOARD_WIDTH
        bottom = BOARD_Y + BOARD_HEIGHT
        canvas.create_rectangle(
            BOARD_X + 5,
            BOARD_Y + 7,
            right + 5,
            bottom + 7,
            fill="#D8DEE8",
            outline="",
        )
        canvas.create_rectangle(
            BOARD_X,
            BOARD_Y,
            right,
            bottom,
            fill=document.background,
            outline="#D4DBE6",
            width=1,
            tags=("board",),
        )
        if not document.elements:
            canvas.create_text(
                BOARD_X + BOARD_WIDTH / 2,
                BOARD_Y + BOARD_HEIGHT / 2,
                text="Холст пустой\nДобавьте кнопку или текст слева",
                fill="#98A2B3",
                font=(UI_FONT, 13),
                justify="center",
                tags=("empty-hint",),
            )

        for element in document.elements:
            tag = f"element-id:{element.id}"
            tags = ("element", tag)
            px = BOARD_X + element.x
            py = BOARD_Y + element.y
            if element.kind == "button":
                text_id = canvas.create_text(
                    px + 16,
                    py + 9,
                    anchor="nw",
                    text=element.text,
                    fill=element.text_color,
                    font=(UI_FONT, element.font_size, "bold"),
                    justify="left",
                    tags=tags,
                )
                bounds = canvas.bbox(text_id) or (px + 16, py + 9, px + 48, py + 30)
                rect_id = canvas.create_rectangle(
                    bounds[0] - 16,
                    bounds[1] - 9,
                    bounds[2] + 16,
                    bounds[3] + 9,
                    fill=element.fill or DEFAULT_BUTTON_BACKGROUND,
                    outline=element.fill or DEFAULT_BUTTON_BACKGROUND,
                    width=1,
                    tags=tags,
                )
                canvas.tag_lower(rect_id, text_id)
            else:
                text_id = canvas.create_text(
                    px + 2,
                    py + 2,
                    anchor="nw",
                    text=element.text,
                    fill=element.text_color,
                    font=(UI_FONT, element.font_size),
                    justify="left",
                    tags=tags,
                )
                if element.fill is not None:
                    bounds = canvas.bbox(text_id) or (px + 2, py + 2, px + 22, py + 24)
                    rect_id = canvas.create_rectangle(
                        bounds[0] - 4,
                        bounds[1] - 3,
                        bounds[2] + 4,
                        bounds[3] + 3,
                        fill=element.fill,
                        outline=element.fill,
                        width=1,
                        tags=tags,
                    )
                    canvas.tag_lower(rect_id, text_id)
        self._draw_selection()

    def _draw_selection(self) -> None:
        if self.canvas is None or self.selected_id is None:
            return
        tag = f"element-id:{self.selected_id}"
        bounds = self.canvas.bbox(tag)
        if bounds is None:
            return
        self.canvas.create_rectangle(
            bounds[0] - 4,
            bounds[1] - 4,
            bounds[2] + 4,
            bounds[3] + 4,
            outline=COLOR_ACCENT,
            width=2,
            dash=(4, 3),
            tags=("element", tag, "selection"),
        )

    def _element_id_at_pointer(self) -> str | None:
        if self.canvas is None:
            return None
        for tag in self.canvas.gettags("current"):
            if tag.startswith("element-id:"):
                return tag.split(":", 1)[1]
        return None

    def _background_click(self, event: tk.Event) -> None:
        if self._element_id_at_pointer() is None and self.selected_id is not None:
            self.selected_id = None
            self.canvas.delete("selection")
            self._populate_inspector()

    def _begin_drag(self, event: tk.Event) -> str | None:
        if self.canvas is None or self.project is None:
            return None
        element_id = self._element_id_at_pointer()
        element = self.project.active_canvas.get_element(element_id)
        if element is None:
            return None
        self.selected_id = element.id
        self.canvas.delete("selection")
        self._draw_selection()
        self._populate_inspector()
        self._drag_id = element.id
        self._drag_point = (self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        self._drag_moved = False
        return "break"

    def _drag_element(self, event: tk.Event) -> str | None:
        if self.canvas is None or self.project is None or self._drag_id is None or self._drag_point is None:
            return None
        element = self.project.active_canvas.get_element(self._drag_id)
        if element is None:
            return None
        current = (self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        dx = current[0] - self._drag_point[0]
        dy = current[1] - self._drag_point[1]
        self._drag_point = current
        bounds = self.canvas.bbox(f"element-id:{element.id}")
        if bounds is None:
            return None
        dx = max(BOARD_X - bounds[0], min(dx, BOARD_X + BOARD_WIDTH - bounds[2]))
        dy = max(BOARD_Y - bounds[1], min(dy, BOARD_Y + BOARD_HEIGHT - bounds[3]))
        if dx or dy:
            self.canvas.move(f"element-id:{element.id}", dx, dy)
            element.x = max(0, round(element.x + dx))
            element.y = max(0, round(element.y + dy))
            self._drag_moved = True
        return "break"

    def _finish_drag(self, _event: tk.Event) -> str | None:
        if self._drag_id is not None:
            moved = self._drag_moved
            self._drag_id = None
            self._drag_point = None
            self._drag_moved = False
            self._populate_inspector()
            if moved:
                self._mark_dirty("Элемент перемещён")
        return "break"

    def _select_element(self, element_id: str | None) -> None:
        if self.project is None:
            return
        self.selected_id = element_id
        if self.canvas is not None:
            self.canvas.delete("selection")
            self._draw_selection()
        self._populate_inspector()

    def _populate_inspector(self) -> None:
        if self.project is None or not hasattr(self, "selected_title_var"):
            return
        element = self.project.active_canvas.get_element(self.selected_id)
        self._inspector_loading = True
        try:
            if element is None:
                self.selected_title_var.set("Ничего не выбрано")
                self.selected_kind_var.set("Выберите элемент на холсте")
                self.element_text_var.set("")
                self.x_var.set("")
                self.y_var.set("")
                self.font_size_var.set("")
                self.fill_swatch.configure(bg=self.project.active_canvas.background)
                self.text_color_swatch.configure(bg=DEFAULT_TEXT_COLOR)
                self._set_inspector_state("disabled")
                return
            self.selected_title_var.set(element.text or "Без названия")
            self.selected_kind_var.set("Кнопка" if element.kind == "button" else "Текст")
            self.element_text_var.set(element.text)
            self.x_var.set(str(element.x))
            self.y_var.set(str(element.y))
            self.font_size_var.set(str(element.font_size))
            self.fill_swatch.configure(bg=element.fill or self.project.active_canvas.background)
            self.text_color_swatch.configure(bg=element.text_color)
            self._set_inspector_state("normal")
            if element.kind == "button":
                self.clear_fill_button.configure(state="disabled")
            else:
                self.clear_fill_button.configure(state="normal")
        finally:
            self._inspector_loading = False

    def _set_inspector_state(self, state: str) -> None:
        for widget in (
            self.element_text_entry,
            self.fill_button,
            self.text_color_button,
            self.x_entry,
            self.y_entry,
            self.font_size_entry,
            self.delete_button,
        ):
            widget.configure(state=state)
        if state == "disabled":
            self.clear_fill_button.configure(state="disabled")

    def _commit_inspector(self, _event: tk.Event | None = None) -> str | None:
        if self._inspector_loading or self.project is None:
            return None
        element = self.project.active_canvas.get_element(self.selected_id)
        if element is None:
            return None
        try:
            text = self.element_text_var.get()
            if len(text) > 2000:
                raise ValueError("Текст не может быть длиннее 2000 символов.")
            x = int(self.x_var.get())
            y = int(self.y_var.get())
            font_size = int(self.font_size_var.get())
            if not 0 <= x <= CANVAS_WIDTH or not 0 <= y <= CANVAS_HEIGHT:
                raise ValueError(f"Координаты должны быть от 0 до {CANVAS_WIDTH} по X и от 0 до {CANVAS_HEIGHT} по Y.")
            if not 8 <= font_size <= 72:
                raise ValueError("Размер шрифта должен быть от 8 до 72.")
        except ValueError as exc:
            self._set_status(str(exc))
            self._populate_inspector()
            return "break"
        if (element.text, element.x, element.y, element.font_size) == (text, x, y, font_size):
            return None
        element.text = text
        element.x = x
        element.y = y
        element.font_size = font_size
        self.selected_title_var.set(text or "Без названия")
        self._render_canvas()
        self._mark_dirty("Свойства элемента изменены")
        return None

    def _choose_canvas_color(self) -> None:
        if self.project is None:
            return
        initial = self.project.active_canvas.background
        result = colorchooser.askcolor(color=initial, title="Цвет фона холста", parent=self.root)[1]
        if not result:
            return
        self.project.active_canvas.background = result.upper()
        if hasattr(self, "canvas_color_swatch"):
            self.canvas_color_swatch.configure(bg=result)
        self._render_canvas()
        self._populate_inspector()
        self._mark_dirty("Изменён цвет фона холста")

    def _choose_element_fill(self) -> None:
        element = self._selected_element()
        if element is None:
            return
        initial = element.fill or self.project.active_canvas.background
        result = colorchooser.askcolor(color=initial, title="Цвет заливки", parent=self.root)[1]
        if not result:
            return
        element.fill = result.upper()
        self._render_canvas()
        self._populate_inspector()
        self._mark_dirty("Изменён цвет заливки")

    def _clear_element_fill(self) -> None:
        element = self._selected_element()
        if element is None or element.kind == "button":
            return
        element.fill = None
        self._render_canvas()
        self._populate_inspector()
        self._mark_dirty("Заливка текста сделана прозрачной")

    def _choose_element_text_color(self) -> None:
        element = self._selected_element()
        if element is None:
            return
        result = colorchooser.askcolor(color=element.text_color, title="Цвет текста", parent=self.root)[1]
        if not result:
            return
        element.text_color = result.upper()
        self._render_canvas()
        self._populate_inspector()
        self._mark_dirty("Изменён цвет текста")

    def _selected_element(self) -> Element | None:
        if self.project is None:
            return None
        return self.project.active_canvas.get_element(self.selected_id)

    def _delete_selected(self) -> None:
        if self.project is None or self.selected_id is None:
            return
        element = self.project.active_canvas.get_element(self.selected_id)
        if element is None:
            return
        label = element.text or ("кнопка" if element.kind == "button" else "текст")
        self.project.active_canvas.remove_element(element.id)
        self.selected_id = None
        self._render_canvas()
        self._populate_inspector()
        self._mark_dirty("Удалён элемент: " + label)

    def save_current(self) -> bool:
        if self.project is None:
            return True
        path = self.current_path
        if path is None:
            initial_name = self.project.name if self.project.is_project else Path(self.project.active_canvas.name).stem
            path_text = filedialog.asksaveasfilename(
                parent=self.root,
                title="Сохранить файл Pystructor",
                initialfile=f"{initial_name}.pystructor",
                defaultextension=".pystructor",
                filetypes=[
                    ("Pystructor project", "*.pystructor"),
                    ("JSON project", "*.json"),
                ],
            )
            if not path_text:
                return False
            path = Path(path_text).expanduser()
            if path.suffix.lower() not in {".pystructor", ".json"}:
                messagebox.showerror(
                    "Неподдерживаемое расширение",
                    "Проект можно сохранить с расширением .pystructor или .json.",
                    parent=self.root,
                )
                return False
        try:
            self.current_path = save_project(self.project, path)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Не удалось сохранить проект", str(exc), parent=self.root)
            return False
        self.dirty = False
        self._remember_current()
        self._update_window_title()
        self._set_status(f"Сохранено: {self.current_path}")
        return True

    def _remember_current(self) -> None:
        if self.current_path is None or self.project is None:
            return
        self.recent_files = remember_recent_file(
            self.current_path,
            self.project.name,
            self.project.kind,
        )

    def _update_window_title(self) -> None:
        if self.project is None:
            self.root.title(APP_NAME)
            return
        name = self.project.name if self.project.is_project else self.project.active_canvas.name
        marker = " *" if self.dirty else ""
        self.root.title(f"{APP_NAME} — {name}{marker}")

    def _mark_dirty(self, status: str) -> None:
        self.dirty = True
        self._update_window_title()
        self._set_status(status)

    def _set_status(self, status: str) -> None:
        self.status_var.set(status)


def main() -> int:
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"Не удалось запустить графический интерфейс Tkinter: {exc}", file=sys.stderr)
        return 1
    PystructorApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
