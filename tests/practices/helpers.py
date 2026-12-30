import pytest
from practices.main import findings

PASSES: set[str] = set()
COMMENT = {"comment"}
DOCSTRING = {"docstring"}
LOADED_VALUE = {"loaded-value"}
SKIPPED_CHECK = {"skipped-check"}
UNCHECKED_JSON = {"unchecked-json"}

APP = "app/services/case.py"
COMMONS = "commons/case.py"
MIGRATION = "database/versions/abc123_add_x.py"
ROUTER = "app/api/v1/routers/case.py"
TOOL = "app/api/mcp/tools/case.py"
IN_TESTS = "tests/unit/case.py"

TRIED = "Tried the fix the rule gives, but it breaks the callers."


def cases(*rows: tuple[object, ...]) -> list[object]:
    return [pytest.param(*values, id=str(name)) for name, *values in rows]


def broken_rules(path: str, text: str) -> set[str]:
    return {finding.rule.name for finding in findings(path, text)}
