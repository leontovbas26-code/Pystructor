"""Document model, validation, persistence, and Tkinter source generation.

This module intentionally uses only the Python standard library so the project
format and generated-code logic can be tested without a display server.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

FORMAT_NAME = "pystructor"
FORMAT_VERSION = 1
CANVAS_WIDTH = 840
CANVAS_HEIGHT = 520
DEFAULT_CANVAS_BACKGROUND = "#FFFFFF"
DEFAULT_BUTTON_BACKGROUND = "#6558D3"
DEFAULT_TEXT_COLOR = "#202638"

_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class ProjectFormatError(ValueError):
    """Raised when a project file is invalid or unsupported."""


def validate_color(value: str, field_name: str = "color") -> str:
    """Return a normalized Tk-compatible #RRGGBB color or raise ValueError."""
    if not isinstance(value, str) or not _COLOR_RE.fullmatch(value):
        raise ValueError(f"{field_name} must be a six-digit hex color such as #AABBCC")
    return value.upper()


def validate_name(value: str, field_name: str = "name") -> str:
    """Validate a user-facing name that may be used in Windows save dialogs."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text")
    value = value.strip()
    if not value:
        raise ValueError(f"{field_name} cannot be empty")
    windows_invalid = '<>:"/\\|?*\0'
    if (
        value in {".", ".."}
        or any(ord(char) < 32 or char in windows_invalid for char in value)
        or value.endswith(".")
    ):
        raise ValueError(f"{field_name} contains characters that are not allowed in a Windows file name")
    reserved_names = {"CON", "PRN", "AUX", "NUL"}
    reserved_names.update(f"COM{index}" for index in range(1, 10))
    reserved_names.update(f"LPT{index}" for index in range(1, 10))
    if value.split(".", 1)[0].upper() in reserved_names:
        raise ValueError(f"{field_name} uses a reserved Windows file name")
    if len(value) > 120:
        raise ValueError(f"{field_name} must be 120 characters or fewer")
    return value


def _as_int(value: Any, field_name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be an integer")
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field_name} must be an integer") from exc
    if number != value or not minimum <= number <= maximum:
        raise ValueError(f"{field_name} must be between {minimum} and {maximum}")
    return number


@dataclass(slots=True)
class Element:
    """A button or text label placed on a design canvas."""

    kind: str
    text: str
    x: int = 40
    y: int = 40
    fill: str | None = None
    text_color: str = DEFAULT_TEXT_COLOR
    font_size: int = 16
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def __post_init__(self) -> None:
        if self.kind not in {"button", "text"}:
            raise ValueError("element kind must be 'button' or 'text'")
        if not isinstance(self.text, str):
            raise ValueError("element text must be a string")
        if len(self.text) > 2000:
            raise ValueError("element text must be 2000 characters or fewer")
        self.x = _as_int(self.x, "x", 0, 100000)
        self.y = _as_int(self.y, "y", 0, 100000)
        self.font_size = _as_int(self.font_size, "font_size", 8, 72)
        self.text_color = validate_color(self.text_color, "text_color")
        if self.fill is None:
            if self.kind == "button":
                self.fill = DEFAULT_BUTTON_BACKGROUND
        else:
            self.fill = validate_color(self.fill, "fill")
        if not isinstance(self.id, str) or not self.id.strip() or len(self.id) > 64:
            raise ValueError("element id must be a non-empty string of at most 64 characters")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "text": self.text,
            "x": self.x,
            "y": self.y,
            "fill": self.fill,
            "text_color": self.text_color,
            "font_size": self.font_size,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Element":
        if not isinstance(data, dict):
            raise ValueError("element must be an object")
        try:
            return cls(
                id=data.get("id", uuid.uuid4().hex[:12]),
                kind=data["kind"],
                text=data.get("text", ""),
                x=data.get("x", 40),
                y=data.get("y", 40),
                fill=data.get("fill"),
                text_color=data.get("text_color", DEFAULT_TEXT_COLOR),
                font_size=data.get("font_size", 16),
            )
        except KeyError as exc:
            raise ValueError(f"element is missing required field {exc.args[0]!r}") from exc


@dataclass(slots=True)
class CanvasDocument:
    """One named visual layout."""

    name: str
    background: str = DEFAULT_CANVAS_BACKGROUND
    elements: list[Element] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.name = validate_name(self.name, "file name")
        self.background = validate_color(self.background, "canvas background")
        if not isinstance(self.elements, list):
            raise ValueError("elements must be a list")
        if len(self.elements) > 1000:
            raise ValueError("a canvas cannot contain more than 1000 elements")
        ids: set[str] = set()
        for element in self.elements:
            if not isinstance(element, Element):
                raise ValueError("elements must contain Element objects")
            if element.id in ids:
                raise ValueError(f"duplicate element id: {element.id}")
            ids.add(element.id)

    def add_element(self, kind: str, text: str | None = None) -> Element:
        if len(self.elements) >= 1000:
            raise ValueError("A canvas cannot contain more than 1000 elements")
        count = sum(element.kind == kind for element in self.elements) + 1
        if kind == "button":
            label = text if text is not None else ("Кнопка" if count == 1 else f"Кнопка {count}")
            element = Element(
                kind="button",
                text=label,
                x=40 + ((count - 1) % 5) * 24,
                y=40 + ((count - 1) % 5) * 24,
                fill=DEFAULT_BUTTON_BACKGROUND,
                text_color="#FFFFFF",
                font_size=15,
            )
        elif kind == "text":
            label = text if text is not None else ("Новый текст" if count == 1 else f"Текст {count}")
            element = Element(
                kind="text",
                text=label,
                x=64 + ((count - 1) % 5) * 24,
                y=64 + ((count - 1) % 5) * 24,
                fill=None,
                text_color=DEFAULT_TEXT_COLOR,
                font_size=20,
            )
        else:
            raise ValueError("element kind must be 'button' or 'text'")
        self.elements.append(element)
        return element

    def remove_element(self, element_id: str) -> bool:
        for index, element in enumerate(self.elements):
            if element.id == element_id:
                del self.elements[index]
                return True
        return False

    def get_element(self, element_id: str | None) -> Element | None:
        if element_id is None:
            return None
        return next((element for element in self.elements if element.id == element_id), None)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "background": self.background,
            "elements": [element.to_dict() for element in self.elements],
        }

    @classmethod
    def from_dict(cls, data: Any) -> "CanvasDocument":
        if not isinstance(data, dict):
            raise ValueError("canvas must be an object")
        raw_elements = data.get("elements", [])
        if not isinstance(raw_elements, list):
            raise ValueError("canvas elements must be a list")
        return cls(
            name=data.get("name", "main.py"),
            background=data.get("background", DEFAULT_CANVAS_BACKGROUND),
            elements=[Element.from_dict(item) for item in raw_elements],
        )


@dataclass(slots=True)
class Project:
    """A Pystructor file or a project containing one or more canvas files."""

    kind: str
    name: str
    files: list[CanvasDocument]
    active_file: str

    def __post_init__(self) -> None:
        if self.kind not in {"file", "project"}:
            raise ValueError("document kind must be 'file' or 'project'")
        self.name = validate_name(self.name, "project name" if self.kind == "project" else "file name")
        if not isinstance(self.files, list) or not self.files:
            raise ValueError("a document must contain at least one canvas file")
        if len(self.files) > 500:
            raise ValueError("a project cannot contain more than 500 files")
        if not all(isinstance(canvas, CanvasDocument) for canvas in self.files):
            raise ValueError("files must contain CanvasDocument objects")
        names = [canvas.name.casefold() for canvas in self.files]
        if len(names) != len(set(names)):
            raise ValueError("canvas file names must be unique")
        self.active_file = validate_name(self.active_file, "active file")
        if self.active_file.casefold() not in set(names):
            raise ValueError("active file does not exist in this document")
        if self.kind == "file" and len(self.files) != 1:
            raise ValueError("a single-file document must contain exactly one canvas")

    @classmethod
    def new_file(cls, file_name: str = "main.py") -> "Project":
        canvas = CanvasDocument(name=file_name)
        return cls(kind="file", name=canvas.name, files=[canvas], active_file=canvas.name)

    @classmethod
    def new_project(cls, project_name: str, first_file: str = "main.py") -> "Project":
        canvas = CanvasDocument(name=first_file)
        return cls(kind="project", name=project_name, files=[canvas], active_file=canvas.name)

    @property
    def is_project(self) -> bool:
        return self.kind == "project"

    @property
    def active_canvas(self) -> CanvasDocument:
        for canvas in self.files:
            if canvas.name.casefold() == self.active_file.casefold():
                return canvas
        # The constructor validates this invariant; keep a defensive error here.
        raise ValueError("active canvas is missing")

    def select_file(self, file_name: str) -> CanvasDocument:
        candidate = validate_name(file_name, "file name")
        for canvas in self.files:
            if canvas.name.casefold() == candidate.casefold():
                self.active_file = canvas.name
                return canvas
        raise ValueError(f"file {candidate!r} does not exist in this project")

    def add_file(self, file_name: str) -> CanvasDocument:
        if not self.is_project:
            raise ValueError("new files can only be added to a project")
        candidate = validate_name(file_name, "file name")
        if any(canvas.name.casefold() == candidate.casefold() for canvas in self.files):
            raise ValueError(f"a file named {candidate!r} already exists")
        canvas = CanvasDocument(name=candidate)
        self.files.append(canvas)
        self.active_file = canvas.name
        return canvas

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": FORMAT_NAME,
            "version": FORMAT_VERSION,
            "kind": self.kind,
            "name": self.name,
            "active_file": self.active_file,
            "files": [canvas.to_dict() for canvas in self.files],
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Project":
        if not isinstance(data, dict):
            raise ProjectFormatError("The selected file is not a Pystructor project.")
        if data.get("format") != FORMAT_NAME:
            raise ProjectFormatError("This file is not a Pystructor project file.")
        version = data.get("version")
        if version != FORMAT_VERSION:
            raise ProjectFormatError(
                f"Unsupported Pystructor project version: {version!r}. "
                f"This version supports format {FORMAT_VERSION}."
            )
        raw_files = data.get("files")
        if not isinstance(raw_files, list):
            raise ProjectFormatError("The project does not contain a valid files list.")
        try:
            return cls(
                kind=data.get("kind"),
                name=data.get("name"),
                files=[CanvasDocument.from_dict(item) for item in raw_files],
                active_file=data.get("active_file"),
            )
        except (TypeError, ValueError) as exc:
            raise ProjectFormatError(f"The Pystructor project is invalid: {exc}") from exc


def generate_python(canvas: CanvasDocument, window_title: str | None = None) -> str:
    """Generate a runnable Tkinter program matching the selected canvas."""
    title = window_title or canvas.name
    lines = [
        "import tkinter as tk",
        "",
        "",
        "def main() -> None:",
        "    root = tk.Tk()",
        f"    root.title({title!r})",
        f"    root.geometry({f'{CANVAS_WIDTH}x{CANVAS_HEIGHT}'!r})",
        f"    root.configure(bg={canvas.background!r})",
        "    root.minsize(480, 320)",
        "    root.resizable(True, True)",
        "",
    ]

    for index, element in enumerate(canvas.elements, start=1):
        variable = f"widget_{index}"
        if element.kind == "button":
            lines.extend(
                [
                    f"    {variable} = tk.Button(",
                    "        root,",
                    f"        text={element.text!r},",
                    f"        bg={element.fill!r},",
                    f"        fg={element.text_color!r},",
                    f"        activebackground={element.fill!r},",
                    f"        activeforeground={element.text_color!r},",
                    f"        font=('Segoe UI', {element.font_size}, 'bold'),",
                    "        padx=16,",
                    "        pady=9,",
                    "        relief='flat',",
                    "        bd=0,",
                    "        cursor='hand2',",
                    "    )",
                    f"    {variable}.place(x={element.x}, y={element.y})",
                    "",
                ]
            )
        else:
            fill = element.fill or canvas.background
            lines.extend(
                [
                    f"    {variable} = tk.Label(",
                    "        root,",
                    f"        text={element.text!r},",
                    f"        bg={fill!r},",
                    f"        fg={element.text_color!r},",
                    f"        font=('Segoe UI', {element.font_size}),",
                    "        anchor='nw',",
                    "        justify='left',",
                    "        padx=2,",
                    "        pady=2,",
                    "    )",
                    f"    {variable}.place(x={element.x}, y={element.y})",
                    "",
                ]
            )

    lines.extend(["    root.mainloop()", "", "", "if __name__ == '__main__':", "    main()", ""])
    return "\n".join(lines)


def export_python(
    canvas: CanvasDocument,
    path: str | os.PathLike[str],
    window_title: str | None = None,
) -> Path:
    """Atomically export a canvas as a standalone .py file."""
    destination = Path(path).expanduser().resolve()
    if destination.suffix.lower() != ".py":
        raise ValueError("Python source exports must use the .py extension")
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = generate_python(canvas, window_title)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_file.write(source)
            temporary_path = Path(temporary_file.name)
        temporary_path.replace(destination)
    except OSError:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise
    return destination


def save_project(project: Project, path: str | os.PathLike[str]) -> Path:
    """Atomically write a project file and return its absolute path."""
    destination = Path(path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(project.to_dict(), ensure_ascii=False, indent=2) + "\n"
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_file.write(payload)
            temporary_path = Path(temporary_file.name)
        temporary_path.replace(destination)
    except OSError:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise
    return destination


def load_project(path: str | os.PathLike[str]) -> Project:
    """Load and validate a saved Pystructor project."""
    source = Path(path).expanduser()
    try:
        with source.open("r", encoding="utf-8-sig") as project_file:
            data = json.load(project_file)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProjectFormatError(f"Could not read project file: {exc}") from exc
    return Project.from_dict(data)


def config_directory() -> Path:
    """Return the platform-appropriate per-user Pystructor settings directory."""
    if os.name == "nt":
        root = os.environ.get("APPDATA")
        base = Path(root) if root else Path.home() / "AppData" / "Roaming"
        return base / "Pystructor"
    root = os.environ.get("XDG_CONFIG_HOME")
    base = Path(root) if root else Path.home() / ".config"
    return base / "pystructor"


def load_recent_files(config_dir: str | os.PathLike[str] | None = None) -> list[dict[str, str]]:
    """Read recent project paths, ignoring a missing or malformed history file."""
    history_path = Path(config_dir or config_directory()) / "recent.json"
    try:
        with history_path.open("r", encoding="utf-8") as history_file:
            data = json.load(history_file)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return []
    if not isinstance(data, list):
        return []
    recent: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        raw_path = item.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            continue
        normalized = os.path.normcase(os.path.abspath(os.path.expanduser(raw_path)))
        if normalized in seen:
            continue
        seen.add(normalized)
        recent.append(
            {
                "path": os.path.abspath(os.path.expanduser(raw_path)),
                "name": str(item.get("name") or Path(raw_path).stem),
                "kind": str(item.get("kind") or "file"),
            }
        )
        if len(recent) == 12:
            break
    return recent


def remember_recent_file(
    path: str | os.PathLike[str],
    name: str,
    kind: str,
    config_dir: str | os.PathLike[str] | None = None,
) -> list[dict[str, str]]:
    """Put a project at the top of recent history and persist the bounded list."""
    absolute_path = os.path.abspath(os.path.expanduser(os.fspath(path)))
    normalized_path = os.path.normcase(absolute_path)
    recent = [
        item
        for item in load_recent_files(config_dir)
        if os.path.normcase(os.path.abspath(item["path"])) != normalized_path
    ]
    recent.insert(0, {"path": absolute_path, "name": str(name), "kind": str(kind)})
    recent = recent[:12]
    history_path = Path(config_dir or config_directory()) / "recent.json"
    try:
        history_path.parent.mkdir(parents=True, exist_ok=True)
        history_path.write_text(json.dumps(recent, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError:
        # Recent-file history is a convenience; inability to save it must not
        # prevent opening or saving the actual project.
        pass
    return recent
