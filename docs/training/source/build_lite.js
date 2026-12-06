// AutoPlay Lite user training deck - structured pptxgenjs build (same helpers as build.js).
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("./apply_theme.js");

const SHOTS = path.resolve(__dirname, "../lite/images");
const MAN = JSON.parse(fs.readFileSync(path.join(__dirname, "manifest_lite.json"), "utf8"));
const OUT = process.argv[2] || path.resolve(__dirname, "../lite/AutoPlay_Lite_User_Training.pptx");

const THEME = {
  name: "AutoPlay Lite Training",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "0F172A", lt1: "FFFFFF", dk2: "1E293B", lt2: "F1F5F9",
    accent1: "2563EB", accent2: "E84C3D", accent3: "16A34A", accent4: "D97706",
    accent5: "38BDF8", accent6: "64748B", hlink: "2563EB", folHlink: "7C3AED",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "AutoPlay Lite User Training";
pres.author = "AutoPlay training";
pres.subject = "Run, read, debug and adjust browser tests with AutoPlay Lite";
const C = pres.SchemeColor;
const W = 10, H = 5.625;
// document model: the same content is also written as a Word guide (see build_lite_doc.js)
const DOC = []; let docOn = true; const rec = (o) => { if (docOn) DOC.push(o); };

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITLE", background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.55, w: 8.8, h: 1.3, fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left", fontFace: THEME.headFontFace }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 2.95, w: 8.8, h: 1.0, fontSize: 18, color: "CBD5E1", valign: "top", align: "left" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "SECTION", background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "kicker", type: "body", x: 0.6, y: 1.35, w: 8.8, h: 0.5, fontSize: 14, bold: true, color: C.accent5, charSpacing: 3, align: "left" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.85, w: 8.8, h: 1.1, fontSize: 36, bold: true, color: C.background1, valign: "top", align: "left", fontFace: THEME.headFontFace }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 3.05, w: 8.4, h: 1.3, fontSize: 16, color: "CBD5E1", valign: "top", align: "left" }, text: "" } },
  ],
  slideNumber: { x: 9.1, y: 5.2, w: 0.5, h: 0.3, fontSize: 9, color: "94A3B8" },
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: HEX.lt1 },
  margin: [0.9, 0.45, 0.5, 0.45],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.45, y: 0.22, w: 9.1, h: 0.6, fontSize: 22, bold: true, color: C.text1, valign: "middle", align: "left", fontFace: THEME.headFontFace }, text: "" } },
    { text: { text: "AutoPlay Lite user training", options: { x: 0.45, y: 5.28, w: 4, h: 0.25, fontSize: 8, color: "94A3B8" } } },
  ],
  slideNumber: { x: 9.1, y: 5.26, w: 0.45, h: 0.28, fontSize: 9, color: "94A3B8", align: "right" },
});

let curSection = "";
function section(title) { curSection = title; pres.addSection({ title }); }
function content(title, notes) {
  rec({ t: "h2", text: title });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: curSection });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
  return s;
}
function divider(num, title, body, notes) {
  rec({ t: "h1", num, text: title, body });
  section(`${num}. ${title}`);
  const s = pres.addSlide({ masterName: "SECTION", sectionTitle: curSection });
  s.addText(`MODULE ${num}`, { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  s.addText(body, { placeholder: "body" });
  s.addNotes(notes || `Module ${num}: ${title}. ${body}`);
  return s;
}
const tb = (o) => Object.assign({ isTextBox: true, margin: 0, fontFace: THEME.bodyFontFace }, o);

// ---------- helpers ----------
function img(s, name, x, y, w, h, align = "center") {
  const m = MAN[name]; if (!m) throw new Error("no image " + name);
  rec({ t: "img", name });
  const r = Math.min(w / m.w, h / m.h);
  const iw = m.w * r, ih = m.h * r;
  const ix = align === "left" ? x : x + (w - iw) / 2;
  const iy = y + (h - ih) / 2;
  s.addShape(pres.shapes.RECTANGLE, { x: ix - 0.02, y: iy - 0.02, w: iw + 0.04, h: ih + 0.04, fill: { color: C.background2 }, line: { color: "CBD5E1", width: 0.75 }, objectName: "frame " + name });
  s.addImage({ path: path.join(SHOTS, name + ".png"), x: ix, y: iy, w: iw, h: ih, altText: "Screenshot: " + name.replace(/_/g, " "), objectName: name });
  return { x: ix, y: iy, w: iw, h: ih };
}
function badge(s, n, x, y, d = 0.24) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: C.accent2 }, line: { color: C.accent2 }, objectName: "marker " + n });
  s.addText(String(n), tb({ x, y, w: d, h: d, fontSize: d > 0.22 ? 9 : 8, bold: true, color: C.background1, align: "center", valign: "middle" }));
}
function legend(s, items, x, y, w, h, opts = {}) {
  const n = items.length; if (!n) return;
  rec({ t: "legend", items });
  const cols = opts.cols || (n > 11 ? 2 : 1);
  const per = Math.ceil(n / cols);
  const cw = w / cols;
  const rh = Math.min(opts.maxRow || 0.42, h / per);
  const fs = opts.fontSize || (rh < 0.27 ? 9 : rh < 0.33 ? 10 : 11);
  items.forEach((t, i) => {
    const c = Math.floor(i / per), r = i % per;
    const lx = x + c * cw, ly = y + r * rh;
    badge(s, i + 1, lx, ly + (rh - 0.22) / 2, 0.22);
    s.addText(t, tb({ x: lx + 0.3, y: ly, w: cw - 0.34, h: rh, fontSize: fs, color: C.text1, valign: "middle" }));
  });
}
// screen slide: image + numbered legend (labels from manifest unless given)
function screen(title, name, notes, o = {}) {
  const s = content(title, notes);
  rec({ t: "p", text: notes });
  const m = MAN[name];
  const items = o.items || m.legend;
  const aspect = m.w / m.h;
  const top = 0.95, bottom = 5.15;
  if (o.layout === "wide" || (!o.layout && aspect >= 2.2)) {
    const ih = Math.min((bottom - top) * (items.length ? 0.62 : 1), 9.1 / aspect);
    const r = img(s, name, 0.45, top, 9.1, ih);
    const ly = r.y + r.h + 0.15;
    legend(s, items, 0.45, ly, 9.1, bottom - ly - (o.caption ? 0.35 : 0), { cols: o.cols || (items.length > 4 ? 3 : 2), maxRow: 0.3 });
    if (o.caption) caption(s, o.caption, 0.45, bottom - 0.3, 9.1);
  } else {
    const lw = items.length ? (o.legendW || 3.0) : 0;
    const iw = 9.1 - lw - (lw ? 0.25 : 0);
    const r = img(s, name, 0.45, top, iw, bottom - top - (o.caption && !lw ? 0.35 : 0));
    if (lw) {
      const lx = r.x + r.w + 0.25, lww = 9.55 - lx;
      legend(s, items, lx, top + 0.05, lww, bottom - top - (o.caption ? 0.8 : 0.1), o);
      if (o.caption) caption(s, o.caption, lx, bottom - 0.7, lww, 0.7);
    } else if (o.caption) caption(s, o.caption, 0.45, bottom - 0.3, 9.1);
  }
  return s;
}
function tabSlide(title, name, pts, notes, kind) {
  const s = content(title, notes);
  const m = MAN[name];
  const ih = Math.min(kind ? 2.35 : 3.0, 9.1 * m.h / m.w);
  const r = img(s, name, 0.45, 0.95, 9.1, ih);
  const y = r.y + r.h + 0.2;
  if (kind) note(s, pts.pop(), 0.45, 5.15 - 0.55, 9.1, 0.5, kind);
  bullets(s, pts, 0.45, y, 9.1, (kind ? 4.5 : 5.15) - y, 12);
  return s;
}
function caption(s, text, x, y, w, h = 0.3) {
  rec({ t: "caption", text });
  s.addText(text, tb({ x, y, w, h, fontSize: 10, italic: true, color: C.accent6, valign: "top" }));
}
function card(s, x, y, w, h, head, body, color = C.accent1, o = {}) {
  rec({ t: "card", head, body, num: o.num });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: o.fill || C.background2 }, line: { color: o.line || "E2E8F0", width: 0.75 }, objectName: "card " + head });
  if (o.num !== undefined) {
    s.addShape(pres.shapes.OVAL, { x: x + 0.15, y: y + 0.15, w: 0.34, h: 0.34, fill: { color }, line: { color } });
    s.addText(String(o.num), tb({ x: x + 0.15, y: y + 0.15, w: 0.34, h: 0.34, fontSize: 12, bold: true, color: C.background1, align: "center", valign: "middle" }));
  }
  const hx = o.num !== undefined ? x + 0.58 : x + 0.15;
  s.addText(head, tb({ x: hx, y: y + 0.12, w: w - (hx - x) - 0.12, h: 0.4, fontSize: o.headSize || 13, bold: true, color: o.headColor || C.text1, valign: "middle" }));
  if (body) s.addText(body, tb({ x: x + 0.15, y: y + 0.56, w: w - 0.3, h: h - 0.66, fontSize: o.bodySize || 10.5, color: o.bodyColor || C.text2, valign: "top", paraSpaceAfter: 3 }));
}
function box(s, x, y, w, h, text, o = {}) {
  s.addShape(o.shape || pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.06, fill: { color: o.fill || C.background2 }, line: { color: o.line || o.fill || "CBD5E1", width: o.lw || 1 }, objectName: o.name || ("box " + String(text).slice(0, 30)) });
  s.addText(text, tb({ x: x + 0.06, y, w: w - 0.12, h, fontSize: o.fs || 11, bold: o.bold, color: o.color || C.text1, align: o.align || "center", valign: "middle", fontFace: o.mono ? "Courier New" : THEME.bodyFontFace }));
}
function arrow(s, x1, y1, x2, y2, color = "94A3B8") {
  s.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1) || 0.001, h: Math.abs(y2 - y1) || 0.001, flipH: x2 < x1, flipV: y2 < y1, line: { color, width: 1.5, endArrowType: "triangle" }, objectName: "arrow" });
}
function code(s, text, x, y, w, h, fs = 9) {
  rec({ t: "code", text });
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: "0F172A" }, line: { color: "0F172A" }, objectName: "code panel" });
  s.addText(text, tb({ x: x + 0.15, y: y + 0.1, w: w - 0.3, h: h - 0.2, fontSize: fs, fontFace: "Courier New", color: "E2E8F0", valign: "top" }));
}
function bullets(s, items, x, y, w, h, fs = 13) {
  rec({ t: "bullets", items: items.map((t) => (typeof t === "object" ? t.text : t)) });
  s.addText(items.map((t, i) => {
    const isObj = typeof t === "object";
    return { text: isObj ? t.text : t, options: { bullet: true, breakLine: i < items.length - 1, bold: isObj && t.bold, indentLevel: isObj && t.indent ? 1 : 0 } };
  }), tb({ x, y, w, h, fontSize: fs, color: C.text1, valign: "top", paraSpaceAfter: 6 }));
}
function table(s, rows, x, y, w, colW, o = {}) {
  rec({ t: "table", rows });
  const fs = o.fs || 10;
  const head = rows[0].map((t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text1 }, fontSize: fs } }));
  const body = rows.slice(1).map((r, i) => r.map((t, j) => ({ text: t, options: { fontSize: fs, color: C.text1, fill: { color: i % 2 ? C.background1 : C.background2 }, bold: j === 0 && o.boldFirst, fontFace: (o.monoCols || []).includes(j) ? "Courier New" : THEME.bodyFontFace } })));
  s.addTable([head, ...body], { x, y, w, colW, border: { type: "solid", color: "E2E8F0", pt: 0.5 }, margin: [0.04, 0.07, 0.04, 0.07], valign: "middle", autoPage: false, rowH: o.rowH });
}
function note(s, text, x, y, w, h, kind = "info") {
  rec({ t: "note", kind, text });
  const col = { info: HEX.accent1, warn: HEX.accent4, ok: HEX.accent3, bad: HEX.accent2 }[kind];
  const sc = { info: C.accent1, warn: C.accent4, ok: C.accent3, bad: C.accent2 }[kind];
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.06, fill: { color: sc, transparency: 88 }, line: { color: sc, width: 1 }, objectName: "note " + kind });
  s.addText(text, tb({ x: x + 0.15, y, w: w - 0.3, h, fontSize: 10.5, color: C.text1, valign: "middle" }));
  return col;
}

