import json
import tempfile
import unittest
from pathlib import Path

from pystructor_core import (
    CanvasDocument,
    Element,
    Project,
    ProjectFormatError,
    ProjectHistory,
    export_python,
    export_windows_build_script,
    generate_python,
    generate_windows_build_script,
    import_generated_python,
    load_project,
    load_recent_files,
    remember_recent_file,
    save_project,
)


class ProjectModelTests(unittest.TestCase):
    def test_new_single_file_has_one_empty_canvas(self):
        project = Project.new_file("welcome.py")
        self.assertEqual(project.kind, "file")
        self.assertEqual(project.name, "welcome.py")
        self.assertFalse(project.is_project)
        self.assertEqual(project.active_canvas.name, "welcome.py")
        self.assertEqual(project.active_canvas.elements, [])

    def test_canvas_dimensions_and_backward_compatible_defaults(self):
        project = Project.new_file("welcome.py")
        canvas = project.active_canvas
        self.assertEqual((canvas.width, canvas.height), (840, 520))
        element = canvas.add_element("text", "Keep coordinates")
        element.x = 700
        canvas.resize(1280, 720)
        self.assertEqual((canvas.width, canvas.height), (1280, 720))
        canvas.resize(480, 280)
        self.assertEqual((element.x, element.y), (700, 64))
        cropped_round_trip = Project.from_dict(project.to_dict())
        self.assertEqual(cropped_round_trip.active_canvas.get_element(element.id).x, 700)
        canvas.resize(1280, 720)
        restored = Project.from_dict(project.to_dict())
        self.assertEqual((restored.active_canvas.width, restored.active_canvas.height), (1280, 720))

        legacy = Project.new_file("legacy.py").to_dict()
        legacy["files"][0].pop("width")
        legacy["files"][0].pop("height")
        restored_legacy = Project.from_dict(legacy)
        self.assertEqual((restored_legacy.active_canvas.width, restored_legacy.active_canvas.height), (840, 520))

    def test_canvas_dimensions_are_validated_atomically(self):
        canvas = CanvasDocument("main.py")
        with self.assertRaisesRegex(ValueError, "canvas width"):
            canvas.resize(100, 720)
        self.assertEqual((canvas.width, canvas.height), (840, 520))
        with self.assertRaisesRegex(ValueError, "canvas height"):
            CanvasDocument("invalid.py", height=100)
        with self.assertRaisesRegex(ValueError, "canvas width"):
            CanvasDocument("invalid.py", width=3841)

    def test_project_can_add_and_select_multiple_files(self):
        project = Project.new_project("Demo", "main.py")
        second = project.add_file("settings.py")
        self.assertEqual(project.active_file, "settings.py")
        self.assertIs(project.active_canvas, second)
        self.assertIs(project.select_file("MAIN.PY"), project.files[0])
        self.assertEqual(project.active_file, "main.py")
        with self.assertRaisesRegex(ValueError, "already exists"):
            project.add_file("Main.PY")

    def test_file_cannot_add_project_tabs(self):
        project = Project.new_file("main.py")
        with self.assertRaisesRegex(ValueError, "only be added to a project"):
            project.add_file("other.py")

    def test_history_undo_and_redo_restore_project_snapshots(self):
        project = Project.new_file("main.py")
        history = ProjectHistory()
        history.reset(project)
        self.assertFalse(history.can_undo)
        self.assertFalse(history.can_redo)

        element = project.active_canvas.add_element("button", "Before")
        element.x = 120
        self.assertTrue(history.record(project))
        element.text = "After"
        element.x = 240
        self.assertTrue(history.record(project))

        undone = history.undo()
        self.assertIsNotNone(undone)
        self.assertEqual(undone.active_canvas.get_element(element.id).text, "Before")
        self.assertEqual(undone.active_canvas.get_element(element.id).x, 120)
        self.assertTrue(history.can_undo)
        self.assertTrue(history.can_redo)

        redone = history.redo()
        self.assertIsNotNone(redone)
        self.assertEqual(redone.active_canvas.get_element(element.id).text, "After")
        self.assertEqual(redone.active_canvas.get_element(element.id).x, 240)
        self.assertTrue(history.can_undo)
        self.assertFalse(history.can_redo)

    def test_history_new_edit_clears_redo_branch(self):
        project = Project.new_file("main.py")
        history = ProjectHistory()
        history.reset(project)
        project.active_canvas.add_element("text", "First")
        history.record(project)
        project.active_canvas.add_element("text", "Second")
        history.record(project)

        undone = history.undo()
        self.assertEqual(len(undone.active_canvas.elements), 1)
        undone.active_canvas.add_element("button", "Replacement")
        self.assertTrue(history.record(undone))
        self.assertFalse(history.can_redo)
        self.assertEqual(len(history.undo().active_canvas.elements), 1)

    def test_history_ignores_unchanged_snapshots_without_losing_redo(self):
        project = Project.new_file("main.py")
        history = ProjectHistory()
        history.reset(project)
        project.active_canvas.add_element("text", "One")
        self.assertTrue(history.record(project))
        undone = history.undo()
        self.assertIsNotNone(undone)
        self.assertFalse(history.record(undone))
        self.assertTrue(history.can_redo)

    def test_history_discards_oldest_entries_at_its_limit(self):
        project = Project.new_file("main.py")
        history = ProjectHistory(limit=2)
        history.reset(project)
        for index in range(3):
            project.active_canvas.add_element("text", f"Item {index}")
            self.assertTrue(history.record(project))

        after_undo = history.undo()
        self.assertEqual(len(after_undo.active_canvas.elements), 2)
        after_second_undo = history.undo()
        self.assertEqual(len(after_second_undo.active_canvas.elements), 1)
        self.assertFalse(history.can_undo)

    def test_history_limit_must_be_a_positive_integer(self):
        for invalid_limit in (0, -1, True, 1.5):
            with self.subTest(limit=invalid_limit):
                with self.assertRaisesRegex(ValueError, "positive integer"):
                    ProjectHistory(limit=invalid_limit)

    def test_element_defaults_and_removal(self):
        canvas = CanvasDocument("main.py")
        button = canvas.add_element("button")
        label = canvas.add_element("text")
        self.assertEqual(button.kind, "button")
        self.assertEqual(button.fill, "#6558D3")
        self.assertEqual(button.text_color, "#FFFFFF")
        self.assertEqual(label.text, "Новый текст")
        self.assertIsNone(label.fill)
        self.assertTrue(canvas.remove_element(button.id))
        self.assertFalse(canvas.remove_element(button.id))
        self.assertEqual(canvas.get_element(label.id), label)

    def test_colors_and_bounds_are_validated(self):
        self.assertEqual(Element("button", "OK", fill="#aabbcc").fill, "#AABBCC")
        with self.assertRaisesRegex(ValueError, "six-digit"):
            Element("button", "OK", fill="red")
        with self.assertRaisesRegex(ValueError, "between"):
            Element("text", "Bad", x=-1)
        with self.assertRaisesRegex(ValueError, "font_size"):
            Element("text", "Bad", font_size=100)
        with self.assertRaisesRegex(ValueError, "Windows file name"):
            Project.new_file("../unsafe.py")
        with self.assertRaisesRegex(ValueError, "reserved"):
            Project.new_file("CON.py")

    def test_round_trip_preserves_canvas_and_elements(self):
        project = Project.new_project("Тестовый проект", "main.py")
        canvas = project.active_canvas
        canvas.background = "#112233"
        button = canvas.add_element("button", "Сохранить \"всё\"")
        button.x = 127
        button.y = 236
        button.fill = "#F0A020"
        button.text_color = "#102030"
        button.font_size = 18
        label = canvas.add_element("text", "Привет, мир!\nВторая строка")
        label.fill = "#F7F7F7"
        label.text_color = "#333333"
        project.add_file("other.py")
        project.select_file("main.py")

        restored = Project.from_dict(project.to_dict())
        self.assertEqual(restored.to_dict(), project.to_dict())
        self.assertEqual(restored.active_canvas.get_element(button.id).x, 127)
        self.assertEqual(restored.active_canvas.get_element(label.id).text, "Привет, мир!\nВторая строка")

    def test_rejects_bad_format_versions_and_duplicate_ids(self):
        with self.assertRaises(ProjectFormatError):
            Project.from_dict({"format": "other", "version": 1})
        with self.assertRaisesRegex(ProjectFormatError, "version"):
            Project.from_dict({"format": "pystructor", "version": 999})

        project = Project.new_file("main.py")
        first = project.active_canvas.add_element("text", "one")
        second = project.active_canvas.add_element("text", "two")
        second.id = first.id
        with self.assertRaisesRegex(ValueError, "duplicate element id"):
            CanvasDocument("bad.py", elements=[first, second])

    def test_save_and_load_round_trip(self):
        project = Project.new_project("Сохранение", "start.py")
        project.active_canvas.add_element("button", "Запустить")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.pystructor"
            returned = save_project(project, path)
            self.assertEqual(returned, path.resolve())
            self.assertTrue(path.exists())
            self.assertEqual(load_project(path).to_dict(), project.to_dict())
            self.assertIn('"format": "pystructor"', path.read_text(encoding="utf-8"))

    def test_load_reports_malformed_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.pystructor"
            path.write_text("{not json", encoding="utf-8")
            with self.assertRaises(ProjectFormatError):
                load_project(path)

    def test_python_export_writes_a_compilable_script(self):
        canvas = CanvasDocument("main.py")
        canvas.add_element("button", "Запуск")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "app.py"
            exported = export_python(canvas, path, "Exported app")
            source = exported.read_text(encoding="utf-8")
            self.assertEqual(exported, path.resolve())
            self.assertIn("root.title('Exported app')", source)
            compile(source, str(exported), "exec")
            with self.assertRaisesRegex(ValueError, r"\.py extension"):
                export_python(canvas, Path(directory) / "app.txt")

    def test_generated_python_can_be_imported_without_execution(self):
        canvas = CanvasDocument("portrait.py", background="#ABCDEF", width=720, height=1280)
        button = canvas.add_element("button", "Сохранить")
        button.x = 111
        button.y = 222
        source = generate_python(canvas, "Portrait app")
        compile(source, "portrait.py", "exec")
        self.assertIn("# Pystructor-Document: ", source)
        self.assertIn("root.geometry('720x1280')", source)

        restored = import_generated_python(source + "\nraise RuntimeError('must not execute')\n")
        self.assertEqual(restored.kind, "file")
        self.assertEqual(restored.active_canvas.to_dict(), canvas.to_dict())
        with self.assertRaisesRegex(ProjectFormatError, "Only Python files exported by Pystructor"):
            import_generated_python("print('arbitrary Python')")

    def test_windows_build_script_is_optional_and_safe(self):
        script = generate_windows_build_script("main.py", "My Tk App")
        self.assertIn("chcp 65001 >nul", script)
        russian_script = generate_windows_build_script("Моё приложение.py", "Моё приложение")
        self.assertIn('"--name=Моё приложение" "Моё приложение.py"', russian_script)
        self.assertIn("%PYTHON% -m pip install PyInstaller==6.22.3", script)
        self.assertIn('"--name=My Tk App" "main.py"', script)
        self.assertIn("dist\\My Tk App.exe", script)
        with self.assertRaisesRegex(ValueError, "local .py filename"):
            generate_windows_build_script("../unsafe.py")
        with self.assertRaisesRegex(ValueError, "Batch build names"):
            generate_windows_build_script("main%PATH%.py")

        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "main.py"
            export_python(CanvasDocument("main.py"), source_path)
            script_path = export_windows_build_script("main.py", Path(directory) / "main.bat")
            self.assertTrue(script_path.is_file())
            loaded = load_project(source_path)
            self.assertEqual(loaded.active_canvas.width, 840)
            with self.assertRaisesRegex(ValueError, r"\.bat extension"):
                export_windows_build_script("main.py", Path(directory) / "main.txt")

    def test_generated_tkinter_code_compiles_and_contains_current_properties(self):
        canvas = CanvasDocument("main.py", background="#EEEEEE")
        button = canvas.add_element("button", "Открыть \"файл\"")
        button.x = 91
        button.y = 120
        button.fill = "#123456"
        button.text_color = "#F0F0F0"
        button.font_size = 17
        canvas.add_element("text", "Привет из Pystructor")

        source = generate_python(canvas, 'Demo "App"')
        compile(source, "generated_app.py", "exec")
        self.assertIn("import tkinter as tk", source)
        self.assertIn('root.title(\'Demo "App"\')', source)
        self.assertIn("bg='#EEEEEE'", source)
        self.assertIn('text=\'Открыть "файл"\'', source)
        self.assertIn("bg='#123456'", source)
        self.assertIn("fg='#F0F0F0'", source)
        self.assertIn(".place(x=91, y=120)", source)
        self.assertIn("root.mainloop()", source)

    def test_recent_files_are_deduplicated_and_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "settings"
            for index in range(14):
                remember_recent_file(
                    Path(directory) / f"item-{index}.pystructor",
                    f"Item {index}",
                    "project" if index % 2 else "file",
                    config,
                )
            recent = load_recent_files(config)
            self.assertEqual(len(recent), 12)
            self.assertEqual(recent[0]["name"], "Item 13")
            remember_recent_file(Path(directory) / "item-13.pystructor", "Renamed", "project", config)
            recent = load_recent_files(config)
            self.assertEqual(len(recent), 12)
            self.assertEqual(recent[0]["name"], "Renamed")
            self.assertEqual(sum(item["path"].endswith("item-13.pystructor") for item in recent), 1)

    def test_malformed_recent_history_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory)
            (config / "recent.json").write_text("not json", encoding="utf-8")
            self.assertEqual(load_recent_files(config), [])
            (config / "recent.json").write_text(json.dumps({"not": "a list"}), encoding="utf-8")
            self.assertEqual(load_recent_files(config), [])


if __name__ == "__main__":
    unittest.main()
