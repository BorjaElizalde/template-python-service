# From the python-service template: change the template, not this copy.
import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass

from practice import Edit, Finding, reason_form, reason_steps, short
from source import DIRECTIVE, PythonFile, comment_block_above, comments_above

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
STOPPED = (
    "Stopped by the practices hook, skipped-checks rule (in .claude/rules/). This edit skips a"
    " check without a reason in the required form.\n"
)
WHERE_THE_REASON_GOES = (
    "The reason goes after the directive and its rule code, on the same line. When that line"
    " would pass 100 columns, it goes on the comment lines directly above, and the line keeps"
    " only the directive. `# fmt: off` and `# pyright:` file directives must stand alone, so"
    " their reason always goes above.\n"
)


# Each form puts the reason where its tool still reads the directive; review judges the reason.
def check(edit: Edit, file: PythonFile) -> Iterator[Finding]:
    unreasoned = sorted([*comment_skips(edit, file), *code_skips(edit, file)])
    if not unreasoned:
        return
    skips = "\n".join(
        f"- `{short(edit.new[at])}`\n  Write it in this form: {form}" for at, form in unreasoned
    )
    steps = reason_steps("skipping the check", "the skipped check")
    yield Finding("stop", f"{STOPPED}{steps}{WHERE_THE_REASON_GOES}{skips}")


def skipped_check_lines(lines: list[str], file: PythonFile) -> set[int]:
    directives = (range(at, at + 1) for at in file.comments if DIRECTIVE.match(file.comments[at]))
    calls = (skip.lines for skip in pytest_skips(file.tree))
    found: set[int] = set()
    for skipped in (*directives, *calls):
        found.update(skipped)
        if reason_form(comments_above(lines, skipped.start, file.comments)):
            found.update(comment_block_above(lines, skipped.start, file.comments))
    return found


def comment_skips(edit: Edit, file: PythonFile) -> Iterator[tuple[int, str]]:
    for at in sorted(edit.added_at & file.comments.keys()):
        comment = file.comments[at]
        stands_alone = edit.new[at].lstrip().startswith("#")
        form = comment_form(
            comment, comments_above(edit.new, at, file.comments), stands_alone=stands_alone
        )
        if form:
            yield at, form


def comment_form(comment: str, above: str, *, stands_alone: bool) -> str | None:
    # The form a stop shows for a skip that lacks its code or reason; None when nothing lacks.
    if holds(comment, r"#\s*(ruff:\s*)?noqa\b"):
        if reasoned(comment, r"#\s*(ruff:\s*)?noqa:\s*[a-z]+[0-9]+(\s*,\s*[a-z]+[0-9]+)*", above):
            return None
        return "# noqa: <rule code> <reason>"
    if holds(comment, r"#\s*type:\s*ignore\b"):
        return (
            "# pyright: ignore[<rule name>] <reason>  (basedpyright's recommended mode does not"
            " read # type: ignore)"
        )
    if holds(comment, r"#\s*pyright:\s*ignore\b"):
        return (
            None
            if reasoned(comment, r"pyright:\s*ignore\[[^\]]+\]", above)
            else "# pyright: ignore[<rule name>] <reason>"
        )
    if stands_alone and holds(comment, r"^#\s*pyright:"):
        return (
            None
            if reason_form(above)
            else "<reason> on the comment lines above the # pyright: directive"
        )
    if holds(comment, r"#\s*nosec\b"):
        return (
            None
            if reasoned(comment, r"nosec\s+b[0-9]+(\s*,\s*b[0-9]+)*", above)
            else "# nosec <test ID> <reason>"
        )
    if holds(comment, r"#\s*pragma:?\s*no\s*cover"):
        return None if reasoned(comment, r"no\s*cover", above) else "# pragma: no cover <reason>"
    if holds(comment, r"#\s*fmt:\s*skip\b"):
        if reasoned(comment, r"fmt:\s*skip\s*(#|$)", above):
            return None
        return "# fmt: skip  # <reason>  (the second # is required)"
    if holds(comment, r"#\s*fmt:\s*off\b"):
        if stands_alone and holds(comment, r"^#\s*fmt:\s*off\s*$") and reason_form(above):
            return None
        return "<reason> on the comment lines above; # fmt: off must stand alone"
    if holds(comment, r"#.*jscpd:ignore-start"):
        if reasoned(comment, "jscpd:ignore-start", above):
            return None
        return "# jscpd:ignore-start <reason>, and # jscpd:ignore-end after the copy"
    return None


def holds(comment: str, directive: str) -> bool:
    return re.search(directive, comment, re.IGNORECASE) is not None


def reasoned(comment: str, directive: str, above: str) -> bool:
    # The comment holds the directive, and the text after it or the lines above the reason.
    match = re.search(directive + "(?P<reason>.*)$", comment, re.IGNORECASE)
    return match is not None and (reason_form(match["reason"]) or reason_form(above))


@dataclass(frozen=True)
class PytestSkip:
    node: ast.expr
    form: str
    # A skip states why in its call, as reason="..."; a warning filter has no such argument: None.
    reason: str | None

    @property
    def lines(self) -> range:
        return range(self.node.lineno - 1, self.node.end_lineno or self.node.lineno)


def code_skips(edit: Edit, file: PythonFile) -> Iterator[tuple[int, str]]:
    # Judged when the edit adds any of its lines, so a call that ruff format split is read whole.
    for skip in pytest_skips(file.tree):
        if edit.added_at.isdisjoint(skip.lines):
            continue
        comments = "\n".join(file.comments[at] for at in skip.lines if at in file.comments)
        above = comments_above(edit.new, skip.lines.start, file.comments)
        if skip.reason == "" or not (
            reason_form(f"{skip.reason or ''}\n{comments}") or reason_form(above)
        ):
            yield skip.lines.start, skip.form


def pytest_skips(tree: ast.Module) -> Iterator[PytestSkip]:
    called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            if name in (*SKIP_MARKS, "pytest.importorskip"):
                yield PytestSkip(node, MARK_FORM, reason=text_of(keyword(node, "reason")))
            elif name == "pytest.skip":
                reason = node.args[0] if node.args else keyword(node, "reason")
                yield PytestSkip(node, SKIP_FORM, reason=text_of(reason))
            elif lets_warnings_pass(node):
                yield PytestSkip(node, FILTER_FORM, reason=None)
        elif (
            isinstance(node, ast.Attribute)
            and dotted(node) in SKIP_MARKS
            and id(node) not in called
        ):
            yield PytestSkip(node, MARK_FORM, reason="")


def lets_warnings_pass(call: ast.Call) -> bool:
    # A single error filter makes the tests stricter; any other filter can let a warning pass.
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
    return not (len(filters) == 1 and re.match(r"\s*error\s*(:|$)", text_of(filters[0])))


def dotted(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return f"{dotted(node.value)}.{node.attr}"
    return node.id if isinstance(node, ast.Name) else ""


def keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((kw.value for kw in call.keywords if kw.arg == name), None)


def text_of(node: ast.expr | None) -> str:
    # A string literal's text, or an f-string's source; "" for anything else.
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return ast.unparse(node) if isinstance(node, ast.JoinedStr) else ""
