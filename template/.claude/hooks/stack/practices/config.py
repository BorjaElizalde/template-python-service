# From the python-service template: change the template, not this copy.
import re
from collections.abc import Iterator

import pyproject
from practice import Change, Edit, Finding, reason_form, reason_steps, short
from source import comments_above, text_comments

CHECKERS = re.compile("ruff|basedpyright|bandit|pytest|jscpd")
# pre-commit.base.yaml holds the template's hooks, which a project can switch off there too.
PRE_COMMIT_FILES = re.compile(r"(^|/)(\.pre-commit-config|pre-commit\.base)\.yaml$")
HOOK_FILTER = re.compile(r"\s*(exclude|files):", re.IGNORECASE)
HOOK_SKIP = re.compile(
    r"stages:.*manual|--exit-zero|--skip|--ignore|[\s\[\"]-s[\s\",\]]", re.IGNORECASE
)
# A line that runs pre-commit, as template-hooks does, runs the template's hooks.
HOOK_RUN = re.compile(r"^\s*-\s*(id|repo):|pre-commit\s+run", re.IGNORECASE)
RECIPE_THAT_PASSES_ON_FAILURE = re.compile(r"^\t-|\|\|\s*true|--exit-zero")


def check(edit: Edit) -> Iterator[Finding]:
    # No rule reads a CI workflow: the owner, who alone merges a PR, reviews each CI change in it.
    if re.search(r"(^|/)pyproject\.toml$", edit.rel):
        changes = pyproject.changes(edit)
    elif PRE_COMMIT_FILES.search(edit.rel):
        changes = precommit_changes(edit, removed(edit))
    elif re.search(r"(^|/)Makefile$", edit.rel):
        changes = makefile_changes(edit, removed(edit))
    else:
        return
    comments = text_comments(edit.new)
    unreasoned = [change.text for change in changes if not reasoned(change, edit, comments)]
    if not unreasoned:
        return
    yield Finding(
        "stop",
        "Stopped by the practices hook, skipped-checks rule (in .claude/rules/). This edit may"
        f" switch off a check in {edit.rel} without a reason in the required form.\n"
        + reason_steps("switching the check off", "the config change")
        + "The reason goes in a comment on the entry's line, or on the comment lines directly above"
        " it, as above a per-file-ignores entry; it starts with the rule code where there is one"
        " (`# E402: ...`). For a removed entry, the edit adds the reason as a comment where the"
        " entry was.\n" + "\n".join(f"- {text}" for text in unreasoned),
    )


def removed(edit: Edit) -> list[str]:
    # A conflict-marked file reads as empty, so a session can resolve it one edit at a time.
    conflicted = any(line.startswith("<<<<<<< ") for line in edit.old)
    return [] if conflicted else edit.removed


def reasoned(change: Change, edit: Edit, comments: dict[int, str]) -> bool:
    if change.lines:
        return any(
            reason_form(comments.get(at, "")) or reason_form(comments_above(edit.new, at, comments))
            for at in change.lines
        )
    return reason_form("\n".join(comments[at] for at in sorted(edit.added) if at in comments))


def precommit_changes(edit: Edit, removed: list[str]) -> Iterator[Change]:
    for at in sorted(edit.added):
        line = edit.new[at]
        if (HOOK_FILTER.match(line) and narrows_old_checks(edit, at)) or HOOK_SKIP.search(line):
            yield Change(f"added `{short(line)}`", (at,))
    for line in removed:
        if HOOK_RUN.search(line):
            yield Change(f"removed `{short(line)}`", ())


def narrows_old_checks(edit: Edit, at: int) -> bool:
    # A top-level line narrows every hook; one in a hook narrows it unless the edit adds the hook.
    above = range(at - 1, -1, -1)
    hook = next((line_at for line_at in above if re.match(r"\s*-\s*id:", edit.new[line_at])), None)
    return re.match(r"\S", edit.new[at]) is not None or hook is None or hook not in edit.added


def makefile_changes(edit: Edit, removed: list[str]) -> Iterator[Change]:
    added = [edit.new[at] for at in sorted(edit.added)]
    for at in sorted(edit.added):
        if RECIPE_THAT_PASSES_ON_FAILURE.search(edit.new[at]):
            yield Change(f"added `{short(edit.new[at])}`", (at,))
    gate = next((line for line in added if line.startswith("gate:")), "").split(" ")
    for line in removed:
        tool = CHECKERS.search(line)
        drops_tool = tool is not None and not any(tool.group() in other for other in added)
        drops_leg = line.startswith("gate:") and any(
            leg and leg not in gate for leg in line.split(" ")[1:]
        )
        if drops_tool or drops_leg:
            yield Change(f"removed `{short(line)}`", ())
