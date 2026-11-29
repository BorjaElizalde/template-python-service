# From the python-service template: change the template, not this copy.
import re
from collections.abc import Iterator

import comments
import config
import docstrings
import excepts
import logs
import skipped_checks
import testing
from practice import Edit, Finding, Stack
from source import parse_python

# The files beside Python whose comments start with `#`: config files and data files.
COMMENTED = re.compile(r"(^|/)(Makefile|[^/]+\.mk|\.bandit|\.?pytest\.ini)$|\.(toml|ya?ml)$")


def findings(edit: Edit, stack: Stack) -> Iterator[Finding]:
    if edit.rel.endswith(".py"):
        yield from python_findings(edit, stack)
    elif COMMENTED.search(edit.rel):
        yield from config.check(edit)
        yield from comments.in_text(edit)


def python_findings(edit: Edit, stack: Stack) -> Iterator[Finding]:
    # A file the edit leaves that does not parse gets no finding; one that did not parse before
    # the edit reads as empty, so only the lines the edit adds are judged.
    new = parse_python(edit.new)
    if new is None:
        return
    old = parse_python(edit.old)
    yield from skipped_checks.check(edit, new)
    yield from docstrings.check(edit, new, stack)
    yield from comments.in_python(edit, new, old)
    yield from excepts.check(edit, new)
    yield from logs.check(edit, new)
    yield from testing.check(edit, new, old, stack)
