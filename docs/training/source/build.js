// AutoPlay user training deck - structured pptxgenjs build.
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("./apply_theme.js");

const SHOTS = path.resolve(__dirname, "../images");
const MAN = JSON.parse(fs.readFileSync(path.join(__dirname, "manifest.json"), "utf8"));
const OUT = process.argv[2] || path.resolve(__dirname, "../AutoPlay_User_Training.pptx");

const THEME = {
  name: "AutoPlay Training",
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
pres.title = "AutoPlay User Training";
pres.author = "AutoPlay training";
pres.subject = "Install, create, run and troubleshoot AutoPlay browser tests";
const C = pres.SchemeColor;
const W = 10, H = 5.625;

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
    { text: { text: "AutoPlay user training", options: { x: 0.45, y: 5.28, w: 4, h: 0.25, fontSize: 8, color: "94A3B8" } } },
  ],
  slideNumber: { x: 9.1, y: 5.26, w: 0.45, h: 0.28, fontSize: 9, color: "94A3B8", align: "right" },
});

let curSection = "";
function section(title) { curSection = title; pres.addSection({ title }); }
function content(title, notes) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: curSection });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
  return s;
}
function divider(num, title, body, notes) {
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
  s.addText(text, tb({ x, y, w, h, fontSize: 10, italic: true, color: C.accent6, valign: "top" }));
}
function card(s, x, y, w, h, head, body, color = C.accent1, o = {}) {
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
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: "0F172A" }, line: { color: "0F172A" }, objectName: "code panel" });
  s.addText(text, tb({ x: x + 0.15, y: y + 0.1, w: w - 0.3, h: h - 0.2, fontSize: fs, fontFace: "Courier New", color: "E2E8F0", valign: "top" }));
}
function bullets(s, items, x, y, w, h, fs = 13) {
  s.addText(items.map((t, i) => {
    const isObj = typeof t === "object";
    return { text: isObj ? t.text : t, options: { bullet: true, breakLine: i < items.length - 1, bold: isObj && t.bold, indentLevel: isObj && t.indent ? 1 : 0 } };
  }), tb({ x, y, w, h, fontSize: fs, color: C.text1, valign: "top", paraSpaceAfter: 6 }));
}
function table(s, rows, x, y, w, colW, o = {}) {
  const fs = o.fs || 10;
  const head = rows[0].map((t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text1 }, fontSize: fs } }));
  const body = rows.slice(1).map((r, i) => r.map((t, j) => ({ text: t, options: { fontSize: fs, color: C.text1, fill: { color: i % 2 ? C.background1 : C.background2 }, bold: j === 0 && o.boldFirst, fontFace: (o.monoCols || []).includes(j) ? "Courier New" : THEME.bodyFontFace } })));
  s.addTable([head, ...body], { x, y, w, colW, border: { type: "solid", color: "E2E8F0", pt: 0.5 }, margin: [0.04, 0.07, 0.04, 0.07], valign: "middle", autoPage: false, rowH: o.rowH });
}
function note(s, text, x, y, w, h, kind = "info") {
  const col = { info: HEX.accent1, warn: HEX.accent4, ok: HEX.accent3, bad: HEX.accent2 }[kind];
  const sc = { info: C.accent1, warn: C.accent4, ok: C.accent3, bad: C.accent2 }[kind];
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.06, fill: { color: sc, transparency: 88 }, line: { color: sc, width: 1 }, objectName: "note " + kind });
  s.addText(text, tb({ x: x + 0.15, y, w: w - 0.3, h, fontSize: 10.5, color: C.text1, valign: "middle" }));
  return col;
}

// =====================================================================
// TITLE
section("Introduction");
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: curSection });
  s.addText("AutoPlay: hands-on user training", { placeholder: "title" });
  s.addText("Install, start, navigate, build a test in the Generator, run it from the Control tab, read the console and reports, and fix failures.", { placeholder: "body" });
  s.addText("Every screenshot was taken from the running application  |  December 2026", tb({ x: 0.6, y: 4.6, w: 8.8, h: 0.35, fontSize: 12, color: "94A3B8" }));
  s.addNotes("Welcome. This deck trains new users on AutoPlay, the JSON-driven browser test tool built on Python, pytest and Playwright. Every screenshot comes from the real application, driven against a small demo portal built for this session. Red numbered markers on screenshots match the numbered lists beside them.");
}
// How built
{
  const s = content("How this training was built", "Explain the evidence behind the deck: a live AutoPlay instance was started, a demo system called DEMO was created through the real Generator, and five real runs were executed. The red numbered markers are drawn from the real positions of the elements on the screen. A few things could not be executed here; they are listed on the last slides.");
  const stats = [["49", "real screenshots, annotated from element positions"], ["5", "real runs: passes, a failure, a pause and a fix"], ["0", "mock-ups: nothing is drawn to look like the app"]];
  stats.forEach(([n, t], i) => {
    const x = 0.45 + i * 3.08;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.05, w: 2.9, h: 1.65, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: "E2E8F0" } });
    s.addText(n, tb({ x: x + 0.2, y: 1.15, w: 2.5, h: 0.85, fontSize: 48, bold: true, color: C.accent1, fontFace: THEME.headFontFace }));
    s.addText(t, tb({ x: x + 0.2, y: 2.0, w: 2.5, h: 0.6, fontSize: 11, color: C.text2 }));
  });
  bullets(s, [
    "The app was started with python -m webapp against a demo workspace (system DEMO, environment dev).",
    "The demo portal is two plain pages made for this training: a home page and a registration form.",
    "Pages and the test case were created by clicking through the real Generator, then run from the Control tab.",
    "Red numbered markers sit on the real element boxes. The numbered list beside each screenshot explains them.",
  ], 0.45, 2.95, 9.1, 1.9, 12);
}
// Agenda
{
  const s = content("Agenda: 13 modules", "Walk through the agenda. Modules 1 to 5 orient the learner, 6 and 7 cover building tests, 8 to 11 cover running and troubleshooting, 12 is a complete end-to-end demo and 13 is the take-away reference.");
  const mods = ["Introduction", "Installation & setup", "Startup", "Navigation", "Tab tour", "Generator: build a test", "Page objects (POM)", "Running tests (the console)", "Console feature reference", "Results & reports", "Troubleshooting", "End-to-end demo", "Quick reference"];
  mods.forEach((m, i) => {
    const col = i % 4, row = Math.floor(i / 4);
    const x = 0.45 + col * 2.3, y = 1.0 + row * 1.03;
    card(s, x, y, 2.18, 0.9, m, null, i >= 5 && i <= 10 ? C.accent1 : C.accent6, { num: i + 1, headSize: 11.5 });
  });
}