// =====================================================================
section("Introduction");
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: curSection });
  s.addText("AutoPlay Lite: hands-on user training", { placeholder: "title" });
  s.addText("Create pages and test cases, run them, read the results, debug a failure and keep your tests healthy, all from three tabs.", { placeholder: "body" });
  s.addText("Every screenshot was taken from the running application  |  December 2026", tb({ x: 0.6, y: 4.6, w: 8.8, h: 0.35, fontSize: 12, color: "94A3B8" }));
  s.addNotes("Welcome. AutoPlay Lite runs browser tests that are stored as JSON files. It has three tabs: Control, Generator and History. In this training you build a page object and a test case from nothing, run it, break it on purpose, fix it and compare the runs. Every screenshot comes from the real application running against a small demo portal. Red numbered markers match the numbered lists beside each screenshot.");
}
{
  const s = content("How this training was built", "Explain the evidence behind the deck: the application was started and every screen was driven for real. The pages and the test case were created from an empty workspace through the Generator, then run, broken, fixed and compared. The red markers are drawn from the real positions of the elements. The last slides list what could not be run here.");
  const stats = [["59", "real screenshots, annotated from element positions"], ["5", "real runs: a pass, a failure, a pause and fix, a clean pass, a run from the Generator"], ["0", "mock-ups: nothing is drawn to look like the app"]];
  rec({ t: "bullets", items: stats.map(([n, t]) => n + " " + t) });
  stats.forEach(([n, t], i) => {
    const x = 0.45 + i * 3.08;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.05, w: 2.9, h: 1.65, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: "E2E8F0" } });
    s.addText(n, tb({ x: x + 0.2, y: 1.15, w: 2.5, h: 0.85, fontSize: 48, bold: true, color: C.accent1, fontFace: THEME.headFontFace }));
    s.addText(t, tb({ x: x + 0.2, y: 2.0, w: 2.5, h: 0.6, fontSize: 11, color: C.text2 }));
  });
  bullets(s, [
    "The demo portal is two plain pages: a home page with a Register link, and a registration form.",
    "The workspace started empty: no pages, no tests. Everything was created in the Generator.",
    "Red numbered markers sit on the real element boxes. The numbered list beside each screenshot explains them.",
    "Anything that could not be run in this environment is listed on the second-to-last slide.",
  ], 0.45, 2.95, 9.1, 1.9, 12);
}
{
  const s = content("Agenda: 8 modules", "Module 1 gets you started and shows the screen. Modules 2 and 3 are the build: pages first, then test cases. Modules 4 to 7 are the daily job: run, read failures, debug, compare. Module 8 is the cheat sheet and troubleshooting.");
  const mods = ["Get started", "Create pages (POM)", "Create test cases", "Run tests (Control)", "When a test fails", "Pause on failure", "History", "Daily routine and fixes"];
  mods.forEach((m, i) => {
    const col = i % 4, row = Math.floor(i / 4);
    card(s, 0.45 + col * 2.3, 1.1 + row * 1.3, 2.18, 1.1, m, null, i >= 3 && i <= 6 ? C.accent1 : C.accent6, { num: i + 1, headSize: 12 });
  });
  note(s, "Build once (modules 2 and 3), then run, read and fix every day (modules 4 to 7).", 0.45, 3.9, 9.1, 0.5, "info");
}

