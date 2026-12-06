// Builds the Word user guide from lite_doc.json (written by build_lite.js) and the screenshots in ../lite/images.
const fs = require("fs");
const path = require("path");
const D = require("docx");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell, WidthType, ShadingType, BorderStyle,
  AlignmentType, ImageRun, LevelFormat, Header, Footer, PageNumber, PageBreak, VerticalAlign, Bookmark, InternalHyperlink, TabStopType, TabStopPosition,
} = D;

// the slide text is reused for the guide; adjust the few phrases that only make sense on slides
const fixText = (t) => t
  .replace("is listed on the second-to-last slide", "is listed in the last section of this guide")
  .replace("(next slides)", "(next sections)")
  .replace("(see the last slides)", "(see the last section)")
  .replace(/this training/g, "this guide");
const deep = (o) => (typeof o === "string" ? fixText(o) : Array.isArray(o) ? o.map(deep) : o && typeof o === "object" ? Object.fromEntries(Object.entries(o).map(([k, v]) => [k, deep(v)])) : o);
const DOC = deep(JSON.parse(fs.readFileSync(path.join(__dirname, "lite_doc.json"), "utf8")));
const MAN = JSON.parse(fs.readFileSync(path.join(__dirname, "manifest_lite.json"), "utf8"));
const IMG = path.resolve(__dirname, "../lite/images");
const OUT = process.argv[2] || path.resolve(__dirname, "../lite/AutoPlay_Lite_User_Guide.docx");

const FONT = "Calibri", HEAD = "Cambria";
const INK = "0F172A", BLUE = "2563EB", RED = "E84C3D", GREY = "64748B";
const CW = 9360; // content width in DXA (US Letter, 1 inch margins)
const KIND = { info: ["2563EB", "EFF6FF"], warn: ["D97706", "FFFBEB"], ok: ["16A34A", "F0FDF4"], bad: ["E84C3D", "FEF2F2"] };
const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const thin = { style: BorderStyle.SINGLE, size: 4, color: "CBD5E1" };
const cellBorders = { top: thin, bottom: thin, left: thin, right: thin };

const run = (text, o = {}) => new TextRun({ text, font: FONT, size: 22, ...o });
const para = (text, o = {}) => new Paragraph({ spacing: { after: 120, line: 276 }, ...o, children: Array.isArray(text) ? text : [run(text)] });
function cell(children, w, o = {}) {
  return new TableCell({ width: { size: w, type: WidthType.DXA }, borders: o.borders || cellBorders, margins: { top: 60, bottom: 60, left: 100, right: 100 }, verticalAlign: o.v || VerticalAlign.TOP, shading: o.fill ? { fill: o.fill, type: ShadingType.CLEAR, color: "auto" } : undefined, children });
}
function widths(rows) {
  const n = rows[0].length; const len = Array(n).fill(0);
  rows.forEach((r) => r.forEach((t, i) => { len[i] = Math.max(len[i], Math.min(String(t).length, 60)); }));
  const w = len.map((l) => Math.max(l, 8)); const sum = w.reduce((a, b) => a + b, 0);
  let cols = w.map((x) => Math.max(1200, Math.round((x / sum) * CW)));
  const diff = CW - cols.reduce((a, b) => a + b, 0); cols[cols.indexOf(Math.max(...cols))] += diff; return cols;
}

let fig = 0, lastH2 = "";
const out = [];
const heads = []; let hid = 0;
const PAGES = fs.existsSync(path.join(__dirname, "toc_pages.json")) ? JSON.parse(fs.readFileSync(path.join(__dirname, "toc_pages.json"), "utf8")) : {};
function heading(level, text, o = {}) {
  const id = "h" + (++hid); heads.push({ level, text, id });
  return new Paragraph({ heading: level === 1 ? HeadingLevel.HEADING_1 : HeadingLevel.HEADING_2, pageBreakBefore: !!o.pageBreak, children: [new Bookmark({ id, children: [new TextRun({ text })] })] });
}