// =====================================================================
divider(1, "Introduction", "What AutoPlay is, how its parts fit together, and the words used throughout this training.");
{
  const s = content("What AutoPlay is", "AutoPlay runs browser tests that are written as JSON, not code. Python, pytest and Playwright do the work underneath. The web app is where people choose what to run, watch it live, and edit tests and pages. Point out the three building blocks.");
  s.addText("Browser tests written as JSON, run by Python, pytest and Playwright, managed from a web app.", tb({ x: 0.45, y: 0.95, w: 9.1, h: 0.45, fontSize: 14, color: C.text2 }));
  card(s, 0.45, 1.6, 2.9, 2.6, "Pages (page objects)", "One JSON file per screen of the application. Each field has a name, a type, a locator and an optional rule for generating test data.\n\nPages/<SYSTEM>/<Screen>.json", C.accent1, { num: 1 });
  card(s, 3.55, 1.6, 2.9, 2.6, "Test cases", "Ordered steps. A step names a page (screen) and the values for its fields, or calls a common action.\n\nTests/<SYSTEM>/MasterRegressionSuite/*.json", C.accent1, { num: 2 });
  card(s, 6.65, 1.6, 2.9, 2.6, "Runs", "Started from the Control tab by system, environment and tags. Each run keeps its console log, results, report and screenshots.\n\nruns/<run-id>/", C.accent1, { num: 3 });
  note(s, "There is no code to write for a normal test: the Generator edits these JSON files for you.", 0.45, 4.4, 9.1, 0.55, "info");
}
{
  const s = content("Architecture: how the parts fit", "Read the diagram left to right. The user works in a browser with the AutoPlay web app (NiceGUI and FastAPI, started with python -m webapp). The app reads and writes the workspace JSON files. A run starts pytest on tests/dynamic_test_suite.py, which drives Playwright against the application under test. Results come back to the app live and are stored per run. This was confirmed in the console output, which prints the pytest command.");
  box(s, 0.45, 1.25, 1.75, 1.0, "You\n(web browser)", { fill: C.background2, bold: true });
  box(s, 2.6, 1.0, 2.5, 1.5, "AutoPlay web app\nNiceGUI + FastAPI\npython -m webapp\nhttp://127.0.0.1:8080", { fill: C.accent1, color: C.background1, line: C.accent1, fs: 11, bold: true });
  box(s, 5.5, 1.0, 2.0, 1.5, "Run\npytest +\ntests/dynamic_test_suite.py", { fill: C.text2, color: C.background1, line: C.text2, fs: 11 });
  box(s, 7.9, 1.0, 1.65, 1.5, "Playwright browser\n(Chromium, Chrome, Edge...)", { fill: C.background2, fs: 10.5 });
  arrow(s, 2.2, 1.75, 2.6, 1.75); arrow(s, 5.1, 1.75, 5.5, 1.75); arrow(s, 7.5, 1.75, 7.9, 1.75);
  box(s, 7.9, 2.8, 1.65, 0.7, "Application under test", { fill: "FEF3C7", line: "F59E0B", fs: 10.5, bold: true });
  arrow(s, 8.72, 2.5, 8.72, 2.8);
  // workspace
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 2.6, y: 2.95, w: 2.5, h: 2.05, rectRadius: 0.06, fill: { color: C.background2 }, line: { color: "CBD5E1" }, objectName: "workspace" });
  s.addText([
    { text: "Workspace (JSON)", options: { bold: true, breakLine: true } },
    { text: "Pages/<SYSTEM>/...", options: { breakLine: true } },
    { text: "Tests/<SYSTEM>/...", options: { breakLine: true } },
    { text: "Tests/com/commonActions.json", options: { breakLine: true } },
    { text: "Data/systemData.json", options: { breakLine: true } },
    { text: "Data/rand_gen_rules.json", options: { breakLine: true } },
    { text: ".env (settings, secrets)" },
  ], tb({ x: 2.75, y: 3.0, w: 2.25, h: 1.95, fontSize: 10, color: C.text1, valign: "top" }));
  arrow(s, 3.85, 2.5, 3.85, 2.95);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 5.5, y: 2.95, w: 2.0, h: 2.05, rectRadius: 0.06, fill: { color: C.background2 }, line: { color: "CBD5E1" }, objectName: "runs folder" });
  s.addText([
    { text: "runs/<run-id>/", options: { bold: true, breakLine: true } },
    { text: "console.log", options: { breakLine: true } },
    { text: "report.html", options: { breakLine: true } },
    { text: "run.json", options: { breakLine: true } },
    { text: "screenshots/, traces/", options: { breakLine: true } },
    { text: "allure-results/" },
  ], tb({ x: 5.65, y: 3.0, w: 1.8, h: 1.95, fontSize: 10, color: C.text1, valign: "top" }));
  arrow(s, 6.5, 2.5, 6.5, 2.95);
  s.addText("Folder contents taken from a real run folder of this session.", tb({ x: 0.45, y: 3.0, w: 1.95, h: 1.0, fontSize: 9.5, italic: true, color: C.accent6 }));
}
{
  const s = content("Key terms", "Go through each term. These words appear on every screen of the app and in the rest of this training.");
  table(s, [
    ["Term", "Meaning in AutoPlay"],
    ["System", "An application under test (here: DEMO). Has its own Pages and Tests folders."],
    ["Environment", "Where a system runs (dev, uat...). base_url and login come from Data/systemData.json."],
    ["Page (POM)", "A JSON file describing one screen: its path and its fields. Found by file name."],
    ["Field / locator", "A named element on a page, and how to find it (CSS, text=, role and name...)."],
    ["autoGen", "A rule from rand_gen_rules.json that generates test data (name, email, phone...)."],
    ["Test case / step", "A test is a list of steps: {screen, formData} or {commonAction}."],
    ["Tag", "Labels on a test. The Control tab runs the tests whose tags match."],
    ["Run", "One execution of selected tests on a system, environment and browser(s)."],
    ["Journey", "A business transaction (for example a registration) and the tests that prove it."],
  ], 0.45, 0.98, 9.1, [2.0, 7.1], { fs: 12, boldFirst: true });
}

// =====================================================================
divider(2, "Installation & setup", "What the setup script installs, and the settings that control the app. Read from setup.ps1, .env.example and the getting-started help page.");
{
  const s = content("First-time setup on a machine", "Setup is one PowerShell script, run once per machine from the project folder. It needs Python 3.12 or later on the PATH. These steps were read from setup.ps1 and the getting-started help page. The script itself is Windows PowerShell and was not executed for this training, which ran on Linux.");
  code(s, "powershell -ExecutionPolicy Bypass -File setup.ps1", 0.45, 1.0, 9.1, 0.5, 12);
  const steps = [["Python 3.12+", "must be on PATH"], [".venv", "a private Python environment"], ["Packages", "from requirements-lock.txt, checked by hash"], ["Chromium", "Playwright's browser"], [".env", "created from .env.example if missing"], ["Shortcut", "'Start AutoPlay' on the desktop"]];
  steps.forEach(([h, b], i) => {
    const x = 0.45 + i * 1.53;
    box(s, x, 1.8, 1.38, 0.62, h, { fill: C.accent1, color: C.background1, line: C.accent1, bold: true, fs: 12 });
    s.addText(b, tb({ x, y: 2.5, w: 1.38, h: 0.7, fontSize: 10, color: C.text2, align: "center", valign: "top" }));
    if (i < steps.length - 1) arrow(s, x + 1.38, 2.11, x + 1.53, 2.11);
  });
  note(s, "Safe to re-run after pulling updates: it skips what is already installed.", 0.45, 3.4, 9.1, 0.5, "ok");
  note(s, "Not executed here: setup.ps1 is a Windows script. The steps above come from reading the script and the help page.", 0.45, 4.05, 9.1, 0.55, "warn");
}
{
  const s = content("Settings: .env and AUTOPLAY_* variables", "Two kinds of settings. The .env file holds run defaults (system, environment, tags, browser options) and secrets; Save as defaults on the Control tab writes it. The AUTOPLAY_ variables control the web app itself. All names were read from .env.example and the app's settings code, and this session used AUTOPLAY_PORT, AUTOPLAY_WORKSPACE, AUTOPLAY_RUNS_DIR and AUTOPLAY_DOTENV_PATH.");
  table(s, [
    ["Variable", "What it sets"],
    ["AUTOPLAY_PORT / AUTOPLAY_HOST", "Where the web app listens (default 127.0.0.1:8080)"],
    ["AUTOPLAY_WORKSPACE", "Folder with Pages, Tests and Data"],
    ["AUTOPLAY_RUNS_DIR", "Where each run's folder is written"],
    ["AUTOPLAY_DOTENV_PATH", "Which .env file to use"],
    ["AUTOPLAY_ALLURE_CMD", "Path to the Allure CLI (for the Allure report)"],
  ], 0.45, 1.0, 5.2, [2.45, 2.75], { fs: 10, monoCols: [0] });
  table(s, [
    [".env key (examples)", "Meaning"],
    ["systemConfig / envConfig", "Default system and environment"],
    ["runTags / browsers", "Default tags and browsers"],
    ["headlessMode / slowmo", "Browser window and speed"],
    ["pageWaitUntil", "When a page counts as loaded"],
    ["recording / tracing / snapshots", "Artifacts kept per run"],
  ], 5.85, 1.0, 3.7, [1.95, 1.75], { fs: 10, monoCols: [0] });
  note(s, "Secrets (passwords, API keys, webhook URLs) stay in .env only. Test steps refer to them as ENV.<NAME>, never as values in files.", 0.45, 4.15, 9.1, 0.65, "bad");
}

// =====================================================================
divider(3, "Startup", "Starting the web app and what you see first.");
{
  const s = content("Starting the app", "After setup, start the app with the desktop shortcut or start.cmd; both run python -m webapp and open the browser at http://127.0.0.1:8080. The log lines shown are the real start-up lines of this session's instance. It used port 8090 because the training set AUTOPLAY_PORT, and Allure was not installed, which the app reports and handles.");
  card(s, 0.45, 1.0, 4.4, 1.55, "Windows (after setup)", "Double-click 'Start AutoPlay' on the desktop, or run start.cmd in the project folder. The browser opens http://127.0.0.1:8080.", C.accent1, { num: 1 });
  card(s, 5.15, 1.0, 4.4, 1.55, "Any platform", "From the project folder, with the virtual environment active:\npython -m webapp", C.accent1, { num: 2 });
  s.addText("Real start-up log from this training's instance:", tb({ x: 0.45, y: 2.8, w: 9.1, h: 0.3, fontSize: 11, bold: true, color: C.text1 }));
  code(s, "INFO webapp: workspace=.../train/demo_ws dotenv=.../train/demo.env\n     runs=.../train/runs allure='allure' not found (reports disabled)\nNiceGUI ready to go on http://127.0.0.1:8090", 0.45, 3.15, 9.1, 0.95, 10);
  note(s, "'allure not found' is a warning, not an error: the built-in Report still works. Install Allure or set AUTOPLAY_ALLURE_CMD to enable the Allure button.", 0.45, 4.3, 9.1, 0.6, "info");
}
screen("The first screen: the Control tab", "c01_control_overview", "The app opens on the Control tab. Six areas: the top bar, Run setup on the left, the Tests panel, the current run card, the Console output, and Run history at the bottom. We come back to each area in modules 8 and 9.", { legendW: 3.6, caption: "Full page of the Control tab after a passed run." });

