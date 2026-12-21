"""A POM "fullpath" must be a full URL: anything else fails the step with a message that names the screen."""
import asyncio

import pytest

from pages.dynamic_page import DynamicPage, is_full_url


class Page:
    def __init__(self):
        self.opened = []

    async def goto(self, url, wait_until=None):
        self.opened.append(url)

    async def wait_for_url(self, url):
        pass


def navigate(config):
    page = Page()
    asyncio.run(DynamicPage(page, "dashboardPage", config, None).navigate("https://base.example/"))
    return page.opened


@pytest.mark.parametrize("value", ["https://about.example/", "http://localhost:8080/x", "file:///tmp/a.html",
                                   "about:blank"])
def test_full_urls_are_accepted(value):
    assert is_full_url(value)
    assert navigate({"fullpath": value}) == [value]


@pytest.mark.parametrize("value", ["SlaDashboardPageFullPath", "/app/dashboard", "www.example.org", "", None, 5])
def test_anything_else_is_not_a_full_url(value):
    assert not is_full_url(value)


def test_a_placeholder_fullpath_fails_the_step_with_a_clear_message():
    with pytest.raises(pytest.fail.Exception) as info:
        navigate({"fullpath": "SlaDashboardPageFullPath"})
    assert "dashboardPage" in str(info.value) and "not a full URL" in str(info.value)


def test_no_path_and_a_path_still_work():
    assert navigate({}) == []
    assert navigate({"path": "app/home"}) == ["https://base.example/app/home"]
