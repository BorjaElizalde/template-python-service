# From the python-service template: change the template, not this copy.
import ast
import re
from collections.abc import Iterator

from practice import SAY_IT_IN_CODE, Edit, Finding, Stack, and_more, short
from source import PythonFile

API_READERS = [
    (
        r"{package}/api/v1/(routers/.+|responses|types|core/schemas)|[^/]+/types",
        "API docs and SDK hover text",
    ),
    (r"{package}/api/mcp/(tools/.+|responses)", "the MCP client"),
]
CLI_COMMAND = re.compile(r"([\w.]+\.)?(command|group|callback)\b")
ARGS_SECTION = re.compile(
    r"\s*(args|arguments|parameters|params)\s*:?\s*$|\s*:(param|type)\b", re.IGNORECASE
)
Definition = ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef
Documentable = ast.Module | Definition
MCP_ARGS = (
    " On an MCP tool, the Args: section becomes the parameter descriptions in the tool's"
    " schema. Put it last: fastmcp keeps only the text before it as the tool's description."
)


def check(edit: Edit, file: PythonFile, stack: Stack) -> Iterator[Finding]:
    documented = [
        node
        for node in ast.walk(file.tree)
        if isinstance(node, Documentable) and adds_docstring(edit, node)
    ]
    if migration(edit.rel, stack) and file.tree in documented:
        documented.remove(file.tree)
    readers = [outside_reader(node, edit.rel, stack) for node in documented]
    lines = [first_line(edit, node) for node in documented]
    internal = [line for line, reader in zip(lines, readers, strict=True) if reader is None]
    loose = [
        edit.new[string.lineno - 1]
        for string in loose_strings(file.tree)
        if adds_lines(edit, string)
    ]
    if internal or loose:
        yield internal_stop([*internal, *loose])
        return
    if not documented:
        return
    with_args = mcp_tool(edit.rel, stack) and any(args_section(node) for node in documented)
    yield outside_remind(readers[0], lines, stack, with_args=with_args)


def migration(rel: str, stack: Stack) -> bool:
    return (
        "database" in stack.parts and re.fullmatch(r"database/versions/[^/]+\.py", rel) is not None
    )


def mcp_tool(rel: str, stack: Stack) -> bool:
    return (
        "api" in stack.parts
        and re.fullmatch(rf"{stack.package}/api/mcp/tools/.+\.py", rel) is not None
    )


def outside_reader(node: Documentable, rel: str, stack: Stack) -> str | None:
    if isinstance(node, ast.Module):
        return None
    if any(CLI_COMMAND.match(ast.unparse(decorator)) for decorator in node.decorator_list):
        return "--help"
    is_plain_function = not isinstance(node, ast.ClassDef) and not node.decorator_list
    return None if is_plain_function else api_reader(rel, stack)


def api_reader(rel: str, stack: Stack) -> str | None:
    if "api" not in stack.parts:
        return None
    for files, reader in API_READERS:
        if re.fullmatch(rf"({files.format(package=stack.package)})\.py", rel):
            return reader
    return None


def adds_docstring(edit: Edit, node: Documentable) -> bool:
    return ast.get_docstring(node, clean=False) is not None and adds_lines(edit, node.body[0])


def loose_strings(tree: ast.Module) -> list[ast.Expr]:
    first_statements = {
        node.body[0] for node in ast.walk(tree) if isinstance(node, Documentable) and node.body
    }
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
        and node not in first_statements
    ]


def adds_lines(edit: Edit, statement: ast.stmt) -> bool:
    lines = range(statement.lineno - 1, statement.end_lineno or statement.lineno)
    return not edit.added_at.isdisjoint(lines)


def args_section(node: Documentable) -> bool:
    docstring = ast.get_docstring(node) or ""
    return any(ARGS_SECTION.match(line) for line in docstring.splitlines())


def first_line(edit: Edit, node: Documentable) -> str:
    start = node.body[0] if isinstance(node, ast.Module) else node
    return edit.new[start.lineno - 1]


def internal_stop(lines: list[str]) -> Finding:
    bullets = "\n".join(f"- `{short(line)}`" for line in lines)
    text = (
        "Stopped by the practices hook, docstring rule (Docstrings and comments in .claude/rules/)."
        " This edit adds or changes a docstring that no reader outside the code sees, or a string"
        f" that stands alone like one:\n{bullets}\n{SAY_IT_IN_CODE} Don't turn it into a comment or"
        " another string: this hook stops those too. A body left empty gets `pass`, or `...` in a"
        " Protocol or abstract stub."
    )
    return Finding("stop", text)


def outside_remind(
    reader: str | None, lines: list[str], stack: Stack, *, with_args: bool
) -> Finding:
    error_codes = " by their ``ERR_...`` code" if "api" in stack.parts else ""
    text = (
        "Practices hook, docstring rule (Docstrings and comments in .claude/rules/). This docstring"
        f" is read outside the code ({reader}): `{short(lines[0])}`{and_more(lines)}. Write for"
        " that reader in one to three sentences: what it does for them, what to send, what comes"
        f" back, and which errors come back{error_codes}. No internals (tables, sessions,"
        " transactions, internal steps, other modules, history)."
    )
    return Finding("remind", text + (MCP_ARGS if with_args else ""))
