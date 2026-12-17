"""Designer canvas plus all element addition and editing controls."""

from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

from pystructor_core import (
    CANVAS_HEIGHT, CANVAS_WIDTH, DEFAULT_BUTTON_BACKGROUND, DEFAULT_TEXT_COLOR, Element,
)
from .dialogs import CanvasSettingsDialog
from .theme import BOARD_X, BOARD_Y, COLOR_ACCENT, COLOR_CANVAS_OUTSIDE, UI_FONT


class ElementsMixin:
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
        self.canvas_size_label = ttk.Label(
            sidebar,
            text=self._canvas_size_text(),
            style="PanelMuted.TLabel",
            wraplength=160,
            justify="left",
        )
        self.canvas_size_label.pack(anchor="w", pady=(15, 7))
        ttk.Button(
            sidebar,
            text="Настроить размер…",
            style="Quiet.TButton",
            command=self._edit_canvas_size,
        ).pack(fill="x")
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
            width=CANVAS_WIDTH + 2 * BOARD_X,
            height=CANVAS_HEIGHT + 2 * BOARD_Y,
            bg=COLOR_CANVAS_OUTSIDE,
            highlightthickness=0,
            bd=0,
            scrollregion=(0, 0, CANVAS_WIDTH + 2 * BOARD_X, CANVAS_HEIGHT + 2 * BOARD_Y),
        )
        vertical = ttk.Scrollbar(canvas_frame, orient="vertical", command=self.canvas.yview)
        horizontal = ttk.Scrollbar(canvas_frame, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        canvas_frame.rowconfigure(0, weight=1)
        canvas_frame.columnconfigure(0, weight=1)
        self.canvas.bind("<Configure>", self._resize_canvas_preview)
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

    def _canvas_size_text(self) -> str:
        if self.project is None:
            return "Реальный размер: —"
        canvas = self.project.active_canvas
        return f"Реальный размер: {canvas.width} × {canvas.height} px"

    def _edit_canvas_size(self) -> None:
        if self.project is None:
            return
        canvas = self.project.active_canvas
        dialog = CanvasSettingsDialog(self.root, canvas.width, canvas.height)
        self.root.wait_window(dialog)
        if dialog.result is None or dialog.result == (canvas.width, canvas.height):
            return
        try:
            canvas.resize(*dialog.result)
        except ValueError as exc:
            messagebox.showerror("Не удалось изменить размер холста", str(exc), parent=self.root)
            return
        self._resize_canvas_preview()
        self._populate_inspector()
        self._mark_dirty(f"Размер холста изменён: {canvas.width} × {canvas.height}")

    def _resize_canvas_preview(self, _event: tk.Event | None = None) -> None:
        if self.canvas is None or self.project is None:
            return
        document = self.project.active_canvas
        viewport_width = self.canvas.winfo_width()
        viewport_height = self.canvas.winfo_height()
        if viewport_width <= 1:
            viewport_width = CANVAS_WIDTH + 2 * BOARD_X
        if viewport_height <= 1:
            viewport_height = CANVAS_HEIGHT + 2 * BOARD_Y
        available_width = max(1, viewport_width - 2 * BOARD_X)
        available_height = max(1, viewport_height - 2 * BOARD_Y)
        self.canvas_preview_scale = min(1.0, available_width / document.width, available_height / document.height)
        self._render_canvas()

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
        self.x_entry = ttk.Spinbox(position, from_=0, to=self.project.active_canvas.width, textvariable=self.x_var, width=7)
        self.y_entry = ttk.Spinbox(position, from_=0, to=self.project.active_canvas.height, textvariable=self.y_var, width=7)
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
        scale = max(0.001, min(1.0, float(getattr(self, "canvas_preview_scale", 1.0))))
        board_width = document.width * scale
        board_height = document.height * scale
        right = BOARD_X + board_width
        bottom = BOARD_Y + board_height
        canvas.configure(scrollregion=(0, 0, right + BOARD_X, bottom + BOARD_Y))
        if hasattr(self, "canvas_size_label"):
            self.canvas_size_label.configure(text=self._canvas_size_text())
        canvas.create_rectangle(
            BOARD_X + 5 * scale,
            BOARD_Y + 7 * scale,
            right + 5 * scale,
            bottom + 7 * scale,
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
            width=max(1, round(scale)),
            tags=("board",),
        )
        if not document.elements:
            canvas.create_text(
                BOARD_X + board_width / 2,
                BOARD_Y + board_height / 2,
                text="Холст пустой\nДобавьте кнопку или текст слева",
                fill="#98A2B3",
                font=(UI_FONT, max(8, round(13 * scale))),
                justify="center",
                tags=("empty-hint",),
            )

        for element in document.elements:
            tag = f"element-id:{element.id}"
            tags = ("element", tag)
            px = BOARD_X + element.x * scale
            py = BOARD_Y + element.y * scale
            font_size = max(1, round(element.font_size * scale))
            if element.kind == "button":
                pad_x = max(1, round(16 * scale))
                pad_y = max(1, round(9 * scale))
                text_id = canvas.create_text(
                    px + pad_x,
                    py + pad_y,
                    anchor="nw",
                    text=element.text,
                    fill=element.text_color,
                    font=(UI_FONT, font_size, "bold"),
                    justify="left",
                    tags=tags,
                )
                bounds = canvas.bbox(text_id) or (px + pad_x, py + pad_y, px + pad_x + 32 * scale, py + pad_y + 21 * scale)
                rect_id = canvas.create_rectangle(
                    bounds[0] - pad_x,
                    bounds[1] - pad_y,
                    bounds[2] + pad_x,
                    bounds[3] + pad_y,
                    fill=element.fill or DEFAULT_BUTTON_BACKGROUND,
                    outline=element.fill or DEFAULT_BUTTON_BACKGROUND,
                    width=max(1, round(scale)),
                    tags=tags,
                )
                canvas.tag_lower(rect_id, text_id)
            else:
                inset = max(1, round(2 * scale))
                text_id = canvas.create_text(
                    px + inset,
                    py + inset,
                    anchor="nw",
                    text=element.text,
                    fill=element.text_color,
                    font=(UI_FONT, font_size),
                    justify="left",
                    tags=tags,
                )
                if element.fill is not None:
                    bounds = canvas.bbox(text_id) or (px + inset, py + inset, px + inset + 20 * scale, py + inset + 22 * scale)
                    margin_x = max(1, round(4 * scale))
                    margin_y = max(1, round(3 * scale))
                    rect_id = canvas.create_rectangle(
                        bounds[0] - margin_x,
                        bounds[1] - margin_y,
                        bounds[2] + margin_x,
                        bounds[3] + margin_y,
                        fill=element.fill,
                        outline=element.fill,
                        width=max(1, round(scale)),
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
        document = self.project.active_canvas
        scale = max(0.001, float(getattr(self, "canvas_preview_scale", 1.0)))
        dx = max(BOARD_X - bounds[0], min(dx, BOARD_X + document.width * scale - bounds[2]))
        dy = max(BOARD_Y - bounds[1], min(dy, BOARD_Y + document.height * scale - bounds[3]))
        next_x = max(0, min(document.width, round(element.x + dx / scale)))
        next_y = max(0, min(document.height, round(element.y + dy / scale)))
        move_x = (next_x - element.x) * scale
        move_y = (next_y - element.y) * scale
        if move_x or move_y:
            self.canvas.move(f"element-id:{element.id}", move_x, move_y)
            element.x = next_x
            element.y = next_y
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
        canvas = self.project.active_canvas
        element = canvas.get_element(self.selected_id)
        self.x_entry.configure(to=canvas.width)
        self.y_entry.configure(to=canvas.height)
        if hasattr(self, "canvas_size_label"):
            self.canvas_size_label.configure(text=self._canvas_size_text())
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
            canvas = self.project.active_canvas
            invalid_x = not 0 <= x <= canvas.width and x != element.x
            invalid_y = not 0 <= y <= canvas.height and y != element.y
            if invalid_x or invalid_y:
                raise ValueError(f"Новые координаты должны быть от 0 до {canvas.width} по X и от 0 до {canvas.height} по Y.")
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
