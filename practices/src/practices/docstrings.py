import ast
import re
from collections.abc import Iterator

from practices.findings import SAY_IT_IN_CODE, Finding, Rule
from practices.source import PythonFile

DOCSTRING = Rule(
    "docstring",
    (
        "This is a docstring that no reader outside the code sees, or a string that stands alone"
        f" like one (Docstrings and comments in .claude/rules/). {SAY_IT_IN_CODE} Don't turn it"
        " into a comment or another string: those fail too. A body left empty gets `pass`, or"
        " `...` in a Protocol or abstract stub."
    ),
)
MIGRATION = re.compile(r"database/versions/[^/]+\.py")
READ_BY_API_OR_MCP_CLIENTS = re.compile(
    r"[^/]+/(types|api/v1/(routers/.+|responses|types|core/schemas)|api/mcp/(tools/.+|responses))\.py"
)
CLI_COMMAND = re.compile(r"([\w.]+\.)?(command|group|callback)\b")
Documentable = ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef


def check(file: PythonFile) -> Iterator[Finding]:
    nodes = list(ast.walk(file.tree))
    read_outside = {
        node.body[0]
        for node in nodes
        if isinstance(node, Documentable) and node.body and has_outside_reader(node, file.path)
    }
    for node in nodes:
        match node:
            case ast.Expr(value=ast.Constant(value=str())) if node not in read_outside:
                yield file.finding(node.lineno, DOCSTRING)
            case _:
                pass


def has_outside_reader(node: Documentable, path: str) -> bool:
    if isinstance(node, ast.Module):
        return MIGRATION.fullmatch(path) is not None
    if any(CLI_COMMAND.match(ast.unparse(decorator)) for decorator in node.decorator_list):
        return True
    is_helper = not isinstance(node, ast.ClassDef) and not node.decorator_list
    return not is_helper and READ_BY_API_OR_MCP_CLIENTS.fullmatch(path) is not None