// =====================================================================
divider(4, "Navigation", "The top bar: twelve tabs and five tools, plus search, AI assist, runners and clean-up.");
{
  const s = content("The top bar", "The top bar is the same on every page. Twelve tabs on the first row; on the second row, AI assist, Runners, Activity, Clear all and the API documentation link. Search sits at the right of the first row and opens with Ctrl+K.");
  img(s, "a01_top_bar", 0.45, 0.95, 9.1, 0.7);
  table(s, [
    ["Tab", "Use it to", "Tab", "Use it to"],
    ["Control", "Pick tests, run them, watch the console", "History", "Past runs, flaky tests, compare, re-run"],
    ["Confidence", "Is each environment safe to release?", "Schedules", "Start runs on a timetable"],
    ["Journeys", "Group tests into business transactions", "Automations", "When X happens, do Y"],
    ["Releases", "GO / NO-GO release checks", "Help", "Built-in documentation"],
    ["Monitors", "Re-run safe journeys every few minutes", "Search (Ctrl K)", "Jump to a page, field or test case"],
    ["Impact", "Which tests a change reaches", "AI", "Optional AI assist (off by default)"],
    ["Map", "Screens and how tests move between them", "Runners", "Remote machines that run tests"],
    ["Generator", "Create and edit pages and test cases", "Activity / Clear all", "Audit trail / delete run files"],
  ], 0.45, 1.8, 9.1, [1.25, 3.3, 1.45, 3.1], { fs: 9.5, boldFirst: true });
}
{
  const s = content("Search (Ctrl+K) and Clear all", "Search finds pages, fields and test cases across the system as you type: arrows to move, Enter to open. Clear all deletes run output only (logs, results, reports, screenshots); it lists what is kept, such as tests, pages, data, settings and schedules. Both dialogs were opened for real and then cancelled.");
  img(s, "x01_search_palette", 0.45, 0.95, 4.4, 3.6);
  img(s, "x04_clear_all", 5.15, 0.95, 4.4, 3.6);
  caption(s, "Typing 'Regis' finds the field registerLink, the RegistrationPage page and the test case.", 0.45, 4.65, 4.4, 0.5);
  caption(s, "Clear all shows exactly what is deleted and what is kept, with the total size.", 5.15, 4.65, 4.4, 0.5);
}
{
  const s = content("AI assist and Runners", "AI assist is off by default. Turned on, it triages failures, suggests locator fixes, drafts tests from plain English and summarises runs, but it only suggests: nothing is saved or run until you click. The dialog states what would be sent. It needs ANTHROPIC_API_KEY in .env, which was not set here, so AI features were not exercised. Runners lets other machines run tests for this app; none were configured here.");
  img(s, "x02_ai_assist", 0.45, 0.95, 4.2, 3.85);
  img(s, "x03_runners", 4.9, 0.95, 4.65, 2.2);
  note(s, "Not exercised: AI features need an API key, and remote runners need another machine. Both dialogs are shown as the app presents them.", 4.9, 3.4, 4.65, 0.9, "warn");
}

// =====================================================================
divider(5, "Tab tour", "What each tab shows, in the real app with the demo system. Empty tabs show the app's own explanation of how to start.");
screen("Generator: where tests and pages are edited", "g01_generator_pages_empty", "The Generator edits the workspace JSON files directly. Five sections: Test cases, Pages, Data sets, Common actions and Studio. The Recorder switch adds recording. Module 6 builds a complete test here.", { legendW: 3.3 });
screen("History: past runs, flaky tests and why runs failed", "h01_history", "History lists every run with filters and Trends. The flaky table appeared on its own after this session's mix of passes and a failure. Selecting a run shows its options, Re-run, Delete, Report, Compare and Console log, and 'Why it failed' groups failures by cause and suggests what to try.", { legendW: 3.9 });
{
  const s = content("Journeys: business transactions", "A journey is a business transaction plus the tests that prove it. We created 'Customer registration' as a critical journey owned by the QA team, proven by TC-DEMO-001. Its status on dev comes from the latest results: passing, 80% of the last 5 runs (one of the five failed on purpose).");
  img(s, "j01_new_journey", 0.45, 0.95, 3.5, 3.4);
  img(s, "j02_journeys", 4.15, 0.95, 5.4, 2.0);
  bullets(s, [
    "Name, criticality, owner, purpose and the test cases that prove it.",
    "'Safe to monitor' marks journeys whose tests create no real records.",
    "Critical journeys always run in a Plan and gate release checks.",
  ], 4.15, 3.15, 5.4, 1.6, 11.5);
  caption(s, "New journey dialog, filled in.", 0.45, 4.45, 3.5);
}
tabSlide("Confidence: is each environment safe and working?", "j03_confidence", [
  "One card per environment: Ready when every journey that ran there is passing.",
  "Shows journeys, the latest release check and monitors; buttons open Release check and Monitors.",
  "Journeys by environment lists each journey's status per environment.",
], "Confidence answers two questions per environment: is it safe to release, and is it working. It combines journeys, the latest release decision and monitors. Here dev is Ready: one critical journey passing, no release check or monitor yet.");
tabSlide("Map: screens and how tests move between them", "j04_map", [
  "Boxes are screens (pages); arrows are moves the tests make between them.",
  "Untested and failing screens stand out; a new screen with few tests is marked new.",
  "Needs attention filters the Screens table to the screens to look at first.",
], "The application map, drawn from the tests. HomePage leads to RegistrationPage; both are tested and both are marked new because they have few tests. In this build the counters and the colour legend above the map show as plain text.");
tabSlide("Releases: GO or NO-GO from the journeys", "j05_releases", [
  "A release check passes only if every critical and high journey is proven working on that environment.",
  "Evidence is kept and signed; people approve or reject it.",
  "A pipeline announces each deploy with the REST call shown on the page.",
  "Not configured here: needs journeys run on a real release environment.",
], "Release checks decide GO or NO-GO from the journeys. A CI/CD pipeline can post each deploy to /api/v1/deploys; the journeys then run and the decision goes back to the pipeline. This was not configured in the training.", "warn");
tabSlide("Monitors: watch journeys on an environment", "j06_monitors", [
  "Runs journeys marked 'Safe to monitor' every few minutes, e.g. on production.",
  "Tells your channels when a journey goes down and when it recovers; keeps uptime and incidents.",
  "Not configured here: first mark safe journeys, then New monitor.",
], "Monitors re-run journeys whose tests create no real records, on a schedule, and alert channels. The demo had no monitor, so the page shows the app's own instructions.", "warn");
tabSlide("Impact: which tests a change reaches", "j07_impact", [
  "Changes from git (pages, fields, tests, common actions, data files) or screens the developers changed.",
  "Compare with a commit or branch, up to now; Find impact lists the tests and journeys reached.",
  "Run just those, and see the changes that nothing tests.",
], "Change impact maps a change to the tests and journeys it reaches, so you can run only what matters. The same idea feeds the Plan dialog's 'Change since' box.");
tabSlide("Automations: when this happens, do that", "j09_automations", [
  "Triggers: a deploy, a finished run, a monitored journey going down.",
  "Actions: run tests, re-run the smoke tests, tell a channel.",
  "Your pipeline announces deploys with the curl command shown; Recent lists what fired.",
], "Automations are rules. The deploy hook is a REST call with a run-permission token when sign-in is on. Nothing had fired in this session.");
tabSlide("Schedules: runs on a timetable", "j08_schedules", [
  "Fire while the app is running, in this computer's time zone.",
  "Example: the smoke tests every weekday at 06:30.",
  "Can tell Slack, Teams or email when a scheduled run fails (webhooks in .env).",
], "Schedules start runs on their own. Notification webhooks and SMTP settings are secrets and live in .env only.");
tabSlide("Help: the documentation inside the app", "j10_help", [
  "Using the web app: every tab, Studio, History, API, AI assist, runners, credentials.",
  "Test framework: form data, systems and login, common actions, custom fields, action types, helper scripts.",
  "Troubleshooting: common problems.",
], "Every topic in this training is backed by a Help page. Encourage learners to use Help and the Search box first.");

