# From the python-service template: change the template, not this copy.
# make lint-check runs this on the project's Python files. It fails each function defined inside
# another, which no ruff rule reports.
import ast
import sys
from collections.abc import Iterator
from pathlib import Path


def nested_functions(file: str) -> list[str]:
    tree = ast.parse(Path(file).read_bytes(), file)
    nested = {
        inner for outer in functions(tree) for inner in functions(outer) if inner is not outer
    }
    return [
        f"{file}:{function.lineno}: `{function.name}` is defined inside another function"
        for function in sorted(nested, key=lambda function: function.lineno)
    ]


def functions(tree: ast.AST) -> Iterator[ast.FunctionDef | ast.AsyncFunctionDef]:
    return (
        node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    )


found = [line for file in sys.argv[1:] for line in nested_functions(file)]
if found:
    sys.exit("\n".join([*found, "Define each at module level (Code Style in .claude/rules/)."]))