function image(name, nLegend) {
  const m = MAN[name]; const f = path.join(IMG, name + ".png");
  const rows = Math.ceil(nLegend / 2); const maxH = Math.max(330, Math.min(560, 640 - 27 * rows));
  let w = m.w, h = m.h; const sc = Math.min(624 / w, maxH / h, 1.5); w = Math.round(w * sc); h = Math.round(h * sc);
  fig += 1;
  out.push(new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 }, children: [new ImageRun({ type: "png", data: fs.readFileSync(f), transformation: { width: w, height: h }, altText: { title: name, description: "Screenshot: " + name.replace(/_/g, " "), name } })] }));
  out.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 160 }, children: [run("Figure " + fig + ". ", { bold: true, size: 19, color: GREY }), run(lastH2, { italics: true, size: 19, color: GREY })] }));
}
function legendTable(items) {
  const two = items.length >= 6; const half = two ? Math.ceil(items.length / 2) : items.length;
  const nw = 520, lw = two ? (CW - 2 * nw) / 2 : CW - nw;
  const mk = (i) => [
    cell([new Paragraph({ alignment: AlignmentType.CENTER, children: [run(String(i + 1), { bold: true, color: "FFFFFF", size: 19 })] })], nw, { fill: RED, v: VerticalAlign.CENTER, borders: { top: none, bottom: { style: BorderStyle.SINGLE, size: 4, color: "FFFFFF" }, left: none, right: none } }),
    cell([new Paragraph({ children: [run(items[i], { size: 19 })] })], lw, { borders: { top: none, bottom: thin, left: none, right: none }, v: VerticalAlign.CENTER }),
  ];
  const blank = () => [cell([new Paragraph({ children: [] })], nw, { borders: { top: none, bottom: none, left: none, right: none } }), cell([new Paragraph({ children: [] })], lw, { borders: { top: none, bottom: none, left: none, right: none } })];
  const rows = [];
  for (let r = 0; r < half; r++) {
    const left = mk(r); const j = r + half; const right = two ? (j < items.length ? mk(j) : blank()) : [];
    rows.push(new TableRow({ cantSplit: true, children: [...left, ...right] }));
  }
  const colW = two ? [nw, lw, nw, lw] : [nw, lw];
  out.push(new Table({ width: { size: CW, type: WidthType.DXA }, columnWidths: colW, rows }));
  out.push(para("", { spacing: { after: 80 } }));
}
function tableOf(rows) {
  const cols = widths(rows);
  const trs = rows.map((r, ri) => new TableRow({ tableHeader: ri === 0, cantSplit: true, children: r.map((t, ci) => cell([new Paragraph({ children: [run(String(t), { size: 19, bold: ri === 0 || ci === 0, color: ri === 0 ? "FFFFFF" : INK })] })], cols[ci], { fill: ri === 0 ? INK : (ri % 2 ? "FFFFFF" : "F8FAFC") })) }));
  out.push(new Table({ width: { size: CW, type: WidthType.DXA }, columnWidths: cols, rows: trs }));
  out.push(para("", { spacing: { after: 80 } }));
}
function codeBlock(text) {
  const lines = text.split("\n");
  lines.forEach((l, i) => out.push(new Paragraph({ keepNext: i < lines.length - 1, keepLines: true, spacing: { after: 0, line: 240 }, shading: { type: ShadingType.CLEAR, fill: "F1F5F9", color: "auto" }, indent: { left: 120, right: 120 }, children: [new TextRun({ text: l === "" ? " " : l, font: "Courier New", size: 17, color: INK })] })));
  out.push(para("", { spacing: { after: 100 } }));
}
function noteBox(kind, text) {
  const [c, fill] = KIND[kind] || KIND.info;
  const b = { style: BorderStyle.SINGLE, size: 24, color: c };
  out.push(new Table({ width: { size: CW, type: WidthType.DXA }, columnWidths: [CW], rows: [new TableRow({ cantSplit: true, children: [cell([new Paragraph({ children: [run(text, { size: 20 })] })], CW, { fill, borders: { top: none, bottom: none, right: none, left: b } })] })] }));
  out.push(para("", { spacing: { after: 80 } }));
}
function cardTable(cards) {
  const w1 = 2700, w2 = CW - w1;
  const rows = cards.map((c) => new TableRow({ cantSplit: true, children: [
    cell([new Paragraph({ children: [run((c.num !== undefined ? c.num + ". " : "") + c.head, { bold: true, size: 20, color: INK })] })], w1, { fill: "F1F5F9" }),
    cell((c.body ? String(c.body).split("\n").filter((x) => x.trim() !== "") : [""]).map((t) => new Paragraph({ spacing: { after: 40 }, children: [run(t, { size: 20 })] })), w2),
  ] }));
  out.push(new Table({ width: { size: CW, type: WidthType.DXA }, columnWidths: [w1, w2], rows }));
  out.push(para("", { spacing: { after: 100 } }));
}
function bulletList(items) {
  items.forEach((t) => out.push(new Paragraph({ numbering: { reference: "bul", level: 0 }, spacing: { after: 60, line: 276 }, children: [run(t)] })));
  out.push(para("", { spacing: { after: 40 } }));
}

