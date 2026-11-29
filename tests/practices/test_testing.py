import pytest
from guard import (
    EVERY_PART,
    IN_TESTS,
    NO_PART,
    REMIND,
    SILENT,
    TEST_MODULE,
    answer,
    cases,
    edit_call,
    says,
    write_call,
)
from practice import Stack

DIRECT = 'def test_x():\n    assert sanitize("a ") == "a"'
BATCH = Stack(package="app", parts=frozenset({"batch"}))
DATABASE = Stack(package="app", parts=frozenset({"database"}))


@pytest.mark.parametrize(
    "content",
    cases(
        ("a test that calls a helper directly", DIRECT),
        (
            "a test through an endpoint",
            'def test_x(client):\n    assert client.get("/x").status_code == 200\n',
        ),
        (
            "a test in a class",
            'class TestX:\n    def test_y(self):\n        assert sanitize("a") == "a"\n',
        ),
        (
            "signature on its own lines",
            (
                "def test_x(\n    monkeypatch,\n    user,\n):\n"
                '    assert call_tool(monkeypatch, user.id, "x") == []\n'
            ),
        ),
    ),
)
def test_a_new_test_in_any_shape_reminds(content: str) -> None:
    assert answer(write_call(TEST_MODULE, content), EVERY_PART) == REMIND


@pytest.mark.parametrize(
    ("want", "rel", "stack"),
    cases(
        (
            "a contract-like file outside tests/contracts",
            REMIND,
            "tests/unit/api/test_openapi.py",
            EVERY_PART,
        ),
        ("no part: a test", REMIND, TEST_MODULE, NO_PART),
        (
            "batch: a migration test is no contract check",
            REMIND,
            "tests/migrations/test_case.py",
            BATCH,
        ),
        ("contract check: migration test", SILENT, "tests/migrations/test_case.py", EVERY_PART),
        (
            "contract check: shipped config",
            SILENT,
            "tests/config_integrity/test_case.py",
            EVERY_PART,
        ),
        ("test-like name outside a test file", SILENT, IN_TESTS, EVERY_PART),
    ),
)
def test_where_a_new_test_reminds(want: str, rel: str, stack: Stack) -> None:
    assert answer(write_call(rel, DIRECT), stack) == want


@pytest.mark.parametrize(
    ("rel", "content"),
    cases(
        (
            "contract check: the OpenAPI document",
            "tests/contracts/test_openapi.py",
            'def test_x():\n    assert app.openapi()["paths"]\n',
        ),
        ("new helper in a test file", TEST_MODULE, 'def _rows():\n    return sanitize("a")\n'),
    ),
)
def test_a_contract_check_or_a_new_helper_is_silent(rel: str, content: str) -> None:
    assert answer(write_call(rel, content), EVERY_PART) == SILENT


@pytest.mark.parametrize(
    ("want", "old", "new"),
    cases(
        (
            "a new test beside an old one",
            REMIND,
            'def test_x(client):\n    client.get("/x")',
            (
                'def test_x(client):\n    client.get("/x")\n\n\n'
                'def test_y():\n    assert sanitize("a") == "a"'
            ),
        ),
        ("old test edited", SILENT, DIRECT, 'def test_x():\n    assert sanitize("b ") == "b"'),
        (
            "old test gains a fixture",
            SILENT,
            DIRECT,
            'def test_x(monkeypatch):\n    assert sanitize("a ") == "a"',
        ),
        (
            "old test moved into a class",
            SILENT,
            DIRECT,
            'class TestX:\n    def test_x(self):\n        assert sanitize("a ") == "a"',
        ),
    ),
)
def test_an_edit_reminds_only_when_it_adds_a_test(want: str, old: str, new: str) -> None:
    assert answer(edit_call(TEST_MODULE, old, new), EVERY_PART) == want


def test_reminder_names_the_database_helpers_in_a_project_with_a_database() -> None:
    assert "with `mock_*`" in says(write_call(TEST_MODULE, DIRECT), DATABASE)


def test_reminder_names_no_database_helper_in_a_project_without_one() -> None:
    assert "mock_" not in says(write_call(TEST_MODULE, DIRECT), NO_PART)