// =====================================================================
divider(6, "Generator: build a test case", "A complete, real walk-through: two pages and one test case for the demo portal, created with the Generator and run from it.");
{
  const s = content("The flow we follow", "This is the path taken in the real app, in order. Pages first, because steps refer to pages by name. Then the test case, its steps, Check, Save and Run.");
  const st = ["New page", "Page settings", "Scan the live page", "Review fields, Save", "New test case", "Add steps", "Check & Save", "Run"];
  st.forEach((t, i) => {
    const row = Math.floor(i / 4), col = i % 4;
    const x = 0.45 + col * 2.3, y = 1.2 + row * 1.7;
    box(s, x, y, 2.0, 0.9, t, { fill: row ? C.accent1 : C.text2, color: C.background1, line: row ? C.accent1 : C.text2, bold: true, fs: 13 });
    badge(s, i + 1, x - 0.08, y - 0.1, 0.3);
    if (col < 3) arrow(s, x + 2.0, y + 0.45, x + 2.3, y + 0.45);
  });
  s.addText("Pages (POM)", tb({ x: 0.45, y: 2.12, w: 4, h: 0.3, fontSize: 11, italic: true, color: C.accent6 }));
  s.addText("Test case", tb({ x: 0.45, y: 3.82, w: 4, h: 0.3, fontSize: 11, italic: true, color: C.accent6 }));
  note(s, "Demo target: http://127.0.0.1:8765. index.html has a 'Register a customer' link; register.html has the form.", 0.45, 4.35, 9.1, 0.55, "info");
}
screen("1. New page", "g02_new_page_dialog", "Pages section, plus button. The page name becomes the file name and the screen name used in steps: HomePage creates Pages/DEMO/HomePage.json. Pages are found by file name only, so names must be unique within a system.");
screen("2. The page editor", "g03_page_editor", "A new, empty page. Form and JSON show the same file. Maintain renames or moves fields safely across tests; Revert reloads the saved file; History shows earlier versions. Fields can come from HTML, from the live page, by hand, and Learn identities records how to find each field if its locator breaks.", { legendW: 3.4 });
screen("3. Page settings", "g04_page_settings", "Page settings hold the path (added to the system base_url), or a full URL, the expected title text, and error locators that make a step fail when an error message shows. For RegistrationPage: path /register.html and titleContains Register.");
screen("4. Scan the live page (From page)", "g05_scan_dialog", "From page opens the URL in headless Chromium and lists everything a person can use, with a proposed name, type and unique locator. It found seven elements on the registration form. Rename fields here, untick what you do not need, then Add selected fields.", { legendW: 3.2 });
screen("5. Review fields, then Save", "g06_page_fields", "The added fields. For text boxes, choose an autoGen rule so tests get fresh data: name, email, phone. The page is not written until Save. After saving, RegistrationPage.json has eight fields; successMessage was added by hand with + Field.", { legendW: 3.2 });
screen("6. Every key of a field", "g07_field_all_keys", "The braces button opens the field as JSON. Here successMessage gets contains = 'Registration complete', the text that Verify text checks for.");
screen("7. The page as JSON", "g08_page_json", "The JSON view shows exactly what is on disk. It is the same file the framework reads during a run.");
screen("8. New test case", "g10_new_test_dialog", "Test cases section, plus button. Give a unique ID and pick a file, or create a new file under Tests/DEMO/MasterRegressionSuite. We used TC-DEMO-001-Registration in RegistrationTests.json.");
screen("9. The test editor", "g11_test_editor", "The editor toolbar: Check, More, Run, Debug (run and pause on a failure), From step to run part of a test, and Save. Problems are listed live; warnings do not block saving. Tags decide which runs pick the test up. Steps are added with the four buttons at the bottom.", { legendW: 3.4 });
screen("10. Steps: page, field, action, value", "g12_steps", "Two steps. Step 1 on HomePage clicks registerLink. Step 2 on RegistrationPage generates values for four text fields from their autoGen rules, selects NY, ticks the terms box, clicks Submit and verifies the success message. The action menu only offers what fits each field.", { legendW: 3.3 });
{
  const s = content("Step actions and how they are saved", "The action menu is a friendly view of the JSON. This table is from the Generator help page. The braces button next to a value inserts ENV.NAME or DICT.name.");
  table(s, [
    ["Action in the menu", "Saved in the step as", "What it does"],
    ["Fill / Select option", "\"value\"  (select: \"index=N\" too)", "Types or selects this value"],
    ["Generate a value", "null", "Uses the field's autoGen rule"],
    ["Click, Double-click, Hover, Check", "\"click\", \"dblclick\", \"hover\", \"check\"", "Does that to the field"],
    ["Verify text", "{\"type\": \"confirmtext\"}", "Checks the field's text against its 'contains'"],
    ["Press key", "{\"type\": \"keyboard\", \"value\": \"Enter\"}", "Sends a key"],
    ["Wait (seconds)", "{\"type\": \"wait\", \"value\": \"2\"}", "Pauses"],
    ["(value from .env)", "\"ENV.NAME\"", "Reads a setting or secret from .env"],
    ["(value saved earlier)", "\"DICT.key\" / \"DATA.key\"", "From earlier in the test / from a data set"],
  ], 0.45, 1.0, 9.1, [2.55, 3.45, 3.1], { fs: 11, monoCols: [1] });
}
{
  const s = content("11. Check, then Save", "Check lists problems before you run: missing pages, unknown fields, missing steps. Save writes the test file. Both screenshots are from the real session.");
  img(s, "g13_check", 0.45, 0.95, 4.45, 3.5);
  img(s, "g14_saved", 5.1, 0.95, 4.45, 3.5);
  caption(s, "Check: the result appears under the toolbar.", 0.45, 4.55, 4.45);
  caption(s, "Saved: Tests/DEMO/MasterRegressionSuite/RegistrationTests.json.", 5.1, 4.55, 4.45);
}
screen("12. The test case as JSON", "g15_test_json", "The saved test case as JSON. Null means 'generate a value'. Module 7 explains how each step is resolved against the page files.");
screen("13. Run it from the Generator", "g16_inline_run", "Run executes just this test with the saved defaults, here dev, chromium and headless. The result appears inline: passed, 11.9 seconds, both steps green. Open in Control shows the full run.", { legendW: 3.0 });
screen("Other ways to capture pages: Studio", "g20_studio", "Studio opens the real page and lets you click what the test should use. Each click proposes a field and an action; Run step performs it on the live page and adds it to the steps. Here clicking 'Register a customer' proposed locator #startRegistration with Click.", { legendW: 3.0 });
{
  const s = content("Recorder, Data sets and Common actions", "The Recorder switch adds a Record button that captures a flow as you click. Data sets run one test once per set of values, through DATA.key. Common actions are reusable step lists in Tests/com, called as {commonAction}. The demo system had none yet, so the screens show their empty state.");
  const rows = [["g23_recorder", "Recorder switch on: a Record button appears. Click through the flow; steps and page fields are written."], ["g21_data_sets", "Data sets: files under Data/TestData. One test runs once per set, values as DATA.key."], ["g22_common_actions", "Common actions: shared steps in Tests/com, e.g. 'Next', called as {\"commonAction\": \"Next\"}."]];
  rows.forEach(([n, t], i) => {
    const y = 0.95 + i * 1.42;
    img(s, n, 0.45, y, 6.4, 1.3, "left");
    s.addText(t, tb({ x: 7.05, y, w: 2.5, h: 1.3, fontSize: 11, color: C.text1, valign: "middle" }));
  });
}
// =====================================================================
divider(7, "Page objects (POM) architecture", "How pages and test cases are stored, and how one step becomes browser actions.");
{
  const s = content("Where files live, and how they are named", "Pages are found by file name only, anywhere under Pages/<SYSTEM>, so a screen name must be unique within its system. New pages from capture_pages.py are named <FOLDER>_<PageName>. Test files sit under Tests/<SYSTEM>/MasterRegressionSuite, usually one folder per code, and a test's tags decide when it runs.");
  code(s, [
    "workspace/",
    "├─ Pages/",
    "│  └─ <SYSTEM>/                e.g. DEMO/",
    "│     ├─ HomePage.json",
    "│     └─ <folder>/<FOLDER>_<PageName>.json",
    "├─ Tests/",
    "│  ├─ <SYSTEM>/MasterRegressionSuite/",
    "│  │  └─ <code>/TC_<SYSTEM>_<CODE>_<NNN>.json",
    "│  └─ com/commonActions.json",
    "└─ Data/",
    "   ├─ systemData.json          base_url, login per env",
    "   ├─ rand_gen_rules.json      autoGen rules",
    "   └─ TestData/                data sets",
  ].join("\n"), 0.45, 1.0, 5.3, 3.95, 10);
  card(s, 6.0, 1.0, 3.55, 1.2, "Pages: by file name", "The step's screen must match a file name under Pages/<SYSTEM>.", C.accent1);
  card(s, 6.0, 2.35, 3.55, 1.2, "Tests: by tag", "Tags such as [\"NYBE\",\"<code>\",\"smoke\",\"<ID>\"] select tests.", C.accent1);
  card(s, 6.0, 3.7, 3.55, 1.25, "Check after edits", "python tools/check_pom.py <Pages dir> <Tests dir>", C.accent1);
}
{
  const s = content("Anatomy of a page file", "Real extract from Pages/DEMO/RegistrationPage.json, with the identity block left out for space. path is appended to the system's base_url. Each field has a locator and a type; autoGen gives generated data; contains is the expected text for Verify text.");
  code(s, [
    "{",
    "  \"path\": \"/register.html\",",
    "  \"titleContains\": \"Register\",",
    "  \"fields\": {",
    "    \"email\": {",
    "      \"locator\": \"#email\", \"type\": \"text\",",
    "      \"autoGen\": \"email\" },",
    "    \"state\": { \"locator\": \"#state\", \"type\": \"select\" },",
    "    \"submitButton\": {",
    "      \"locator\": \"#submitBtn\", \"type\": \"button\" },",
    "    \"successMessage\": {",
    "      \"locator\": \"#done\", \"type\": \"text\",",
    "      \"contains\": \"Registration complete\" }",
    "  }",
    "}",
  ].join("\n"), 0.45, 1.0, 5.6, 3.95, 10.5);
  const keys = [["path / fullpath", "where the page is"], ["titleContains", "page title check"], ["locator", "how to find the field"], ["type", "text, select, checkbox, button, link..."], ["autoGen", "rule for generated data"], ["contains", "expected text (Verify text)"], ["identity", "other ways to find it (fallback)"]];
  keys.forEach(([k, v], i) => {
    s.addText([{ text: k, options: { bold: true, fontFace: "Courier New", color: C.accent1 } }, { text: "  " + v, options: { color: C.text1 } }], tb({ x: 6.3, y: 1.05 + i * 0.55, w: 3.25, h: 0.5, fontSize: 10.5, valign: "middle" }));
  });
}
{
  const s = content("Anatomy of a test file", "Real extract from Tests/DEMO/MasterRegressionSuite/RegistrationTests.json. A test case has an ID, system, env, module, tags, description and steps. Each step is a screen with formData, or a commonAction.");
  code(s, [
    "{ \"testCases\": [ {",
    "  \"testCaseID\": \"TC-DEMO-001-Registration\",",
    "  \"system\": \"DEMO\", \"env\": \"dev\", \"module\": \"registration\",",
    "  \"tags\": [\"DEMO\", \"smoke\"],",
    "  \"steps\": [",
    "    { \"screen\": \"HomePage\",",
    "      \"formData\": { \"registerLink\": \"click\" } },",
    "    { \"screen\": \"RegistrationPage\",",
    "      \"formData\": { \"firstName\": null, \"lastName\": null,",
    "        \"email\": null, \"phone\": null, \"state\": \"NY\",",
    "        \"acceptTerms\": \"click\", \"submitButton\": \"click\",",
    "        \"successMessage\": { \"type\": \"confirmtext\" } } }",
    "  ] } ] }",
  ].join("\n"), 0.45, 1.0, 5.9, 3.95, 10);
  bullets(s, [
    "screen = the page file name",
    "formData keys = field names on that page",
    "null = generate with autoGen",
    "\"NY\" = fill or select this value",
    "\"click\" = do this action",
    "{\"type\": \"confirmtext\"} = verify text",
    "Field order in formData is the order of actions",
  ], 6.55, 1.05, 3.0, 3.9, 11);
}
{
  const s = content("How one step becomes browser actions", "Follow the email field. The step names RegistrationPage, so the framework loads Pages/DEMO/RegistrationPage.json. formData has email: null, so the field's autoGen rule 'email' is used. The resolved action is fill #email with the generated value. These are real log lines from the console of run 20261204-104204-d16b.");
  const flow = [["Step", "screen: RegistrationPage\nemail: null"], ["Page file", "Pages/DEMO/\nRegistrationPage.json"], ["Field", "locator #email\nautoGen: email"], ["Value", "rand_gen_rules.json\n'email' rule"], ["Playwright", "fill('#email',\n'fakeEmail5@its.com')"]];
  flow.forEach(([h, b], i) => {
    const x = 0.45 + i * 1.86;
    box(s, x, 1.0, 1.6, 0.42, h, { fill: C.accent1, color: C.background1, line: C.accent1, bold: true, fs: 12 });
    box(s, x, 1.42, 1.6, 0.85, b, { fill: C.background2, fs: 9 });
    if (i < 4) arrow(s, x + 1.6, 1.6, x + 1.86, 1.6);
  });
  s.addText("Real log lines (Info level) for this step:", tb({ x: 0.45, y: 2.55, w: 9.1, h: 0.3, fontSize: 11, bold: true, color: C.text1 }));
  code(s, [
    "Test Data: {'firstName': None, 'lastName': None, 'email': None, 'phone': None,",
    "            'state': 'NY', 'acceptTerms': 'click', 'submitButton': 'click', ...}",
    "Field config for email: {'locator': '#email', 'type': 'text', ..., 'autoGen': 'email'}",
    "Actions to execute: [... {'type': 'fill', 'field': 'email', 'locator': '#email',",
    "                          'value': 'fakeEmail5@its.com'} ...]",
  ].join("\n"), 0.45, 2.9, 9.1, 1.35, 9.5);
  note(s, "Explicit values in formData always win over autoGen. Locator settings (index, contains...) always come from the page file.", 0.45, 4.4, 9.1, 0.5, "info");
}
{
  const s = content("When a locator breaks: element identity", "A real case from this session. We changed submitButton's locator to #submitButton, which does not exist. The run still passed: the field's saved identity tried its other locator, role button named 'Submit registration', found the same element and noted a fallback in the log. With the identity removed too, the run failed. That failure is the one used in module 11.");
  code(s, "WARNING utils.element_identity: [identity] submitButton: its locator found nothing;\n        used fallback 1 {'role': 'button', 'name': 'Submit registration'} (100%)", 0.45, 1.0, 9.1, 0.75, 10);
  card(s, 0.45, 2.0, 2.9, 2.0, "Locator finds it", "Used as always. If it no longer looks like the field's element, the run notes a drift.", C.accent3, { num: 1 });
  card(s, 3.55, 2.0, 2.9, 2.0, "Locator finds nothing", "Other locators are tried in order. The first that finds one element at least 60% alike is used, and a fallback is noted.", C.accent4, { num: 2 });
  card(s, 6.65, 2.0, 2.9, 2.0, "Nothing finds it", "Noted as missing; the step fails as before. Page files are never changed by a run.", C.accent2, { num: 3 });
  note(s, "Identities come from From page, the Recorder, or Learn identities. Promote a fallback that keeps being used from the field's shield button.", 0.45, 4.2, 9.1, 0.65, "info");
}

