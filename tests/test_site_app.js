"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class FakeClassList {
  constructor(element) { this.element = element; }
  _values() { return new Set(String(this.element.className || "").split(/\s+/).filter(Boolean)); }
  contains(name) { return this._values().has(name); }
  add(name) { const values = this._values(); values.add(name); this.element.className = [...values].join(" "); }
  remove(name) { const values = this._values(); values.delete(name); this.element.className = [...values].join(" "); }
  toggle(name, force) {
    const values = this._values();
    const shouldAdd = force === undefined ? !values.has(name) : Boolean(force);
    if (shouldAdd) values.add(name); else values.delete(name);
    this.element.className = [...values].join(" ");
    return shouldAdd;
  }
}

class FakeElement {
  constructor(tagName = "div") {
    this.tagName = tagName.toUpperCase();
    this.children = [];
    this.listeners = {};
    this.attributes = {};
    this.dataset = {};
    this.style = {};
    this.className = "";
    this.classList = new FakeClassList(this);
    this.hidden = false;
    this.disabled = false;
    this.value = "";
    this.textContent = "";
    this.innerHTML = "";
    this.clientWidth = 840;
    this.clientHeight = 520;
  }
  addEventListener(type, listener) {
    (this.listeners[type] ||= []).push(listener);
  }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  removeAttribute(name) { delete this.attributes[name]; }
  append(...children) {
    for (const child of children) {
      if (child && typeof child === "object") child.parentElement = this;
      this.children.push(child);
    }
  }
  appendChild(child) { this.append(child); return child; }
  replaceChildren(...children) { this.children = []; this.append(...children); }
  querySelector() { return new FakeElement("input"); }
  querySelectorAll(selector) {
    if (selector === ".canvas-item") {
      return this.children.filter((child) => String(child.className || "").split(/\s+/).includes("canvas-item"));
    }
    return [];
  }
  focus() { this.focused = true; }
  click() { this.clicked = true; }
  select() {}
  showModal() { this.modalOpen = true; }
  close() { this.modalOpen = false; }
  setPointerCapture() {}
  releasePointerCapture() {}
  remove() {
    if (this.parentElement) this.parentElement.children = this.parentElement.children.filter((item) => item !== this);
  }
}

const elements = new Map();
const document = {
  getElementById(id) {
    if (!elements.has(id)) elements.set(id, new FakeElement());
    return elements.get(id);
  },
  createElement(tagName) { return new FakeElement(tagName); },
  querySelectorAll() { return []; },
  body: new FakeElement("body"),
  execCommand() { return true; },
};
const storage = new Map();
const localStorage = {
  getItem(key) { return storage.has(key) ? storage.get(key) : null; },
  setItem(key, value) { storage.set(key, String(value)); },
};
const window = {
  addEventListener() {},
  setTimeout() { return 1; },
  clearTimeout() {},
  scrollTo() {},
  isSecureContext: false,
};
const context = {
  document,
  window,
  localStorage,
  navigator: {},
  console,
  TextEncoder,
  TextDecoder,
  CompressionStream,
  Blob,
  Response,
  URL,
  URLSearchParams,
  atob,
  btoa,
};

const sourceApp = fs.readFileSync("site/app.js", "utf8");
const htmlSource = fs.readFileSync("site/index.html", "utf8");
const htmlIds = [...htmlSource.matchAll(/\bid="([^"]+)"/g)].map((match) => match[1]);
const appScript = htmlSource.match(/<script\b[^>]*\bsrc="([^"]+)"[^>]*><\/script>/i);
assert.ok(appScript, "the page should load its browser app script");
assert.match(appScript[1], /[?&]v=[^&]+/, "the app script URL should change when its cache version is bumped");
assert.ok(htmlIds.length > 0, "the page should expose its DOM IDs");
assert.equal(new Set(htmlIds).size, htmlIds.length, "the page must not contain duplicate element IDs");
const referencedIds = [...sourceApp.matchAll(/\$\("([A-Za-z][A-Za-z0-9_-]*)"\)/g)].map((match) => match[1]);
assert.ok(referencedIds.length > 0, "the app should have direct DOM ID lookups");
const missingIds = [...new Set(referencedIds)].filter((id) => !htmlIds.includes(id));
assert.deepEqual(missingIds, [], "all direct JavaScript ID lookups must exist in the page");

