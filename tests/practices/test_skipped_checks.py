import pytest
from helpers import (
    APP,
    IN_TESTS,
    PASSES,
    SKIPPED_CHECK,
    TRIED,
    broken_rules,
    cases,
)
from practices.main import findings

NO_FORK = 'pytest.mark.skipif(sys.platform == "win32", reason="no fork on Windows")'
IGNORES = 'pytest.mark.filterwarnings("ignore::DeprecationWarning")'


@pytest.mark.parametrize(
    ("want", "line"),
    cases(
        ("bare noqa", SKIPPED_CHECK, "x = 1  # noqa"),
        ("noqa, no reason", SKIPPED_CHECK, "x = c()  # noqa: F821"),
        ("noqa after a second #", PASSES, f"q = c == True  # noqa: E712  # SQL needs ==. {TRIED}"),
        ("file-level noqa", SKIPPED_CHECK, "# ruff: noqa: E501"),
        ("type ignore, with a reason", SKIPPED_CHECK, f"a = f()  # type: ignore[x] a bug. {TRIED}"),
        ("pyright ignore, no reason", SKIPPED_CHECK, "a = f()  # pyright: ignore[reportAny]"),
        ("pyright ignore", PASSES, f"a = f()  # pyright: ignore[reportAny] stub bug. {TRIED}"),
        ("nosec, no reason", SKIPPED_CHECK, "y = load(f)  # nosec B506"),
        ("nosec", PASSES, f"y = load(f)  # nosec B506 the file is ours. {TRIED}"),
        ("no cover, no reason", SKIPPED_CHECK, "def f(): ...  # pragma: no cover"),
        ("no cover", PASSES, f"def f(): ...  # pragma: no cover only on the host. {TRIED}"),
        ("fmt skip, one #", SKIPPED_CHECK, f"x = [1]  # fmt: skip keep aligned. {TRIED}"),
        ("fmt skip", PASSES, f"x = [1]  # fmt: skip  # keep aligned. {TRIED}"),
    ),
)
def test_a_directive_on_its_line(want: set[str], line: str) -> None:
    assert broken_rules(APP, line) == want


@pytest.mark.parametrize(
    ("want", "reason"),
    cases(
        ("a why, no Tried sentence", SKIPPED_CHECK, "defined by the plugin loader"),
        ("Tried with no but", SKIPPED_CHECK, "defined by the loader. Tried importing it."),
        ("Tried with no why", SKIPPED_CHECK, "Tried importing it, but the import cycles."),
        ("a second Tried with no but", SKIPPED_CHECK, f"the loader's. {TRIED} Tried a stub."),
        ("a why and what was tried", PASSES, f"defined by the plugin loader. {TRIED}"),
    ),
)
def test_the_form_of_a_reason(want: set[str], reason: str) -> None:
    assert broken_rules(APP, f"x = c()  # noqa: F821 {reason}") == want


@pytest.mark.parametrize(
    "text",
    cases(
        ("a noqa", f"# The loader defines c.\n# {TRIED}\nx = c()  # noqa: F821"),
        (
            "a noqa, its Tried sentence wrapped",
            "# A plugin.\n# Tried importing it, but the\n#   import cycles.\nx = c()  # noqa: F821",
        ),
        ("a pyright directive", f"# The types come from the wire.\n# {TRIED}\n# pyright: basic"),
        ("a fmt off", f"# One case per row.\n# {TRIED}\n# fmt: off\nx = [1]"),
        ("a jscpd marker", f"# The totals change apart.\n# {TRIED}\n# jscpd:ignore-start\nx = 1"),
        ("a pytest skip", f"# Only upstream has the icons.\n# {TRIED}\npytest.skip('no icons')"),
        ("a split mark", f"# The SDK warns.\n# {TRIED}\nmark = {IGNORES.replace('(', '(\n    ')}"),
    ),
)
def test_a_reason_above_the_line_passes(text: str) -> None:
    assert broken_rules(APP, text) == PASSES


