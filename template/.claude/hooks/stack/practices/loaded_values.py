# From the python-service template: change the template, not this copy.
import ast
from collections import Counter
from collections.abc import Iterator

from practice import Finding, short
from source import PythonFile

MAX_OPERATIONS = 5


def check(new: PythonFile, old: PythonFile | None) -> Iterator[Finding]:
    # With no parsed file to compare with, as after a merge conflict, /gate judges the whole branch.
    if old is None:
        return
    added = Counter(loaded_values(new.tree)) - Counter(loaded_values(old.tree))
    if not added:
        return
    values = "\n".join(f"- `{short(value)}`" for value in added)
    text = (
        "Stopped by the practices hook, loaded-value rule (Code Style in .claude/rules/). This edit"
        " adds an `if` or `while` condition, a `for` iterable or a `return` value that does not"
        f" fit on the line of its statement or does more than {MAX_OPERATIONS} operations, such as"
        f" calls, comparisons, `and`s and `or`s:\n{values}\n"
        "Give it, or the steps to it, a name that says what it is, on the lines before, and use the"
        " name. One that must not run earlier, as in an `elif` or a `while`, goes in a small"
        " function with such a name."
    )
    yield Finding("stop", text)


def loaded_values(tree: ast.Module) -> Iterator[str]:
    for node in ast.walk(tree):
        match node:
            case ast.If(test=value) | ast.While(test=value) | ast.Return(value=ast.expr() as value):
                line = node.lineno
            case ast.For(target=target, iter=value) | ast.AsyncFor(target=target, iter=value):
                line = target.end_lineno
            case _:
                continue
        if value.end_lineno != line or operations(value) > MAX_OPERATIONS:
            yield ast.unparse(value)


def operations(value: ast.expr) -> int:
    return sum(operations_of(node) for node in ast.walk(value))


def operations_of(node: ast.AST) -> int:
    match node:
        case ast.BoolOp(values=values):
            return len(values) - 1
        case ast.Compare(ops=ops):
            return len(ops)
        case ast.comprehension(ifs=ifs):
            return 1 + len(ifs)
        case ast.UnaryOp(op=ast.Not()) | ast.BinOp() | ast.Call() | ast.IfExp() | ast.Lambda():
            return 1
        case _:
            return 0
