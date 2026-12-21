"""confirmtext: the text of an element, or the value of a text box (itself, or in a grid cell that shows no text)."""
import asyncio

import pytest
from playwright.async_api import async_playwright, expect

from utils import custom_field_helper, executables

PAGE = """<input id="box" value="Aircraft Permit">
<textarea id="area">Served on premises</textarea>
<table>
 <thead><tr id="head"><th><input type="checkbox"> License Description</th></tr></thead>
 <tbody>
  <tr><td id="editing"><input type="checkbox"><input type="hidden" value="17"><input value="Trucking"></td></tr>
  <tr><td id="labelled">Status: Approved <input value="note"></td></tr>
 </tbody>
</table>"""


async def _confirm(locator: str, contains: str, **options):
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        await page.set_content(PAGE)
        try:
            await executables.confirmTextAction(page, {}, {"contains": contains, **options}, page.locator(locator))
        finally:
            await browser.close()


@pytest.mark.parametrize("locator, contains", [
    ("#box", "Aircraft"),           # part of the value is enough, as for text
    ("#area", "on premises"),
    ("#editing", "Trucking"),       # the text box in the cell, not its tick box or hidden input
    ("#head", "License"),           # a header with a tick box still has its text read
    ("#labelled", "Approved"),
])
def test_text_and_values_are_found(locator, contains):
    asyncio.run(_confirm(locator, contains))


@pytest.mark.parametrize("locator, contains", [("#box", "aircraft PERMIT"), ("#head", "license description")])
def test_case_can_be_ignored(locator, contains):
    asyncio.run(_confirm(locator, contains, caseSensitive=False))


@pytest.mark.parametrize("locator, contains", [("#box", "aircraft"), ("#head", "license"), ("#box", "Trucking")])
def test_case_counts_unless_told_otherwise(locator, contains, monkeypatch):
    monkeypatch.setattr(executables, "expect", _quick_expect())
    failures = []

    async def fail(message):
        failures.append(message)

    async def nothing(*args, **kwargs):
        pass

    monkeypatch.setattr(executables, "addFail", fail)
    monkeypatch.setattr(executables, "addWarn", nothing)
    monkeypatch.setattr(executables, "attach_allure_failure_details", nothing)
    asyncio.run(_confirm(locator, contains))
    assert failures == [f"Unable to confirm text on screen: {contains}"]


def _quick_expect():
    quick = expect.__class__()
    quick.set_options(timeout=50)
    return quick


@pytest.mark.parametrize("value, sensitive", [("title|Permit", True), ("title|Permit|false", False),
                                              ("title|Permit|TRUE", True)])
def test_the_third_part_sets_case_sensitivity(value, sensitive):
    action = asyncio.run(custom_field_helper.customField_ConfirmText_CreateAction({"title": {"locator": "h1"}}, value))
    assert (action["field"], action["contains"], action["caseSensitive"]) == ("title", "Permit", sensitive)
