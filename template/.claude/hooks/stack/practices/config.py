# From the python-service template: change the template, not this copy.
import re
from collections.abc import Iterable, Iterator

from practice import CHECKERS, Edit, Finding, Loosening, reason_form, reason_steps, short
from source import comments_above, text_comments

CHECKER = re.compile("|".join(CHECKERS))
HOOK_FILTER = re.compile(r"\s*(exclude|files):", re.IGNORECASE)
HOOK_SKIP = re.compile(
    r"stages:.*manual|--exit-zero|--skip|--ignore|[\s\[\"]-s[\s\",\]]", re.IGNORECASE
)
# A line that runs pre-commit, as template-hooks does, runs the template's hooks.
HOOK_RUN = re.compile(r"^\s*-\s*(id|repo):|pre-commit\s+run", re.IGNORECASE)
PASSES_ON_FAILURE = re.compile(r"^\t-|\|\|\s*true")
RUNS_A_CHECK = re.compile(rf"{CHECKER.pattern}|\$\(MAKE\)|\bmake\b|pre-commit\s+run")
WHERE_THE_REASON_GOES = (
    "The reason goes in a comment on the entry's line, or on the comment lines directly above"
    " it, as above a per-file-ignores entry; it starts with the rule code where there is one"
    " (`# E402: ...`). For a removed entry, the edit adds the reason as a comment where the"
    " entry was.\n"
)


def stop(edit: Edit, loosenings: Iterable[Loosening]) -> Iterator[Finding]:
    comments = text_comments(edit.new)
    unreasoned = [
        loosening.text for loosening in loosenings if not reasoned(loosening, edit, comments)
    ]
    if not unreasoned:
        return
    stopped = (
        "Stopped by the practices hook, skipped-checks rule (in .claude/rules/). This edit may"
        f" switch off a check in {edit.rel} without a reason in the required form.\n"
    )
    steps = reason_steps("switching the check off", "the config change")
    entries = "\n".join(f"- {text}" for text in unreasoned)
    yield Finding("stop", f"{stopped}{steps}{WHERE_THE_REASON_GOES}{entries}")


def reasoned(loosening: Loosening, edit: Edit, comments: dict[int, str]) -> bool:
    if loosening.removed:
        # No line of a removed entry is left, so its reason may be in any comment the edit adds.
        return reason_form(
            "\n".join(comments[at] for at in sorted(edit.added_at) if at in comments)
        )
    return any(
        reason_form(comments.get(at, "")) or reason_form(comments_above(edit.new, at, comments))
        for at in loosening.added_lines
    )


def precommit_loosenings(edit: Edit) -> Iterator[Loosening]:
    for at in sorted(edit.added_at):
        line = edit.new[at]
        narrows = HOOK_FILTER.match(line) and narrows_old_checks(edit, at)
        if narrows or HOOK_SKIP.search(line):
            yield Loosening(f"added `{short(line)}`", (at,))
    for line in removed_lines_to_judge(edit):
        if HOOK_RUN.search(line):
            yield Loosening(f"removed `{short(line)}`", ())


def narrows_old_checks(edit: Edit, at: int) -> bool:
    # A top-level line narrows every hook; one in a hook narrows it unless the edit adds the hook.
    above = range(at - 1, -1, -1)
    hook = next((line_at for line_at in above if re.match(r"\s*-\s*id:", edit.new[line_at])), None)
    return re.match(r"\S", edit.new[at]) is not None or hook is None or hook not in edit.added_at


def makefile_loosenings(edit: Edit) -> Iterator[Loosening]:
    added = [edit.new[at] for at in sorted(edit.added_at)]
    for at in sorted(edit.added_at):
        line = edit.new[at]
        ignores_a_failure = PASSES_ON_FAILURE.search(line) and RUNS_A_CHECK.search(line)
        # Only a checker takes --exit-zero, whatever name the line calls it by.
        if ignores_a_failure or "--exit-zero" in line:
            yield Loosening(f"added `{short(line)}`", (at,))
    gate = next((line for line in added if line.startswith("gate:")), "").split(" ")
    for line in removed_lines_to_judge(edit):
        tool = CHECKER.search(line)
        drops_tool = tool is not None and not any(tool.group() in other for other in added)
        drops_leg = line.startswith("gate:") and any(
            leg and leg not in gate for leg in line.split(" ")[1:]
        )
        if drops_tool or drops_leg:
            yield Loosening(f"removed `{short(line)}`", ())


def removed_lines_to_judge(edit: Edit) -> list[str]:
    # A conflict-marked file reads as empty, so a session can resolve it one edit at a time.
    conflicted = any(line.startswith("<<<<<<< ") for line in edit.old)
    return [] if conflicted else edit.removed
