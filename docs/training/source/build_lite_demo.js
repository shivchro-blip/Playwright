// AutoPlay Lite demo deck - structured pptxgenjs build (same helpers as build.js).
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("./apply_theme.js");

const SHOTS = path.resolve(__dirname, "../lite/images");
const MAN = JSON.parse(fs.readFileSync(path.join(__dirname, "manifest_lite.json"), "utf8"));
const OUT = process.argv[2] || path.resolve(__dirname, "../lite/AutoPlay_Lite_Demo.pptx");

const THEME = {
  name: "AutoPlay Lite Demo",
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
pres.title = "AutoPlay Lite demo";
pres.author = "AutoPlay training";
pres.subject = "Run, read, debug and adjust browser tests with AutoPlay Lite";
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
    { text: { text: "AutoPlay Lite demo", options: { x: 0.45, y: 5.28, w: 4, h: 0.25, fontSize: 8, color: "94A3B8" } } },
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

// demo slide: screenshot with its numbered legend, plus the key message(s) of the step
function demo(title, name, pts, notes, o = {}) {
  const s = content(title, notes);
  const m = MAN[name]; const aspect = m.w / m.h; const items = m.legend;
  if (aspect >= 1.9) {
    const n = items.length;
    const cols = n > 8 ? 3 : (n > 4 ? 2 : 2);
    const legendH = Math.ceil(n / cols) * 0.27 + 0.05;
    const bulletsH = 0.5 + 0.2 * (pts.length > 2 ? 1 : 0);
    const maxImg = 5.15 - 0.95 - legendH - bulletsH - 0.3;
    const ih = Math.min(o.maxH || 3.0, maxImg, 9.1 / aspect);
    const r = img(s, name, 0.45, 0.95, 9.1, ih);
    const ly = r.y + r.h + 0.12;
    legend(s, items, 0.45, ly, 9.1, legendH, { cols, maxRow: 0.27, fontSize: 9.5 });
    note(s, pts.join("   |   "), 0.45, 5.15 - bulletsH, 9.1, bulletsH, "info");
  } else {
    const iw = o.imgW || 4.8;
    const r = img(s, name, 0.45, 0.95, iw, 4.2);
    const x = r.x + r.w + 0.3, w = 9.55 - x;
    const n = items.length, per = n;
    const lh = Math.min(2.4, per * 0.3 + 0.05);
    legend(s, items, x, 1.0, w, lh, { cols: 1, maxRow: 0.3, fontSize: 10 });
    bullets(s, pts, x, 1.0 + lh + 0.15, w, 5.15 - (1.0 + lh + 0.15), 12);
  }
  return s;
}

section("Demo");
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: curSection });
  s.addText("AutoPlay Lite: live demo", { placeholder: "title" });
  s.addText("Create a page and a test, run it, watch it fail, fix it and compare the runs.", { placeholder: "body" });
  s.addText("About 15 minutes  |  every screen is the real application  |  December 2026", tb({ x: 0.6, y: 4.6, w: 8.8, h: 0.35, fontSize: 12, color: "94A3B8" }));
  s.addNotes("Say: this is a short tour of AutoPlay Lite using a small demo portal. Everything you will see is live: no mock-ups. Do: have the app open on the Generator tab, the demo portal reachable, and the workspace empty if you want to build the page live (or use the prepared screenshots).");
}
{
  const s = content("What you will see", "Say: AutoPlay Lite has three tabs. We start in the Generator, where tests are built, then go to Control to run them, and finish in History. The six boxes are the whole demo. Do: do not explain any tab in depth here; just name them.");
  card(s, 0.45, 1.0, 2.9, 1.75, "Generator", "Build pages and test cases. Edits save straight to JSON files.", C.accent1, { num: 1 });
  card(s, 3.55, 1.0, 2.9, 1.75, "Control", "Choose tests, press Run, watch the console, open the report.", C.accent1, { num: 2 });
  card(s, 6.65, 1.0, 2.9, 1.75, "History", "See why a run failed, trends, and compare two runs.", C.accent1, { num: 3 });
  const flow = ["Create a page", "Create a test", "Run it", "Watch it fail", "Fix it", "Compare runs"];
  flow.forEach((t, i) => { box(s, 0.45 + i * 1.54, 3.3, 1.3, 0.85, t, { fill: i === 3 ? "FEE2E2" : (i === 4 ? "DCFCE7" : C.background2), line: i === 3 ? "E84C3D" : (i === 4 ? "16A34A" : "CBD5E1"), fs: 11, bold: true }); if (i < 5) arrow(s, 1.75 + i * 1.54, 3.72, 1.99 + i * 1.54, 3.72); });
  note(s, "The demo system is a two-page portal: a home page with a Register link and a registration form.", 0.45, 4.4, 9.1, 0.5, "info");
}
demo("1. Create a page by scanning the live page", "n10_scan_results_reg", [
  "Generator > Pages > New page, then From page.",
  "AutoPlay opens the page in headless Chromium and lists what a person can use: 7 elements.",
  "Tick what you need, tidy the names, press Add selected fields.",
  "No code and no locator hunting.",
], "Do: Generator, Pages, plus, name it RegistrationPage, Create, From page, enter the register.html address, Scan page. Say: it lists every element a user can touch and proposes a name and a locator. Do: rename firstname to firstName and similar, then Add selected fields and Save.");
demo("2. Fields get types and generated data", "n12_autogen_menu", [
  "Each field has a name, a type and a locator.",
  "An autoGen rule makes up a value, so tests need no typed data: name, email, phone ...",
  "A field you add by hand can carry a check, for example contains: Registration complete.",
  "Learn identities stores fallback locators for every field.",
], "Do: open the autoGen list on firstName and pick name; repeat for lastName (name), email, phone. Say: the rule list comes from one shared file, so the whole team generates data the same way.", { imgW: 4.2 });
demo("3. Check the page against the live site", "n15_check_locators", [
  "Maintain > Check all locators on the live page.",
  "Result in about a second: 7 found, 1 hidden.",
  "The hidden one, successMessage, only appears after Submit: expected, not a bug.",
  "Do this whenever a locator might have changed.",
], "Do: Maintain, Check all locators, Check. Say: it resolves every field the way a real run does. The hidden successMessage is a good example: it exists but is not visible until the form is submitted.");
demo("4. Create a test case: page, field, action", "n26_step_field", [
  "Generator > Test cases > New test case. Give it an ID and a file.",
  "Add a Page step, pick the page, add fields and choose what to do with each one.",
  "Generate a value, Click, Select option, Verify text: each shows a one-line hint.",
  "Add tags such as smoke: Control runs tests by tag.",
], "Do: New test case TC-DEMO-001-Registration, add the module and the smoke tag, Page step HomePage with registerLink and Click, then a second Page step RegistrationPage with the eight fields. Say: the hint beside each action explains what it does.");
demo("5. Check, save and run from the Generator", "l42_inline_run", [
  "Check looks for problems without saving: No problems found.",
  "Save writes the JSON file the team shares.",
  "Run runs just this test and shows the result right above the form, with steps and times.",
], "Do: Check, Save, Run. Say: about twelve seconds end to end, and the result appears in place. Open in Control would show the same run on the Control tab.");
demo("6. Control: choose what to run", "l01_control_overview", [
  "Run setup: system, environment, tags, browsers, options.",
  "Tests table: the tests that match the tags, then Plan or Run.",
  "Current run, console and run history on the same screen.",
], "Do: switch to Control; System DEMO, Environment dev, tag smoke, one test selected. Say: this is the screen testers use every day. Press Run.", { imgW: 4.6 });
demo("7. Watch the run", "l07_current_run", [
  "Status, counters and one duration bar per test.",
  "One result row per test and browser; Details opens the steps and times.",
  "The Console output panel streams the run live: filter, find, copy.",
], "Do: press Run and watch the counters and the console. Say: this run passed in about twelve seconds. Details shows each step with its time.");
demo("8. Open the report", "l10_report", [
  "Report opens a standalone HTML page for the run.",
  "Summary totals, a trend of recent runs and one row per test.",
  "The run folder also keeps the console log, results and screenshots.",
], "Do: click Report. Say: you can send this page to someone who does not use the tool.");
demo("9. When it fails, the failure explains itself", "l11_what_went_wrong", [
  "We broke submitButton's locator on purpose and ran again.",
  "What went wrong names the screen, the field, the action and the error.",
  "Details, Open test case, Re-run and Show in log are one click away.",
], "Do: before the demo, change submitButton's locator to something that does not exist (and remove its identity). Run. Say: it names RegistrationPage, submitButton, CLICK, and the error. No digging through logs.");
demo("10. Find the cause in seconds", "l13_console_errors_only", [
  "Show: Errors only, then Find the field name.",
  "Here 773 lines are hidden and the first match is the cause.",
  "The error text shows the exact locator that matched nothing.",
], "Do: set Show to Errors only, type submitButton in Find. Say: out of hundreds of console lines, the first match shows the locator that was not found.");
demo("11. Pause on failure: fix it on the live page", "l16_pause_on_failure", [
  "With Pause on failure on, a failing step stops and keeps the browser open.",
  "Fix on the live page > Suggest fixes found #submitBtn with a 79% match.",
  "Run the step again carries on: the run finished passed, labelled as debugged.",
], "Do: turn on Pause on failure in Browser and artifacts, run the broken test, then Fix on the live page, Suggest fixes. Restore the locator, then Run the step again. Say: you fix it while the test is still running. The run is labelled debugged so it does not pollute the trends.", { imgW: 5.8 });
demo("12. History: why it failed, and what changed", "l23_compare", [
  "History > select a run: Why it failed groups failures by cause and says what to try.",
  "Compare shows the failed run became passed: 1 fixed.",
  "Trends and flaky tests build up from every run.",
], "Do: History, select the failed run and show Why it failed, then pick the later run and press Compare. Say: that is the proof the fix worked.");
{
  const s = content("Recap: build once, run every day", "Say: the first two cards are done once. The last two are what a tester does daily. Then invite questions. Do: offer to repeat any step.");
  card(s, 0.45, 1.0, 2.2, 2.5, "Build", "Pages from the live site, tests from those pages. No code.", C.accent1, { num: 1, bodySize: 11.5 });
  card(s, 2.8, 1.0, 2.2, 2.5, "Run", "Choose by tag, press Run, read the console and the report.", C.accent1, { num: 2, bodySize: 11.5 });
  card(s, 5.15, 1.0, 2.2, 2.5, "Debug", "What went wrong, console filters, pause and fix on the live page.", C.accent1, { num: 3, bodySize: 11.5 });
  card(s, 7.5, 1.0, 2.05, 2.5, "Learn", "History, trends, flaky tests and compare.", C.accent1, { num: 4, bodySize: 11.5 });
  note(s, "Next step for you: pick one screen of your application, scan it into a page, write a two-step test and run it from Control. The full training guide has every step.", 0.45, 3.75, 9.1, 0.7, "info");
  s.addText("Questions?", tb({ x: 0.45, y: 4.55, w: 9.1, h: 0.45, fontSize: 18, bold: true, color: C.accent1, fontFace: THEME.headFontFace }));
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
