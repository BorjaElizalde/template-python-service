# From the python-service template: change the template, not this copy.
# STOP on a module docstring anywhere but in a migration, whose docstring Alembic shows as the
# revision message. REMIND on every other new docstring, with the bar of its reader.
import ast
import re
from collections.abc import Iterator

from practice import DURABILITY, Edit, Finding, Stack, and_more, short
from source import PythonFile

# The files whose docstrings a reader outside the code reads, by part, with that reader.
OUTSIDE_READERS = {
    "api": [
        (r"api/v1/(routers/.+|responses|core/schemas)|types", "API docs and SDK hover text"),
        (r"api/mcp/(tools/.+|responses)", "the MCP client"),
    ],
    "batch": [(r"batch/main", "--help")],
}
BARE_QUOTE = re.compile(r"\s*[ur]?(\"\"\"|''')\\?\s*$", re.IGNORECASE)
ARGS_SECTION = re.compile(
    r"\s*(args|arguments|parameters|params)\s*:?\s*$|\s*:(param|type)\b", re.IGNORECASE
)
BODIES = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def check(edit: Edit, file: PythonFile, stack: Stack) -> Iterator[Finding]:
    new = [
        (docstring, module) for docstring, module in docstrings(file.tree) if added(edit, docstring)
    ]
    migration = (
        "database" in stack.parts
        and re.fullmatch(r"database/versions/[^/]+\.py", edit.rel) is not None
    )
    modules = [first_line(edit, docstring) for docstring, module in new if module and not migration]
    if modules:
        yield module_stop(modules, stack)
        return
    others = [docstring for docstring, module in new if not module]
    if not others:
        return
    lines = [first_line(edit, docstring) for docstring in others]
    reader = outside_reader(edit.rel, stack)
    if reader is None:
        yield internal_remind(lines)
        return
    mcp_tool = re.fullmatch(rf"{stack.package}/api/mcp/tools/.+\.py", edit.rel) is not None
    with_args = mcp_tool and any(
        ARGS_SECTION.match(line)
        for docstring in others
        for line in edit.new[docstring.lineno - 1 : docstring.end_lineno]
    )
    yield outside_remind(reader, lines, stack, with_args=with_args)


def docstrings(tree: ast.Module) -> list[tuple[ast.Expr, bool]]:
    # Python makes a str literal a docstring when it is the first statement of the module or of a
    # def or class body; b- and f-strings never are. Each comes with whether it is the module's, in
    # the order of the file.
    bodies = [node for node in ast.walk(tree) if isinstance(node, BODIES) and node.body]
    found = [
        (node.body[0], isinstance(node, ast.Module))
        for node in bodies
        if isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
        and isinstance(node.body[0].value.value, str)
    ]
    return sorted(found, key=lambda docstring: docstring[0].lineno)


def added(edit: Edit, docstring: ast.Expr) -> bool:
    # A bare opening quote is often already in the file, so its first line of text counts as well.
    return bool(edit.added & {docstring.lineno - 1, text_start(edit, docstring)})


def text_start(edit: Edit, docstring: ast.Expr) -> int:
    opening = docstring.lineno - 1
    bare = BARE_QUOTE.match(edit.new[opening]) and opening + 1 < len(edit.new)
    return opening + 1 if bare else opening


def first_line(edit: Edit, docstring: ast.Expr) -> str:
    return edit.new[text_start(edit, docstring)]


def outside_reader(rel: str, stack: Stack) -> str | None:
    for part, surfaces in OUTSIDE_READERS.items():
        for files, reader in surfaces:
            if part in stack.parts and re.fullmatch(rf"{stack.package}/({files})\.py", rel):
                return reader
    return None


def module_stop(lines: list[str], stack: Stack) -> Finding:
    bullets = "\n".join(f"- `{short(line)}`" for line in lines)
    migration = (
        ", except a migration's, which Alembic shows as the revision message"
        if "database" in stack.parts
        else ""
    )
    return Finding(
        "stop",
        "Stopped by the practices hook, docstring rule (Docstrings in .claude/rules/). This edit"
        f" adds a module docstring:\n{bullets}\nModules don't get docstrings in this"
        f" codebase{migration}. Remove it. If it held something the code can't show, keep only"
        " that, in the docstring of the function or class it is about or as a one-line comment"
        " where it applies.",
    )


def outside_remind(reader: str, lines: list[str], stack: Stack, *, with_args: bool) -> Finding:
    error_codes = " by their ``ERR_...`` code" if "api" in stack.parts else ""
    args = (
        " On an MCP tool, the Args: section becomes the parameter descriptions in the tool's"
        " schema. Put it last: fastmcp keeps only the text before it as the tool's description."
        if with_args
        else ""
    )
    return Finding(
        "remind",
        "Practices hook, docstring rule (Docstrings in .claude/rules/). This docstring is read"
        f" outside the code ({reader}): `{short(lines[0])}`{and_more(lines)}. Write for that reader"
        " in one to three sentences: what it does for them, what to send, what comes back, and"
        f" which errors come back{error_codes}. No internals (tables, sessions, transactions,"
        " internal steps, other modules, history). A helper in this file has no outside reader, so"
        " the bar for internal code applies to it instead: one or two sentences on why it exists"
        " or how a caller must use it, and only if a clearer name or simpler code can't say it."
        + args,
    )


def internal_remind(lines: list[str]) -> Finding:
    return Finding(
        "remind",
        "Practices hook, docstring rule (Docstrings in .claude/rules/). This edit adds a docstring:"
        f" `{short(lines[0])}`{and_more(lines)}. This codebase prefers code that explains itself."
        " Before keeping it, ask: could a clearer name, a smaller function or a simpler structure"
        " say this instead, without hurting performance or the design? If so, change the code and"
        f" drop the docstring. {DURABILITY} Keep it only if it says why this exists or how a caller"
        " must use it, something a reader can't work out from the code and its name: a contract to"
        " respect, a required order of calls, a side effect to expect. One or two sentences; no"
        " parameters, return values or exceptions; nothing the code already shows; no history.",
    )
