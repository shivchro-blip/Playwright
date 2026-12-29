"""waitforcontains: fail at once, without reloading, when the saved value it looks for is missing."""
import asyncio

import pytest

from utils import executables


def test_fails_at_once_when_nothing_is_saved():
    action = {"contains": ["DICT.LicenseID"]}
    with pytest.raises(pytest.fail.Exception, match="DICT.LicenseID has no saved value"):
        asyncio.run(executables.waitForContainsAction(action, {}, element=None, page=None))