// =====================================================================
divider(1, "Get started", "What AutoPlay Lite is, how to install and start it, where your files live, and a tour of the screen.");
{
  const s = content("AutoPlay Lite: three tabs", "AutoPlay Lite runs browser tests that are written as JSON files, not code. Python, pytest and Playwright do the work underneath. You choose what to run, watch it live, read the result, and create or adjust the pages and test cases in the Generator. The header shows AutoPlay Lite and exactly three tabs.");
  rec({ t: "p", text: "Browser tests stored as JSON, run by Python, pytest and Playwright, managed from one web app." });
  s.addText("Browser tests stored as JSON, run by Python, pytest and Playwright, managed from one web app.", tb({ x: 0.45, y: 0.95, w: 9.1, h: 0.4, fontSize: 14, color: C.text2 }));
  card(s, 0.45, 1.5, 2.9, 2.75, "Control", "Choose a system, environment and tests, press Run, watch the console, open the report.\n\nThe daily screen.", C.accent1, { num: 1 });
  card(s, 3.55, 1.5, 2.9, 2.75, "Generator", "Create and edit pages, test cases, data sets and common actions. Edits save straight to the workspace JSON files.\n\nWhere tests are built.", C.accent1, { num: 2 });
  card(s, 6.65, 1.5, 2.9, 2.75, "History", "Past runs, flaky tests, trends, compare two runs, re-run, report, console log.\n\nWhere you learn what changed.", C.accent1, { num: 3 });
  note(s, "The top bar also has Search (Ctrl+K) and Clear all.", 0.45, 4.45, 9.1, 0.5, "info");
}
{
  const s = content("The building blocks", "Three kinds of JSON file. A page lists the fields of one screen of the application. A test case is an ordered list of steps; each step names a page and what to do with its fields. A run keeps its console log, results, report and screenshots. The Generator edits the first two for you, so no code is needed.");
  card(s, 0.45, 1.0, 2.9, 2.9, "Pages (page objects)", "One JSON file per screen of the application. Each field has a name, a type, a locator and, if you want, a rule that generates test data.\n\nPages/<SYSTEM>/<Screen>.json", C.accent1, { num: 1 });
  card(s, 3.55, 1.0, 2.9, 2.9, "Test cases", "Ordered steps. A step names a page and the action for each of its fields, or calls a common action.\n\nTests/<SYSTEM>/MasterRegressionSuite/*.json", C.accent1, { num: 2 });
  card(s, 6.65, 1.0, 2.9, 2.9, "Runs", "Started from Control by system, environment and tags. Each run keeps its console log, results, report and screenshots.\n\nruns/<run-id>/", C.accent1, { num: 3 });
  note(s, "Build pages first (module 2), then a test case that uses them (module 3), then run it from Control (module 4).", 0.45, 4.1, 9.1, 0.6, "info");
}
{
  const s = content("First time on a machine", "These steps come from the README and setup.ps1 in the AutoPlay Lite folder. They are Windows scripts and could not be run in this Linux environment, so treat them as documented rather than demonstrated. Point out that setup is safe to re-run and never overwrites an existing .env.");
  card(s, 0.45, 0.95, 4.45, 3.1, "From the README", "1. Install Python 3.12 or newer (python.org) and tick Add python.exe to PATH.\n2. Double-click setup.cmd. Use it instead of setup.ps1: Windows refuses to run a downloaded .ps1 file directly.\n3. Put the passwords your tests need in .env (never in a test file).\n4. Put the shared test files in workspace/ (Tests, Pages, Data), keeping the folder layout.", C.accent1, { num: 1, bodySize: 11 });
  card(s, 5.1, 0.95, 4.45, 3.1, "What setup does", "0. Checks the folder path is short enough (Windows stops at 260 characters).\n1. Creates the .venv virtual environment.\n2. Installs the pinned packages from requirements-lock.txt.\n3. Installs the Playwright Chromium browser.\n4. Creates .env from .env.example if there is none, and a Start AutoPlay Lite desktop shortcut.\nSafe to re-run.", C.accent1, { num: 2, bodySize: 11 });
  note(s, "Not run here: setup.cmd, setup.ps1 and the desktop shortcut are Windows scripts. The application was started directly with python -m webapp on Linux.", 0.45, 4.25, 9.1, 0.7, "warn");
}
{
  const s = content("Every day: start the app", "start.cmd checks that .venv exists, opens the browser at http://127.0.0.1:8080/ and starts python -m webapp. In this training the same application was started directly, with the workspace and port set by environment variables. The console lines shown are the real start-up output.");
  code(s, "@echo off\nrem Starts AutoPlay Lite and opens it in the browser. Run setup.ps1 first.\ncd /d \"%~dp0\"\n...\nstart \"\" http://127.0.0.1:8080/\n\".venv\\Scripts\\python.exe\" -m webapp", 0.45, 0.95, 4.5, 1.7, 10);
  rec({ t: "caption", text: "start.cmd (read from the folder)" });
  s.addText("start.cmd (read from the folder)", tb({ x: 0.45, y: 2.7, w: 4.5, h: 0.3, fontSize: 10, italic: true, color: C.accent6 }));
  code(s, "AUTOPLAY_WORKSPACE=<workspace> AUTOPLAY_PORT=8091 \\\n  python -m webapp\n\nINFO webapp: workspace=<workspace> dotenv=<.env> runs=<runs>\nNiceGUI ready to go on http://127.0.0.1:8091", 5.15, 0.95, 4.4, 1.7, 9.5);
  rec({ t: "caption", text: "How it was started in this training (real output)" });
  s.addText("How it was started in this training (real output)", tb({ x: 5.15, y: 2.7, w: 4.4, h: 0.3, fontSize: 10, italic: true, color: C.accent6 }));
  bullets(s, [
    "Double-click start.cmd, or the Start AutoPlay Lite desktop shortcut. The app opens at http://127.0.0.1:8080.",
    "The page title and header read AutoPlay Lite.",
    "Settings come from AUTOPLAY_ environment variables: AUTOPLAY_WORKSPACE (test files), AUTOPLAY_PORT, AUTOPLAY_RUNS_DIR (default: workspace/reports/runs).",
  ], 0.45, 3.1, 9.1, 1.9, 12);
}
{
  const s = content("Where things live", "Explain the two homes: the workspace holds the team's test files; runs hold what each run produced. The .env file holds run defaults and credentials. Credentials never go in test files; the app only shows which variable names a system needs and whether each is set.");
  table(s, [
    ["What", "Where", "Who edits it"],
    ["Test cases", "workspace/Tests/<SYSTEM>/MasterRegressionSuite/*.json", "Generator > Test cases"],
    ["Page objects (screens and fields)", "workspace/Pages/<SYSTEM>/<Screen>.json", "Generator > Pages"],
    ["Data sets", "workspace/Data/TestData/<name>.json", "Generator > Data sets"],
    ["Common actions", "workspace/Tests/com/commonActions.json", "Generator > Common actions"],
    ["System, environment, base URL, login variable names", "workspace/Data/systemData.json", "The maintainer"],
    ["Generated-value rules (autoGen)", "workspace/Data/rand_gen_rules.json", "The maintainer"],
    ["Run defaults and passwords", ".env (next to the app)", "You: Save as defaults; passwords by hand"],
    ["Each run's log, results, report, screenshots", "runs/<run-id>/ (default workspace/reports/runs)", "The app"],
  ], 0.45, 0.95, 9.1, [3.0, 3.9, 2.2], { fs: 10, monoCols: [1], boldFirst: true });
  note(s, "Never put a password in a test or page file. Use the environment-variable names the Login credentials card shows, and set their values in .env.", 0.45, 4.35, 9.1, 0.6, "warn");
}
{
  const s = content("The demo system used in this training", "The demo system is described in Data/systemData.json: one system, DEMO, with one environment, dev, and a base URL. The two pages of the demo portal are what the pages and the test case are built for in the next modules.");
  code(s, "{\n  \"systems\": {\n    \"DEMO\": {\n      \"dev\": {\n        \"base_url\": \"http://127.0.0.1:8765\",\n        \"logged_in_check\": \"h1\"\n      }\n    }\n  }\n}", 0.45, 0.95, 4.4, 2.9, 10.5);
  rec({ t: "caption", text: "workspace/Data/systemData.json" });
  s.addText("workspace/Data/systemData.json", tb({ x: 0.45, y: 3.9, w: 4.4, h: 0.3, fontSize: 10, italic: true, color: C.accent6 }));
  card(s, 5.1, 0.95, 4.45, 1.35, "Home page: /index.html", "A heading and one link, Register a customer (id startRegistration).", C.accent1, { bodySize: 11.5 });
  card(s, 5.1, 2.45, 4.45, 1.9, "Registration page: /register.html", "First name, Last name, Email, Phone, a State list, an I accept the terms box and a Submit registration button. After Submit it shows Registration complete.", C.accent1, { bodySize: 11.5 });
  note(s, "Environment dev, base URL http://127.0.0.1:8765, check h1: that is all the system needs to run.", 0.45, 4.45, 9.1, 0.5, "info");
}
screen("The Control tab at a glance", "l01_control_overview", "Control is the daily screen. Left: Run setup. Right, top to bottom: the Tests table with Plan and Run, the Current run card with results and the console, and Run history. The header shows AutoPlay Lite and the three tabs, plus Search and Clear all. The screenshot was taken after the first passed run.", { legendW: 3.3 });
screen("Search everything (Ctrl+K)", "l60_search_palette", "Press Ctrl+K from any tab and type. Results list fields, pages and test cases with their type. Arrow keys move, Enter opens the result, Escape closes. Typing Regis found fields of the registration page, the page itself and the test case.", { legendW: 3.3 });
screen("Clear all: free disk space safely", "l61_clear_all", "Clear all lists exactly what it will delete and how big it is before it deletes anything, and what it keeps. Here the dialog was opened and cancelled, so nothing was deleted. Use Delete run on a single run if you only want one removed.", { legendW: 3.3, caption: "The dialog was cancelled in this training: nothing was deleted." });

