"use strict";

const CANVAS_WIDTH = 840;
const CANVAS_HEIGHT = 520;
const FORMAT_NAME = "pystructor";
const FORMAT_VERSION = 1;
const RECENT_KEY = "pystructor.web.recent.v1";
const DEFAULT_BUTTON_FILL = "#6558D3";
const DEFAULT_TEXT_COLOR = "#202638";

const $ = (id) => document.getElementById(id);
const homeView = $("homeView");
const editorView = $("editorView");
const canvasSurface = $("canvasSurface");
const canvasViewport = $("canvasViewport");
const statusMessage = $("statusMessage");
const projectPicker = $("projectFileInput");

let project = null;
let activeView = "constructor";
let selectedId = null;
let dragState = null;
let statusTimer = null;

function makeId() {
  if (globalThis.crypto && typeof globalThis.crypto.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }
  return `item-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function validateName(value, label = "Имя") {
  const name = String(value ?? "").trim();
  if (!name) throw new Error(`${label}: введите непустое название.`);
  const invalid = '<>:"/\\|?*';
  if (name === "." || name === ".." || name.endsWith(".") || [...name].some((char) => char.charCodeAt(0) < 32 || invalid.includes(char))) {
    throw new Error(`${label}: используйте имя без символов, запрещённых в Windows.`);
  }
  const reserved = /^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?$/i;
  if (reserved.test(name)) throw new Error(`${label}: это зарезервированное имя Windows.`);
  if (name.length > 120) throw new Error(`${label}: максимум 120 символов.`);
  return name;
}

function normalizeColor(value, fallback, label) {
  const color = typeof value === "string" ? value : fallback;
  if (!/^#[\da-f]{6}$/i.test(color)) throw new Error(`${label}: ожидается цвет формата #RRGGBB.`);
  return color.toUpperCase();
}

function normalizeProject(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Файл не содержит документ Pystructor.");
  }
  if (raw.format !== FORMAT_NAME || raw.version !== FORMAT_VERSION) {
    throw new Error("Неподдерживаемый формат. Откройте файл .pystructor или JSON, сохранённый в Pystructor.");
  }
  if (!["file", "project"].includes(raw.kind)) throw new Error("В документе указан неизвестный тип.");
  const name = validateName(raw.name, raw.kind === "project" ? "Название проекта" : "Имя файла");
  if (!Array.isArray(raw.files) || raw.files.length < 1 || raw.files.length > 500) {
    throw new Error("В документе должен быть хотя бы один файл.");
  }

  const files = raw.files.map((rawCanvas) => {
    if (!rawCanvas || typeof rawCanvas !== "object" || Array.isArray(rawCanvas)) {
      throw new Error("Не удалось прочитать один из файлов проекта.");
    }
    const fileName = validateName(rawCanvas.name, "Имя файла");
    const background = normalizeColor(rawCanvas.background, "#FFFFFF", "Фон холста");
    if (!Array.isArray(rawCanvas.elements) || rawCanvas.elements.length > 1000) {
      throw new Error(`Файл «${fileName}» содержит неправильный список элементов.`);
    }
    const ids = new Set();
    const elements = rawCanvas.elements.map((rawElement) => {
      if (!rawElement || typeof rawElement !== "object" || !["button", "text"].includes(rawElement.kind)) {
        throw new Error(`В файле «${fileName}» найден неизвестный элемент.`);
      }
      const id = typeof rawElement.id === "string" && rawElement.id ? rawElement.id : makeId();
      if (ids.has(id)) throw new Error(`В файле «${fileName}» повторяется идентификатор элемента.`);
      ids.add(id);
      const text = typeof rawElement.text === "string" ? rawElement.text : "";
      if (text.length > 2000) throw new Error("Текст элемента слишком длинный.");
      const numberInRange = (value, fallback, maximum, label) => {
        const number = Number(value ?? fallback);
        if (!Number.isFinite(number)) throw new Error(`${label}: требуется число.`);
        return Math.max(0, Math.min(maximum, Math.round(number)));
      };
      const fontSize = Number(rawElement.font_size ?? 16);
      if (!Number.isFinite(fontSize) || fontSize < 8 || fontSize > 72) {
        throw new Error("Размер шрифта должен быть от 8 до 72.");
      }
      const fillValue = rawElement.fill ?? null;
      const fill = fillValue === null && rawElement.kind === "text"
        ? null
        : normalizeColor(fillValue, DEFAULT_BUTTON_FILL, "Заливка элемента");
      return {
        id,
        kind: rawElement.kind,
        text,
        x: numberInRange(rawElement.x, 40, CANVAS_WIDTH, "Координата X"),
        y: numberInRange(rawElement.y, 40, CANVAS_HEIGHT, "Координата Y"),
        fill,
        text_color: normalizeColor(rawElement.text_color ?? rawElement.textColor, DEFAULT_TEXT_COLOR, "Цвет текста"),
        font_size: Math.round(fontSize),
      };
    });
    return { name: fileName, background, elements };
  });

  const fileNames = files.map((file) => file.name.toLowerCase());
  if (new Set(fileNames).size !== fileNames.length) throw new Error("В проекте есть файлы с одинаковыми именами.");
  if (raw.kind === "file" && files.length !== 1) throw new Error("Документ типа «Файл» должен содержать один макет.");
  const active = files.find((file) => file.name.toLowerCase() === String(raw.active_file ?? "").toLowerCase());
  if (!active) throw new Error("Активный файл не найден в проекте.");

  return {
    format: FORMAT_NAME,
    version: FORMAT_VERSION,
    kind: raw.kind,
    name,
    active_file: active.name,
    files,
    localId: typeof raw.localId === "string" ? raw.localId : makeId(),
  };
}

