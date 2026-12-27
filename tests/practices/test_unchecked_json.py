import pytest
from guard import APP, COMMONS, IN_TESTS, SILENT, STOP, answer, cases, edit_call, says

BODY = "async def f():\n    y = f()"
SPLIT_CALL = "def f():\n    answer = httpx.get(\n        url,\n    )"
CONFLICT = "<<<<<<< HEAD\nx = 1\n=======\nx = 2\n>>>>>>> branch\n"


@pytest.mark.parametrize(
    ("want", "rel", "line"),
    cases(
        ("a field of a web answer", STOP, APP, 'total = response.json()["total"]'),
        ("a web answer in another top-level folder", STOP, COMMONS, "body = response.json()"),
        ("an async client's answer", STOP, APP, "body = await response.json(content_type=None)"),
        ("a web answer in tests", SILENT, IN_TESTS, "body = response.json()"),
        ("into a model", SILENT, APP, "order = Order.model_validate(response.json())"),
        ("into a type adapter", SILENT, APP, "orders = ORDERS.validate_python(response.json())"),
        (
            "an async client's answer into a model",
            SILENT,
            APP,
            "order = Order.model_validate(await response.json())",
        ),
        (
            "a field of a web answer into a model",
            SILENT,
            APP,
            'order = Order.model_validate(response.json()["order"])',
        ),
        ("a file our own code wrote", SILENT, APP, "manifest = json.loads(path.read_text())"),
        ("a method that takes a value", SILENT, APP, "query = select(func.json(Order.lines))"),
    ),
)
def test_a_line_added_to_a_function(want: str, rel: str, line: str) -> None:
    assert answer(edit_call(rel, "    y = f()", f"    y = f()\n    {line}", BODY)) == want


@pytest.mark.parametrize(
    ("want", "old", "new", "file"),
    cases(
        ("a read added to the end of an old split call", STOP, "    )", "    ).json()", SPLIT_CALL),
        (
            "a second split read, whose last line the file already has",
            STOP,
            "answer = ",
            "other = httpx.get(\n        other_url,\n    ).json()\n    answer = ",
            f"{SPLIT_CALL}.json()",
        ),
        (
            "the model taken away from around an old read",
            STOP,
            "Order.model_validate(",
            "dict(",
            "order = Order.model_validate(\n    response.json()\n)",
        ),
        (
            "a new name on the first line of an old split read",
            SILENT,
            "answer",
            "body",
            f"{SPLIT_CALL}.json()",
        ),
        (
            "an old read re-indented",
            SILENT,
            "if a:\n    body = response.json()",
            "body = response.json()",
            None,
        ),
        (
            "a merge conflict resolved beside an old read",
            SILENT,
            CONFLICT,
            "x = 2\n",
            f"{CONFLICT}body = response.json()",
        ),
    ),
)
def test_an_old_call_that_the_edit_changes(want: str, old: str, new: str, file: str | None) -> None:
    assert answer(edit_call(APP, old, new, file)) == want


def test_a_stop_names_each_read_the_edit_adds() -> None:
    reads = "    order = first.json()\n    lines = second.json()"
    text = says(edit_call(APP, "    y = f()", reads, BODY))
    assert "- `order = first.json()`\n- `lines = second.json()`" in text
