# The agentic guard's part of each case: the edit it hands the checks, and the answer it gives.
import pytest
from checks import findings
from practice import Edit, Stack

STOP, REMIND, SILENT = "stop", "remind", "silent"
EVERY_PART = Stack(package="app", parts=frozenset({"api", "batch", "database"}))
NO_PART = Stack(package="app", parts=frozenset())

APP = "app/services/case.py"
COMMONS = "commons/case.py"
MIGRATION = "database/versions/abc123_add_x.py"
ROUTER = "app/api/v1/routers/case.py"
TOOL = "app/api/mcp/tools/case.py"
IN_TESTS = "tests/unit/case.py"
TEST_MODULE = "tests/unit/test_case.py"
CONFTEST = "tests/conftest.py"

# A reason in the form the rules give follows the why with one of these per alternative.
TRIED = "Tried the fix the rule gives, but it breaks the callers."


def cases(*rows: tuple[object, ...]) -> list[object]:
    # Each row is one case: its id, then the values its test takes.
    return [pytest.param(*values, id=str(case)) for case, *values in rows]


def edit_call(rel: str, old_string: str, new_string: str, file: str | None = None) -> Edit:
    # An Edit of a file that holds `file`, or exactly old_string.
    on_disk = old_string if file is None else file
    return edit_between(
        rel, on_disk, on_disk.replace(old_string, new_string) if old_string else new_string
    )


def write_call(rel: str, content: str, on_disk: str = "") -> Edit:
    return edit_between(rel, on_disk, content)


def edit_between(rel: str, before: str, after: str) -> Edit:
    # A set difference on trimmed lines, as the guard computes it.
    old, new = before.split("\n"), after.split("\n")
    old_lines, new_lines = {line.strip() for line in old}, {line.strip() for line in new}
    return Edit(
        rel=rel,
        old=old,
        new=new,
        added_at=frozenset(at for at, line in enumerate(new) if line.strip() not in old_lines),
        removed=[line for line in old if line.strip() not in new_lines],
    )


def answer(edit: Edit, stack: Stack = EVERY_PART) -> str:
    levels = {finding.level for finding in findings(edit, stack)}
    return STOP if STOP in levels else REMIND if REMIND in levels else SILENT


def says(edit: Edit, stack: Stack = EVERY_PART) -> str:
    # The text the guard answers with: the stops when there is one, else the reminds.
    found = list(findings(edit, stack))
    stops = [finding.text for finding in found if finding.level == STOP]
    return "\n\n".join(stops) if stops else "\n".join(finding.text for finding in found)
