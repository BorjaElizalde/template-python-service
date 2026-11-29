# From the python-service template: change the template, not this copy.
# STOP: a skipped check, a suppression such as a noqa comment, without its rule code, or without a
# reason in the form the rules give. The hook checks the form; review judges whether the reason
# holds. Each form below puts the reason where its tool still reads the directive.
import ast
import re
from collections.abc import Iterator

from practice import Edit, Finding, reason_form, reason_steps, short
from source import PythonFile, comments_above

SKIP_MARKS = ("pytest.mark.skip", "pytest.mark.skipif", "pytest.mark.xfail")
MARK_FORM = (
    'reason="<the outside condition that makes this test impossible here>", and the Tried'
    " sentences in a comment"
)
SKIP_FORM = (
    'pytest.skip("<the outside condition that makes this test impossible here>"), and the Tried'
    " sentences in a comment"
)
FILTER_FORM = "<the line that sets the filter>  # <reason>"


def check(edit: Edit, file: PythonFile) -> Iterator[Finding]:
    unreasoned = sorted([*comment_skips(edit, file), *code_skips(edit, file)])
    if not unreasoned:
        return
    yield Finding(
        "stop",
        "Stopped by the practices hook, skipped-checks rule (in .claude/rules/). This edit skips a"
        " check without a reason in the required form.\n"
        + reason_steps("skipping the check", "the skipped check")
        + "The reason goes after the directive and its rule code, on the same line. When that line"
        " would pass 100 columns, it goes on the comment lines directly above, and the line keeps"
        " only the directive. `# fmt: off` and `# pyright:` file directives must stand alone, so"
        " their reason always goes above.\n"
        + "\n".join(
            f"- `{short(edit.new[at])}`\n  Write it in this form: {form}" for at, form in unreasoned
        ),
    )


def comment_skips(edit: Edit, file: PythonFile) -> Iterator[tuple[int, str]]:
    for at in sorted(edit.added & file.comments.keys()):
        comment = file.comments[at]
        stands_alone = edit.new[at].lstrip().startswith("#")
        form = comment_form(
            comment, comments_above(edit.new, at, file.comments), stands_alone=stands_alone
        )
        if form:
            yield at, form


def comment_form(comment: str, above: str, *, stands_alone: bool) -> str | None:
    # The form to show for a skip in the comment that lacks its code or reason, or that its tool
    # does not read; None for a comment that skips nothing, or a skip in the form.
    def found(directive: str) -> bool:
        return re.search(directive, comment, re.IGNORECASE) is not None

    def given(directive: str) -> bool:
        # The comment holds the directive, and the text after it or the comment lines above hold
        # the reason.
        match = re.search(directive + "(?P<reason>.*)$", comment, re.IGNORECASE)
        return match is not None and (reason_form(match["reason"]) or reason_form(above))

    if found(r"#\s*(ruff:\s*)?noqa\b"):
        if given(r"#\s*(ruff:\s*)?noqa:\s*[a-z]+[0-9]+(\s*,\s*[a-z]+[0-9]+)*"):
            return None
        return "# noqa: <rule code> <reason>"
    if found(r"#\s*type:\s*ignore\b"):
        return (
            "# pyright: ignore[<rule name>] <reason>  (basedpyright's recommended mode does not"
            " read # type: ignore)"
        )
    if found(r"#\s*pyright:\s*ignore\b"):
        return (
            None
            if given(r"pyright:\s*ignore\[[^\]]+\]")
            else "# pyright: ignore[<rule name>] <reason>"
        )
    if stands_alone and found(r"^#\s*pyright:"):
        return (
            None
            if reason_form(above)
            else "<reason> on the comment lines above the # pyright: directive"
        )
    if found(r"#\s*nosec\b"):
        return None if given(r"nosec\s+b[0-9]+(\s*,\s*b[0-9]+)*") else "# nosec <test ID> <reason>"
    if found(r"#\s*pragma:?\s*no\s*cover"):
        return None if given(r"no\s*cover") else "# pragma: no cover <reason>"
    if found(r"#\s*fmt:\s*skip\b"):
        if given(r"fmt:\s*skip\s*(#|$)"):
            return None
        return "# fmt: skip  # <reason>  (the second # is required)"
    if found(r"#\s*fmt:\s*off\b"):
        if stands_alone and found(r"^#\s*fmt:\s*off\s*$") and reason_form(above):
            return None
        return "<reason> on the comment lines above; # fmt: off must stand alone"
    if found(r"#.*jscpd:ignore-start"):
        if given("jscpd:ignore-start"):
            return None
        return "# jscpd:ignore-start <reason>, and # jscpd:ignore-end after the copy"
    return None


def code_skips(edit: Edit, file: PythonFile) -> Iterator[tuple[int, str]]:
    # A pytest skip or warning filter is judged when the edit adds one of its lines, so a call that
    # ruff format split over several lines is read whole. Its reason is the reason it gives in the
    # call, if any, with the comments on its lines, or the comment lines directly above it.
    for node, why, form in pytest_skips(file.tree):
        lines = range(node.lineno - 1, node.end_lineno or node.lineno)
        if edit.added.isdisjoint(lines):
            continue
        comments = "\n".join(file.comments[at] for at in lines if at in file.comments)
        above = comments_above(edit.new, lines.start, file.comments)
        if why is None or not (reason_form(f"{why}\n{comments}") or reason_form(above)):
            yield lines.start, form


def pytest_skips(tree: ast.Module) -> Iterator[tuple[ast.expr, str | None, str]]:
    # Each pytest skip and each warning filter other than a single error filter, with the reason
    # the call gives ("" where it needs none, None where it gives none) and the form a stop shows.
    called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            if name in SKIP_MARKS:
                yield node, text_of(keyword(node, "reason")), MARK_FORM
            elif name == "pytest.skip":
                yield (
                    node,
                    text_of(node.args[0] if node.args else keyword(node, "reason")),
                    SKIP_FORM,
                )
            elif lets_warnings_pass(node):
                yield node, "", FILTER_FORM
        elif (
            isinstance(node, ast.Attribute)
            and dotted(node) in SKIP_MARKS
            and id(node) not in called
        ):
            yield node, None, MARK_FORM


def lets_warnings_pass(call: ast.Call) -> bool:
    # A warning filter set in Python, a pytest mark or a conftest's
    # config.addinivalue_line("filterwarnings", ...), other than a single error filter, which makes
    # the tests stricter.
    if dotted(call.func) == "pytest.mark.filterwarnings":
        filters = call.args
    elif (
        isinstance(call.func, ast.Attribute)
        and call.func.attr == "addinivalue_line"
        and call.args
        and text_of(call.args[0]) == "filterwarnings"
    ):
        filters = call.args[1:]
    else:
        return False
    return not (len(filters) == 1 and re.match(r"\s*error\s*(:|$)", text_of(filters[0]) or ""))


def dotted(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return f"{dotted(node.value)}.{node.attr}"
    return node.id if isinstance(node, ast.Name) else ""


def keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((kw.value for kw in call.keywords if kw.arg == name), None)


def text_of(node: ast.expr | None) -> str | None:
    # A string literal's text, or an f-string's source; None for anything else, and for "".
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value or None
    return ast.unparse(node) if isinstance(node, ast.JoinedStr) else None