@pytest.mark.parametrize(
    "text",
    cases(
        ("pyright directive", "# pyright: basic\nimport x"),
        ("fmt off", "# fmt: off\nx = [1]"),
        ("fmt off, its reason after it", f"# fmt: off  # aligned table. {TRIED}\nx = [1]"),
        ("jscpd marker", "# jscpd:ignore-start\nx = c()\n# jscpd:ignore-end"),
        ("jscpd marker inside prose", "x = c()  # keep this jscpd:ignore-start"),
    ),
)
def test_a_directive_with_no_reason_above_fails(text: str) -> None:
    assert broken_rules(APP, text) >= SKIPPED_CHECK


def test_a_reason_above_a_bare_noqa_is_not_enough() -> None:
    text = f"# The loader defines c. {TRIED}\nx = c()  # noqa"
    assert broken_rules(APP, text) == SKIPPED_CHECK


@pytest.mark.parametrize(
    ("want", "code"),
    cases(
        ("mark.skip", SKIPPED_CHECK, "mark = pytest.mark.skip"),
        ("skipif, no reason", SKIPPED_CHECK, 'mark = pytest.mark.skipif(sys.platform == "win32")'),
        ("skipif, no Tried sentence", SKIPPED_CHECK, f"mark = {NO_FORK}"),
        ("skipif", PASSES, f"mark = {NO_FORK}  # {TRIED}"),
        (
            "skipif, Tried inside the call",
            PASSES,
            f"mark = {NO_FORK.replace(', ', f',  # {TRIED}\n')}",
        ),
        ("filter that ignores, no reason", SKIPPED_CHECK, f"mark = {IGNORES}"),
        ("filter that ignores", PASSES, f"mark = {IGNORES}  # The SDK warns on import. {TRIED}"),
        ("filter that raises", PASSES, 'mark = pytest.mark.filterwarnings("error::UserWarning")'),
        (
            "error beside another filter",
            SKIPPED_CHECK,
            'mark = pytest.mark.filterwarnings("error", "ignore::UserWarning")',
        ),
        ("pytest.skip", SKIPPED_CHECK, "pytest.skip()"),
        ("pytest.skip, no Tried sentence", SKIPPED_CHECK, 'pytest.skip(f"no icons: {exc}")'),
        ("importorskip, no reason", SKIPPED_CHECK, 'pytest.importorskip("torch")'),
        (
            "importorskip",
            PASSES,
            f'pytest.importorskip("torch", reason="CI has no GPU")  # {TRIED}',
        ),
        (
            "conftest filter that ignores",
            SKIPPED_CHECK,
            'config.addinivalue_line("filterwarnings", "ignore::UserWarning")',
        ),
        (
            "conftest filter that raises",
            PASSES,
            'config.addinivalue_line("filterwarnings", "error::UserWarning")',
        ),
        ("conftest marker", PASSES, 'config.addinivalue_line("markers", "slow: runs for minutes")'),
    ),
)
def test_a_pytest_skip(want: set[str], code: str) -> None:
    assert broken_rules(IN_TESTS, code) == want


@pytest.mark.parametrize(
    "text",
    cases(
        ("noqa inside a string", 'x = "# noqa"'),
        ("a skip mark inside a string", 'x = "@pytest.mark.skip"'),
        ("jscpd's end marker alone", "x = c()\n# jscpd:ignore-end"),
    ),
)
def test_text_that_only_looks_like_a_skip_passes(text: str) -> None:
    assert broken_rules(APP, text) == PASSES


@pytest.mark.parametrize(
    ("form", "line"),
    cases(
        ("noqa", "# noqa: <rule code> <reason>", "x = 1  # noqa: E501"),
        (
            "pyright",
            "# pyright: ignore[<rule name>] <reason>",
            "a = f()  # pyright: ignore[reportAny]",
        ),
        ("type ignore", "# pyright: ignore[<rule name>] <reason>", "a = f()  # type: ignore[x]"),
        ("jscpd", "# jscpd:ignore-start <reason>, and # jscpd:ignore-end", "# jscpd:ignore-start"),
        ("filter", "<the line that sets the filter>  # <reason>", f"mark = {IGNORES}"),
    ),
)
def test_the_hint_shows_the_form(form: str, line: str) -> None:
    (finding,) = findings(APP, line)
    assert form in finding.hint
