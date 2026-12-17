"""Generated-code view, clipboard copy, and .py export."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from pystructor_core import (
    export_python,
    export_windows_build_script,
    generate_python,
    generate_windows_build_script,
)
from .theme import CODE_FONT, COLOR_ACCENT, COLOR_TEXT, UI_FONT


class CodeViewMixin:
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
        ttk.Button(
            code_actions,
            text=".py + Windows .bat",
            style="Quiet.TButton",
            command=self._export_windows_bundle,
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
            text="Экспорт .py + Windows .bat создаёт исходник и локальный сценарий PyInstaller. Запустите .bat на Windows после установки Python и PyInstaller. В web-версии отдельно доступна удалённая сборка через GitHub Actions.",
            style="Muted.TLabel",
            wraplength=760,
            justify="left",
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

    def _export_windows_bundle(self) -> None:
        if self.project is None:
            return
        suggested_name = f"{Path(self.project.active_canvas.name).stem}.py"
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Экспортировать .py и Windows-сценарий сборки",
            initialfile=suggested_name,
            defaultextension=".py",
            filetypes=[("Python source", "*.py")],
        )
        if not path:
            return
        destination = Path(path).expanduser()
        if destination.suffix.lower() != ".py":
            messagebox.showerror("Неподдерживаемое расширение", "Python-файл должен иметь расширение .py.", parent=self.root)
            return
        build_path = destination.with_suffix(".bat")
        if build_path.exists() and not messagebox.askyesno(
            "Заменить сценарий сборки?",
            f"Файл уже существует:\n{build_path}\n\nЗаменить его?",
            parent=self.root,
        ):
            return
        title = self.project.name if self.project.is_project else self.project.active_canvas.name
        try:
            # Validate batch-safe filenames before exporting either half of the pair.
            generate_windows_build_script(destination.name, destination.stem)
            exported_python = export_python(self.project.active_canvas, destination, title)
            exported_batch = export_windows_build_script(destination.name, build_path, destination.stem)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Не удалось создать комплект сборки", str(exc), parent=self.root)
            return
        self._set_status(f"Созданы {exported_python.name} и {exported_batch.name}; запустите .bat на Windows")
