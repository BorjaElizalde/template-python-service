# From the python-service template: change the template, not this copy.
import re
import shlex
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TypeIs

from practice import Edit, Loosening, short

CHECKED_TOOLS = ("ruff", "basedpyright", "pyright", "coverage", "pytest", "bandit", "mypy")
# Lists that skip what they name: each item they gain switches a check off for it.
SKIP_LISTS = re.compile(
    r"(extend-)?(ignore|exclude|force-exclude|omit|exclude_lines|exclude_also|norecursedirs|skips)"
)
LOOSE_REPORT_LEVELS = ("none", "warning", "information", "hint")
LOWER_TYPE_CHECKING_MODES = ("off", "basic", "standard", "strict")
# The settings whose items keep a check on. A rule moved between ruff's two selects stays kept.
KEEPS_A_CHECK = ("select", "extend-select", "include", "testpaths", "extend", "extends")
SELECTS = ("select", "extend-select")
DROPS_TESTS = ("-k", "-m", "--deselect", "--ignore", "--ignore-glob")
# pytest's options that take a value, which comes glued to them (-mslow, --deselect=x) or next.
PYTEST_VALUE_OPTIONS = ("-p", "-W", "--pythonwarnings", *DROPS_TESTS)

# A setting's key from the file's root, with the index of an array of tables' entry.
Key = tuple[str | int, ...]
Table = dict[str, object]


@dataclass(frozen=True)
class Setting:
    value: object
    lines: range


def loosenings(edit: Edit) -> Iterator[Loosening]:
    new = settings(edit.new)
    if new is None:
        return
    old = settings(edit.old) or {}
    for key, setting in new.items():
        lines = tuple(at for at in setting.lines if at in edit.added_at)
        if not lines:
            continue
        before = old[key].value if key in old else None
        added = f"added `{short(edit.new[lines[0]])}`"
        if replaces_base_rules(key, before, new):
            yield Loosening(
                (
                    f"{added}: in a config that extends another, select replaces its whole rule"
                    " list; extend-select adds to it"
                ),
                lines,
            )
        elif loosens(key, before, setting.value):
            yield Loosening(added, lines)
    removed = {line.strip() for line in edit.removed}
    for key, setting in old.items():
        if drops_a_check(key, setting.value, new):
            lines = edit.old[setting.lines.start : setting.lines.stop]
            gone = next(
                (line for line in lines if line.strip() in removed), ".".join(map(str, key))
            )
            yield Loosening(f"removed `{short(gone)}`", ())


def loosens(key: Key, before: object, after: object) -> bool:
    name = str(key[-1])
    if any("per-file-ignores" in str(part) for part in key) or SKIP_LISTS.fullmatch(name):
        return any(item not in items(before) for item in items(after))
    if name.lower().startswith("report"):
        return after != before and (after is False or after in LOOSE_REPORT_LEVELS)
    if name == "typeCheckingMode":
        return after != before and after in LOWER_TYPE_CHECKING_MODES
    if name in ("failOnWarnings", "check-typed-exception"):
        return after is False and before is not False
    if name == "filterwarnings":
        return any(not error_filter(item) for item in items(after) if item not in items(before))
    if name == "addopts":
        return bool(pytest_loosenings(after) - pytest_loosenings(before))
    return False


def drops_a_check(key: Key, before: object, new: dict[Key, Setting]) -> bool:
    name = str(key[-1])
    if name in KEEPS_A_CHECK:
        kept = listed(new, SELECTS if name in SELECTS else (name,))
        return any(item not in kept for item in items(before))
    if name == "filterwarnings":
        kept = listed(new, (name,))
        return any(error_filter(item) and item not in kept for item in items(before))
    after = new[key].value if key in new else None
    if name.lower().startswith("report"):
        return after != before and before in (True, "error")
    if name == "check-typed-exception":
        return before is True and after is not True
    return False


def replaces_base_rules(key: Key, before: object, new: dict[Key, Setting]) -> bool:
    return (
        key in (("tool", "ruff", "select"), ("tool", "ruff", "lint", "select"))
        and before is None
        and ("tool", "ruff", "extend") in new
    )