// =====================================================================
divider(8, "Running tests (the console)", "There is no tab called Console. Tests run from the Control tab, and the console output is a panel on that tab.");
{
  const s = content("Where is the 'Console'?", "Important for new users: the app has no tab named Console. The words come from the Console output panel and the Console log button on the Control tab, plus a Console section in the Generator's inline run. Everything about running tests and reading their output happens on the Control tab.");
  note(s, "There is no Console tab. Run tests on the Control tab; read output in its Console output panel. The full file opens with the Console log button.", 0.45, 1.0, 9.1, 0.7, "warn");
  img(s, "c01_control_overview", 0.45, 1.9, 3.3, 3.2);
  card(s, 4.0, 1.9, 5.55, 0.95, "Control tab: Console output panel", "Live lines while a run is going, filter, find, wrap and copy. Section 5 of the overview.", C.accent1, { num: 1, bodySize: 10 });
  card(s, 4.0, 2.98, 5.55, 0.95, "Console log button", "Opens runs/<run-id>/console.log, the complete output, in a new tab.", C.accent1, { num: 2, bodySize: 10 });
  card(s, 4.0, 4.06, 5.55, 0.95, "Also: History and Generator", "History has a Console log button per run; the Generator's inline result has a Console section.", C.accent1, { num: 3, bodySize: 10 });
}
screen("Pick what to run", "c01b_tests_panel", "Choose system and environment, then tags. The Tests panel shows exactly what will run, with a count. Untick tests to leave them out. The step-count chip opens the steps popup. The formula shows tests times browsers equals runs. Plan picks what matters in a time budget; Run starts.", { layout: "wide" });
{
  const s = content("Browser & artifacts: options for this run", "These switches apply to this run only, unless you click Save as defaults. Explanations come from the Control tab help page. Pause on failure is covered in module 9.");
  img(s, "c02_browser_artifacts", 0.45, 0.95, 2.4, 4.2);
  table(s, [
    ["Option", "What it does"],
    ["Headless", "No browser window (on by default here)"],
    ["Maximized window / Slow-mo", "Window size; slow each action down (ms)"],
    ["Page wait until", "load, domcontentloaded... when a page is ready"],
    ["Record video / Playwright trace", "Keep a video / a trace file per test"],
    ["Snapshots / Step pictures", "Keep DOM snapshots / a picture per step"],
    ["Pause on failure", "Wait with the browser open when a step fails"],
    ["Pause before steps", "Stop before steps: 'all' or numbers like 3,5"],
    ["Accessibility scan", "Log basic a11y problems; never fails a test"],
    ["Self-heal locators", "Try to repair broken locators during the run"],
  ], 3.1, 0.95, 6.45, [2.55, 3.9], { fs: 11, boldFirst: true });
}
{
  const s = content("Before you run: steps popup and Plan", "Click a test case or its step count to see its steps without opening the Generator: page names and the fields each step fills. Plan picks the tests worth running in a time budget, optionally limited to what changed since a git commit.");
  img(s, "c03_steps_popup", 0.45, 0.95, 5.2, 1.6);
  img(s, "c04_plan_dialog", 0.45, 2.95, 5.2, 1.65);
  caption(s, "Steps popup for TC-DEMO-001.", 0.45, 2.58, 5.2);
  caption(s, "Plan: time budget, change since, Plan, then Run.", 0.45, 4.65, 5.2);
  bullets(s, ["Steps popup reads the file as it is now; values are not shown.", "A run of 10 or more tests x browsers asks for confirmation first.", "Plan always includes critical journeys, even past the budget."], 5.9, 1.0, 3.65, 3.6, 11.5);
}
screen("A run in progress", "c05_run_live", "During a run: the status reads Running, Pause and Cancel appear, counters and the striped progress bar update live, and the console shows 'live' with new lines streaming in. The Run button becomes Queue, so a second run waits for the first.", { legendW: 2.7 });
screen("A finished run: Passed", "c12_clean_pass", "After the run: status, run ID with a copy button, target and tags, done, passed and failed counts, test time, a duration bar per test, and the results table. The Recent column shows the last results as dots. The Flaky badge appeared because this test passed and failed across the session's runs.", { caption: "Real result of run 20261204-104958-76c4 (13 s, passed)." });

