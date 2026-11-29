# From the python-service template: change the template, not this copy.
# The settings in pyproject.toml that switch a check off: an edit that adds one, or that removes one
# that keeps a check on, is a config change that needs a reason.
import re
import shlex
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass

from practice import Change, Edit, short

CHECKED_TOOLS = ("ruff", "basedpyright", "pyright", "coverage", "pytest", "bandit", "mypy")
# Lists that skip what they name: each item they gain switches a check off for it.
SKIP_LISTS = re.compile(
    r"(extend-)?(ignore|exclude|force-exclude|omit|exclude_lines|exclude_also|norecursedirs|skips)"
)
LOOSE_REPORT_LEVELS = ("none", "warning", "information", "hint")
LOWER_TYPE_CHECKING_MODES = ("off", "basic", "standard", "strict")
# The lists an item stays in when the edit moves it from one to the other.
KEPT_IN = (("select", "extend-select"), ("include", "testpaths"), ("extend", "extends"))
# pytest's options that take a value, which comes glued to them (-mslow, --deselect=x) or next.
PYTEST_VALUE_OPTIONS = (
    "-p",
    "-k",
    "-m",
    "-W",
    "--pythonwarnings",
    "--deselect",
    "--ignore",
    "--ignore-glob",
)

# A setting's key from the file's root, with the index of an array of tables' entry.
Key = tuple[str | int, ...]


@dataclass(frozen=True)
class Setting:
    value: object
    lines: range


def changes(edit: Edit) -> Iterator[Change]:
    new = settings(edit.new)
    if new is None:
        return
    old = settings(edit.old) or {}
    for key, setting in new.items():
        lines = tuple(at for at in setting.lines if at in edit.added)
        if not lines:
            continue
        before = old[key].value if key in old else None
        added = f"added `{short(edit.new[lines[0]])}`"
        if replaces_base_rules(key, before, new):
            yield Change(
                f"{added}: in a config that extends another, select replaces its whole rule list;"
                " extend-select adds to it",
                lines,
            )
        elif loosens(key, before, setting.value):
            yield Change(added, lines)
    removed = {line.strip() for line in edit.removed}
    for key, setting in old.items():
        if drops_a_check(key, setting.value, new):
            lines = edit.old[setting.lines.start : setting.lines.stop]
            gone = next(
                (line for line in lines if line.strip() in removed), ".".join(map(str, key))
            )
            yield Change(f"removed `{short(gone)}`", ())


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
    family = next((names for names in KEPT_IN if name in names), None)
    if family:
        kept = [
            item
            for other, setting in new.items()
            if other[-1] in family
            for item in items(setting.value)
        ]
        return any(item not in kept for item in items(before))
    if name == "filterwarnings":
        kept = [
            item
            for other, setting in new.items()
            if other[-1] == name
            for item in items(setting.value)
        ]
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
        if (
            (option == "-p" and value is not None and value.startswith("no:"))
            or option in ("-k", "-m", "--deselect", "--ignore", "--ignore-glob")
            or (option in ("-W", "--pythonwarnings") and not error_filter(value))
        ):
            found.add(f"{option} {value}")
    return found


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


def items(value: object) -> list[object]:
    if isinstance(value, list):
        return value
    return [] if value is None else [value]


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


def statements(lines: list[str]) -> Iterator[tuple[range, dict[str, object]]]:
    # tomllib gives no line numbers, so each statement, a table header or a key with its whole
    # value, is parsed alone, from its first line to the first line at which it parses.
    start = 0
    while start < len(lines):
        end, statement = next(
            (end, statement)
            for end in range(start + 1, len(lines) + 1)
            if (statement := parsed(lines[start:end])) is not None
        )
        yield range(start, end), statement
        start = end


def parsed(lines: list[str]) -> dict[str, object] | None:
    try:
        return tomllib.loads("\n".join(lines))
    except tomllib.TOMLDecodeError:
        return None


def header(statement: dict[str, object]) -> tuple[Key, bool]:
    # A table header's key, and whether it opens an entry of an array of tables.
    key: list[str] = []
    node: object = statement
    while isinstance(node, dict) and node:
        name, node = next(iter(node.items()))
        key.append(name)
    return tuple(key), isinstance(node, list)


def leaves(node: dict[str, object], key: Key = ()) -> Iterator[tuple[Key, object]]:
    for name, value in node.items():
        if isinstance(value, dict):
            yield from leaves(value, (*key, name))
        else:
            yield (*key, name), value