// =====================================================================
divider(2, "Create pages (POM)", "A page object lists the fields of one screen: what each field is called, what type it is and how to find it. Build both demo pages from nothing, as a new user would.");
{
  const s = content("What a page object is", "A page object, also called a POM, is a JSON file that describes one screen. Each field has a name that tests use, a type, a locator that finds the element on the page, and optionally an autoGen rule that makes up test data and an identity, which is a set of fallback locators. This is the actual HomePage.json created later in this module.");
  bullets(s, [
    "One file per screen: Pages/<SYSTEM>/<Screen>.json.",
    "Field name: what test steps call the field (registerLink).",
    "Type: link, text, select, checkbox, button ...",
    "Locator: how Playwright finds it (#startRegistration).",
    "autoGen: optional rule that generates a value (name, email, phone ...).",
    "identity: fallback locators learned from the live page, used if the main locator stops matching.",
    "path: appended to the system's base URL to open the page.",
  ], 0.45, 0.95, 4.6, 3.9, 12);
  code(s, "{\n  \"path\": \"/index.html\",\n  \"fields\": {\n    \"registerLink\": {\n      \"locator\": \"#startRegistration\",\n      \"type\": \"link\",\n      \"identity\": {\n        \"fingerprint\": { \"tag\": \"a\",\n          \"id\": \"startRegistration\",\n          \"text\": \"Register a customer\" },\n        \"locators\": [\n          { \"role\": \"link\",\n            \"name\": \"Register a customer\" },\n          { \"locator\": \"a.btn\" }\n        ]\n      }\n    }\n  }\n}", 5.25, 0.95, 4.3, 3.9, 8.5);
  rec({ t: "caption", text: "Pages/DEMO/HomePage.json (real file, shortened)" });
  s.addText("Pages/DEMO/HomePage.json (real file, shortened)", tb({ x: 5.25, y: 4.9, w: 4.3, h: 0.25, fontSize: 9, italic: true, color: C.accent6 }));
}
screen("Step 1: start with an empty Pages list", "n01_pages_empty", "Open the Generator, choose the system, then the Pages section. The workspace was empty, so the list says there are no pages yet. The plus button creates the first page.", { legendW: 3.3, layout: "wide" });
screen("Step 2: New page", "n02_new_page_filled", "The plus button opens New page in the selected system. Leave Folder empty to use the system folder, type the page name and press Create. The file is written at once.", { legendW: 3.3 });
screen("Step 3: the new page is an empty editor", "n03_page_created", "The new file is Pages/DEMO/HomePage.json. The banner says no test uses it yet. Page settings holds the URL and checks. Fields is empty: add them from the live page (From page), from pasted HTML (From HTML) or one at a time (Field). Learn identities adds fallback locators. Save writes the file.", { legendW: 3.3 });
screen("Step 4: page settings: where the page is", "n04_page_settings", "Open Page settings and set path to /index.html. The path is appended to the environment's base URL (http://127.0.0.1:8765). fullpath takes a full URL instead. titleLocator and titleContains prove the right page loaded; errorLocators and errorContains look for error messages. Only path is needed here.", { legendW: 3.3, layout: "wide" });
screen("Step 5: add fields from the live page", "n05_scan_results_home", "From page opens the page in headless Chromium on this machine and lists the buttons, inputs, links, checkboxes and menus a person can use. Pick the environment and the page URL and press Scan page. It found 1 element: a link with the proposed name startregistrationLink and the locator #startRegistration. Untick what you do not want and edit the name before you add it.", { legendW: 3.3 });
screen("Step 6: rename, add, save", "n06_home_fields_saved", "The name was changed to registerLink, Add selected fields put it on the page and Save wrote the file. The toasts read Added 1 field(s); review them and Save the page, then Saved HomePage.json. The row shows the name, the type (link), the locator and the autoGen rule (none).", { legendW: 3.3 });
{
  const s = content("The second page: RegistrationPage", "Repeat the same steps for the registration form: New page named RegistrationPage, then Page settings, then From page. The difference is that this page has seven fields, so the scan lists seven elements, and it needs generated test data and one field that is added by hand.");
  const steps = [["New page", "Name: RegistrationPage"], ["Page settings", "path /register.html, titleContains Register"], ["From page", "Scan http://127.0.0.1:8765/register.html"], ["Rename and add", "Seven elements, names tidied"], ["autoGen rules", "name, name, email, phone"], ["Field by hand", "successMessage, contains the confirmation"]];
  steps.forEach(([h, b], i) => {
    const x = 0.45 + (i % 3) * 3.08, y = 1.0 + Math.floor(i / 3) * 1.55;
    card(s, x, y, 2.95, 1.35, h, b, C.accent1, { num: i + 1, bodySize: 11.5 });
  });
  note(s, "titleContains Register makes every run check that the page title contains Register before it fills anything.", 0.45, 4.2, 9.1, 0.55, "info");
}
screen("Page settings with a title check", "n09_page_settings_reg", "On RegistrationPage the path is /register.html and titleContains is Register. A run that opens the page checks the title contains that text.", { legendW: 3.3, layout: "wide" });
screen("Scan the registration form", "n10_scan_results_reg", "Scan page found 7 elements: first name, last name, email, phone, the State list, the terms checkbox and the Submit button. Each row has a tick box, an editable name, the type and the locator. The proposed names are rough (firstname, stateSelect, termsCheckbox, submitbtnButton).", { legendW: 3.3 });
screen("Tidy the names, then add", "n11_scan_renamed", "Rename the fields to what the test steps will say: firstName, lastName, state, acceptTerms, submitButton. email and phone were already right. Add selected fields puts all seven on the page.", { legendW: 3.3 });
screen("autoGen: let the field make up its value", "n12_autogen_menu", "autoGen is a rule that generates a value for a field, so a test does not need typed data. The list comes from Data/rand_gen_rules.json. firstName and lastName use name, email uses email and phone uses phone. Fields without a rule need a value in the test step.", { legendW: 3.3 });
screen("Add a field by hand and give it a key", "n13_all_keys_contains", "Field adds a row. successMessage was given the type text and the locator #done. The braces icon opens all the field's keys as JSON: here contains was added, the text the field must show (Registration complete). A Verify text step compares the field's text with contains. Apply keeps it.", { legendW: 3.3 });
{
  const s = content("What was saved: RegistrationPage.json", "This is the real file written by the Generator after the steps in this module. firstName shows an autoGen rule and an identity learned during the scan. successMessage was added by hand and has the contains key instead of an identity.");
  code(s, "{\n  \"path\": \"/register.html\",\n  \"titleContains\": \"Register\",\n  \"fields\": {\n    \"firstName\": { \"locator\": \"#firstName\", \"type\": \"text\",\n      \"autoGen\": \"name\", \"identity\": { ... } },\n    \"lastName\":  { \"locator\": \"#lastName\",  \"type\": \"text\", \"autoGen\": \"name\" },\n    \"email\":     { \"locator\": \"#email\",     \"type\": \"text\", \"autoGen\": \"email\" },\n    \"phone\":     { \"locator\": \"#phone\",     \"type\": \"text\", \"autoGen\": \"phone\" },\n    \"state\":     { \"locator\": \"#state\",     \"type\": \"select\" },\n    \"acceptTerms\":  { \"locator\": \"#terms\",     \"type\": \"checkbox\" },\n    \"submitButton\": { \"locator\": \"#submitBtn\", \"type\": \"button\" },\n    \"successMessage\": { \"type\": \"text\", \"locator\": \"#done\",\n      \"contains\": \"Registration complete\" }\n  }\n}", 0.45, 0.95, 9.1, 3.6, 9.5);
  caption(s, "Pages/DEMO/RegistrationPage.json (real file; identities left out of the display, one shown as { ... })", 0.45, 4.65, 9.1);
}
screen("Learn identities: fallback locators for every field", "n14_learn_identities", "Learn identities scans the live page and gives each field whose locator finds its element an identity: what the element looks like and other locators that find just it. If the main locator stops matching, a run can still find the field through the identity. Here 7 of 8 fields were found; successMessage was not, because it only appears after Submit. Nothing is saved until you press Save on the page.", { legendW: 3.3, layout: "wide" });
screen("Check all locators on the live page", "n15_check_locators", "Maintain, Check all locators on the live page opens the page once and resolves every field the way a run does. 7 found, 1 hidden: successMessage exists but is not visible until Submit. Use Problems only to hide the fields that are fine. Suggest fixes offers replacement locators for a broken one. Run this whenever a test fails on a locator.", { legendW: 3.3, layout: "wide" });
screen("The page editor: every control", "l32_page_editor", "Reference for the page editor. Form or JSON switches the view. Maintain opens page-wide tools. Revert drops unsaved edits, History shows earlier saved versions, Save writes the file. Used by lists the tests that use the page. Page settings holds the URL and the checks. Components are shared groups of fields. From HTML and From page build fields, Field adds one, Learn identities stores fallbacks. Each row has a name, type, locator, index and autoGen rule, with icons for all keys, check on the live page, identity health and remove.", { legendW: 3.6, cols: 2, fontSize: 9 });
screen("Maintain: page-wide tools", "l33_maintain_menu", "Maintain offers Rename page, Rename a field, Tidy up this page, Move fields into a component, and Check all locators on the live page (used in this module). The others were not run in this training.", { legendW: 3.3, caption: "Only Check all locators was run; the other four were not." });
screen("From HTML: build fields from pasted HTML", "l35_from_html_dialog", "From HTML builds the fields, their locators and autoGen rules, and the step that fills the page, from HTML you paste. Nothing is sent anywhere and no browser or login is needed. The tool tools/compact_html.py shortens long HTML. Conventions come from Data/pageConventions.json, else a built-in profile. The dialog was opened; Build was not run.", { legendW: 3.3, layout: "wide", caption: "Dialog opened; Build not run." });
{
  const s = content("Page checklist", "Use this as a quick review before saving a page. Everything on it was done in this module.");
  table(s, [
    ["Check", "Why", "Where"],
    ["Page name matches the screen", "Test steps refer to it by name", "New page"],
    ["path (or fullpath) is set", "The run opens the page from it", "Page settings"],
    ["Field names are short and readable", "They appear in every step", "Scan results, Name column"],
    ["Types are right (text, select, checkbox, button, link)", "The type decides what actions are offered", "Type column"],
    ["Fields that need data have an autoGen rule", "A step can then say Generate a value", "autoGen column"],
    ["Fields that verify text have contains", "Verify text compares with it", "All keys"],
    ["Identities exist for the fields that can be scanned", "Fallback if a locator breaks", "Learn identities"],
    ["Check all locators shows no unexpected problems", "Finds broken locators before a run does", "Maintain"],
    ["Saved", "Edits live in memory until Save", "Save"],
  ], 0.45, 0.95, 9.1, [3.7, 3.4, 2.0], { fs: 10.5, boldFirst: true });
}

