"""Screenshot + numbered callouts drawn from real element boxes."""
import json, os
from PIL import Image, ImageDraw, ImageFont
from lib import dump
OUT = os.environ.get("SHOTS_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots"))
LEGEND = os.path.join(OUT, "legend.json")
ACCENT = (232, 76, 61)
def _font(sz):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(f): return ImageFont.truetype(f, sz)
    return ImageFont.load_default()
def shot(pg, name, callouts=(), full=False, clip=None, pad=4):
    """callouts: [(locator, label)]; locator may be a Locator or a dict box."""
    boxes = []
    poss = []
    for c in callouts:
        loc, label = c[0], c[1]; poss.append(c[2] if len(c) > 2 else "l")
        try:
            bb = loc if isinstance(loc, dict) else loc.first.bounding_box(timeout=3000)
        except Exception as e:
            print("NO BOX", name, label, e); bb = None
        boxes.append((bb, label))
    path = os.path.join(OUT, name + ".png")
    kw = {"path": path, "full_page": full}
    if clip: kw["clip"] = clip
    pg.screenshot(**kw)
    img = Image.open(path).convert("RGB"); d = ImageDraw.Draw(img)
    ox, oy = (clip["x"], clip["y"]) if clip else (0, 0)
    sc = img.width / (clip["width"] if clip else pg.viewport_size["width"]) if not full else 1
    f = _font(int(15 * sc)); legend = []
    for n, (bb, label) in enumerate(boxes, 1):
        legend.append({"n": n, "label": label})
        if not bb: continue
        x0, y0 = (bb["x"] - ox - pad) * sc, (bb["y"] - oy - pad) * sc
        x1, y1 = (bb["x"] - ox + bb["width"] + pad) * sc, (bb["y"] - oy + bb["height"] + pad) * sc
        d.rounded_rectangle([x0, y0, x1, y1], radius=int(6 * sc), outline=ACCENT, width=max(2, int(3 * sc)))
        r = int(13 * sc); pos = poss[n - 1]; W, H = img.size
        if pos == "l" and x0 - 2 * r - 6 < 0: pos = "r"
        if pos == "r" and x1 + 2 * r + 6 > W: pos = "t"
        if pos == "l": cx, cy = x0 - r - 3, (y0 + y1) / 2
        elif pos == "r": cx, cy = x1 + r + 3, (y0 + y1) / 2
        elif pos == "b": cx, cy = (x0 + x1) / 2, y1 + r + 3
        elif pos == "c": cx, cy = x0 + 2, y0 + 2
        else: cx, cy = x0 + r + 4, y0 - r - 3
        cx = min(max(cx, r + 1), W - r - 1); cy = min(max(cy, r + 1), H - r - 1)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACCENT, outline=(255, 255, 255), width=max(1, int(2 * sc)))
        t = str(n); tw = d.textlength(t, font=f)
        d.text((cx - tw / 2, cy - f.size / 2 - 1), t, fill=(255, 255, 255), font=f)
    img.save(path)
    data = json.load(open(LEGEND)) if os.path.exists(LEGEND) else {}
    data[name] = {"legend": legend, "w": img.width, "h": img.height}
    json.dump(data, open(LEGEND, "w"), indent=1)
    print("shot", name, img.size, len(legend))
    return path
def box(x, y, w, h): return {"x": x, "y": y, "width": w, "height": h}
def qselect(pg, select_loc, option_text, exact=False):
    select_loc.click(); pg.wait_for_timeout(400)
    menu = pg.locator(".q-menu .q-item")
    (menu.filter(has_text=option_text).first if not exact else menu.get_by_text(option_text, exact=True).first).click()
    pg.wait_for_timeout(400)

class _FakePage:
    def __init__(self, src, w): self.src, self.viewport_size = src, {"width": w}
    def screenshot(self, path, full_page=False, clip=None):
        im = Image.open(self.src)
        if clip: im = im.crop((clip["x"], clip["y"], clip["x"] + clip["width"], clip["y"] + clip["height"]))
        im.save(path)
def annotate(src, name, callouts, clip=None):
    """Offline: callouts use pixel boxes in the source image."""
    w = Image.open(src).width
    return shot(_FakePage(src, w), name, callouts, clip=clip)
