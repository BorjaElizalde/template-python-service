# From the python-service template: change the template, not this copy.
import ast
import re
from collections.abc import Iterator

from practice import Edit, Finding, Stack, and_more, reason_form, short
from source import PythonFile, comment_block_above, comments_above, plain_comment

# The API's files whose docstrings a reader outside the code reads, with that reader. Its models can
# take their enums from the types.py of any top-level package.
API_READERS = [
    (
        r"{package}/api/v1/(routers/.+|responses|types|core/schemas)|[^/]+/types",
        "API docs and SDK hover text",
    ),
    (r"{package}/api/mcp/(tools/.+|responses)", "the MCP client"),
]
# The decorator of a click or typer command, such as `click.command()` or `cli.group("jobs")`, or
# of a typer app's callback.
COMMAND = re.compile(r"([\w.]+\.)?(command|group|callback)\b")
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
    nodes = [node for node in ast.walk(file.tree) if isinstance(node, Documentable)]
    if migration(edit.rel, stack):
        nodes.remove(file.tree)
    readers = {node: outside_reader(node, edit.rel, stack) for node in nodes}
    stopped = [
        node
        for node, reader in readers.items()
        if reader is None and (adds_docstring(edit, node) or adds_comment_above(edit, file, node))
    ]
    if stopped:
        yield internal_stop([first_line(edit, node) for node in stopped])
        return
    documented = [node for node in nodes if adds_docstring(edit, node)]
    if not documented:
        return
    with_args = mcp_tool(edit.rel, stack) and any(args_section(node) for node in documented)
    lines = [first_line(edit, node) for node in documented]
    yield outside_remind(readers[documented[0]], lines, stack, with_args=with_args)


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
    if any(COMMAND.match(ast.unparse(decorator)) for decorator in node.decorator_list):
        return "--help"
    # An endpoint or an MCP tool is known by its decorator: a plain function there is a helper.
    if isinstance(node, ast.ClassDef) or node.decorator_list:
        return api_reader(rel, stack)
    return None


def api_reader(rel: str, stack: Stack) -> str | None:
    if "api" not in stack.parts:
        return None
    for files, reader in API_READERS:
        if re.fullmatch(rf"({files.format(package=stack.package)})\.py", rel):
            return reader
    return None


def adds_docstring(edit: Edit, node: Documentable) -> bool:
    if ast.get_docstring(node, clean=False) is None:
        return False
    docstring = node.body[0]
    lines = range(docstring.lineno - 1, docstring.end_lineno or docstring.lineno)
    return not edit.added_at.isdisjoint(lines)


def adds_comment_above(edit: Edit, file: PythonFile, node: Documentable) -> bool:
    if isinstance(node, ast.Module):
        return False
    top, *below = (*node.decorator_list, node)
    if adds_prose_above(edit, file, top) and not opens_a_body(node, file.tree):
        return True
    return any(adds_prose_above(edit, file, part) for part in below)


def adds_prose_above(edit: Edit, file: PythonFile, part: ast.expr | Definition) -> bool:
    at = part.lineno - 1
    block = comment_block_above(edit.new, at, file.comments)
    added = any(line in edit.added_at and plain_comment(file.comments[line]) for line in block)
    return added and not reason_form(comments_above(edit.new, at, file.comments))


def opens_a_body(definition: Definition, tree: ast.Module) -> bool:
    # A comment above the first method opens the class's body, where the class's own contract goes.
    return any(
        isinstance(node, Definition) and node.body[0] is definition for node in ast.walk(tree)
    )


def args_section(node: Documentable) -> bool:
    docstring = ast.get_docstring(node) or ""
    return any(ARGS_SECTION.match(line) for line in docstring.splitlines())


def first_line(edit: Edit, node: Documentable) -> str:
    start = node.body[0] if isinstance(node, ast.Module) else node
    return edit.new[start.lineno - 1]


def internal_stop(lines: list[str]) -> Finding:
    bullets = "\n".join(f"- `{short(line)}`" for line in lines)
    text = (
        "Stopped by the practices hook, docstring rule (Docstrings in .claude/rules/). This edit"
        " adds or changes a docstring that no reader outside the code sees, or a comment directly"
        f" above a definition, which is a docstring in all but name:\n{bullets}\nInternal code has"
        " neither, except a skipped check and its reason above a definition. Remove the whole text,"
        " an old docstring too. Where the names, the types and the structure don't say it, change"
        " them. Keep only what the code can't show, such as a contract callers must respect, as a"
        " one-line comment in the body, beside the line it is about. A body left empty gets `pass`,"
        " or `...` in a Protocol or abstract stub."
    )
    return Finding("stop", text)


def outside_remind(
    reader: str | None, lines: list[str], stack: Stack, *, with_args: bool
) -> Finding:
    error_codes = " by their ``ERR_...`` code" if "api" in stack.parts else ""
    text = (
        "Practices hook, docstring rule (Docstrings in .claude/rules/). This docstring is read"
        f" outside the code ({reader}): `{short(lines[0])}`{and_more(lines)}. Write for that reader"
        " in one to three sentences: what it does for them, what to send, what comes back, and"
        f" which errors come back{error_codes}. No internals (tables, sessions, transactions,"
        " internal steps, other modules, history)."
    )
    return Finding("remind", text + (MCP_ARGS if with_args else ""))
