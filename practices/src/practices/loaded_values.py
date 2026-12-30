import ast
from collections.abc import Iterator

from practices.findings import Finding, Rule
from practices.source import PythonFile

MAX_OPERATIONS = 5
LOADED_VALUE = Rule(
    "loaded-value",
    (
        "The condition of this `if` or `while`, what this `for` loops over or the value of this"
        " `return` does not fit on the line of its statement, or does more than"
        f" {MAX_OPERATIONS} operations, such as calls, comparisons, `and`s and `or`s (Code Style in"
        " .claude/rules/). Give it, or the steps to it, a name that says what it is, on the lines"
        " before, and use the name. One that must not run earlier, as in an `elif` or a `while`,"
        " goes in a small function with such a name."
    ),
)


def check(file: PythonFile) -> Iterator[Finding]:
    for node in ast.walk(file.tree):
        match node:
            case ast.If(test=value) | ast.While(test=value) | ast.Return(value=ast.expr() as value):
                line = node.lineno
            case ast.For(target=target, iter=value) | ast.AsyncFor(target=target, iter=value):
                line = target.end_lineno or target.lineno
            case _:
                continue
        if value.end_lineno != line or operations(value) > MAX_OPERATIONS:
            yield file.finding(line, LOADED_VALUE)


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
