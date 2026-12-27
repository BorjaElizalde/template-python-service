# From the python-service template: change the template, not this copy.
import ast
from collections.abc import Iterator

from practice import Edit, Finding, short
from source import PythonFile, added_code


# Whether an except's reason holds is the reader's call, so a new one gets a reminder.
def check(edit: Edit, file: PythonFile) -> Iterator[Finding]:
    if edit.rel.startswith("tests/"):
        return
    added = added_code(edit, (handler.lineno for handler in handlers(file.tree)))
    if not added:
        return
    text = (
        "Practices hook, except rule (Error Handling in .claude/rules/). This edit adds an except:"
        f" `{short(added[0])}`. Errors propagate to the boundary in this codebase. Keep it only if"
        " a one-line comment on the except line, or directly above or below it, says why it earns"
        " its keep: the failure can really happen here (bad user input, a provider or network"
        " error, a race), not a case our own code already rules out (input a model has validated,"
        " a value the database forbids, data another of our services always produces), and the"
        " handler does better than the boundary (a clearer API error, one item failing without"
        " stopping the rest, a fallback that is the intended behaviour). If no such sentence holds,"
        " remove the except and let the error propagate."
    )
    yield Finding("remind", text)


def handlers(tree: ast.Module) -> Iterator[ast.ExceptHandler]:
    return (node for node in ast.walk(tree) if isinstance(node, ast.ExceptHandler))
