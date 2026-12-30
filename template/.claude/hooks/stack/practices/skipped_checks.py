# From the python-service template: change the template, not this copy.
import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass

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


@dataclass(frozen=True)
class CommentSkip:
    directive: str
    # The directive with the code its tool needs, after which its reason goes.
    complete: str
    form: str
    own_line_only: bool = False


# Matches no text, for a directive that no reason makes right.
NEVER = r"(?!)"
FMT_OFF_FORM = "<reason> on the comment lines above; # fmt: off must stand alone"
# The first row that matches a comment judges it.
COMMENT_SKIPS = (
    CommentSkip(
        r"#\s*(ruff:\s*)?noqa\b",
        r"#\s*(ruff:\s*)?noqa:\s*[a-z]+[0-9]+(\s*,\s*[a-z]+[0-9]+)*",
        "# noqa: <rule code> <reason>",
    ),
    CommentSkip(
        r"#\s*type:\s*ignore\b",
        NEVER,
        (
            "# pyright: ignore[<rule name>] <reason>  (basedpyright's recommended mode does not"
            " read # type: ignore)"
        ),
    ),
    CommentSkip(
        r"#\s*pyright:\s*ignore\b",
        r"pyright:\s*ignore\[[^\]]+\]",
        "# pyright: ignore[<rule name>] <reason>",
    ),
    CommentSkip(
        r"^#\s*pyright:",
        r"^#\s*pyright:.*",
        "<reason> on the comment lines above the # pyright: directive",
        own_line_only=True,
    ),
    CommentSkip(
        r"#\s*nosec\b",
        r"nosec\s+b[0-9]+(\s*,\s*b[0-9]+)*",
        "# nosec <test ID> <reason>",
    ),
    CommentSkip(
        r"#\s*pragma:?\s*no\s*cover",
        r"no\s*cover",
        "# pragma: no cover <reason>",
    ),
    CommentSkip(
        r"#\s*fmt:\s*skip\b",
        r"fmt:\s*skip\s*(#|$)",
        "# fmt: skip  # <reason>  (the second # is required)",
    ),
    CommentSkip(r"^#\s*fmt:\s*off\s*$", r"^#\s*fmt:\s*off\s*$", FMT_OFF_FORM, own_line_only=True),
    CommentSkip(r"#\s*fmt:\s*off\b", NEVER, FMT_OFF_FORM),
    CommentSkip(
        r"#.*jscpd:ignore-start",
        "jscpd:ignore-start",
        "# jscpd:ignore-start <reason>, and # jscpd:ignore-end after the copy",
    ),
)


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
    candidates = [skip for skip in COMMENT_SKIPS if stands_alone or not skip.own_line_only]
    for skip in candidates:
        if holds(comment, skip.directive):
            return None if reasoned(comment, skip.complete, above) else skip.form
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


def code_skips(edit: Edit, file: PythonFile) -> Iterator[tuple[int, str]]:
    # Judged when the edit adds any of its lines, so a call that ruff format split is read whole.
    for skip in pytest_skips(file.tree):
        lines = range(skip.node.lineno - 1, skip.node.end_lineno or skip.node.lineno)
        if edit.added_at.isdisjoint(lines):
            continue
        comments = "\n".join(file.comments[at] for at in lines if at in file.comments)
        above = comments_above(edit.new, lines.start, file.comments)
        explained = reason_form(f"{skip.reason or ''}\n{comments}") or reason_form(above)
        if skip.reason == "" or not explained:
            yield lines.start, skip.form


def pytest_skips(tree: ast.Module) -> Iterator[PytestSkip]:
    expressions = [node for node in ast.walk(tree) if isinstance(node, ast.expr)]
    called = {id(node.func) for node in expressions if isinstance(node, ast.Call)}
    for node in expressions:
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            if name in SKIP_MARKS:
                yield PytestSkip(node, MARK_FORM, reason=text_of(keyword(node, "reason")))
            elif name == "pytest.skip":
                reason = node.args[0] if node.args else keyword(node, "reason")
                yield PytestSkip(node, SKIP_FORM, reason=text_of(reason))
            elif lets_warnings_pass(node):
                yield PytestSkip(node, FILTER_FORM, reason=None)
        elif dotted(node) in SKIP_MARKS and id(node) not in called:
            yield PytestSkip(node, MARK_FORM, reason="")


def lets_warnings_pass(call: ast.Call) -> bool:
    # A single error filter makes the tests stricter; any other filter can let a warning pass.
    name = dotted(call.func)
    setting = text_of(call.args[0]) if call.args else ""
    if name == "pytest.mark.filterwarnings":
        filters = call.args
    elif name.endswith(".addinivalue_line") and setting == "filterwarnings":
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
