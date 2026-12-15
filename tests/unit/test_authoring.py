from types import SimpleNamespace as NS

import pytest

from webapp.services import authoring as a
from webapp.services.json_files import ConflictError, write_json
from webapp.services.pom_service import PomService
from webapp.services.test_case_service import TestCaseService as Cases


def test_catalog_and_tag_preview(tmp_path):
    pom = PomService(tmp_path, tmp_path)
    svc = NS(pom=pom, settings=NS(workspace=tmp_path), tests=Cases(tmp_path, pom))
    fields = {"first": {"type": "text", "locator": "#q"}, "next": {"type": "keyboard", "locator": "#q"}}
    write_json(tmp_path / "Pages/A/Home.json", {"fields": fields}, None)
    path = svc.tests.suite_dir("A") / "tests.json"
    data = {"testCases": [{"testCaseID": "X", "system": "A", "tags": ["smoke"],
                           "steps": [{"screen": "Home", "formData": {"first": "x"}}]}]}
    write_json(path, data, None)
    rows = a.catalog(svc, "A")
    assert len(rows) == 2 and rows[0]["uses"] == {"X"}
    assert all("different behavior" in row["duplicate"] for row in rows)
    plan = a.bulk_preview(svc, "A", "tests.json", [0], ["new"], [])
    assert svc.tests.load_file("A", "tests.json")[0] == data
    a.save_bulk(svc, "A", "tests.json", plan)
    with pytest.raises(ConflictError):
        a.save_bulk(svc, "A", "tests.json", plan)
