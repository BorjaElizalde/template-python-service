# From the python-service template: change the template, not this copy.
import re
from collections.abc import Iterator

import comments
import config
import docstrings
import excepts
import logs
import pyproject
import skipped_checks
import testing
import unchecked_json
from practice import Edit, Finding, Stack
from source import parse_python

# The files beside Python whose comments start with `#`: config files and data files.
COMMENTED = re.compile(r"(^|/)(Makefile|[^/]+\.mk|\.bandit|\.?pytest\.ini)$|\.(toml|ya?ml)$")
PYPROJECT = re.compile(r"(^|/)pyproject\.toml$")
# pre-commit.base.yaml holds the template's hooks, which a project can switch off there too.
PRE_COMMIT = re.compile(r"(^|/)(\.pre-commit-config|pre-commit\.base)\.yaml$")
MAKEFILE = re.compile(r"(^|/)(Makefile|[^/]+\.mk)$")


def findings(edit: Edit, stack: Stack) -> Iterator[Finding]:
    # No rule reads a CI workflow: the owner, who alone merges a PR, reviews each CI change in it.
    if edit.rel.endswith(".py"):
        yield from python_findings(edit, stack)
        return
    if PYPROJECT.search(edit.rel):
        yield from config.stop(edit, pyproject.loosenings(edit))
    elif PRE_COMMIT.search(edit.rel):
        yield from config.stop(edit, config.precommit_loosenings(edit))
    elif MAKEFILE.search(edit.rel):
        yield from config.stop(edit, config.makefile_loosenings(edit))
    if COMMENTED.search(edit.rel):
        yield from comments.in_text(edit)


def python_findings(edit: Edit, stack: Stack) -> Iterator[Finding]:
    # A file that does not parse after the edit gets no finding; before it, it reads as empty.
    new = parse_python(edit.new)
    if new is None:
        return
    old = parse_python(edit.old)
    yield from skipped_checks.check(edit, new)
    yield from docstrings.check(edit, new, stack)
    yield from comments.in_python(edit, new, old)
    yield from excepts.check(edit, new)
    yield from logs.check(edit, new)
    yield from unchecked_json.check(edit, new, old)
    yield from testing.check(edit, new, old, stack)