const appSource = sourceApp + `
;globalThis.__testApi = {
  createProject,
  normalizeProject,
  serializedProject,
  setProject(value) { project = value; },
  getProject() { return project; },
  renderSurface,
  generatePython,
  parseImportedProjectText,
  generateWindowsBuildScript,
  openCanvasSettings,
  applyCanvasPreset,
  applyCanvasOrientation,
  syncCanvasSettingsControls,
  applyCanvasSettings,
  createOnlineBuildIssueUrl,
  onlineBuildPayload,
  resetHistory,
  undoChange,
  redoChange,
  element(id) { return $(id); },
};
`;
vm.runInNewContext(appSource, context, { filename: "site/app.js" });
const api = context.__testApi;
for (const [id, eventName] of [
  ["canvasSettingsButton", "click"],
  ["canvasSettingsForm", "submit"],
  ["buildExeOnlineButton", "click"],
  ["onlineBuildForm", "submit"],
  ["exportBuildScriptButton", "click"],
]) {
  assert.ok(api.element(id).listeners[eventName]?.length, `#${id} should have a ${eventName} handler`);
}

const legacy = api.normalizeProject({
  format: "pystructor",
  version: 1,
  kind: "file",
  name: "legacy.py",
  active_file: "legacy.py",
  files: [{ name: "legacy.py", background: "#ffffff", elements: [] }],
});
assert.equal(legacy.files[0].width, 840, "old documents retain the default width");
assert.equal(legacy.files[0].height, 520, "old documents retain the default height");

const project = api.createProject("file", "screen.py", "screen.py");
project.files[0].width = 960;
project.files[0].height = 540;
project.files[0].elements.push({
  id: "roundtrip-item",
  kind: "button",
  text: "Сохранить",
  x: 800,
  y: 234,
  fill: "#6558D3",
  text_color: "#FFFFFF",
  font_size: 15,
});
api.setProject(project);
api.resetHistory();
api.renderSurface();
const clickBoundButton = (id) => {
  const element = api.element(id);
  for (const listener of element.listeners.click || []) listener({ currentTarget: element, target: element });
};
clickBoundButton("canvasSettingsButton");
assert.equal(api.element("canvasSettingsDialog").modalOpen, true, "canvas settings button opens its dialog");
api.element("canvasSettingsDialog").close();
clickBoundButton("buildExeOnlineButton");
assert.equal(api.element("onlineBuildDialog").modalOpen, true, "online build button opens its privacy confirmation");
api.element("onlineBuildDialog").close();
clickBoundButton("exportBuildScriptButton");
assert.match(api.element("statusMessage").textContent, /screen\.bat/, "Windows .bat button initiates the file export");
assert.equal(api.element("canvasSurface").style.aspectRatio, "960 / 540");
assert.equal(api.element("canvasSizeLabel").textContent.includes("960 × 540"), true);
assert.equal(api.serializedProject().files[0].width, 960);

const generated = api.generatePython();
assert.match(generated, /root\.geometry\('960x540'\)/);
const imported = api.normalizeProject(api.parseImportedProjectText("screen.py", generated));
assert.equal(imported.files[0].width, 960);
assert.equal(imported.files[0].height, 540);
assert.equal(imported.files[0].elements[0].text, "Сохранить");
assert.equal(imported.files[0].elements[0].x, 800);
assert.throws(() => api.parseImportedProjectText("arbitrary.py", "print('not a layout')"), /произвольный код не преобразуется/);

