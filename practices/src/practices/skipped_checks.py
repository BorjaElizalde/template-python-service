import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass

from practices.findings import Finding
from practices.reasons import SKIPPED_CHECK, has_reason_form
from practices.source import PythonFile

SKIP_MARKS = ("pytest.mark.skip", "pytest.mark.skipif", "pytest.mark.xfail")
MARK_FORM = (
    'reason="<the outside condition that makes this test impossible here>", and the Tried'
    " sentences in a comment"
)
SKIP_FORM = (
    'pytest.skip("<the outside condition that makes this test impossible here>"), and the Tried'
    " sentences in a comment"
)
WRITE_IT_AS = "Write it in this form: "
FILTER_FORM = "<the line that sets the filter>  # <reason>"


@dataclass(frozen=True)
class CommentSkip:
    directive: str
    directive_with_its_code: str
    form: str
    own_line_only: bool = False

    def is_in(self, comment: str) -> bool:
        return re.search(self.directive, comment, re.IGNORECASE) is not None

    def has_reason(self, comment: str, above: str) -> bool:
        directive = re.search(self.directive_with_its_code, comment, re.IGNORECASE)
        if directive is None:
            return False
        return has_reason_form(comment[directive.end() :]) or has_reason_form(above)


NO_REASON_MAKES_IT_RIGHT = r"(?!)"
FMT_OFF_FORM = "<reason> on the comment lines above; # fmt: off must stand alone"
SKIPS_IN_THE_ORDER_TRIED = (
    CommentSkip(
        r"#\s*(ruff:\s*)?noqa\b",
        r"#\s*(ruff:\s*)?noqa:\s*[a-z]+[0-9]+(\s*,\s*[a-z]+[0-9]+)*",
        "# noqa: <rule code> <reason>",
    ),
    CommentSkip(
        r"#\s*type:\s*ignore\b",
        NO_REASON_MAKES_IT_RIGHT,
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
    CommentSkip(r"#\s*fmt:\s*off\b", NO_REASON_MAKES_IT_RIGHT, FMT_OFF_FORM),
    CommentSkip(
        r"#.*jscpd:ignore-start",
        "jscpd:ignore-start",
        "# jscpd:ignore-start <reason>, and # jscpd:ignore-end after the copy",
    ),
)


def check(file: PythonFile) -> Iterator[Finding]:
    for line in file.comments:
        form = form_that_the_comment_lacks(file, line)
        if form:
            yield file.finding(line, SKIPPED_CHECK, WRITE_IT_AS + form)
    for skip in pytest_skips(file.tree):
        if not is_explained(skip, file):
            yield file.finding(skip.lines.start, SKIPPED_CHECK, WRITE_IT_AS + skip.form)


def form_that_the_comment_lacks(file: PythonFile, line: int) -> str | None:
    comment = file.comments[line]
    on_own_line = file.is_comment_line(line)
    possible = (skip for skip in SKIPS_IN_THE_ORDER_TRIED if on_own_line or not skip.own_line_only)
    skip = next((skip for skip in possible if skip.is_in(comment)), None)
    if skip is None or skip.has_reason(comment, file.text_above(line)):
        return None
    return skip.form


@dataclass(frozen=True)
class PytestSkip:
    node: ast.expr
    form: str
    reason_argument: str | None

    @property
    def lines(self) -> range:
        last_line = self.node.end_lineno or self.node.lineno
        return range(self.node.lineno, last_line + 1)


def is_explained(skip: PytestSkip, file: PythonFile) -> bool:
    if skip.reason_argument == "":
        return False
    comments = (file.comments.get(line, "") for line in skip.lines)
    text = "\n".join((skip.reason_argument or "", *comments))
    return has_reason_form(text) or has_reason_form(file.text_above(skip.lines.start))


def pytest_skips(tree: ast.Module) -> Iterator[PytestSkip]:
    expressions = [node for node in ast.walk(tree) if isinstance(node, ast.expr)]
    called = {id(node.func) for node in expressions if isinstance(node, ast.Call)}
    for node in expressions:
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            if name in (*SKIP_MARKS, "pytest.importorskip"):
                yield PytestSkip(node, MARK_FORM, reason_argument=text_of(keyword(node, "reason")))
            elif name == "pytest.skip":
                reason = node.args[0] if node.args else keyword(node, "reason")
                yield PytestSkip(node, SKIP_FORM, reason_argument=text_of(reason))
            elif lets_warnings_pass(node):
                yield PytestSkip(node, FILTER_FORM, reason_argument=None)
        elif dotted(node) in SKIP_MARKS and id(node) not in called:
            yield PytestSkip(node, MARK_FORM, reason_argument="")


def lets_warnings_pass(call: ast.Call) -> bool:
    name = dotted(call.func)
    setting = text_of(call.args[0]) if call.args else ""
    if name == "pytest.mark.filterwarnings":
        filters = call.args
    elif name.endswith(".addinivalue_line") and setting == "filterwarnings":
        filters = call.args[1:]
    else:
        return False
    only_makes_tests_stricter = len(filters) == 1 and is_error_filter(text_of(filters[0]))
    return not only_makes_tests_stricter


def is_error_filter(warning_filter: str) -> bool:
    return re.match(r"\s*error\s*(:|$)", warning_filter) is not None


def dotted(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return f"{dotted(node.value)}.{node.attr}"
    return node.id if isinstance(node, ast.Name) else ""


def keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((kw.value for kw in call.keywords if kw.arg == name), None)


def text_of(node: ast.expr | None) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return ast.unparse(node) if isinstance(node, ast.JoinedStr) else ""
