"""Document creation, opening, saving, closing, and recent-file lifecycle."""

from __future__ import annotations

import os
from pathlib import Path
from tkinter import filedialog, messagebox

from pystructor_core import Project, ProjectFormatError, ProjectHistory, load_project, remember_recent_file, save_project
from .dialogs import NewDocumentDialog
from .theme import APP_NAME


class DocumentMixin:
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
        self._reset_history(saved=False)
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
                ("Python exports from Pystructor", "*.py"),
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
        source_path = Path(path).expanduser().resolve()
        imported_python = source_path.suffix.lower() == ".py"
        self.current_path = None if imported_python else source_path
        self.current_view = "constructor"
        self.selected_id = None
        self._reset_history(saved=True)
        self._remember_current()
        self._update_window_title()
        self._show_editor()
        if imported_python:
            self._set_status("Python-экспорт импортирован. Сохраните редактируемый документ отдельно как .pystructor или .json.")
        else:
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
        self._saved_snapshot = self.project.to_dict()
        self._update_dirty_state()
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

    def _reset_history(self, *, saved: bool) -> None:
        if self.project is None:
            self.history = ProjectHistory()
            self._saved_snapshot = None
            self.dirty = False
        else:
            self.history.reset(self.project)
            self._saved_snapshot = self.project.to_dict() if saved else None
            self._update_dirty_state()
        self._update_history_buttons()

    def _update_dirty_state(self) -> None:
        self.dirty = self.project is not None and (
            self._saved_snapshot is None or self.project.to_dict() != self._saved_snapshot
        )

    def _update_history_buttons(self) -> None:
        if self.undo_button is not None:
            self.undo_button.configure(state="normal" if self.history.can_undo else "disabled")
        if self.redo_button is not None:
            self.redo_button.configure(state="normal" if self.history.can_redo else "disabled")

    def _undo(self) -> None:
        restored = self.history.undo()
        if restored is None:
            return
        self.project = restored
        self.selected_id = None
        self._update_dirty_state()
        self._update_window_title()
        self._show_editor()
        self._set_status("Последнее действие отменено")

    def _redo(self) -> None:
        restored = self.history.redo()
        if restored is None:
            return
        self.project = restored
        self.selected_id = None
        self._update_dirty_state()
        self._update_window_title()
        self._show_editor()
        self._set_status("Последнее действие повторено")

    def _mark_dirty(self, status: str) -> None:
        if self.project is not None:
            self.history.record(self.project)
        self._update_dirty_state()
        self._update_history_buttons()
        self._update_window_title()
        self._set_status(status)

    def _set_status(self, status: str) -> None:
        self.status_var.set(status)
