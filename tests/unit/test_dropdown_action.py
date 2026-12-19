"""dropdown: a component dropdown (role="combobox", options in a popup at the end of the page, as Kendo and Angular
Material draw them) is opened with a click and the option is picked by its text."""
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
