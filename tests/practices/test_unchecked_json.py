import pytest
from helpers import APP, COMMONS, IN_TESTS, PASSES, UNCHECKED_JSON, broken_rules, cases


@pytest.mark.parametrize(
    ("want", "path", "line"),
    cases(
        ("a field of a web answer", UNCHECKED_JSON, APP, 'total = response.json()["total"]'),
        ("in another top-level folder", UNCHECKED_JSON, COMMONS, "body = response.json()"),
        ("an async client", UNCHECKED_JSON, APP, "body = await response.json(content_type=None)"),
        (
            "at the end of a split call",
            UNCHECKED_JSON,
            APP,
            "body = get(\n        url,\n    ).json()",
        ),
        ("in tests", PASSES, IN_TESTS, "body = response.json()"),
        ("into a model", PASSES, APP, "order = Order.model_validate(response.json())"),
        ("into a type adapter", PASSES, APP, "orders = ORDERS.validate_python(response.json())"),
        (
            "an async client's answer into a model",
            PASSES,
            APP,
            "order = Order.model_validate(await response.json())",
        ),
        (
            "a field of a web answer into a model",
            PASSES,
            APP,
            'order = Order.model_validate(response.json()["order"])',
        ),
        ("a file our own code wrote", PASSES, APP, "manifest = json.loads(path.read_text())"),
        ("a method that takes a value", PASSES, APP, "query = select(func.json(Order.lines))"),
    ),
)
def test_a_line_that_reads_json(want: set[str], path: str, line: str) -> None:
    assert broken_rules(path, f"async def f():\n    {line}\n") == want
