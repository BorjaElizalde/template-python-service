import pytest
from guard import EVERY_PART, NO_PART, REMIND, SILENT, TEST, UNIT, answer, edit, says, write
from practice import Edit, Stack

DIRECT = 'def test_x():\n    assert sanitize("a ") == "a"'
BATCH = Stack(package="app", parts=frozenset({"batch"}))
DATABASE = Stack(package="app", parts=frozenset({"database"}))


@pytest.mark.parametrize(
    ("want", "change", "stack"),
    [
        pytest.param(
            REMIND, write(UNIT, DIRECT), EVERY_PART, id="a test that calls a helper directly"
        ),
        pytest.param(
            REMIND,
            write(UNIT, 'def test_x(client):\n    assert client.get("/x").status_code == 200\n'),
            EVERY_PART,
            id="a test through an endpoint",
        ),
        pytest.param(
            REMIND,
            write(
                UNIT, 'class TestX:\n    def test_y(self):\n        assert sanitize("a") == "a"\n'
            ),
            EVERY_PART,
            id="a test in a class",
        ),
        pytest.param(
            REMIND,
            edit(
                UNIT,
                'def test_x(client):\n    client.get("/x")',
                'def test_x(client):\n    client.get("/x")\n\n\ndef test_y():\n    assert sanitize("a") == "a"',
            ),
            EVERY_PART,
            id="a new test beside an old one",
        ),
        pytest.param(
            REMIND,
            write(
                UNIT,
                'def test_x(\n    monkeypatch,\n    user,\n):\n    assert call_tool(monkeypatch, user.id, "x") == []\n',
            ),
            EVERY_PART,
            id="signature on its own lines",
        ),
        pytest.param(
            REMIND,
            write("tests/unit/api/test_openapi.py", DIRECT),
            EVERY_PART,
            id="a contract-like file outside tests/contracts",
        ),
        pytest.param(REMIND, write(UNIT, DIRECT), NO_PART, id="no part: a test"),
        pytest.param(
            REMIND,
            write("tests/migrations/test_case.py", DIRECT),
            BATCH,
            id="batch: a migration test is no contract check",
        ),
        pytest.param(
            SILENT,
            write("tests/migrations/test_case.py", DIRECT),
            EVERY_PART,
            id="contract check: migration test",
        ),
        pytest.param(
            SILENT,
            write("tests/config_integrity/test_case.py", DIRECT),
            EVERY_PART,
            id="contract check: shipped config",
        ),
        pytest.param(
            SILENT,
            write(
                "tests/contracts/test_openapi.py",
                'def test_x():\n    assert app.openapi()["paths"]\n',
            ),
            EVERY_PART,
            id="contract check: the OpenAPI document",
        ),
        pytest.param(
            SILENT, write(TEST, DIRECT), EVERY_PART, id="test-like name outside a test file"
        ),
        pytest.param(
            SILENT,
            write(UNIT, 'def _rows():\n    return sanitize("a")\n'),
            EVERY_PART,
            id="new helper in a test file",
        ),
        pytest.param(
            SILENT,
            edit(UNIT, DIRECT, 'def test_x():\n    assert sanitize("b ") == "b"'),
            EVERY_PART,
            id="old test edited",
        ),
        pytest.param(
            SILENT,
            edit(UNIT, DIRECT, 'def test_x(monkeypatch):\n    assert sanitize("a ") == "a"'),
            EVERY_PART,
            id="old test gains a fixture",
        ),
        pytest.param(
            SILENT,
            edit(
                UNIT,
                DIRECT,
                'class TestX:\n    def test_x(self):\n        assert sanitize("a ") == "a"',
            ),
            EVERY_PART,
            id="old test moved into a class",
        ),
    ],
)
def test_answer(want: str, change: Edit, stack: Stack) -> None:
    assert answer(change, stack) == want


def test_reminder_names_the_database_helpers_in_a_project_with_a_database() -> None:
    assert "with `mock_*`" in says(write(UNIT, DIRECT), DATABASE)


def test_reminder_names_no_database_helper_in_a_project_without_one() -> None:
    assert "mock_" not in says(write(UNIT, DIRECT), NO_PART)
