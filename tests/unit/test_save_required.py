"""CUSTOMFIELD_SAVEREQUIRED: a value the test cannot go on without is waited for, and its absence fails the step."""
import asyncio

import pytest
from playwright.async_api import async_playwright

from utils import custom_field_helper, executables

PATTERN = r":\s*([A-Z]{2}-\d{2}-\d{6}-[A-Z])"
VALUE = f"ApplicationID|header|{PATTERN}"


class Saved(dict):
    def set(self, key, value):
        self[key] = value


async def _save(html: str, saved: Saved, locator: str = "#header"):
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        await page.set_content(html)
        try:
            action = await custom_field_helper.customFieldHandler(
                saved, {"header": {"locator": locator}}, "CUSTOMFIELD_SAVEREQUIRED|", VALUE)
            await executables.saveAction(page, saved, action, page.locator(locator))
        finally:
            await browser.close()


@pytest.fixture
def failures(monkeypatch):
    messages = []

    async def fail(message):
        messages.append(message)

    async def nothing(*args, **kwargs):
        pass

    monkeypatch.setattr(executables, "addFail", fail)
    monkeypatch.setattr(executables, "attach_allure_failure_details", nothing)
    return messages


def test_a_value_that_shows_later_and_in_parts_is_saved_whole(failures):
    saved = Saved()
    asyncio.run(_save("""<p id="header">Application ID: pending</p>
<script>
 const h = document.getElementById('header');
 setTimeout(() => h.textContent = 'Application ID: NA-26-', 400);
 setTimeout(() => h.textContent = 'Application ID: NA-26-123456-A', 900);
</script>""", saved))
    assert saved == {"ApplicationID": "NA-26-123456-A"} and not failures


@pytest.mark.parametrize("html, actual", [
    ('<p id="header">Application ID: pending</p>', "actual: 'Application ID: pending'"),
    ('<p id="header">Application ID: 12345</p>', "actual: 'Application ID: 12345'"),
    ("<p>nothing here</p>", "actual: the field could not be read"),
])
def test_a_value_that_never_shows_fails_and_the_earlier_one_is_not_replaced(failures, monkeypatch, html, actual):
    monkeypatch.setattr(executables, "SAVE_REQUIRED_SECONDS", 1)
    saved = Saved(ApplicationID="NA-25-000001-Z")
    asyncio.run(_save(html, saved))
    assert len(failures) == 1 and "'ApplicationID' was not found in 'header'" in failures[0]
    assert actual in failures[0]
    assert saved == {"ApplicationID": "NA-25-000001-Z"}  # untouched: the step has failed, nothing uses it


@pytest.mark.parametrize("value", ["ApplicationID|header", "ApplicationID|header|", "ApplicationID|header|no group"])
def test_it_needs_a_regex_with_a_group(value):
    with pytest.raises(ValueError, match="variable\\|field\\|regex"):
        asyncio.run(custom_field_helper.customField_SaveRequired_CreateAction({"header": {}}, value))