function createProject(kind, name, fileName) {
  const checkedFile = validateName(fileName, kind === "project" ? "Имя первого файла" : "Имя файла");
  const checkedName = validateName(name, kind === "project" ? "Название проекта" : "Имя файла");
  const canvas = { name: checkedFile, background: "#FFFFFF", elements: [] };
  return {
    format: FORMAT_NAME,
    version: FORMAT_VERSION,
    kind,
    name: kind === "project" ? checkedName : checkedFile,
    active_file: checkedFile,
    files: [canvas],
    localId: makeId(),
  };
}

function serializedProject(source = project) {
  return {
    format: FORMAT_NAME,
    version: FORMAT_VERSION,
    kind: source.kind,
    name: source.name,
    active_file: source.active_file,
    files: source.files.map((canvas) => ({
      name: canvas.name,
      background: canvas.background,
      elements: canvas.elements.map((element) => ({
        id: element.id,
        kind: element.kind,
        text: element.text,
        x: element.x,
        y: element.y,
        fill: element.fill,
        text_color: element.text_color,
        font_size: element.font_size,
      })),
    })),
  };
}

function currentCanvas() {
  if (!project) return null;
  return project.files.find((canvas) => canvas.name.toLowerCase() === project.active_file.toLowerCase()) || null;
}

function selectedElement() {
  return currentCanvas()?.elements.find((element) => element.id === selectedId) || null;
}

function recentEntries() {
  try {
    const value = JSON.parse(localStorage.getItem(RECENT_KEY) || "[]");
    return Array.isArray(value) ? value.filter((entry) => entry && entry.document && typeof entry.id === "string") : [];
  } catch (_error) {
    return [];
  }
}

function updateRecent() {
  if (!project) return;
  const entry = {
    id: project.localId || makeId(),
    name: project.name,
    kind: project.kind,
    updated: new Date().toISOString(),
    document: serializedProject(),
  };
  project.localId = entry.id;
  const entries = recentEntries().filter((item) => item.id !== entry.id);
  entries.unshift(entry);
  try {
    localStorage.setItem(RECENT_KEY, JSON.stringify(entries.slice(0, 10)));
  } catch (_error) {
    showStatus("Браузер не сохранил историю. Скачайте файл кнопкой «Сохранить».");
  }
}

