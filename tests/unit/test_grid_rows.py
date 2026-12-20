"""Picking one grid row among many: a row is held by a cell whose text is exactly the step's value
(`tr:has(:text-is('{value}'))`), "A && B" for a row with both, a list for several rows."""
import asyncio

from playwright.async_api import async_playwright

from utils import dynamic_form_handler as dfh

ROW = ".k-grid tr:has(:text-is('{value}')) [title='Edit']"
POM = {"Edit": {"locator": ROW, "type": "button", "index": "0"},
       "SelectRow": {"locator": ".k-grid tr:has(:text-is('{value}')) label", "type": "click", "index": "0"}}


class Ctx(dict):
    def get(self, key):
        return super().get(key)


def resolve(value, locator=ROW, ctx=None):
    return asyncio.run(dfh.resolve_value_locator(ctx or Ctx(), "Edit", locator, value))


def test_the_value_is_the_cell_text_and_a_dictionary_value_works():
    assert resolve("NA-0081-23-140537") == ".k-grid tr:has(:text-is('NA-0081-23-140537')) [title='Edit']"
    assert resolve("DICT.InitAppID", ctx=Ctx(InitAppID="NA-1")) == ".k-grid tr:has(:text-is('NA-1')) [title='Edit']"


def test_a_row_with_two_cells_is_found_by_both():
    assert resolve("Broome && DICT.p", ctx=Ctx(p="High")) == \
        ".k-grid tr:has(:text-is('Broome')):has(:text-is('High')) [title='Edit']"


def test_and_and_is_only_split_for_a_grid_row_and_quotes_are_escaped():
    assert resolve("Fish && Chips", "button:text-is('{value}')") == "button:text-is('Fish && Chips')"
    assert resolve("O'Brien") == ".k-grid tr:has(:text-is('O\\'Brien')) [title='Edit']"


def test_a_list_ticks_several_rows_one_click_each():
    actions = asyncio.run(dfh.createActionsFromTestData(Ctx(), POM, {"SelectRow": ["NA-1", "NA-2"]}))
    assert [a["locator"] for a in actions] == [".k-grid tr:has(:text-is('NA-1')) label",
                                               ".k-grid tr:has(:text-is('NA-2')) label"]


EDIT = '<td><span title="Edit" id="{}">E</span></td>'
GRID = ('<div class="k-grid"><table>'
        '<tr><td><a> NA-0081-23-140537 </a></td><td>Broome</td><td>&nbsp;High</td>' + EDIT.format("e1") + '</tr>'
        '<tr><td><a> NA-0081-23-136466 </a></td><td>Albany</td><td>&nbsp;High</td>' + EDIT.format("e2") + '</tr>'
        '<tr><td><a> NA-0081-23-1 </a></td><td>Albany</td><td>Low</td>' + EDIT.format("e3") + '</tr>'
        '</table></div>')


async def _clicked(locator: str) -> list[str]:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        await page.set_content(GRID)
        ids = await page.locator(locator).evaluate_all("els => els.map(e => e.id)")
        await browser.close()
        return ids


def test_a_cell_is_matched_whole_so_an_id_that_starts_another_does_not_pick_it():
    assert asyncio.run(_clicked(resolve("NA-0081-23-1"))) == ["e3"]  # not the two ids it begins
    assert asyncio.run(_clicked(resolve("Albany && High"))) == ["e2"]