// =====================================================================
divider(3, "Create test cases", "A test case is an ordered list of steps. Each step uses one page and says what to do with its fields. Build the registration test, check it, save it and run it from the Generator.");
{
  const s = content("What a test case is", "A test case lives in a JSON file under Tests/<SYSTEM>/MasterRegressionSuite. It has an ID, a system and environment, a module, tags, a description and steps. A step names a screen, which is a page, and a formData object that says what to do with each of the page's fields. A value of click clicks, null means use the field's autoGen rule, a text is typed or selected, and an object such as type confirmtext verifies. This is the real saved file.");
  bullets(s, [
    "Test case ID: unique, for example TC-DEMO-001-Registration.",
    "system and env decide where it runs; tags decide when (Control runs by tag).",
    "Step = one page + what to do with each of its fields.",
    "click: click the field. null: generate a value with the field's autoGen rule.",
    "\"NY\": type or select that value.",
    "{ \"type\": \"confirmtext\" }: verify the field's text against contains.",
  ], 0.45, 0.95, 4.6, 3.9, 12);
  code(s, "{ \"testCases\": [ {\n  \"testCaseID\": \"TC-DEMO-001-Registration\",\n  \"system\": \"DEMO\", \"env\": \"dev\",\n  \"module\": \"registration\",\n  \"tags\": [\"DEMO\", \"smoke\"],\n  \"description\": \"Open the Demo Portal, register ...\",\n  \"steps\": [\n    { \"screen\": \"HomePage\",\n      \"formData\": { \"registerLink\": \"click\" } },\n    { \"screen\": \"RegistrationPage\",\n      \"formData\": {\n        \"firstName\": null, \"lastName\": null,\n        \"email\": null, \"phone\": null,\n        \"state\": \"NY\",\n        \"acceptTerms\": \"click\",\n        \"submitButton\": \"click\",\n        \"successMessage\": { \"type\": \"confirmtext\" }\n      } } ] } ] }", 5.25, 0.95, 4.3, 3.9, 8);
  rec({ t: "caption", text: "Tests/DEMO/MasterRegressionSuite/RegistrationTests.json (real file)" });
  s.addText("Tests/DEMO/MasterRegressionSuite/RegistrationTests.json (real file)", tb({ x: 5.25, y: 4.9, w: 4.3, h: 0.25, fontSize: 9, italic: true, color: C.accent6 }));
}
screen("Step 1: an empty Test cases list", "n20_tests_empty", "The Test cases section starts empty for a new system. The plus button creates the first test case.", { legendW: 3.3, layout: "wide" });
screen("Step 2: New test case", "n21_new_test_dialog", "Give the test case a unique ID, pick the file it belongs to (or create a new file) and press Create. Here the ID is TC-DEMO-001-Registration and the new file is RegistrationTests.json, saved under the system's MasterRegressionSuite folder.", { legendW: 3.3 });
screen("Step 3: the new test case, still empty", "n22_test_created", "The toast says Created TC-DEMO-001-Registration in RegistrationTests.json. The editor warns that a test without steps is skipped, which is fine until you add steps. System and environment are already DEMO and dev.", { legendW: 3.3 });
screen("Step 4: module, tags, description", "n23_test_meta", "Type a module (registration), add the tag smoke next to DEMO and write a description. Control picks tests by tag, so the tag decides which runs include this test. Data set stays empty for now.", { legendW: 3.3 });
screen("Step 5: add the first step", "n24_step_added", "Page adds a step. The step starts with an empty Page selector. Its icons move the step up or down, duplicate it or remove it. Field adds a field of the chosen page to the step.", { legendW: 3.3, layout: "wide" });
screen("Step 6: choose the page", "n25_page_list", "The selector lists the pages of the system: HomePage and RegistrationPage, the two pages built in module 2. Choose HomePage.", { legendW: 3.3, layout: "wide" });
screen("Step 7: choose the field and the action", "n26_step_field", "Field added a row. Pick registerLink from the page's fields, then the action Click. The grey hint beside the action says what it does: Clicks the field. The repeat box (x1) repeats the action, and the cross removes the field from the step.", { legendW: 3.3, layout: "wide" });
{
  const s = content("Step 8: the second step, field by field", "Repeat Page for RegistrationPage and add one field per row. The action list changes with the field. The hint text beside each action is shown by the Generator. Generate a value uses the field's autoGen rule, so no value is typed. Select option takes the value NY. Verify text compares the field's text with contains on the page.");
  table(s, [
    ["Field", "Action", "Value or hint shown by the Generator"],
    ["firstName", "Generate a value", "Uses the field's autoGen rule on the page (name)"],
    ["lastName", "Generate a value", "Uses the field's autoGen rule on the page (name)"],
    ["email", "Generate a value", "Uses the field's autoGen rule on the page (email)"],
    ["phone", "Generate a value", "Uses the field's autoGen rule on the page (phone)"],
    ["state", "Select option", "NY (typed into the value box)"],
    ["acceptTerms", "Click", "Clicks the field"],
    ["submitButton", "Click", "Clicks the field"],
    ["successMessage", "Verify text", "Checks the field's text against contains on the page"],
  ], 0.45, 0.95, 9.1, [2.0, 2.4, 4.7], { fs: 11, boldFirst: true });
  note(s, "Order matters: the steps and the rows inside a step run top to bottom.", 0.45, 4.35, 9.1, 0.5, "info");
}
screen("The test editor: every control", "l40_test_editor", "Reference for the test editor. Form or JSON switches the view. Check validates without running, More holds extra actions, Run runs only this test now, Debug runs with Pause on failure, From step runs from a chosen step, Save writes the file. The line under the buttons says where it runs and Change in Control opens the run setup. Below are ID, system, environment, module, data set, tags and description, then the steps: add a Page, Common action, Reusable test, or Plain words. Each step has the page, move and remove icons and rows of field, action, value and repeat.", { legendW: 3.8, cols: 2, fontSize: 8.5 });
screen("Check before you save or run", "l41_check_toast", "Check looks for problems in the test case without saving it. For TC-DEMO-001 it showed the toast No problems found. The button tooltip reads Look for problems in this test case without saving.", { legendW: 3.3 });
screen("Run one test from the Generator", "l42_inline_run", "Run starts only this test and shows the result right above the form: Passed, the test, environment and browser, the run ID, the steps with times and the console. Open in Control shows the run on the Control tab. The X dismisses the result. The run appears in History like any other.", { legendW: 3.3, layout: "wide" });
{
  const s = content("Step types in a test case", "Page steps were built in this module. The other three buttons are in the editor. Common action steps call a named list of steps; reusable tests call another test case; plain words lets you type steps as text. The demo test only uses Page steps, so the other buttons were seen but not used in a test.");
  table(s, [
    ["Button", "What it adds", "In this training"],
    ["Page", "A step on one page: choose fields and actions", "Used: two steps"],
    ["Common action", "A step that calls a named list of steps (Generator > Common actions)", "Created one (next slides); not used in the test"],
    ["Reusable test", "A step that runs another test case", "Seen, not used"],
    ["Plain words", "Describe steps as text lines", "Seen, not used"],
  ], 0.45, 0.95, 9.1, [1.8, 4.8, 2.5], { fs: 11.5, boldFirst: true });
}
screen("Data sets: one row per set", "l50_data_sets_editor", "A data set file holds one row per set and one column per key. Pick the file in the test's Data set box and the test runs once per row, using a value with DATA.<key> in a step. An empty cell falls back to the defaults row. The toolbar exports to CSV, imports from CSV or Excel, shows earlier versions and deletes the file. Here customers has a firstName column, a defaults value Pat, and sets default (Alex) and second (Sam). It is unused: the warning says so.", { legendW: 3.3, layout: "wide", cols: 3 });
screen("Common actions: reusable steps", "l51_common_actions_editor", "A common action is a named list of steps, edited as JSON, that tests can call. Here Open registration form has one step: HomePage, registerLink, click. Check validates it, Rename renames it, the clock icon shows earlier versions, the bin deletes it, Revert drops unsaved edits and Save writes Tests/com/commonActions.json. The list shows how many tests call it: none yet.", { legendW: 3.3, layout: "wide", cols: 3 });

