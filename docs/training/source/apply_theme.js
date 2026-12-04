// Writes the deck's theme name and colours into ppt/theme/theme1.xml.
// pptxgenjs sets the theme fonts but keeps Office's default palette, so scheme colours
// would otherwise show as Office blue/orange.
const fs = require("fs");
const JSZip = require("jszip");

const KEYS = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"];
const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

async function applyTheme(file, theme) {
  const colors = theme.colors || theme;
  for (const k of KEYS) {
    if (!/^[0-9A-Fa-f]{6}$/.test(colors[k] || "")) throw new Error(`theme colour ${k} must be 6 hex digits`);
  }
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const names = Object.keys(zip.files).filter((n) => /^ppt\/theme\/theme\d+\.xml$/.test(n));
  for (const n of names) {
    let xml = await zip.file(n).async("string");
    const scheme = `<a:clrScheme name="${esc(theme.name || "Custom")}">` +
      KEYS.map((k) => `<a:${k}><a:srgbClr val="${colors[k].toUpperCase()}"/></a:${k}>`).join("") +
      "</a:clrScheme>";
    xml = xml.replace(/<a:clrScheme\b[\s\S]*?<\/a:clrScheme>/, scheme);
    if (theme.name) xml = xml.replace(/(<a:theme\b[^>]*\bname=")[^"]*"/, `$1${esc(theme.name)}"`);
    zip.file(n, xml);
  }
  for (const n of Object.keys(zip.files)) if (zip.files[n].dir) delete zip.files[n]; // folder entries break cloud co-editing
  fs.writeFileSync(file, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

module.exports = { applyTheme };