const howtoH1 = heading(1, "How to use this guide", { pageBreak: true });
const howtoH2 = heading(2, "Reading the screenshots");
// ---- walk the recorded content ----
let skip = false, i = 0, firstH1 = true;
while (i < DOC.length) {
  const r = DOC[i];
  if (r.t === "h2" && r.text.startsWith("Agenda")) { skip = true; i++; continue; }
  if (skip && r.t !== "h1") { i++; continue; }
  skip = false;
  if (r.t === "h1") {
    out.push(heading(1, `Module ${r.num}. ${r.text}`, { pageBreak: true }));
    out.push(para([run(r.body, { italics: true, color: GREY, size: 23 })], { spacing: { after: 200 } }));
  } else if (r.t === "h2") { lastH2 = r.text; out.push(heading(2, r.text)); }
  else if (r.t === "p") out.push(para(r.text));
  else if (r.t === "img") image(r.name, DOC[i + 1] && DOC[i + 1].t === "legend" ? DOC[i + 1].items.length : 0);
  else if (r.t === "legend") legendTable(r.items);
  else if (r.t === "bullets") bulletList(r.items);
  else if (r.t === "table") tableOf(r.rows);
  else if (r.t === "code") codeBlock(r.text);
  else if (r.t === "note") noteBox(r.kind, r.text);
  else if (r.t === "caption") out.push(para([run(r.text, { italics: true, size: 18, color: GREY })], { spacing: { after: 140 } }));
  else if (r.t === "card") { const cards = [r]; while (DOC[i + 1] && DOC[i + 1].t === "card") { i++; cards.push(DOC[i]); } cardTable(cards); }
  else if (r.t === "flow") {
    out.push(para([run("Happy path: ", { bold: true, color: "16A34A" }), run(r.top.join("  >  "))]));
    out.push(para([run("When a run fails: ", { bold: true, color: RED }), run(r.bot.join("  >  "))]));
  }
  i++;
}

// ---- front matter ----
const cover = [
  new Paragraph({ spacing: { before: 2600, after: 120 }, children: [run("AutoPlay Lite", { size: 28, bold: true, color: BLUE, font: HEAD })] }),
  new Paragraph({ spacing: { after: 240 }, children: [new TextRun({ text: "User Guide", font: HEAD, size: 76, bold: true, color: INK })] }),
  new Paragraph({ spacing: { after: 600 }, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: BLUE, space: 8 } }, children: [run("Create pages and test cases, run them, read the results, debug a failure and keep your tests healthy.", { size: 26, color: GREY })] }),
  para([run("Every screenshot in this guide was taken from the running application.", { size: 22 })]),
  para([run("December 2026", { size: 22, color: GREY })]),
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ spacing: { after: 200 }, children: [new TextRun({ text: "Contents", font: HEAD, size: 36, bold: true, color: INK })] }),
  "__TOC__",
];
const howtoBullets = ["Red numbered markers on a screenshot match the numbered list directly below it.", "Names of buttons, tabs and fields are written as they appear on screen.", "Boxes with a blue bar give tips; boxes with an amber bar are warnings or limits; green and red mark what is and is not in scope.", "File names and commands are shown in a grey code block."];

function tocParas() {
  const ps = [];
  heads.forEach((h) => {
    const pg = PAGES[h.id] !== undefined ? String(PAGES[h.id]) : "00";
    ps.push(new Paragraph({ tabStops: [{ type: TabStopType.RIGHT, position: CW, leader: "dot" }], spacing: { before: h.level === 1 ? 120 : 0, after: h.level === 1 ? 40 : 20 }, indent: { left: h.level === 1 ? 0 : 360 }, children: [new InternalHyperlink({ anchor: h.id, children: [new TextRun({ text: h.text, font: FONT, size: h.level === 1 ? 21 : 19, bold: h.level === 1, color: INK }), new TextRun({ text: "\t" + pg, font: FONT, size: h.level === 1 ? 21 : 19, color: GREY })] })] }));
  });
  return ps;
}
const doc = new Document({
  creator: "AutoPlay training", title: "AutoPlay Lite User Guide", description: "Create pages and test cases, run them, read the results and fix failures",
  features: { updateFields: true },
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: HEAD, size: 44, bold: true, color: INK }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 0, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: BLUE, space: 6 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: HEAD, size: 30, bold: true, color: "1E293B" }, paragraph: { spacing: { before: 320, after: 120 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: [{ reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] }] },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1300, right: 1440, bottom: 1200, left: 1440 } } },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [run("AutoPlay Lite User Guide", { size: 17, color: GREY })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [run("Page ", { size: 17, color: GREY }), new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 17, color: GREY }), run(" of ", { size: 17, color: GREY }), new TextRun({ children: [PageNumber.TOTAL_PAGES], font: FONT, size: 17, color: GREY })] })] }) },
    children: [
      ...cover.filter((c) => c !== "__TOC__"),
      ...tocParas(),
      howtoH1,
      para("This guide follows the order of the training: get started, create pages, create test cases, run them from Control, handle failures, debug with Pause on failure, read History, and finish with a daily routine and troubleshooting."),
      howtoH2,
      ...howtoBullets.map((t) => new Paragraph({ numbering: { reference: "bul", level: 0 }, spacing: { after: 60, line: 276 }, children: [run(t)] })),
      ...out,
    ],
  }],
});
fs.writeFileSync(path.join(__dirname, "toc_heads.json"), JSON.stringify(heads));
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(OUT, b); console.log("wrote", OUT, "figures:", fig); });