// =====================================================================
divider(4, "Control: run a test", "Run setup, the Tests table, the current run, the console and the report: the daily job, with a real passing run.");
screen("Run setup: pick the target and how to run", "l02_run_setup", "Run setup is the left panel. System and Environment choose where tests run (from Data/systemData.json). Tags choose which tests. Browsers lists chrome, msedge, chromium, firefox and webkit; each test runs once per browser. Parallel workers is how many tests run side by side. Retry failed tests re-runs a failure. Also run on repeats the run on a second environment to compare. Console log level controls how much the run prints. Browser and artifacts opens the per-run options. Login credentials shows which variables a system needs. Save as defaults writes the selections to .env. In this training: DEMO, dev, tag smoke, chromium, 1 worker.", { legendW: 3.2 });
screen("Browser & artifacts: twelve per-run options", "l03_browser_artifacts", "Open the Browser and artifacts panel to see the twelve options. They apply to the next run unless saved as defaults. Pause on failure is never saved. Headless and Maximized window were on in this training.", { legendW: 3.4 });
{
  const s = content("What each option does", "Read from the Control tab help in the repository and confirmed by the labels on screen. Headless and Maximized window were on; Pause on failure was turned on for the debugging run and Pause before steps was left empty.");
  table(s, [
    ["Option", "What it does"],
    ["Headless", "Runs without a visible browser window"],
    ["Maximized window", "Maximizes the browser window"],
    ["Slow-mo (ms)", "Slows every action by this many milliseconds"],
    ["Page wait until", "When a page counts as loaded (load, domcontentloaded ...)"],
    ["Record video", "Keeps a video of each test"],
    ["Pause on failure", "Waits with the browser open when a step fails (one test at a time, up to 30 minutes)"],
    ["Pause before steps", "Stops before the steps you name: all, or numbers like 3,5"],
    ["Playwright trace", "Keeps a Playwright trace per test"],
    ["Snapshots", "Keeps DOM snapshots"],
    ["Accessibility scan", "Logs basic accessibility problems per screen; never fails a test"],
    ["Step pictures", "Keeps a picture for each step"],
    ["Self-heal locators", "Tries to repair broken locators during the run"],
  ], 0.45, 0.95, 9.1, [2.4, 6.7], { fs: 10.5, boldFirst: true, rowH: 0.3 });
}
screen("The Tests table: choose what to run", "l04_tests_panel", "The Tests card lists the test cases that match the tags. Selected count shows how many are ticked of how many match. Selected only hides tests that do not match. Reload re-reads the test files from disk. The steps chip opens the steps popup. The run formula shows tests times browsers equals runs. Plan picks tests worth running in a time budget. Run starts the run; it reads Queue while another run is going.", { legendW: 3.2, layout: "wide" });
tabSlide("Steps popup: see a test without opening it", "l05_steps_popup", [
  "Click the step-count chip (the 2 at the right of the row) to see each step's page and the fields it fills.",
  "Values are not shown here: open the test in the Generator to see them.",
  "Shows the test name, ID, file, description and tags, so you know what you are about to run.",
], "Click the steps chip in the Tests table. The popup lists the test's steps by page and the fields each step fills, without values. It was captured from the running app.");
tabSlide("Plan: run what matters in the time you have", "l06_plan_dialog", [
  "Time budget (minutes) and Change since (a git commit or branch) feed the Plan button.",
  "Plan picks the test cases worth running: what a change reaches, critical journeys, recent failures, flaky and stale ones. Critical journeys are always included.",
  "Run starts the plan. Close leaves without running.",
  "Opened and closed in this training; Plan was not run (see the last slides).",
], "The Plan dialog. It was opened and closed; the plan itself was not run, so only the dialog text is verified.", "warn");
screen("Current run: status, counters, results", "l07_current_run", "The Current run card shows the result, the run ID with a copy icon, the target and tags, and for a finished run the Delete run and Report buttons. The counters show done, passed and failed; Test time sums the tests. The duration bar has one bar per test, coloured by result. The results table has one row per test and browser; Details opens test details. This run, 20261204-152302-687c, passed in 11.92 seconds.", { legendW: 3.3, layout: "wide" });
screen("Console output: the toolbar", "l08_console_toolbar", "The Console output panel is the console. Show filters to Everything, Warnings and errors, or Errors only. Find highlights matches and shows how many. The arrows move between matches. Wrap lines wraps long lines. Copy copies the shown lines. Console log opens the complete console.log file for the run.", { legendW: 3.3, layout: "wide" });
screen("Test details: steps, times and the log", "l09_test_details", "Details opens the test details dialog. For a passed test it shows the test name and result, ID, browser, duration and run ID, each step with its result and time, and the expandable Test log. Timeline opens the step timeline.", { legendW: 3.3, layout: "wide" });
screen("The HTML report of a run", "l10_report", "Report opens runs/<run-id>/report.html in a new tab: result, summary totals, a trend of recent runs for the same system and environment (it appears after two finished runs), and one row per test and browser. The Allure button appears only when the Allure CLI is found; it was not found here, so the button was not shown.", { legendW: 3.3, layout: "wide", caption: "Allure CLI not installed in this environment: the Allure button is hidden, as designed." });
{
  const s = content("Run a test: the six steps", "Walk the six steps with the audience. This is the whole daily job. Each step was done in the running app; the first run passed in 11.92 seconds.");
  const steps = [["Pick the target", "Run setup: System, Environment, Tags"], ["Check the tests", "Tests table: ticked tests, run formula"], ["Press Run", "Blue button; reads Queue if busy"], ["Watch it live", "Current run card and the console"], ["Read the result", "Passed or Failed; results table"], ["Open the report", "Report, or Details for one test"]];
  steps.forEach(([h, b], i) => {
    const x = 0.45 + (i % 3) * 3.08, y = 1.0 + Math.floor(i / 3) * 1.6;
    card(s, x, y, 2.95, 1.4, h, b, C.accent1, { num: i + 1, bodySize: 11.5 });
  });
  code(s, "[webapp] Finished: passed (exit code 0)\n1 passed in 12.47s   (run 20261204-152302-687c)", 0.45, 4.3, 9.1, 0.7, 10);
}