def pytest_loosenings(addopts: object) -> set[str]:
    # The options in pytest's addopts that turn a plugin off, drop tests or let a warning pass.
    args = (
        shlex.split(addopts) if isinstance(addopts, str) else [str(arg) for arg in items(addopts)]
    )
    found: set[str] = set()
    for at, arg in enumerate(args):
        option, value = pytest_option(arg, args[at + 1] if at + 1 < len(args) else None)
        if loosens_pytest(option, value):
            found.add(f"{option} {value}")
    return found


def loosens_pytest(option: str, value: str | None) -> bool:
    if option == "-p":
        return value is not None and value.startswith("no:")
    if option in ("-W", "--pythonwarnings"):
        return not error_filter(value)
    return option in DROPS_TESTS


def pytest_option(arg: str, following: str | None) -> tuple[str, str | None]:
    if arg in PYTEST_VALUE_OPTIONS:
        return arg, following
    if arg.startswith("--") and "=" in arg:
        option, value = arg.split("=", 1)
        return option, value
    if arg[:2] in PYTEST_VALUE_OPTIONS:
        return arg[:2], arg[2:]
    return arg, None


def error_filter(item: object) -> bool:
    # A warning filter that makes the warnings it matches fail the test.
    return isinstance(item, str) and re.match(r"\s*error\s*(:|$)", item) is not None


def listed(new: dict[Key, Setting], names: tuple[str, ...]) -> list[object]:
    # The items of every setting with one of these names, in any table.
    return [
        item for key, setting in new.items() if key[-1] in names for item in items(setting.value)
    ]


def items(value: object) -> list[object]:
    if is_list(value):
        return value
    return [] if value is None else [value]


# tomllib gives a TOML array as a list and a table as a dict, with str keys.
def is_list(value: object) -> TypeIs[list[object]]:
    return isinstance(value, list)


def is_table(value: object) -> TypeIs[Table]:
    return isinstance(value, dict)


def settings(lines: list[str]) -> dict[Key, Setting] | None:
    # Each setting of a checked tool, with the lines that set it; None when the file does not parse.
    if parsed(lines) is None:
        return None
    found: dict[Key, Setting] = {}
    table: Key = ()
    entries: dict[Key, int] = {}
    for span, statement in statements(lines):
        if lines[span.start].lstrip().startswith("["):
            table, array = header(statement)
            if array:
                entries[table] = entries.get(table, -1) + 1
                table = (*table, entries[table])
            continue
        for key, value in leaves(statement):
            found[(*table, *key)] = Setting(value, span)
    return {
        key: setting
        for key, setting in found.items()
        if len(key) > 2 and key[0] == "tool" and key[1] in CHECKED_TOOLS
    }


def statements(lines: list[str]) -> Iterator[tuple[range, Table]]:
    # tomllib gives no line numbers, so each statement is parsed alone, up to the line it ends on.
    start = 0
    while start < len(lines):
        end, statement = next(
            (end, statement)
            for end in range(start + 1, len(lines) + 1)
            if (statement := parsed(lines[start:end])) is not None
        )
        yield range(start, end), statement
        start = end


def parsed(lines: list[str]) -> Table | None:
    # A CRLF file's lines end in a \r, which TOML reads only before a \n.
    try:
        return tomllib.loads("\n".join(line.removesuffix("\r") for line in lines))
    except tomllib.TOMLDecodeError:
        return None


def header(statement: Table) -> tuple[Key, bool]:
    # A table header's key, and whether it opens an entry of an array of tables.
    key: list[str] = []
    node: object = statement
    while is_table(node) and node:
        name, node = next(iter(node.items()))
        key.append(name)
    return tuple(key), isinstance(node, list)


def leaves(node: Table, key: Key = ()) -> Iterator[tuple[Key, object]]:
    for name, value in node.items():
        if is_table(value):
            yield from leaves(value, (*key, name))
        else:
            yield (*key, name), value
