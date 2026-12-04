import sys, re, pathlib, markdown
from playwright.sync_api import sync_playwright
O = pathlib.Path(sys.argv[1])
CSS = """
@page { size: A4; margin: 16mm 14mm 18mm 14mm; }
body { font-family: Calibri, 'Segoe UI', Arial, sans-serif; color: #0F172A; font-size: 10.5pt; line-height: 1.45; }
h1 { font-family: Cambria, Georgia, serif; font-size: 24pt; color: #0F172A; border-bottom: 3px solid #2563EB; padding-bottom: 6px; }
h2 { font-family: Cambria, Georgia, serif; font-size: 16pt; color: #1E293B; margin-top: 22px; page-break-after: avoid; }
h3, h4 { color: #1E293B; page-break-after: avoid; }
a { color: #2563EB; text-decoration: none; }
img { max-width: 100%; border: 1px solid #CBD5E1; border-radius: 4px; margin: 6px 0; page-break-inside: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9.5pt; page-break-inside: auto; }
th { background: #0F172A; color: #fff; text-align: left; padding: 4px 6px; }
td { border-bottom: 1px solid #E2E8F0; padding: 4px 6px; vertical-align: top; }
tr:nth-child(even) td { background: #F8FAFC; }
code { font-family: 'Courier New', monospace; font-size: 9pt; background: #F1F5F9; padding: 0 3px; border-radius: 3px; }
pre { background: #0F172A; color: #E2E8F0; padding: 10px; border-radius: 4px; overflow-wrap: anywhere; white-space: pre-wrap; page-break-inside: avoid; }
pre code { background: none; color: inherit; }
blockquote { border-left: 4px solid #D97706; background: #FEF3C7; margin: 10px 0; padding: 6px 12px; }
"""
names = ["AutoPlay_Application_User_Guide", "AutoPlay_Console_Feature_Reference", "AutoPlay_Source_and_Evidence_Appendix"]
with sync_playwright() as p:
    b = p.chromium.launch()
    for n in names:
        src = (O / f"{n}.md").read_text()
        src = re.sub(r"\]\((AutoPlay_[A-Za-z_]+)\.md(#[^)]*)?\)", lambda m: f"]({m.group(1)}.pdf{m.group(2) or ''})", src)
        html = markdown.markdown(src, extensions=["tables", "fenced_code", "toc", "sane_lists"])
        doc = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{n.replace('_',' ')}</title><style>{CSS}</style></head><body>{html}</body></html>"
        tmp = O / f".{n}.html"; tmp.write_text(doc)
        pg = b.new_page(); pg.goto(tmp.as_uri(), wait_until="load")
        pg.pdf(path=str(O / f"{n}.pdf"), format="A4", print_background=True, display_header_footer=True,
               header_template="<span></span>",
               footer_template="<div style='font-size:8px;color:#94A3B8;width:100%;text-align:center'><span class='title'></span> &middot; <span class='pageNumber'></span>/<span class='totalPages'></span></div>",
               margin={"top": "16mm", "bottom": "18mm", "left": "14mm", "right": "14mm"})
        pg.close(); tmp.unlink(); print("pdf", n)
    b.close()
