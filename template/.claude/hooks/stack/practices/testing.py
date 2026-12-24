# From the python-service template: change the template, not this copy.
import ast
import re
from collections.abc import Iterator

from practice import Edit, Finding, Stack
from source import PythonFile

DATABASE_CHECK = (
    ": a write reads the changed rows through `db_session`, a refused write shows nothing"
    " changed, a read checks the response against the mock data"
)


def check(edit: Edit, new: PythonFile, old: PythonFile | None, stack: Stack) -> Iterator[Finding]:
    if not needs_a_boundary(edit.rel, stack):
        return
    before: set[str] = {test.name for test in tests(old.tree)} if old else set()
    added = [
        test.name
        for test in sorted(tests(new.tree), key=lambda test: test.lineno)
        if test.lineno - 1 in edit.added_at and test.name not in before
    ]
    if not added:
        return
    database = "database" in stack.parts
    data = " with `mock_*`" if database else ""
    check = DATABASE_CHECK if database else ""
    text = (
        f"Practices hook, test rule (in .claude/rules/). This edit adds a test: `{added[0]}`. Check"
        f" it follows the three steps: the case's data built{data}, the boundary called, then the"
        f" check{check}. Never check how the code got there. Keep it only if no existing test can"
        " take the case in its data, and see it fail without the code that handles the case."
    )
    yield Finding("remind", text)


def needs_a_boundary(rel: str, stack: Stack) -> bool:
    # The contract checks are the only tests that need no boundary; adding one is a reviewed change.
    contract_checks = (
        "tests/config_integrity/",
        *(["tests/unit/api/test_openapi.py"] if "api" in stack.parts else []),
        *(["tests/migrations/"] if "database" in stack.parts else []),
    )
    is_test_file = re.fullmatch(r"tests/(.+/)?test_[^/]+\.py", rel) is not None
    return is_test_file and not rel.startswith(contract_checks)


def tests(tree: ast.Module) -> Iterator[ast.FunctionDef | ast.AsyncFunctionDef]:
    functions = (
        node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    )
    return (function for function in functions if function.name.startswith("test_"))