// =====================================================================
divider(5, "When a test fails", "A real failure: a locator that matches nothing. What went wrong, the console, the details and the History explanation.");
screen("What went wrong: the failure panel", "l11_what_went_wrong", "A failed run shows What went wrong under the counters. It names the test, the screen and field with the action, and the error. The buttons: Details opens the full failure details; Open test case opens the test in the Generator; Re-run runs just this test again; Show in log filters the console to this failure. The failure was caused on purpose by pointing submitButton at a locator that does not exist (and removing its stored identity).", { legendW: 3.3, layout: "wide", caption: "Cause set up for the lesson: submitButton locator changed to #submitBtnBroken, identity removed." });
screen("Show in log: the console jumps to the failure", "l12_show_in_log", "Show in log copies the test ID into the Find box and highlights the matches. The counter reads 1 of 15 here. Use the arrows to move between matches.", { legendW: 3.3, layout: "wide" });
screen("Errors only plus Find: the shortest path to the cause", "l13_console_errors_only", "Set Show to Errors only and type the field name in Find. The counter shows 1 of 3 and the panel says 773 lines hidden by the filter. The first match is the ERROR line from utils.errors, followed by the assertion text: Locator expected to be visible, Expect to_be_visible locator #submitBtnBroken with timeout 30000ms. That tells you the locator matched no element.", { legendW: 3.3, layout: "wide" });
screen("Failure details (1/2): where it failed", "l14_failure_details_top", "Details for a failed test starts with Failed at: the screen and the action with its field number, here RegistrationPage and CLICK submitButton, action 7. Next to it is the picture of the page when it failed. Below are the steps with times (HomePage passed in 1.78 seconds; RegistrationPage failed after 33.33 seconds) and the error text with the call log and an aria snapshot of the page.", { legendW: 3.3, layout: "wide" });
screen("Failure details (2/2): evidence you can open", "l15_failure_details_bottom", "Further down: the traceback (expandable), the screenshots taken at the failure, the DOM snapshot file, the action JSON of the failed step, and the test log. All of these stay with the run, so you can attach them to a bug report.", { legendW: 3.3, layout: "wide" });
{
  const s = content("Reading a failure: a short method", "Teach the three-question method. Where did it fail? What did the test expect? What did the page look like? Each answer is on the failure details dialog. Do not guess: the error text shows the exact locator.");
  table(s, [
    ["Question", "Where to look", "In this lesson"],
    ["Where did it fail?", "Failed at, in Details", "RegistrationPage, CLICK submitButton, action 7"],
    ["What was it looking for?", "Error text: the locator in the call log", "locator(\"#submitBtnBroken\"), timeout 30000ms, element(s) not found"],
    ["What did the page show?", "Picture and screenshots", "The form was filled in; the Submit registration button was there"],
    ["What changed?", "History: Why it failed, Compare", "The locator in the page file did not match the page"],
    ["How do I fix it?", "Generator > Pages > the page > field > Check; or Pause on failure", "Restore #submitBtn (next module)"],
  ], 0.45, 0.95, 9.1, [2.2, 3.1, 3.8], { fs: 11, boldFirst: true });
  note(s, "A failure that waits 30 seconds for an element is usually a locator problem. A failure at once is usually a wrong value or a missing page.", 0.45, 4.2, 9.1, 0.6, "info");
}

// =====================================================================
divider(6, "Pause on failure", "Stop at the failing step with the browser open, fix it, and carry on: a real paused run that ended passed.");
screen("The paused-run panel", "l16_pause_on_failure", "With Pause on failure on, a failing step does not end the test. The panel shows the step, the field and the error, and a picture of the page when it stopped. Headless was on, so there is no browser window. Buttons: Open test case, Open page, Fix on the live page, Save state here; Run field again, Run the step again, Skip this field; Jump to step with Continue from this step; End the test. The panel also shows the time left (30 minutes) and what has been saved since the pause.", { legendW: 3.3, layout: "wide", cols: 3 });
screen("Fix on the live page (1/2)", "l17_fix_live_top", "The Fix on the live page dialog keeps the browser where it is. Refresh the picture re-takes it. Check the field's locator tests the current locator on the live page. Suggest fixes asks for replacements. You can also click the element in the picture to pick it.", { legendW: 3.3, layout: "wide" });
screen("Fix on the live page (2/2): a ranked replacement", "l18_fix_live_suggestion", "Suggest fixes listed one candidate for the broken submitButton: the element named Submit registration with locator #submitBtn, 79 percent match, because it shares submit, has a similar identifier and the same type (button). Use puts that locator into the field. In this training the fix was then saved by restoring the page file.", { legendW: 3.3, layout: "wide" });
screen("Passed after a pause: a debugged result", "l19_debugged_pass", "After the fix, Run the step again passed. The banner says the run paused once for debugging, so it is not a clean result: it is left out of trends, flaky detection and comparisons with the last run. Test time includes the time the run waited for you (57.20 seconds here).", { legendW: 3.3, layout: "wide" });
{
  const s = content("Which resume button to use", "Teach the difference. Run the step again re-runs the whole step from its first field, so earlier fields are filled again. Run field again re-runs only the failed field. In this training Run the step again was used and the run passed; Run field again was not tried.");
  table(s, [
    ["Button", "What it does", "Use it when"],
    ["Run '<field>' again", "Re-reads the files, runs only the failed field again, then carries on", "The page is still in the right state, only the field was wrong"],
    ["Run the step again", "The same, starting from the step's first field (clicks run twice)", "Earlier fields in the step must run again. Passed in this training."],
    ["Skip this field", "Leaves the field out and carries on", "The field is not needed for the check"],
    ["Continue from this step", "Carries on from the step number in Jump to step", "You did the step by hand in the browser"],
    ["End the test", "The failure stands; the browser closes", "You want the failed result"],
  ], 0.45, 0.95, 9.1, [2.3, 3.8, 3.0], { fs: 10.5, boldFirst: true });
  note(s, "Only Run the step again was tried in this training (it passed). Run field again repeats just that field, so use it only when the page is still in the right state.", 0.45, 4.1, 9.1, 0.7, "warn");
}

