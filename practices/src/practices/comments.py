from collections.abc import Iterator

from practices.findings import SAY_IT_IN_CODE, Finding, Rule
from practices.reasons import has_reason_form
from practices.skipped_checks import pytest_skips
from practices.source import DIRECTIVE, PythonFile

COMMENT = Rule(
    "comment",
    (
        "This is a comment in Python code that is not the reason for a skipped check (Docstrings"
        f" and comments in .claude/rules/). {SAY_IT_IN_CODE} The reason for a skipped check stays,"
        " in the form that the skipped-checks rule gives: on the lines directly above its"
        " directive, or after it where the tool reads one there."
    ),
)


def check(file: PythonFile) -> Iterator[Finding]:
    for line in file.comments.keys() - lines_about_a_skipped_check(file):
        yield file.finding(line, COMMENT)


def lines_about_a_skipped_check(file: PythonFile) -> set[int]:
    directives = [
        range(line, line + 1) for line, comment in file.comments.items() if DIRECTIVE.match(comment)
    ]
    skips = [*directives, *(skip.lines for skip in pytest_skips(file.tree))]
    explained = [skip for skip in skips if has_reason_form(file.text_above(skip.start))]
    reasons = [file.comment_lines_above(skip.start) for skip in explained]
    return {line for lines in (*skips, *reasons) for line in lines}
