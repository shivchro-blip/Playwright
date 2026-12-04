import json
from playwright.sync_api import sync_playwright
DUMP_JS = """(root) => [...(root||document).querySelectorAll('button,[role=tab],input,select,textarea,a,[role=switch],[data-testid],label')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0}).map(e=>{const r=e.getBoundingClientRect();return {tag:e.tagName,tid:e.getAttribute('data-testid'),aria:e.getAttribute('aria-label'),text:(e.innerText||e.value||e.placeholder||'').trim().replace(/\\n/g,' | ').slice(0,50),x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)}})"""
def dump(pg, sel=None):
    root = pg.locator(sel).first.element_handle() if sel else None
    for i in pg.evaluate(DUMP_JS, root): print(json.dumps(i))