// =====================================================================
divider(7, "History", "Flaky tests, the list of runs, a run in detail, trends and compare.");
screen("History: flaky tests and the list of runs", "l20_history_list", "History starts with Flaky tests: a test that passed and failed in its last runs, changing result at least twice. Registration was flagged here because the run history had pass, fail and pass. Then the Runs list with System, Status and Search filters, a Trends button and Reload. Tick runs to compare them. A run that paused is labelled debugged in the Result column.", { legendW: 3.3, layout: "wide", cols: 3 });
screen("One run in detail, with Why it failed", "l21_history_run_detail", "Select a run to see its details: ID, result, duration and the buttons Re-run, Delete run, Report, Compare and Console log. Below are system, environment, tags, browsers, workers and exit code, and the options the run used. Why it failed groups the failures by cause and suggests what to try, here: check submitButton's locator on RegistrationPage using Generator, Pages, Maintain, Check all locators. Then the results table and the console tail.", { legendW: 3.3, layout: "wide", cols: 3 });
screen("Trends: pass rate, slowest tests, where tests fail", "l22_trends", "Trends filters by system, environment and period. It shows the pass rate by day (here 66.7 percent of 3 test results passed, 3 runs: the debugged run is excluded), the slowest tests with average, maximum and last time, and where tests fail by screen, field and action.", { legendW: 3.3 });
screen("Compare two runs", "l23_compare", "Select the newer run and press Compare. Pick the earlier run in Compare with (before). The table lists each test with Change, Before and After and the times. Here the failed run became passed: 1 fixed. Show unchanged tests adds the rows that did not change.", { legendW: 3.3, layout: "wide" });
// =====================================================================
divider(8, "Daily routine and fixes", "One-page workflow, a cheat sheet, and the problems seen in this training.");
{
  const s = content("A day with Lite", "Read the diagram left to right. The top row is the happy path. The bottom row is what to do when a run fails: read, debug, fix in the Generator, re-run and compare in History.");
  const top = ["Start the app", "Control: system, environment, tags", "Run", "Console and Current run", "Report"];
  const bot = ["What went wrong", "Details and Show in log", "Fix in Generator (Check, Save)", "Re-run", "History: Compare"];
  rec({ t: "flow", top, bot });
  top.forEach((t, i) => { box(s, 0.45 + i * 1.86, 1.15, 1.6, 0.9, t, { fill: i === 2 ? "DBEAFE" : C.background2, line: i === 2 ? "2563EB" : "CBD5E1", fs: 10.5, bold: i === 2 }); if (i < 4) arrow(s, 2.05 + i * 1.86, 1.6, 2.31 + i * 1.86, 1.6); });
  bot.forEach((t, i) => { box(s, 0.45 + i * 1.86, 3.0, 1.6, 0.9, t, { fill: i === 3 ? "DBEAFE" : "FEE2E2", line: i === 3 ? "2563EB" : "E84C3D", fs: 10.5, bold: i === 3 }); if (i < 4) arrow(s, 2.05 + i * 1.86, 3.45, 2.31 + i * 1.86, 3.45); });
  s.addText("Happy path", tb({ x: 0.45, y: 0.85, w: 3, h: 0.25, fontSize: 10, bold: true, color: C.accent3 }));
  s.addText("When a run fails", tb({ x: 0.45, y: 2.7, w: 3, h: 0.25, fontSize: 10, bold: true, color: C.accent2 }));
  arrow(s, 3.19, 2.05, 1.25, 3.0, "E84C3D");
  note(s, "Pause on failure (Browser & artifacts) lets you fix the field and carry on without starting the run again.", 0.45, 4.2, 9.1, 0.55, "info");
}
{
  const s = content("Cheat sheet", "A one-page reminder of where each task lives. Everything here was done in the running Lite app, except where the earlier slides say otherwise.");
  table(s, [
    ["I want to ...", "Go to"],
    ["Run the smoke tests", "Control > Tags: smoke > Run"],
    ["Run one test", "Generator > Test cases > open it > Run (or untick the others in Control)"],
    ["See a test's steps quickly", "Control > click the test's step count"],
    ["Read why a test failed", "Control > What went wrong > Details / Show in log; History > Why it failed"],
    ["Fix a locator", "Generator > Pages > the page > Maintain > Check all locators > Save"],
    ["Debug with the run held open", "Browser & artifacts > Pause on failure (or Generator > Debug)"],
    ["Run only part of a test", "Generator > test > From step"],
    ["Find any page, field or test", "Search (Ctrl+K)"],
    ["Compare two runs", "History > select the newer run > Compare"],
    ["Free disk space", "Clear all (top bar) or Delete run"],
  ], 0.45, 0.95, 9.1, [3.0, 6.1], { fs: 11.5, boldFirst: true });
}
{
  const s = content("Problems seen, and what to do", "The first four rows were met in this training. The last three come from the setup script and the console text and were not reproduced.");
  table(s, [
    ["Problem", "What to do", "Source"],
    ["Test waits 30 s then fails: element not found", "Read the locator in Errors only plus Find; Maintain > Check all locators; fix the locator in Generator > Pages; Check; Save", "Met here"],
    ["Paused, but there is no browser window", "Headless was on: the picture is the page when it stopped. Turn Headless off before the run to see and click in it", "Met here"],
    ["Learn identities says a field was not found", "The field is hidden until a later step (here successMessage after Submit): that is expected, not a broken locator", "Met here"],
    ["Console is too long to read", "Show: Errors only, then Find the field name; or use Show in log", "Met here"],
    ["No Allure button", "Allure CLI not found: install it or set AUTOPLAY_ALLURE_CMD (the console says so)", "Console text"],
    ["Setup: pip fails with OSError in a deep folder", "Move the AutomationLite folder to a short path such as C:\\AutoPlay (not inside OneDrive), delete the half-made .venv, run setup.cmd again; or ask IT to switch on Windows long paths", "setup.ps1 text"],
    ["Setup: Playwright download fails", "Ask IT to allow cdn.playwright.dev, or set HTTPS_PROXY and re-run", "setup.ps1 text"],
  ], 0.45, 0.95, 9.1, [2.8, 5.1, 1.2], { fs: 10, boldFirst: true });
}
{
  const s = content("What was verified, and what was not", "Be transparent with learners about the limits of this training. Everything in the left column was done in the running application. The right column was read from scripts or documentation, or could not be exercised here.");
  card(s, 0.45, 0.95, 4.45, 4.05, "Verified in the running application", "Start-up; header AutoPlay Lite; three tabs\nCreating two pages from an empty workspace: New page, page settings, From page scan, rename, autoGen, a field by hand with contains, Learn identities, Check all locators, Save\nCreating the test case: New test case, tags, two steps, fields and actions, Check, Save, Run\nA data set and a common action, created and saved\nControl: run setup, options, Tests table, steps popup, Plan dialog (opened), passing run, console, details, report\nFailing run, Show in log, Errors only plus Find, failure details\nPause on failure, Fix on the live page, Suggest fixes, Run the step again\nHistory: flaky, run detail, Why it failed, Trends, Compare\nSearch and Clear all (cancelled)", C.accent3, { fill: "DCFCE7", line: "16A34A", bodySize: 10.5 });
  card(s, 5.1, 0.95, 4.45, 4.05, "Not verified here", "setup.cmd, setup.ps1, start.cmd and the desktop shortcut (Windows; read, not run)\nAllure report (CLI not installed)\nPlan itself, From HTML Build, Maintain tools other than Check all locators\nDebug, From step, Reusable test, Plain words\nUsing a data set or a common action inside a test\nTimeline and Quarantine in History; CSV export and import; Delete run; Re-run in History\nSeveral workers, other browsers, retries, Also run on, Save as defaults\nLogins (the demo portal has no sign-in) and your own systems", C.accent4, { fill: "FEF3C7", line: "F59E0B", bodySize: 11 });
}
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: curSection });
  s.addText("You are ready to build and run tests", { placeholder: "title" });
  s.addText("Next: pick one real screen of your application, create its page, write a two-step test, run it from Control and read the result in History.", { placeholder: "body" });
  s.addText("Quick path: Generator > Pages > New page > From page  |  Generator > Test cases > New test case  |  Control > Run", tb({ x: 0.6, y: 4.5, w: 8.8, h: 0.5, fontSize: 11, color: "94A3B8" }));
  s.addNotes("Close by assigning the first exercise: one page, one test, one run. Point learners to the README in the AutoPlay Lite folder.");
}

(async () => {
  fs.writeFileSync(path.join(__dirname, "lite_doc.json"), JSON.stringify(DOC));
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