function showStatus(message, duration = 2600) {
  statusMessage.textContent = message;
  statusMessage.classList.add("is-visible");
  if (statusTimer) window.clearTimeout(statusTimer);
  statusTimer = window.setTimeout(() => statusMessage.classList.remove("is-visible"), duration);
}

function showHome() {
  editorView.hidden = true;
  homeView.hidden = false;
  project = null;
  selectedId = null;
  renderRecent();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function openEditor(message = "Готово") {
  if (!project) return;
  homeView.hidden = true;
  editorView.hidden = false;
  selectedId = null;
  activeView = "constructor";
  renderFileTabs();
  renderSurface();
  syncInspector();
  setView("constructor");
  updateDocumentTitle();
  showStatus(message);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function updateDocumentTitle() {
  if (!project) return;
  const canvas = currentCanvas();
  $("documentTitle").textContent = canvas ? `${project.name} · ${canvas.name}` : project.name;
}

function renderRecent() {
  const list = $("recentList");
  const entries = recentEntries();
  list.replaceChildren();
  $("emptyRecent").hidden = entries.length > 0;
  for (const entry of entries) {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "recent-card";
    const icon = document.createElement("span");
    icon.className = "recent-file-icon";
    icon.textContent = entry.kind === "project" ? "PRJ" : "FILE";
    const copy = document.createElement("span");
    copy.className = "recent-copy";
    const title = document.createElement("strong");
    title.textContent = entry.name || "Без названия";
    const info = document.createElement("small");
    const date = entry.updated ? new Date(entry.updated).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" }) : "Локальный файл";
    info.textContent = `${entry.kind === "project" ? "Проект" : "Файл"} · ${date}`;
    copy.append(title, info);
    const arrow = document.createElement("span");
    arrow.className = "action-arrow";
    arrow.textContent = "→";
    card.append(icon, copy, arrow);
    card.addEventListener("click", () => openRecent(entry.id));
    list.append(card);
  }
}

function openRecent(id) {
  const entry = recentEntries().find((item) => item.id === id);
  if (!entry) return;
  try {
    project = normalizeProject(entry.document);
    project.localId = entry.id;
    openEditor("Открыт недавний документ");
  } catch (error) {
    showStatus(error.message);
  }
}

function setView(view) {
  activeView = view;
  const isConstructor = view === "constructor";
  $("constructorView").hidden = !isConstructor;
  $("codeView").hidden = isConstructor;
  $("constructorTab").classList.toggle("is-active", isConstructor);
  $("codeTab").classList.toggle("is-active", !isConstructor);
  $("constructorTab").setAttribute("aria-pressed", String(isConstructor));
  $("codeTab").setAttribute("aria-pressed", String(!isConstructor));
  if (!isConstructor) renderCode();
  updateDocumentTitle();
}

function renderFileTabs() {
  const tabs = $("projectTabs");
  tabs.replaceChildren();
  if (!project || project.kind !== "project") {
    tabs.hidden = true;
    return;
  }
  tabs.hidden = false;
  const label = document.createElement("span");
  label.className = "project-tabs-label";
  label.textContent = "ФАЙЛЫ";
  tabs.append(label);
  for (const canvas of project.files) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `project-tab${canvas.name === project.active_file ? " is-active" : ""}`;
    button.textContent = canvas.name;
    button.addEventListener("click", () => {
      if (canvas.name === project.active_file) return;
      project.active_file = canvas.name;
      selectedId = null;
      renderFileTabs();
      renderSurface();
      syncInspector();
      updateDocumentTitle();
      updateRecent();
      showStatus(`Открыт файл ${canvas.name}`);
      if (activeView === "code") renderCode();
    });
    tabs.append(button);
  }
  const add = document.createElement("button");
  add.type = "button";
  add.className = "project-add-tab";
  add.textContent = "＋ Новый файл";
  add.addEventListener("click", openAddFileDialog);
  tabs.append(add);
}

function openAddFileDialog() {
  if (!project || project.kind !== "project") return;
  $("newFileNameInput").value = `screen${project.files.length + 1}.py`;
  $("addFileError").textContent = "";
  openDialog($("addFileDialog"));
  window.setTimeout(() => $("newFileNameInput").focus(), 30);
}

function openDialog(dialog) {
  if (typeof dialog.showModal === "function") dialog.showModal();
  else dialog.setAttribute("open", "");
}

function closeDialog(dialog) {
  if (typeof dialog.close === "function") dialog.close();
  else dialog.removeAttribute("open");
}

function updateCanvasItemPosition(node, element) {
  node.style.left = `${(element.x / CANVAS_WIDTH) * 100}%`;
  node.style.top = `${(element.y / CANVAS_HEIGHT) * 100}%`;
}

function applyCanvasItemStyles(node, element) {
  const canvas = currentCanvas();
  const scale = (canvasSurface.clientWidth || CANVAS_WIDTH) / CANVAS_WIDTH;
  node.style.fontSize = `${Math.max(11, element.font_size * scale)}px`;
  node.style.color = element.text_color;
  node.style.backgroundColor = element.fill || canvas.background;
  if (element.kind === "button") {
    node.style.padding = `${Math.max(6, 9 * scale)}px ${Math.max(10, 16 * scale)}px`;
  } else {
    node.style.padding = `${Math.max(1, 2 * scale)}px`;
  }
  updateCanvasItemPosition(node, element);
}

function renderSurface() {
  if (!project) return;
  const canvas = currentCanvas();
  if (!canvas) return;
  canvasSurface.replaceChildren();
  canvasSurface.style.backgroundColor = canvas.background;
  $("canvasBackground").value = canvas.background;
  $("backgroundValue").textContent = canvas.background;

  if (canvas.elements.length === 0) {
    const empty = document.createElement("div");
    empty.className = "canvas-empty";
    empty.innerHTML = "Холст пустой<br>Добавьте кнопку или текст слева";
    canvasSurface.append(empty);
  }

  for (const element of canvas.elements) {
    const node = document.createElement(element.kind === "button" ? "button" : "div");
    if (element.kind === "button") node.type = "button";
    node.className = `canvas-item ${element.kind === "button" ? "button-item" : "text-item"}${element.id === selectedId ? " is-selected" : ""}`;
    node.dataset.id = element.id;
    node.tabIndex = 0;
    node.setAttribute("aria-label", `${element.kind === "button" ? "Кнопка" : "Текст"}: ${element.text}`);
    if (element.kind === "text") node.setAttribute("role", "button");
    node.textContent = element.text;
    applyCanvasItemStyles(node, element);
    node.addEventListener("pointerdown", (event) => beginDrag(event, node));
    node.addEventListener("pointermove", moveDrag);
    node.addEventListener("pointerup", finishDrag);
    node.addEventListener("pointercancel", finishDrag);
    node.addEventListener("click", (event) => {
      event.preventDefault();
      selectElement(element.id);
    });
    node.addEventListener("keydown", (event) => {
      if (element.kind === "text" && (event.key === "Enter" || event.key === " ")) {
        event.preventDefault();
        selectElement(element.id);
      }
    });
    canvasSurface.append(node);
  }
}

function selectElement(id) {
  selectedId = id;
  for (const node of canvasSurface.querySelectorAll(".canvas-item")) {
    node.classList.toggle("is-selected", node.dataset.id === selectedId);
  }
  syncInspector();
}

function syncInspector() {
  const element = selectedElement();
  const properties = $("elementProperties");
  properties.disabled = !element;
  $("noSelectionHint").hidden = Boolean(element);
  if (!element) {
    $("selectedTitle").textContent = "Ничего не выбрано";
    $("selectedKind").textContent = "Выберите элемент на холсте";
    $("elementText").value = "";
    $("elementX").value = "";
    $("elementY").value = "";
    $("elementFontSize").value = "";
    $("clearFillButton").hidden = true;
    return;
  }
  $("selectedTitle").textContent = element.text || "Без названия";
  $("selectedKind").textContent = element.kind === "button" ? "Кнопка" : "Текстовый элемент";
  $("elementText").value = element.text;
  $("elementFill").value = element.fill || currentCanvas().background;
  $("fillValue").textContent = element.fill || "ПРОЗРАЧНО";
  $("elementTextColor").value = element.text_color;
  $("textColorValue").textContent = element.text_color;
  $("elementX").value = element.x;
  $("elementY").value = element.y;
  $("elementFontSize").value = element.font_size;
  $("clearFillButton").hidden = element.kind === "button";
}

function beginDrag(event, node) {
  const element = currentCanvas()?.elements.find((item) => item.id === node.dataset.id);
  if (!element) return;
  event.preventDefault();
  selectElement(element.id);
  const scale = (canvasSurface.clientWidth || CANVAS_WIDTH) / CANVAS_WIDTH;
  dragState = {
    id: element.id,
    pointerId: event.pointerId,
    startX: event.clientX,
    startY: event.clientY,
    originalX: element.x,
    originalY: element.y,
    scale,
    moved: false,
    node,
  };
  node.classList.add("is-dragging");
  try { node.setPointerCapture(event.pointerId); } catch (_error) { /* Pointer capture is not required on older browsers. */ }
}

function moveDrag(event) {
  if (!dragState || event.pointerId !== dragState.pointerId) return;
  event.preventDefault();
  const element = currentCanvas()?.elements.find((item) => item.id === dragState.id);
  if (!element) return;
  const dx = (event.clientX - dragState.startX) / dragState.scale;
  const dy = (event.clientY - dragState.startY) / dragState.scale;
  const nextX = Math.max(0, Math.min(CANVAS_WIDTH - 24, Math.round(dragState.originalX + dx)));
  const nextY = Math.max(0, Math.min(CANVAS_HEIGHT - 24, Math.round(dragState.originalY + dy)));
  if (nextX !== element.x || nextY !== element.y) dragState.moved = true;
  element.x = nextX;
  element.y = nextY;
  updateCanvasItemPosition(dragState.node, element);
  $("elementX").value = element.x;
  $("elementY").value = element.y;
}

function finishDrag(event) {
  if (!dragState || (event && event.pointerId !== dragState.pointerId)) return;
  const moved = dragState.moved;
  dragState.node.classList.remove("is-dragging");
  try { dragState.node.releasePointerCapture(dragState.pointerId); } catch (_error) { /* Capture may already be released. */ }
  dragState = null;
  if (moved) {
    syncInspector();
    markChanged("Элемент перемещён");
  }
}

function findCanvasNode(id) {
  return [...canvasSurface.querySelectorAll(".canvas-item")].find((node) => node.dataset.id === id) || null;
}

function markChanged(message) {
  updateRecent();
  showStatus(`${message} · черновик сохранён в этом браузере`);
}

function addElement(kind) {
  const canvas = currentCanvas();
  if (!canvas || canvas.elements.length >= 1000) return;
  const count = canvas.elements.filter((item) => item.kind === kind).length + 1;
  const element = kind === "button"
    ? {
        id: makeId(), kind, text: count === 1 ? "Кнопка" : `Кнопка ${count}`,
        x: 40 + ((count - 1) % 5) * 24, y: 40 + ((count - 1) % 5) * 24,
        fill: DEFAULT_BUTTON_FILL, text_color: "#FFFFFF", font_size: 15,
      }
    : {
        id: makeId(), kind, text: count === 1 ? "Новый текст" : `Текст ${count}`,
        x: 64 + ((count - 1) % 5) * 24, y: 64 + ((count - 1) % 5) * 24,
        fill: null, text_color: DEFAULT_TEXT_COLOR, font_size: 20,
      };
  canvas.elements.push(element);
  selectedId = element.id;
  renderSurface();
  syncInspector();
  markChanged(kind === "button" ? "Добавлена кнопка" : "Добавлен текст");
  window.setTimeout(() => $("elementText").focus(), 30);
}

function updateTextProperty() {
  const element = selectedElement();
  if (!element) return;
  element.text = $("elementText").value;
  $("selectedTitle").textContent = element.text || "Без названия";
  const node = findCanvasNode(element.id);
  if (node) node.textContent = element.text;
  markChanged("Изменён текст элемента");
}

function updateColorProperty(key, value, label) {
  const element = selectedElement();
  if (!element) return;
  element[key] = value.toUpperCase();
  const node = findCanvasNode(element.id);
  if (node) applyCanvasItemStyles(node, element);
  if (key === "fill") $("fillValue").textContent = element.fill || "ПРОЗРАЧНО";
  if (key === "text_color") $("textColorValue").textContent = element.text_color;
  markChanged(label);
}

function updateNumericProperty(key, inputId, minimum, maximum, label) {
  const element = selectedElement();
  if (!element) return;
  const raw = Number($(inputId).value);
  if (!Number.isFinite(raw)) {
    syncInspector();
    return;
  }
  element[key] = Math.max(minimum, Math.min(maximum, Math.round(raw)));
  const node = findCanvasNode(element.id);
  if (node) {
    if (key === "font_size") applyCanvasItemStyles(node, element);
    else updateCanvasItemPosition(node, element);
  }
  syncInspector();
  markChanged(label);
}

function deleteSelectedElement() {
  const canvas = currentCanvas();
  if (!canvas || !selectedId) return;
  canvas.elements = canvas.elements.filter((element) => element.id !== selectedId);
  selectedId = null;
  renderSurface();
  syncInspector();
  markChanged("Элемент удалён");
}

function renderCode() {
  if (!project) return;
  $("codeOutput").textContent = generatePython();
}

function pythonString(value) {
  let result = "'";
  for (const char of String(value)) {
    const code = char.codePointAt(0);
    if (char === "\\") result += "\\\\";
    else if (char === "'") result += "\\'";
    else if (char === "\n") result += "\\n";
    else if (char === "\r") result += "\\r";
    else if (char === "\t") result += "\\t";
    else if (char === "\0") result += "\\x00";
    else if (code < 32 || code === 127) result += `\\x${code.toString(16).padStart(2, "0")}`;
    else result += char;
  }
  return `${result}'`;
}

function generatePython() {
  const canvas = currentCanvas();
  if (!canvas) return "";
  const title = project.kind === "project" ? project.name : canvas.name;
  const lines = [
    "import tkinter as tk",
    "",
    "",
    "def main() -> None:",
    "    root = tk.Tk()",
    `    root.title(${pythonString(title)})`,
    `    root.geometry(${pythonString(`${CANVAS_WIDTH}x${CANVAS_HEIGHT}`)})`,
    `    root.configure(bg=${pythonString(canvas.background)})`,
    "    root.minsize(480, 320)",
    "    root.resizable(True, True)",
    "",
  ];

  canvas.elements.forEach((element, index) => {
    const variable = `widget_${index + 1}`;
    if (element.kind === "button") {
      lines.push(
        `    ${variable} = tk.Button(`,
        "        root,",
        `        text=${pythonString(element.text)},`,
        `        bg=${pythonString(element.fill || DEFAULT_BUTTON_FILL)},`,
        `        fg=${pythonString(element.text_color)},`,
        `        activebackground=${pythonString(element.fill || DEFAULT_BUTTON_FILL)},`,
        `        activeforeground=${pythonString(element.text_color)},`,
        `        font=('Segoe UI', ${element.font_size}, 'bold'),`,
        "        padx=16,",
        "        pady=9,",
        "        relief='flat',",
        "        bd=0,",
        "        cursor='hand2',",
        "    )",
        `    ${variable}.place(x=${element.x}, y=${element.y})`,
        "",
      );
    } else {
      lines.push(
        `    ${variable} = tk.Label(`,
        "        root,",
        `        text=${pythonString(element.text)},`,
        `        bg=${pythonString(element.fill || canvas.background)},`,
        `        fg=${pythonString(element.text_color)},`,
        `        font=('Segoe UI', ${element.font_size}),`,
        "        anchor='nw',",
        "        justify='left',",
        "        padx=2,",
        "        pady=2,",
        "    )",
        `    ${variable}.place(x=${element.x}, y=${element.y})`,
        "",
      );
    }
  });

  lines.push("    root.mainloop()", "", "", "if __name__ == '__main__':", "    main()", "");
  return lines.join("\n");
}

async function copyCode() {
  const source = generatePython();
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(source);
    } else {
      const temporary = document.createElement("textarea");
      temporary.value = source;
      temporary.setAttribute("readonly", "");
      temporary.style.position = "fixed";
      temporary.style.opacity = "0";
      document.body.append(temporary);
      temporary.select();
      const copied = document.execCommand("copy");
      temporary.remove();
      if (!copied) throw new Error("Браузер не разрешил доступ к буферу обмена.");
    }
    showStatus("Весь код скопирован");
  } catch (error) {
    showStatus(error.message || "Не удалось скопировать код");
  }
}