// =====================================================================
divider(9, "Console feature reference", "Every control on the Control tab, button by button, including the pause-on-failure panel.");
screen("Console output toolbar", "c09_console_toolbar", "The console toolbar, shown with 'Errors only' selected and 'submitButton' typed in Find. Show filters lines; Find highlights matches and the arrows move between them; Wrap lines wraps long lines; Copy copies the shown lines; Console log opens the full file. Scrolling up holds your place, and Jump to latest returns to the newest line.", { legendW: 3.1 });
{
  const s = content("Reference: Run setup (left panel)", "Every control in the Run setup panel, with what it does. Taken from the screen and the Control tab help page.");
  table(s, [
    ["Control", "What it does"],
    ["System / Environment", "The application and environment to test (from systemData.json)"],
    ["Tags", "Only tests with a matching tag run. Required."],
    ["Browsers", "chrome, msedge, chromium, firefox, webkit: each test runs once per browser"],
    ["Parallel workers  − / +", "Run tests side by side with pytest-xdist (1 = one at a time)"],
    ["Retry failed tests", "No retry, Once, or Up to twice; a retry is traced"],
    ["Also run on", "Run the same tests on another environment to compare"],
    ["Console log level", "Errors only, Warnings and errors, Info (default), Debug (everything)"],
    ["Browser & artifacts", "Per-run browser options (previous module)"],
    ["Login credentials", "Which credential variables the system needs and whether each is set"],
    ["Save as defaults", "Write these selections into .env (credentials untouched)"],
  ], 0.45, 0.95, 9.1, [2.6, 6.5], { fs: 12, boldFirst: true });
}
{
  const s = content("Reference: Tests panel and run card", "Every control in the Tests panel and the current-run card.");
  table(s, [
    ["Control", "What it does"],
    ["N of M selected", "How many matching tests are ticked (M = tests the tags match)"],
    ["Selected only / Reload", "Hide tests that do not match / re-read test files"],
    ["Row checkbox", "Include or leave out one test"],
    ["Steps chip (e.g. 2)", "Open the steps popup"],
    ["Run formula", "tests × browsers = runs"],
    ["Plan / Run (Queue)", "Plan in a time budget / start (queue if a run is going)"],
    ["Pause / Cancel", "While running: stop before the next step / stop the run"],
    ["Delete run…", "Delete this run's files, or all finished runs"],
    ["Report / Allure", "Built-in HTML report / Allure report (needs the Allure CLI)"],
    ["Copy run ID", "Copy the run ID (the icon after it)"],
    ["Details (per row)", "Open the test details dialog: steps, error, screenshots, timeline"],
  ], 0.45, 0.95, 9.1, [2.6, 6.5], { fs: 12, boldFirst: true });
}
{
  const s = content("Reference: console and 'What went wrong'", "The console panel controls and the buttons that appear when a test fails.");
  table(s, [
    ["Control", "What it does"],
    ["Show", "Everything / Warnings and errors / Errors only"],
    ["Find  ↑  ↓", "Find text in the console; previous and next match"],
    ["Wrap lines / Copy", "Wrap long lines / copy the shown lines"],
    ["Console log", "Open the full console.log of the run in a new tab"],
    ["Jump to latest", "Appears after you scroll up; returns to the newest line"],
    ["live badge", "New lines are streaming in"],
  ], 0.45, 0.95, 4.45, [1.55, 2.9], { fs: 11, boldFirst: true });
  table(s, [
    ["What went wrong", "What it does"],
    ["Details", "Test details: failed step, error, screenshot"],
    ["Open test case", "Open the test in the Generator"],
    ["Re-run", "Run just this test again"],
    ["Show in log", "Filter the console to this failure's lines"],
  ], 5.1, 0.95, 4.45, [1.55, 2.9], { fs: 11, boldFirst: true });
  img(s, "c07_what_went_wrong", 5.1, 3.0, 4.45, 2.0);
}
screen("Pause on failure: the paused run", "c11_pause_on_failure", "With Pause on failure on, a failing step waits instead of ending the test. The panel shows the failed step and field, the error and a picture of the page. Fix the page or test file and Save; the panel lists files saved since the pause, and the run reads them again when you resume.", { legendW: 3.2 });
{
  const s = content("Reference: pause panel buttons", "Each button of the pause panel, from the Control tab help page. Limits: one test at a time, this machine only, waits up to 30 minutes, and runs that paused are marked debugged and left out of trends and flaky detection.");
  table(s, [
    ["Button", "What it does"],
    ["Open test case / Open page", "Jump to the Generator to fix the test or page; Save the file"],
    ["Continue in Studio", "Capture the next pages from this paused browser (Chromium)"],
    ["Fix on the live page", "Check the locator, get ranked suggestions, or click the picture"],
    ["Save state here", "Make this browser state the start point for Run from step N"],
    ["Run '<field>' again", "Re-read files from disk, run the failed field again, carry on"],
    ["Run the step again", "The same, from the step's first field (clicks run twice)"],
    ["Skip this field", "Leave the field out and carry on"],
    ["Jump to step + Continue", "After doing steps by hand, carry on from step N"],
    ["End the test", "The failure stands; the browser closes"],
  ], 0.45, 0.95, 9.1, [2.6, 6.5], { fs: 12, boldFirst: true });
}

