"""Welcome screen and recent-document list."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import ttk

from pystructor_core import load_recent_files
from .theme import APP_NAME, COLOR_ACCENT, UI_FONT


class WelcomeMixin:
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
