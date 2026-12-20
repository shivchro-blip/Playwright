"""dropdown: a role="combobox" whose options pop up at the end of the page (Kendo, Angular Material)."""
import asyncio

from playwright.async_api import async_playwright

from utils import executables

PAGE = """<span id="dd" role="combobox" aria-label="Queue" tabindex="0">Select...</span>
<script>
 const dd = document.getElementById('dd');
 dd.addEventListener('click', () => {           // the popup is added to the end of the page, not in the field
   const list = document.createElement('ul');
   list.setAttribute('role', 'listbox');
   for (const text of ['New Application', 'Renewal', 'Renewal Late']) {
     const li = document.createElement('li');
     li.setAttribute('role', 'option');
     li.textContent = ' ' + text + ' ';
     li.addEventListener('click', () => { dd.textContent = text; list.remove(); });
     list.appendChild(li);
   }
   setTimeout(() => document.body.appendChild(list), 150);   // the popup opens a moment after the click
 });
</script>"""


class Ctx(dict):
    def get(self, key):
        return super().get(key)


async def _pick(value: str) -> str:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        await page.set_content(PAGE)
        await executables.dropdownAction(page, Ctx(choice="Renewal Late"), page.locator("#dd"), {"value": value}, "dd")
        shown = await page.locator("#dd").inner_text()
        await browser.close()
        return shown


def test_the_option_with_exactly_that_text_is_picked_not_one_that_only_contains_it():
    assert asyncio.run(_pick("Renewal")) == "Renewal"


def test_the_option_can_be_picked_by_position_or_from_the_dictionary():
    assert asyncio.run(_pick("index=0")) == "New Application"
    assert asyncio.run(_pick("DICT.choice")) == "Renewal Late"


TYPED = """<input id="cb" role="combobox" aria-label="County">
<script>
 const cb = document.getElementById('cb');
 let list = null;
 cb.addEventListener('input', () => {     // a ComboBox: typing filters the list it opens
   if (list) list.remove();
   list = document.createElement('ul');
   list.setAttribute('role', 'listbox');
   for (const text of ['Albany', 'Allegany', 'Bronx'].filter(t => t.toLowerCase().startsWith(cb.value.toLowerCase()))) {
     const li = document.createElement('li');
     li.setAttribute('role', 'option');
     li.textContent = text;
     li.addEventListener('click', () => { cb.value = text; list.remove(); list = null; });
     list.appendChild(li);
   }
   document.body.appendChild(list);
 });
</script>"""

MULTI = """<div id="ms" role="combobox" aria-label="Counties" tabindex="0">Choose...</div><p id="chosen"></p>
<script>
 const ms = document.getElementById('ms');
 ms.addEventListener('click', () => {      // a multiple choice list: it stays open until Escape
   if (document.querySelector('[role=listbox]')) return;
   const list = document.createElement('ul');
   list.setAttribute('role', 'listbox');
   list.setAttribute('aria-multiselectable', 'true');
   for (const text of ['Albany', 'Bronx', 'Kings']) {
     const li = document.createElement('li');
     li.setAttribute('role', 'option');
     li.textContent = text;
     li.addEventListener('click', () => { document.getElementById('chosen').textContent += text + ';'; });
     list.appendChild(li);
   }
   document.body.appendChild(list);
 });
 ms.addEventListener('keydown', e => { if (e.key === 'Escape') document.querySelector('[role=listbox]').remove(); });
</script>"""


async def _run(html: str, target: str, value, read: str) -> tuple[str, int]:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        await page.set_content(html)
        await executables.dropdownAction(page, Ctx(), page.locator(target), {"value": value}, target)
        shown = await page.locator(read).evaluate("e => e.value ?? e.textContent")
        still_open = await page.locator("[role=listbox]").count()
        await browser.close()
        return shown, still_open


def test_a_box_you_type_in_is_typed_to_filter_then_the_option_is_clicked():
    assert asyncio.run(_run(TYPED, "#cb", "Allegany", "#cb")) == ("Allegany", 0)


def test_several_options_are_picked_from_a_list_that_stays_open_and_it_is_closed_after():
    assert asyncio.run(_run(MULTI, "#ms", "Albany|Kings", "#chosen")) == ("Albany;Kings;", 0)
    assert asyncio.run(_run(MULTI, "#ms", ["Bronx"], "#chosen")) == ("Bronx;", 0)
