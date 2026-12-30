import pytest
from guard import APP, IN_TESTS, SILENT, STOP, answer, cases, edit_call, says, write_call

LONG_RETURN = "def f():\n    return late(\n        orders,\n        today,\n    )"
CONFLICT = "<<<<<<< HEAD\nx = 1\n=======\nx = 2\n>>>>>>> branch\n"


@pytest.mark.parametrize(
    ("want", "statement"),
    cases(
        ("a return", STOP, "return late(\n        orders,\n    )"),
        ("a return whose value moved to the next line", STOP, "return (\n        orders\n    )"),
        ("a return of a multi-line string", STOP, 'return """a\n    b"""'),
        ("a return with a comment in it", STOP, "return [  # Oldest first.\n        a,\n    ]"),
        ("one condition of an if", STOP, "if late(\n        orders,\n    ):\n        pass"),
        ("an elif", STOP, "if a:\n        pass\n    elif late(\n        b,\n    ):\n        pass"),
        ("a while", STOP, "while (\n        a\n        and b\n    ):\n        pass"),
        ("a for", STOP, "for a in late(\n        orders,\n    ):\n        pass"),
        ("an async for", STOP, "async for a in late(\n        orders,\n    ):\n        pass"),
        (
            "a for with a long target",
            SILENT,
            "for (\n        a,\n        b,\n    ) in c:\n        pass",
        ),
        ("a value with a name", SILENT, "found = late(\n        orders,\n    )\n    return found"),
        ("a long body under a short if", SILENT, "if a:\n        late(\n            b,\n        )"),
        ("a return with no value", SILENT, "return"),
        ("an if of six operations", STOP, "if not a or a.x != b or c or a.is_old():\n        pass"),
        ("one of five", SILENT, "if a is None or a.x != b or a.is_old():\n        pass"),
        ("a named value of six", SILENT, "old = f(f(f(f(f(f(a))))))\n    return old"),
    ),
)
def test_a_statement_in_a_new_file(want: str, statement: str) -> None:
    assert answer(write_call(APP, f"async def f():\n    {statement}\n")) == want


@pytest.mark.parametrize(
    ("want", "value"),
    cases(
        ("access to a field and an item", SILENT, "a.b[c]"),
        ("a call", STOP, "f(a)"),
        ("an and", STOP, "a and b"),
        ("a comparison", STOP, "a < b"),
        ("a not", STOP, "not a"),
        ("arithmetic", STOP, "a + b"),
        ("a ternary", STOP, "a if b else c"),
        ("a lambda", STOP, "lambda: a"),
        ("a comprehension", STOP, "[a for a in b]"),
    ),
)
def test_what_counts_as_a_sixth_operation(want: str, value: str) -> None:
    assert answer(write_call(APP, f"def f():\n    return f(f(f(f(f({value})))))\n")) == want


@pytest.mark.parametrize(
    "value",
    cases(
        ("a second and", "a and b and c"),
        ("a second comparison in a chain", "a < b < c"),
        ("the if of a comprehension", "[a for a in b if a]"),
    ),
)
def test_each_part_counts_on_its_own(value: str) -> None:
    assert answer(write_call(APP, f"def f():\n    return f(f(f(f({value}))))\n")) == STOP


def test_a_long_return_in_tests_stops() -> None:
    assert answer(write_call(IN_TESTS, LONG_RETURN)) == STOP


@pytest.mark.parametrize(
    ("want", "old", "new", "file"),
    cases(
        ("an edit beside it", SILENT, "x = 1", "x = 2", f"x = 1\n\n\n{LONG_RETURN}"),
        ("its function renamed", SILENT, "def f", "def g", LONG_RETURN),
        ("the same value once more", STOP, "x = 1", LONG_RETURN, f"x = 1\n\n\n{LONG_RETURN}"),
        ("another argument in it", STOP, "today", "yesterday", LONG_RETURN),
        (
            "a merge conflict resolved beside it",
            SILENT,
            CONFLICT,
            "x = 2\n",
            CONFLICT + LONG_RETURN,
        ),
    ),
)
def test_a_file_with_an_old_long_return(want: str, old: str, new: str, file: str) -> None:
    assert answer(edit_call(APP, old, new, file)) == want


def test_a_stop_names_each_value_the_edit_adds() -> None:
    text = says(write_call(APP, f"{LONG_RETURN}\n\n\nfor a in (\n    b\n):\n    pass\n"))
    assert "- `b`\n- `late(orders, today)`" in text