function safeFileStem(value) {
  return String(value).replace(/[<>:"/\\|?*\x00-\x1F]/g, "-").replace(/[. ]+$/g, "").trim() || "pystructor";
}

async function exportFile(filename, content, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  if (typeof File === "function" && navigator.share && navigator.canShare) {
    const file = new File([blob], filename, { type: mimeType });
    if (navigator.canShare({ files: [file] })) {
      try {
        await navigator.share({ files: [file], title: filename });
        showStatus(`Готово: ${filename}`);
      } catch (error) {
        if (error.name === "AbortError") showStatus("Сохранение отменено");
        else showStatus("Не удалось открыть меню отправки файла");
      }
      return;
    }
  }
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.style.display = "none";
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1500);
  showStatus(`Файл подготовлен: ${filename}`);
}

function saveProject() {
  if (!project) return;
  const filename = `${safeFileStem(project.kind === "project" ? project.name : currentCanvas().name.replace(/\.py$/i, ""))}.pystructor`;
  exportFile(filename, `${JSON.stringify(serializedProject(), null, 2)}\n`, "application/json;charset=utf-8");
}

function exportPythonFile() {
  if (!project) return;
  const canvas = currentCanvas();
  const filename = `${safeFileStem(canvas.name.replace(/\.py$/i, ""))}.py`;
  exportFile(filename, generatePython(), "text/x-python;charset=utf-8");
}

function openProjectPicker() {
  projectPicker.value = "";
  projectPicker.click();
}

function openCreateDialog() {
  $("createError").textContent = "";
  $("fileNameInput").value = "main.py";
  $("projectNameInput").value = "Мой проект";
  $("projectNameRow").hidden = true;
  $("fileNameLabel").textContent = "Имя файла";
  $("createDialog").querySelector('input[name="documentKind"][value="file"]').checked = true;
  openDialog($("createDialog"));
  window.setTimeout(() => $("fileNameInput").focus(), 30);
}

function renderEditorAfterFileChange(message) {
  renderFileTabs();
  renderSurface();
  syncInspector();
  updateDocumentTitle();
  if (activeView === "code") renderCode();
  updateRecent();
  showStatus(message);
}

function bindEvents() {
  $("homeNewButton").addEventListener("click", openCreateDialog);
  $("homeOpenButton").addEventListener("click", openProjectPicker);
  $("openEditorButton").addEventListener("click", openProjectPicker);
  $("saveButton").addEventListener("click", saveProject);
  $("homeLink").addEventListener("click", (event) => { event.preventDefault(); showHome(); });
  $("constructorTab").addEventListener("click", () => setView("constructor"));
  $("codeTab").addEventListener("click", () => setView("code"));
  $("addButtonElement").addEventListener("click", () => addElement("button"));
  $("addTextElement").addEventListener("click", () => addElement("text"));
  $("canvasBackground").addEventListener("input", (event) => {
    const canvas = currentCanvas();
    if (!canvas) return;
    canvas.background = event.target.value.toUpperCase();
    $("backgroundValue").textContent = canvas.background;
    canvasSurface.style.backgroundColor = canvas.background;
    if (selectedElement()?.fill === null) {
      const node = findCanvasNode(selectedId);
      if (node) node.style.backgroundColor = canvas.background;
    }
    markChanged("Изменён фон холста");
  });
  $("elementText").addEventListener("input", updateTextProperty);
  $("elementFill").addEventListener("input", (event) => updateColorProperty("fill", event.target.value, "Изменена заливка"));
  $("elementTextColor").addEventListener("input", (event) => updateColorProperty("text_color", event.target.value, "Изменён цвет текста"));
  $("clearFillButton").addEventListener("click", () => {
    const element = selectedElement();
    if (!element || element.kind === "button") return;
    element.fill = null;
    const node = findCanvasNode(element.id);
    if (node) node.style.backgroundColor = currentCanvas().background;
    syncInspector();
    markChanged("Заливка текста прозрачная");
  });
  $("elementX").addEventListener("change", () => updateNumericProperty("x", "elementX", 0, CANVAS_WIDTH - 24, "Изменена координата X"));
  $("elementY").addEventListener("change", () => updateNumericProperty("y", "elementY", 0, CANVAS_HEIGHT - 24, "Изменена координата Y"));
  $("elementFontSize").addEventListener("change", () => updateNumericProperty("font_size", "elementFontSize", 8, 72, "Изменён размер шрифта"));
  $("deleteElementButton").addEventListener("click", deleteSelectedElement);
  $("copyCodeButton").addEventListener("click", copyCode);
  $("exportCodeButton").addEventListener("click", exportPythonFile);
  canvasSurface.addEventListener("click", (event) => {
    if (event.target === canvasSurface || event.target.classList.contains("canvas-empty")) selectElement(null);
  });
  projectPicker.addEventListener("change", async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const raw = JSON.parse(await file.text());
      project = normalizeProject(raw);
      project.localId = makeId();
      openEditor(`Открыт файл ${file.name}`);
      updateRecent();
    } catch (error) {
      showStatus(error.message || "Не удалось открыть этот файл");
    }
  });

  const createForm = $("createForm");
  createForm.addEventListener("change", (event) => {
    if (event.target.name !== "documentKind") return;
    const isProject = event.target.value === "project";
    $("projectNameRow").hidden = !isProject;
    $("fileNameLabel").textContent = isProject ? "Имя первого файла" : "Имя файла";
  });
  createForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const kind = createForm.querySelector('input[name="documentKind"]:checked').value;
    try {
      const fileName = validateName($("fileNameInput").value, kind === "project" ? "Имя первого файла" : "Имя файла");
      const name = kind === "project" ? validateName($("projectNameInput").value, "Название проекта") : fileName;
      project = createProject(kind, name, fileName);
      selectedId = null;
      closeDialog($("createDialog"));
      openEditor("Новый холст готов");
      updateRecent();
    } catch (error) {
      $("createError").textContent = error.message;
    }
  });

  $("addFileForm").addEventListener("submit", (event) => {
    event.preventDefault();
    if (!project || project.kind !== "project") return;
    try {
      const name = validateName($("newFileNameInput").value, "Имя файла");
      if (project.files.some((canvas) => canvas.name.toLowerCase() === name.toLowerCase())) {
        throw new Error(`Файл «${name}» уже есть в проекте.`);
      }
      const canvas = { name, background: "#FFFFFF", elements: [] };
      project.files.push(canvas);
      project.active_file = canvas.name;
      selectedId = null;
      closeDialog($("addFileDialog"));
      renderEditorAfterFileChange(`Добавлен файл ${name}`);
    } catch (error) {
      $("addFileError").textContent = error.message;
    }
  });

  for (const button of document.querySelectorAll("[data-close-dialog]")) {
    button.addEventListener("click", () => closeDialog($(button.dataset.closeDialog)));
  }
  for (const dialog of document.querySelectorAll("dialog")) {
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) closeDialog(dialog);
    });
  }
  window.addEventListener("resize", () => {
    if (project && !editorView.hidden && !$("constructorView").hidden) renderSurface();
  });
}

bindEvents();
renderRecent();