// =====================================================================
divider(10, "Results & reports", "Test details, the HTML report and run history.");
{
  const s = content("Test details and the run report", "Details opens per test: status, browser, duration, run ID, each step with its result and time, the test log and a Timeline button. Report opens the built-in HTML report: summary, trend after two runs of a system and environment, and the tests table. Allure needs the Allure CLI, which was not installed here.");
  img(s, "c06_test_details", 0.45, 0.95, 4.5, 2.4);
  img(s, "c08_report", 5.1, 0.95, 4.45, 2.4);
  caption(s, "Details of the passed test: both steps green with timings.", 0.45, 3.45, 4.5);
  caption(s, "Report: runs/<id>/report.html.", 5.1, 3.45, 4.45);
  note(s, "Not verified: the Allure report. The Allure CLI was not installed; the app said so at start-up and kept the raw Allure results.", 0.45, 4.1, 9.1, 0.65, "warn");
}
{
  const s = content("Details of a failed test", "For a failure, Details shows where it failed, as screen, action and field number, a screenshot of the page at that moment, the step that failed in red, and the full error. Here: element #submitButton not found, with the page's accessibility snapshot below it. Traceback, screenshots and the DOM snapshot are further down.");
  img(s, "c08b_failure_details", 0.45, 0.95, 4.6, 4.2);
  bullets(s, [
    { text: "Failed at: Screen RegistrationPage › CLICK submitButton (action 7)", bold: true },
    "Screenshot of the page when it failed",
    "Step 2 marked failed, with the message",
    "Error: 'Locator expected to be visible ... element(s) not found'",
    "Aria snapshot: what was on the page instead",
    "Traceback, screenshots and DOM snapshot below",
  ], 5.3, 1.0, 4.25, 4.0, 11.5);
}
{
  const s = content("Reading results at a glance", "Status words and markers used across Control, History, Journeys and the report.");
  table(s, [
    ["You see", "Meaning"],
    ["passed / failed / running", "Test status (green / red / blue)"],
    ["Recent dots", "The test's last results, oldest to newest"],
    ["Flaky badge / Flaky tests table", "Passed and failed in recent runs, changing at least twice"],
    ["debugged (Nx paused)", "Run paused for debugging; left out of trends and flaky detection"],
    ["Duration bar", "One bar per test, length = time, colour = result"],
    ["Why it failed (History)", "Failures grouped by cause, with a suggestion"],
    ["Compare (History)", "Diff of two runs' results"],
  ], 0.45, 0.95, 9.1, [3.0, 6.1], { fs: 13, boldFirst: true });
}

// =====================================================================
divider(11, "Troubleshooting", "A real failure from this session, diagnosed and fixed, plus the documented common problems.");
{
  const s = content("A repeatable way to diagnose a failure", "Use the same order every time. Read 'What went wrong': page, field and action, then the message. Open Details for the screenshot and the full error. Use Show in log for the surrounding lines. Fix the page or the test in the Generator, then Re-run. For hard cases, re-run with Pause on failure and fix while the browser is open.");
  const st = [["What went wrong", "page › field (action)\nand the message"], ["Details", "screenshot, error,\naria snapshot"], ["Show in log", "the lines around\nthe failure"], ["Fix", "Open page / Open test\ncase, edit, Save"], ["Re-run", "or Pause on failure\nand fix live"]];
  st.forEach(([h, b], i) => {
    const x = 0.45 + i * 1.86;
    box(s, x, 1.2, 1.6, 0.55, h, { fill: i === 3 ? C.accent3 : C.accent1, color: C.background1, line: i === 3 ? C.accent3 : C.accent1, bold: true, fs: 12 });
    s.addText(b, tb({ x, y: 1.85, w: 1.6, h: 0.75, fontSize: 10, color: C.text2, align: "center" }));
    badge(s, i + 1, x - 0.08, 1.08, 0.28);
    if (i < 4) arrow(s, x + 1.6, 1.47, x + 1.86, 1.47);
  });
  note(s, "Real example: 'RegistrationPage > submitButton (CLICK)' with 'element(s) not found' meant the locator #submitButton did not match. The page has #submitBtn. Fix: correct the locator in Pages > RegistrationPage and Save.", 0.45, 2.95, 9.1, 0.95, "bad");
  note(s, "Tip: 'Why it failed' on History suggests a fix: 'Check submitButton's locator on RegistrationPage (Generator > Pages > Maintain > Check all locators)'.", 0.45, 4.05, 9.1, 0.75, "info");
}
screen("Step 1: read 'What went wrong'", "c07_what_went_wrong", "The failed run from this session. The bar is red; the panel names the test and browser, the step as page, field and action, and the error. The four buttons lead to the next steps of the diagnosis.", { legendW: 2.8 });
{
  const s = content("Fixing while paused: a real lesson", "We re-ran with Pause on failure, restored the correct locator while paused and pressed Run 'submitButton' again. It clicked Submit, but the form was empty again, so the browser's required-field check stopped the submission, and the run paused again on successMessage. Run the step again refilled the fields first and the run passed. The banner warns that a paused run is not a clean result.");
  img(s, "c10_recovered_pass", 0.45, 0.95, 5.6, 1.65);
  caption(s, "Real result: passed after 2 pauses, marked as not a clean result.", 0.45, 2.65, 5.6);
  card(s, 6.3, 0.95, 3.25, 1.9, "Lesson", "When the fix needs earlier fields to be filled again, use Run the step again, not Run '<field>' again.", C.accent4, { fill: "FEF3C7", line: "F59E0B" });
  const seq = [["Paused", "submitButton not found"], ["Fix + Save", "locator → #submitBtn"], ["Run field again", "form was empty: paused on successMessage"], ["Run step again", "fields refilled → passed"]];
  seq.forEach(([h, b], i) => {
    const x = 0.45 + i * 2.32;
    box(s, x, 3.2, 2.05, 0.5, h, { fill: i === 2 ? C.accent4 : i === 3 ? C.accent3 : C.accent1, color: C.background1, line: i === 2 ? C.accent4 : i === 3 ? C.accent3 : C.accent1, bold: true, fs: 12 });
    s.addText(b, tb({ x, y: 3.78, w: 2.05, h: 0.65, fontSize: 10, color: C.text2, align: "center" }));
    if (i < 3) arrow(s, x + 2.05, 3.45, x + 2.32, 3.45);
  });
  note(s, "After fixing, run the test once more without pausing so the result counts. Our clean re-run passed in 13 s.", 0.45, 4.5, 9.1, 0.5, "ok");
}
{
  const s = content("Common problems and fixes", "From the Common problems help page. Read the error, find the row, apply the fix.");
  table(s, [
    ["Message or symptom", "Fix"],
    ["No test cases match the selected tags", "Tags are required; the test needs a matching tag and at least one step"],
    ["Missing login data for system 'X' in env 'Y'", "Add the system/env to Data/systemData.json, or fix the test's system / env"],
    ["Login fails / verification failed", "Login credentials must show 'set'; logged_in_check must match after login"],
    ["Page Config: X not found", "No Pages/<SYSTEM>/X.json; Generator > Check lists these"],
    ["No Field Config for: X", "formData key is not a field of that page: add it or fix the name"],
    ["Unable to confirm text on screen", "Check the field's 'contains' in its { } editor"],
    ["File was changed on disk since you opened it", "Revert to load the latest, then re-apply your edit"],
    ["Allure report button is disabled", "Install the Allure CLI or set AUTOPLAY_ALLURE_CMD"],
  ], 0.45, 0.95, 9.1, [3.6, 5.5], { fs: 11.5, boldFirst: true });
}
{
  const s = content("Setup problems: certificates and proxies", "From the Common problems help page. On company networks the Chromium download can fail because a proxy re-signs HTTPS traffic.");
  table(s, [
    ["Symptom", "Fix"],
    ["unable to get local issuer certificate at 'Installing Playwright Chromium'", "setup.ps1 retries with the Windows store. If it still fails: get the company root certificate from IT, set $env:NODE_EXTRA_CA_CERTS to its path, re-run setup.ps1"],
    ["Timeout or connection refused downloading Chromium", "cdn.playwright.dev is blocked: ask IT to allow it, or set $env:HTTPS_PROXY"],
    ["pip install fails with a certificate error", "setup.ps1 retries with --trusted-host (packages are hash-checked); or set $env:PIP_CERT"],
  ], 0.45, 0.95, 9.1, [3.3, 5.8], { fs: 12, boldFirst: true });
  note(s, "Never set NODE_TLS_REJECT_UNAUTHORIZED=0: it turns certificate checking off for everything that process downloads.", 0.45, 4.15, 9.1, 0.6, "bad");
}

