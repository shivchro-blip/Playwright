"""Actions that need a saved value fail at once, naming it, when it was never saved."""
import asyncio

import pytest

from utils import executables


class Values(dict):
    def dump(self):
        return dict(self)


def test_fill_from_dictionary():
    action = {"field": "SelectValue", "value": "InitAppID"}
    with pytest.raises(pytest.fail.Exception, match="DICT.InitAppID has no saved value"):
        asyncio.run(executables.fillFromDictionaryAction(None, Values(), action, element=None, target="SelectValue"))


def test_search_refresh():
    class Page:
        def locator(self, selector):
            return self

        def nth(self, index):
            return self

    action = {"value": "DICT.InitAppID", "searchFieldLocator": "#a", "confirmFieldLocator": "#b",
              "searchFieldIndex": 0, "confirmFieldIndex": 0, "retryCount": "8", "hasSearchButton": False}
    with pytest.raises(pytest.fail.Exception, match="DICT.InitAppID has no saved value"):
        asyncio.run(executables.searchRefresh(action, Values(), Page()))
