# From the python-service template: change the template, not this copy.
# REMIND: a new log call. Where a log belongs is judgment no linter makes, so the question comes at
# the moment one is written.
import ast
from collections.abc import Iterator

from practice import Edit, Finding, short
from source import PythonFile, added_code

LEVELS = ("debug", "info", "warning", "error", "exception", "critical")
METHODS = frozenset([*LEVELS, *(f"a{level}" for level in LEVELS)])


def check(edit: Edit, file: PythonFile) -> Iterator[Finding]:
    if edit.rel.startswith("tests/"):
        return
    added = added_code(edit, log_calls(file.tree))
    if not added:
        return
    yield Finding(
        "remind",
        "Practices hook, logging rule (Logging in .claude/rules/). This edit adds a log call:"
        f" `{short(added[0])}`. This codebase logs only where an operator would act, and every"
        " line costs money in the log store. Keep it only if it fires once per event an operator"
        " would act on (a request's outcome, a batch run, a failure), never per data item, and"
        " only if that outcome isn't already saved in the database or returned to the caller.",
    )


def log_calls(tree: ast.Module) -> Iterator[ast.Call]:
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in METHODS
            and logger_name(node.func.value) in ("log", "logger")
        ):
            yield node


def logger_name(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""
