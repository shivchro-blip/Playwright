"""Pass 2 helper: find the page of every heading in the PDF rendering of the guide and write toc_pages.json."""
import json, re, subprocess, sys
pdf = sys.argv[1]
heads = json.load(open("toc_heads.json"))
n = int(re.search(r"Pages:\s+(\d+)", subprocess.check_output(["pdfinfo", pdf], text=True)).group(1))
pages = []
for p in range(1, n + 1):
    t = subprocess.check_output(["pdftotext", "-f", str(p), "-l", str(p), "-layout", pdf, "-"], text=True)
    pages.append(re.sub(r"\s+", " ", t))
norm = lambda x: re.sub(r"\s+", " ", x).strip()
# body starts at the page holding the first heading and no dotted leaders (the contents pages have them)
start = next(i for i, t in enumerate(pages) if "Reading the screenshots" in t and "....." not in t)
cur, out = start, {}
for h in heads:
    for i in range(cur, n):
        if norm(h["text"]) in pages[i]:
            out[h["id"]] = i + 1; cur = i; break
json.dump(out, open("toc_pages.json", "w"))
print("headings", len(heads), "found", len(out))
