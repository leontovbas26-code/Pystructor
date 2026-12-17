"""Shared desktop palette, dimensions, and ttk styles."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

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


class ThemeMixin:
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