api.openCanvasSettings();
api.element("canvasRatioPreset").value = "16:9";
api.applyCanvasPreset();
assert.equal(api.element("canvasWidthInput").value, 960);
assert.equal(api.element("canvasHeightInput").value, 540);
api.element("canvasOrientation").value = "portrait";
api.applyCanvasOrientation();
assert.equal(api.element("canvasWidthInput").value, 540);
assert.equal(api.element("canvasHeightInput").value, 960);
api.element("canvasWidthInput").value = "600";
api.element("canvasHeightInput").value = "1200";
api.applyCanvasSettings({ preventDefault() {} });
assert.equal(api.getProject().files[0].width, 600);
assert.equal(api.getProject().files[0].height, 1200);
assert.equal(api.getProject().files[0].elements[0].x, 800, "resizing crops the preview without moving absolute positions");
assert.equal(api.element("canvasSurface").style.aspectRatio, "600 / 1200");
api.undoChange();
assert.equal(api.getProject().files[0].width, 960, "canvas dimensions participate in undo history");
api.redoChange();
assert.equal(api.getProject().files[0].height, 1200, "canvas dimensions participate in redo history");
const afterResize = api.normalizeProject(api.parseImportedProjectText("screen.py", api.generatePython()));
assert.equal(afterResize.files[0].elements[0].x, 800, "off-canvas positions survive an editable Python round-trip");

const batch = api.generateWindowsBuildScript("screen.py", "screen");
assert.match(batch, /PyInstaller==6\.22\.3/);
assert.match(batch, /"--name=screen" "screen\.py"/);
assert.throws(() => api.generateWindowsBuildScript("screen%PATH%.py", "screen"), /Для \.bat/);

(async () => {
  const onlinePayload = api.onlineBuildPayload();
  assert.equal(onlinePayload.protocol, "pystructor-online-build");
  assert.equal(onlinePayload.application_name, "screen");
  assert.equal(onlinePayload.canvas.width, 600);
  assert.equal(onlinePayload.canvas.elements.length, 1);

  const issueUrl = new URL(String(await api.createOnlineBuildIssueUrl()));
  assert.equal(issueUrl.origin, "https://github.com");
  assert.equal(issueUrl.pathname, "/leontovbas26-code/Pystructor/issues/new");
  assert.ok(issueUrl.href.length <= 7500, "build request fits GitHub's prefilled issue URL limit");
  assert.match(issueUrl.searchParams.get("body"), /issue публичная/i);
  const payloadMatch = issueUrl.searchParams.get("body").match(/<!-- pystructor-online-build-payload:v1:(raw|gzip):([A-Za-z0-9_-]+) -->/);
  assert.ok(payloadMatch, "issue body contains the versioned build payload marker");
  const packed = Buffer.from(payloadMatch[2], "base64url");
  const plain = payloadMatch[1] === "gzip" ? require("node:zlib").gunzipSync(packed) : packed;
  const decodedPayload = JSON.parse(plain.toString("utf8"));
  assert.equal(decodedPayload.protocol, "pystructor-online-build");
  assert.equal(decodedPayload.application_name, "screen");
  assert.equal(decodedPayload.canvas.elements[0].text, "Сохранить");

  const oversized = api.createProject("file", "too-many.py", "too-many.py");
  oversized.files[0].elements = Array.from({ length: 201 }, (_, index) => ({
    id: `item-${index}`,
    kind: "text",
    text: "item",
    x: 0,
    y: 0,
    fill: null,
    text_color: "#202638",
    font_size: 16,
  }));
  api.setProject(oversized);
  await assert.rejects(api.createOnlineBuildIssueUrl(), /поддерживает до 200 элементов/);

  const tooLargeForUrl = api.createProject("file", "large.py", "large.py");
  tooLargeForUrl.files[0].elements = Array.from({ length: 5 }, (_, index) => ({
    id: `large-${index}`,
    kind: "text",
    text: require("node:crypto").randomBytes(1500).toString("base64"),
    x: 0,
    y: index * 24,
    fill: null,
    text_color: "#202638",
    font_size: 16,
  }));
  api.setProject(tooLargeForUrl);
  await assert.rejects(api.createOnlineBuildIssueUrl(), /не помещается в форму GitHub/);
  api.setProject(project);
  console.log("Web model smoke tests passed: legacy sizing, editable Python round-trip, canvas undo/redo, Windows helper, and safe GitHub Actions build request.");
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
