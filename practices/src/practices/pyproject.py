import re
import shlex
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TypeIs

from practices.config import has_a_reason, unexplained
from practices.findings import Finding
from practices.skipped_checks import is_error_filter
from practices.source import Source

CHECKED_TOOLS = ("ruff", "basedpyright", "pyright", "coverage", "pytest", "bandit", "mypy")
SKIP_LISTS = re.compile(
    r"(extend-)?(ignore|exclude|force-exclude|omit|exclude_lines|exclude_also|norecursedirs|skips)"
)
LOOSE_REPORT_LEVELS = (False, "none", "warning", "information", "hint")
LOWER_TYPE_CHECKING_MODES = ("off", "basic", "standard", "strict")
RUFF_SELECTS = (("tool", "ruff", "select"), ("tool", "ruff", "lint", "select"))
SELECT_HINT = (
    "In a config that extends another, select replaces its whole rule list; extend-select adds to"
    " it."
)
DROPS_TESTS = ("-k", "-m", "--deselect", "--ignore", "--ignore-glob")
PYTEST_VALUE_OPTIONS = ("-p", "-W", "--pythonwarnings", *DROPS_TESTS)

Key = tuple[str | int, ...]
Table = dict[str, object]


@dataclass(frozen=True)
class Setting:
    value: object
    lines: range


def check(file: Source) -> Iterator[Finding]:
    found = settings(file.lines)
    for key, setting in found.items():
        first_line = setting.lines.start
        if key in RUFF_SELECTS and ("tool", "ruff", "extend") in found:
            yield from unexplained(file, first_line, SELECT_HINT)
        if has_a_reason(file, first_line):
            continue
        for item in items_that_loosen(key, setting.value):
            on_line = (line for line in setting.lines if str(item) in file.lines[line - 1])
            yield from unexplained(file, next(on_line, first_line))


def items_that_loosen(key: Key, value: object) -> list[object]:
    name = str(key[-1])
    is_per_file = any(str(part).endswith("per-file-ignores") for part in key)
    if is_per_file or SKIP_LISTS.fullmatch(name):
        return items(value)
    if name == "filterwarnings":
        filters = map(str, items(value))
        return [text for text in filters if not is_error_filter(text)]
    if name == "addopts":
        return pytest_options_that_loosen(value)
    return [value] if is_loose_level(name, value) else []


def is_loose_level(name: str, value: object) -> bool:
    if name.lower().startswith("report"):
        return value in LOOSE_REPORT_LEVELS
    if name == "typeCheckingMode":
        return value in LOWER_TYPE_CHECKING_MODES
    return name in ("failOnWarnings", "check-typed-exception") and value is False


def pytest_options_that_loosen(addopts: object) -> list[object]:
    parts = shlex.split(addopts) if isinstance(addopts, str) else [str(i) for i in items(addopts)]
    followed = zip(parts, [*parts[1:], ""], strict=True)
    return [part for part, following in followed if loosens_pytest(*pytest_option(part, following))]


def pytest_option(part: str, following: str) -> tuple[str, str]:
    if part in PYTEST_VALUE_OPTIONS:
        return part, following
    if part.startswith("--"):
        option, _, value = part.partition("=")
        return option, value
    return part[:2], part[2:]


def loosens_pytest(option: str, value: str) -> bool:
    if option == "-p":
        return value.startswith("no:")
    if option in ("-W", "--pythonwarnings"):
        return not is_error_filter(value)
    return option in DROPS_TESTS


def items(value: object) -> list[object]:
    return value if is_list(value) else [value]


def is_list(value: object) -> TypeIs[list[object]]:
    return isinstance(value, list)


def is_table(value: object) -> TypeIs[Table]:
    return isinstance(value, dict)


def settings(lines: list[str]) -> dict[Key, Setting]:
    found: dict[Key, Setting] = {}
    table: Key = ()
    entries: dict[Key, int] = {}
    for span, statement in statements(lines):
        if lines[span.start - 1].lstrip().startswith("["):
            table, is_array_entry = header(statement)
            if is_array_entry:
                entries[table] = entries.get(table, -1) + 1
                table = (*table, entries[table])
            continue
        for key, value in leaves(statement):
            found[*table, *key] = Setting(value, span)
    return {key: setting for key, setting in found.items() if is_of_a_checked_tool(key)}


def is_of_a_checked_tool(key: Key) -> bool:
    match key:
        case ("tool", str(tool), _, *_):
            return tool in CHECKED_TOOLS
        case _:
            return False


def statements(lines: list[str]) -> Iterator[tuple[range, Table]]:
    start = 0
    while start < len(lines):
        end, statement = next(
            (end, statement)
            for end in range(start + 1, len(lines) + 1)
            if (statement := parsed(lines[start:end])) is not None
        )
        yield range(start + 1, end + 1), statement
        start = end


def parsed(lines: list[str]) -> Table | None:
    try:
        return tomllib.loads("\n".join(lines))
    except tomllib.TOMLDecodeError:
        return None


def header(statement: Table) -> tuple[Key, bool]:
    key: list[str] = []
    node: object = statement
    while is_table(node) and node:
        name, node = next(iter(node.items()))
        key.append(name)
    return tuple(key), is_list(node)


def leaves(node: Table, key: Key = ()) -> Iterator[tuple[Key, object]]:
    for name, value in node.items():
        if is_table(value):
            yield from leaves(value, (*key, name))
        else:
            yield (*key, name), value