// =====================================================================
divider(12, "End-to-end demo", "Twenty steps from a blank workspace to a fixed, passing test, each one performed in this session.");
{
  const s = content("End-to-end workflow: 20 steps", "The whole journey on one slide, in five phases. Each step was done in the real app in this session. The next two slides list each step with its screenshot.");
  const phases = [["Set up", C.accent6], ["Model pages", C.text2], ["Write the test", C.accent1], ["Run & read", C.accent3], ["Fix & prove", C.accent4]];
  const steps = ["Install (setup.ps1)", "Configure .env", "Start the app", "Open Control", "New page: HomePage", "Scan, add registerLink", "New page: Registration", "Scan, autoGen, Save", "New test case", "Add 2 page steps", "Verify text step", "Check & Save", "Run from Generator", "Run from Control", "Watch the console", "Read Details & Report", "Failure: What went wrong", "Pause on failure, fix", "Run the step again", "Clean re-run passes"];
  phases.forEach(([p, col], r) => {
    const y = 0.98 + r * 0.83;
    box(s, 0.45, y, 1.45, 0.66, p, { fill: col, color: C.background1, line: col, bold: true, fs: 12 });
    for (let c = 0; c < 4; c++) {
      const i = r * 4 + c, x = 2.05 + c * 1.88;
      box(s, x, y, 1.7, 0.66, steps[i], { fill: C.background2, line: "CBD5E1", fs: 10 });
      badge(s, i + 1, x - 0.1, y - 0.08, 0.26);
      if (c < 3) arrow(s, x + 1.7, y + 0.33, x + 1.88, y + 0.33);
    }
  });
}
{
  const s = content("Demo script: steps 1 to 10", "Read the steps with the learners, ideally doing them live. The evidence column names the screenshot from this deck for each step.");
  table(s, [
    ["#", "Do this", "You should see", "Evidence"],
    ["1", "Run setup.ps1 (once per machine)", ".venv, Chromium, .env, desktop shortcut", "Module 2 (read, not run)"],
    ["2", "Set systemConfig, envConfig, runTags in .env", "Defaults picked up at start", "demo.env used here"],
    ["3", "Start AutoPlay (shortcut or python -m webapp)", "'NiceGUI ready to go on http://127.0.0.1:...'", "Start-up log"],
    ["4", "Open the Control tab; pick system and environment", "Tests panel for DEMO / dev", "c01"],
    ["5", "Generator > Pages > + : HomePage", "Pages/DEMO/HomePage.json created", "g02, g03"],
    ["6", "From page: scan index.html, add registerLink", "Field with locator #startRegistration", "g05 (same dialog)"],
    ["7", "+ : RegistrationPage; Page settings path /register.html", "Path and titleContains set", "g04"],
    ["8", "From page: add 7 fields; set autoGen; add successMessage; Save", "8 fields saved", "g05, g06, g07, g08"],
    ["9", "Test cases > + : TC-DEMO-001-Registration", "RegistrationTests.json created", "g10, g11"],
    ["10", "+ Page: HomePage (click), RegistrationPage (fields)", "Two steps listed", "g12"],
  ], 0.45, 0.95, 9.1, [0.4, 3.6, 3.2, 1.9], { fs: 11 });
}
{
  const s = content("Demo script: steps 11 to 20", "Continue the demo. Steps 17 to 20 reproduce the real failure and recovery from this session.");
  table(s, [
    ["#", "Do this", "You should see", "Evidence"],
    ["11", "successMessage: Verify text", "{\"type\": \"confirmtext\"} in JSON", "g12, g15"],
    ["12", "Check, then Save", "No errors; file written", "g13, g14"],
    ["13", "Run (Generator)", "Inline result: passed, 2 steps green", "g16"],
    ["14", "Control: tags smoke, Run", "Running, then Passed", "c05, c12"],
    ["15", "Watch Console output; try Show and Find", "Live lines; filtered matches", "c09"],
    ["16", "Details, then Report", "Steps and times; HTML report", "c06, c08"],
    ["17", "Break a locator (training only) and run", "Failed; What went wrong panel", "c07, c08b"],
    ["18", "Pause on failure on, Run; fix the locator, Save", "Paused panel lists the saved file", "c11"],
    ["19", "Run the step again", "Passed (marked debugged)", "c10"],
    ["20", "Pause off; Run again", "Clean pass, counts in trends", "c12"],
  ], 0.45, 0.95, 9.1, [0.4, 3.6, 3.2, 1.9], { fs: 11 });
}

// =====================================================================
divider(13, "Quick reference", "One-page reminders to keep next to you.");
{
  const s = content("Cheat sheet: step values", "The values you will type most often in formData, from the form-data help page.");
  table(s, [
    ["In formData", "Means"],
    ["null", "Generate with the field's autoGen rule"],
    ["\"text\"", "Default action with this value (fill, select...)"],
    ["\"index=N\"", "Select the Nth option of a dropdown"],
    ["\"click\" \"check\" \"hover\"", "Do that action"],
    ["\"ENV.NAME\"", "Value from .env (use for credentials)"],
    ["\"DICT.key\" / \"DATA.key\"", "Saved earlier / from a data set"],
    ["{\"type\": \"confirmtext\"}", "Verify text against 'contains'"],
    ["{\"type\": \"wait\", \"value\": \"2\"}", "Wait 2 seconds"],
    ["CUSTOMFIELD_WAIT", "Custom wait field (see Custom fields help)"],
  ], 0.45, 0.95, 5.4, [2.45, 2.95], { fs: 11, monoCols: [0] });
  card(s, 6.05, 0.95, 3.5, 1.15, "Step shapes", "{\"screen\": \"Page\", \"formData\": {...}}\n{\"commonAction\": \"Next\"}", C.accent1, { bodySize: 10 });
  card(s, 6.05, 2.25, 3.5, 1.15, "Keyboard", "Ctrl+K: search  |  ↑ ↓ Enter in search  |  Esc closes dialogs", C.accent1, { bodySize: 10 });
  card(s, 6.05, 3.55, 3.5, 1.4, "After every page or test edit", "python tools/check_pom.py <Pages dir> <Tests dir>  (add --strict for capture output)", C.accent1, { bodySize: 10 });
}
{
  const s = content("Cheat sheet: where to click", "Most common tasks and where they live in the app.");
  table(s, [
    ["I want to...", "Go to"],
    ["Run the smoke tests", "Control › Tags: smoke › Run"],
    ["Run one test", "Generator › Test cases › open it › Run  (or untick the others in Control)"],
    ["See a test's steps quickly", "Control › click the test's step count"],
    ["Read why a test failed", "Control › What went wrong › Details / Show in log"],
    ["Fix a locator", "Generator › Pages › the page › field › locator › Check › Save"],
    ["Debug with the browser open", "Browser & artifacts › Pause on failure, or Generator › Debug"],
    ["Run part of a long test", "Generator › From step…"],
    ["Find any page, field or test", "Search (Ctrl+K)"],
    ["Compare two runs", "History › select a run › Compare"],
    ["Free disk space", "Clear all (top bar) or Delete run…"],
  ], 0.45, 0.95, 9.1, [3.0, 6.1], { fs: 12, boldFirst: true });
}
{
  const s = content("What was verified, and what was not", "Be transparent with learners about the limits of this training. Everything in the left column was done in the running app. The right column was learned from the scripts and documentation only, or could not be exercised in this environment.");
  card(s, 0.45, 0.95, 4.45, 4.05, "Verified in the running app", "Start-up and every tab and dialog shown\nCreating pages: New page, settings, From page scan, fields, Save\nCreating the test case, steps, Check, Save, JSON view\nRun from the Generator and from the Control tab (5 runs)\nConsole output, filters, find; details; HTML report\nFailure diagnosis, identity fallback, Pause on failure, fix, recovery\nJourney creation; Confidence, Map, History, flaky detection\nStudio click-to-pick on the live page", C.accent3, { fill: "DCFCE7", line: "16A34A", bodySize: 12.5 });
  card(s, 5.1, 0.95, 4.45, 4.05, "Not verified here (from docs and scripts)", "setup.ps1 and start.cmd (Windows scripts; app started with python -m webapp)\nAllure report (Allure CLI not installed)\nAI assist (needs ANTHROPIC_API_KEY)\nRemote runners, schedules, monitors, release checks and automations (need other machines, time or a pipeline)\nRecorder recording, data sets and common actions (opened, not used)\nLogins (the demo portal has no sign-in)\nNYBE systems (their hosts are not reachable from this environment)", C.accent4, { fill: "FEF3C7", line: "F59E0B", bodySize: 12.5 });
}
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: curSection });
  s.addText("You are ready to build and run tests", { placeholder: "title" });
  s.addText("Next: pick one real screen of your application, capture it as a page, write a two-step test, run it from Control and read the console.", { placeholder: "body" });
  s.addText("Companion documents: User Guide  |  Console Feature Reference  |  End-to-End Workflow Diagram  |  Source and Evidence Appendix", tb({ x: 0.6, y: 4.5, w: 8.8, h: 0.5, fontSize: 11, color: "94A3B8" }));
  s.addNotes("Close by assigning the first exercise. Point learners to the companion documents and the Help tab.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
