import pytest
from helpers import APP, IN_TESTS, LOADED_VALUE, PASSES, broken_rules, cases


@pytest.mark.parametrize(
    ("want", "statement"),
    cases(
        ("a return", LOADED_VALUE, "return late(\n        orders,\n    )"),
        ("a return whose value starts a line below", LOADED_VALUE, "return (\n        a\n    )"),
        ("a return of a multi-line string", LOADED_VALUE, 'return """a\n    b"""'),
        ("an if", LOADED_VALUE, "if late(\n        orders,\n    ):\n        pass"),
        (
            "an elif",
            LOADED_VALUE,
            "if a:\n        pass\n    elif late(\n        b,\n    ):\n        pass",
        ),
        ("a while", LOADED_VALUE, "while (\n        a\n        and b\n    ):\n        pass"),
        ("a for", LOADED_VALUE, "for a in late(\n        orders,\n    ):\n        pass"),
        (
            "an async for",
            LOADED_VALUE,
            "async for a in late(\n        orders,\n    ):\n        pass",
        ),
        (
            "a for with a long target",
            PASSES,
            "for (\n        a,\n        b,\n    ) in c:\n        pass",
        ),
        ("a value with a name", PASSES, "found = late(\n        orders,\n    )\n    return found"),
        ("a long body under a short if", PASSES, "if a:\n        late(\n            b,\n        )"),
        ("a return with no value", PASSES, "return"),
        ("six operations", LOADED_VALUE, "if not a or a.x != b or c or a.is_old():\n        pass"),
        ("five operations", PASSES, "if a is None or a.x != b or a.is_old():\n        pass"),
        ("a named value of six", PASSES, "old = f(f(f(f(f(f(a))))))\n    return old"),
    ),
)
def test_the_value_of_a_statement(want: set[str], statement: str) -> None:
    assert broken_rules(APP, f"async def f():\n    {statement}\n") == want


@pytest.mark.parametrize(
    ("want", "value"),
    cases(
        ("access to a field and an item", PASSES, "a.b[c]"),
        ("a call", LOADED_VALUE, "f(a)"),
        ("an and", LOADED_VALUE, "a and b"),
        ("a comparison", LOADED_VALUE, "a < b"),
        ("a not", LOADED_VALUE, "not a"),
        ("arithmetic", LOADED_VALUE, "a + b"),
        ("a ternary", LOADED_VALUE, "a if b else c"),
        ("a lambda", LOADED_VALUE, "lambda: a"),
        ("a comprehension", LOADED_VALUE, "[a for a in b]"),
    ),
)
def test_what_counts_as_a_sixth_operation(want: set[str], value: str) -> None:
    assert broken_rules(APP, f"def f():\n    return f(f(f(f(f({value})))))\n") == want


@pytest.mark.parametrize(
    "value",
    cases(
        ("a second and", "a and b and c"),
        ("a second comparison in a chain", "a < b < c"),
        ("the if of a comprehension", "[a for a in b if a]"),
    ),
)
def test_each_part_counts_on_its_own(value: str) -> None:
    assert broken_rules(APP, f"def f():\n    return f(f(f(f({value}))))\n") == LOADED_VALUE


def test_a_long_return_in_tests_fails() -> None:
    assert broken_rules(IN_TESTS, "def f():\n    return late(\n        a,\n    )") == LOADED_VALUE
