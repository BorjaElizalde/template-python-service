import re
from collections.abc import Iterator

from practices.findings import Finding
from practices.reasons import SKIPPED_CHECK, has_reason_form
from practices.source import Source

HOOK = re.compile(r"\s*-\s*id:\s*(\S+)")
RUNS_THE_TEMPLATE_HOOKS = "template-hooks"
FILTER_ON_EVERY_HOOK = re.compile(r"(exclude|files):", re.IGNORECASE)
FILTER_ON_A_HOOK = re.compile(r"\s+(exclude|files):", re.IGNORECASE)
SKIP_IN_A_HOOK = re.compile(
    r"stages:.*manual|--exit-zero|--skip|--ignore|[\s\[\"]-s[\s\",\]]", re.IGNORECASE
)
PASSES_ON_FAILURE = re.compile(r"^\t-|\|\|\s*true")
RUNS_A_CHECK = re.compile(
    r"ruff|basedpyright|bandit|pytest|jscpd|\$\(MAKE\)|\bmake\b|pre-commit\s+run"
)


def check_pre_commit(file: Source) -> Iterator[Finding]:
    hook = ""
    for line in range(1, len(file.lines) + 1):
        code = file.without_comment(line)
        hook = match[1] if (match := HOOK.match(code)) else hook
        narrows_the_template_hooks = FILTER_ON_EVERY_HOOK.match(code) or (
            hook == RUNS_THE_TEMPLATE_HOOKS and FILTER_ON_A_HOOK.match(code)
        )
        if narrows_the_template_hooks or SKIP_IN_A_HOOK.search(code):
            yield from unexplained(file, line)


def check_makefile(file: Source) -> Iterator[Finding]:
    for line in range(1, len(file.lines) + 1):
        code = file.without_comment(line)
        ignores_a_failure = PASSES_ON_FAILURE.search(code) and RUNS_A_CHECK.search(code)
        if ignores_a_failure or "--exit-zero" in code:
            yield from unexplained(file, line)


def unexplained(file: Source, line: int, hint: str = "") -> Iterator[Finding]:
    if not has_a_reason(file, line):
        yield file.finding(line, SKIPPED_CHECK, hint)


def has_a_reason(file: Source, line: int) -> bool:
    return has_reason_form(file.comments.get(line, "")) or has_reason_form(file.text_above(line))
