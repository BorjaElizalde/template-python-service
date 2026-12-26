import pytest
from guard import (
    APP,
    CONFTEST,
    IN_TESTS,
    SILENT,
    STOP,
    TRIED,
    answer,
    cases,
    edit_call,
    says,
    write_call,
)
from practice import Edit

FUNCTION = "def f():\n    pass"
A_TEST = "def test_x():\n    pass"


@pytest.mark.parametrize(
    ("want", "line", "comment"),
    cases(
        ("bare noqa", STOP, "x = 1", "# noqa"),
        ("noqa code, no reason", STOP, "x = c()", "# noqa: F821"),
        (
            "noqa code + 2nd-hash reason",
            SILENT,
            "q = c == True",
            f"# noqa: E712  # SQLAlchemy needs ==. {TRIED}",
        ),
        (
            "type ignore, even with a reason",
            STOP,
            "a = f()",
            f"# type: ignore[assignment] stub is wrong upstream. {TRIED}",
        ),
        ("pyright ignore, no reason", STOP, "a = f()", "# pyright: ignore[reportAssignmentType]"),
        (
            "pyright ignore + reason",
            SILENT,
            "a = f()",
            f"# pyright: ignore[reportAssignmentType]  # stub bug. {TRIED}",
        ),
        ("nosec code, no reason", STOP, "y = load(f)", "# nosec B506"),
        (
            "nosec code + reason",
            SILENT,
            "y = load(f)",
            f"# nosec B506 config file is ours. {TRIED}",
        ),
        ("fmt skip, reason w/o 2nd #", STOP, "x = [1]", f"# fmt: skip keep aligned. {TRIED}"),
        ("fmt skip + 2nd-hash reason", SILENT, "x = [1]", f"# fmt: skip  # keep aligned. {TRIED}"),
    ),
)
def test_a_directive_at_the_end_of_a_line(want: str, line: str, comment: str) -> None:
    assert answer(edit_call(APP, line, f"{line}  {comment}")) == want


@pytest.mark.parametrize(
    ("want", "comment"),
    cases(
        ("pragma no cover", STOP, "# pragma: no cover"),
        ("pragma no cover + reason", SILENT, f"# pragma: no cover runs only on the host. {TRIED}"),
    ),
)
def test_a_pragma_on_a_function(want: str, comment: str) -> None:
    assert answer(edit_call(APP, "def f():", f"def f():  {comment}", FUNCTION)) == want


@pytest.mark.parametrize(
    ("want", "reason"),
    cases(
        ("a why, no Tried sentence", STOP, "defined by the plugin loader"),
        ("Tried with no but", STOP, "defined by the plugin loader. Tried importing it."),
        ("Tried with no why before it", STOP, "Tried importing it, but the import cycles."),
        ("second Tried with no but", STOP, f"defined by the plugin loader. {TRIED} Tried a stub."),
        ("noqa code + reason", SILENT, f"defined by the plugin loader. {TRIED}"),
    ),
)
def test_the_reason_after_a_noqa_code(want: str, reason: str) -> None:
    assert answer(edit_call(APP, "x = c()", f"x = c()  # noqa: F821 {reason}")) == want


@pytest.mark.parametrize(
    ("want", "above"),
    cases(
        ("reason above, code in between", STOP, f"# Defined by the plugin loader. {TRIED}\ny = 1"),
        ("reason on the lines above", SILENT, f"# Defined by the plugin loader.\n# {TRIED}"),
        (
            "a Tried sentence wrapped over two lines",
            SILENT,
            (
                "# Defined by the plugin loader.\n# Tried importing it, but the import\n"
                "#   cycles back into this module."
            ),
        ),
    ),
)
def test_a_reason_on_the_lines_above_a_noqa(want: str, above: str) -> None:
    assert answer(edit_call(APP, "x = c()", f"{above}\nx = c()  # noqa: F821")) == want


@pytest.mark.parametrize(
    ("above", "line"),
    cases(
        ("reason above a bare noqa", f"# Defined by the plugin loader.\n# {TRIED}", "x = c()"),
    ),
)
def test_a_bare_noqa_under_comment_lines_stops(above: str, line: str) -> None:
    assert answer(edit_call(APP, line, f"{above}\n{line}  # noqa")) == STOP


@pytest.mark.parametrize(
    ("want", "rel", "above", "line"),
    cases(
        ("file-level ruff noqa", STOP, APP, "# ruff: noqa: E501", "import x"),
        ("pyright directive, no reason", STOP, APP, "# pyright: basic", "import x"),
        (
            "pyright directive + reason above",
            SILENT,
            APP,
            f"# Generated module; types come from the wire.\n# {TRIED}\n# pyright: basic",
            "import x",
        ),
        ("fmt off, nothing above", STOP, APP, "# fmt: off", "x = [1]"),
        ("fmt off, trailing reason", STOP, APP, f"# fmt: off  # aligned table. {TRIED}", "x = [1]"),
        (
            "fmt off + reason above",
            SILENT,
            IN_TESTS,
            f"# One case per row reads as a spec.\n# {TRIED}\n# fmt: off",
            "x = [1]",
        ),
        ("jscpd marker inside prose", STOP, APP, "# keep this jscpd:ignore-start", "x = c()"),
    ),
)
def test_a_directive_on_a_line_of_its_own(want: str, rel: str, above: str, line: str) -> None:
    assert answer(edit_call(rel, line, f"{above}\n{line}")) == want


@pytest.mark.parametrize(
    ("want", "start"),
    cases(
        ("jscpd ignore-start, no reason", STOP, "# jscpd:ignore-start"),
        (
            "jscpd ignore-start + reason",
            SILENT,
            f"# jscpd:ignore-start the two totals change apart. {TRIED}",
        ),
        (
            "jscpd ignore-start + reason above",
            SILENT,
            f"# The two totals change apart.\n# {TRIED}\n# jscpd:ignore-start",
        ),
    ),
)
def test_a_jscpd_block_around_a_copy(want: str, start: str) -> None:
    assert answer(edit_call(APP, "x = c()", f"{start}\nx = c()\n# jscpd:ignore-end")) == want


@pytest.mark.parametrize(
    ("want", "decorator"),
    cases(
        ("mark.skip, no reason", STOP, "@pytest.mark.skip"),
        ("skipif, no reason", STOP, '@pytest.mark.skipif(sys.platform == "win32")'),
        (
            "skipif reason, no Tried",
            STOP,
            '@pytest.mark.skipif(sys.platform == "win32", reason="no fork on Windows")',
        ),
        (
            "skipif + reason + Tried comment",
            SILENT,
            f'@pytest.mark.skipif(sys.platform == "win32", reason="no fork on Windows")  # {TRIED}',
        ),
        (
            "filterwarnings mark that ignores, no reason",
            STOP,
            '@pytest.mark.filterwarnings("ignore::DeprecationWarning")',
        ),
        (
            "filterwarnings mark, no Tried",
            STOP,
            '@pytest.mark.filterwarnings("ignore::DeprecationWarning")  # the SDK warns on import',
        ),
        (
            "filterwarnings mark + reason",
            SILENT,
            (
                '@pytest.mark.filterwarnings("ignore::DeprecationWarning")'
                f"  # The SDK warns on import. {TRIED}"
            ),
        ),
        (
            "mark with error and another filter",
            STOP,
            '@pytest.mark.filterwarnings("error", "ignore::UserWarning")',
        ),
        (
            "filterwarnings mark that raises",
            SILENT,
            '@pytest.mark.filterwarnings("error::UserWarning")',
        ),
        # The parser reads each call and each comment whole, whatever lines it spans.
        (
            "mark with its filter on the next line + reason above",
            SILENT,
            (
                f"# The SDK warns on import.\n# {TRIED}\n"
                '@pytest.mark.filterwarnings(\n    "ignore::DeprecationWarning"\n)'
            ),
        ),
        (
            "mark with its error filter on the next line",
            SILENT,
            '@pytest.mark.filterwarnings(\n    "error::UserWarning"\n)',
        ),
        (
            "skipif split over lines, its reason inside the call",
            SILENT,
            (
                '@pytest.mark.skipif(\n    sys.platform == "win32",\n'
                f'    reason="no fork on Windows",\n)  # {TRIED}'
            ),
        ),
        (
            "skipif split over lines, its reason between them",
            SILENT,
            (
                f'@pytest.mark.skipif(\n    # {TRIED}\n    sys.platform == "win32",\n'
                '    reason="no fork on Windows",\n)'
            ),
        ),
    ),
)
def test_a_mark_on_a_test(want: str, decorator: str) -> None:
    test = "def test_x():"
    assert answer(edit_call(IN_TESTS, test, f"{decorator}\n{test}", A_TEST)) == want


@pytest.mark.parametrize(
    ("want", "body"),
    cases(
        ("pytest.skip()", STOP, "    pytest.skip()"),
        ("pytest.importorskip, no reason", STOP, '    pytest.importorskip("torch")'),
        (
            "pytest.importorskip + reason + Tried comment",
            SILENT,
            f'    pytest.importorskip("torch", reason="CI has no GPU build")  # {TRIED}',
        ),
        (
            "pytest.skip reason, no Tried",
            STOP,
            '    pytest.skip(f"Lucide icon source unreachable: {exc}")',
        ),
        (
            "pytest.skip + reason above",
            SILENT,
            (
                f"    # The icon list lives only upstream.\n    # {TRIED}\n"
                '    pytest.skip(f"Lucide icon source unreachable: {exc}")'
            ),
        ),
    ),
)
def test_a_skip_in_a_test_body(want: str, body: str) -> None:
    assert answer(edit_call(IN_TESTS, "    pass", body, A_TEST)) == want


@pytest.mark.parametrize(
    ("want", "line"),
    cases(
        (
            "conftest filter that ignores, no reason",
            STOP,
            '    config.addinivalue_line("filterwarnings", "ignore::DeprecationWarning")',
        ),
        (
            "conftest filter split before its name, no reason",
            STOP,
            (
                "    config.addinivalue_line(\n"
                '        "filterwarnings", "ignore::DeprecationWarning"\n    )'
            ),
        ),
        (
            "conftest filter + reason",
            SILENT,
            (
                '    config.addinivalue_line("filterwarnings", "ignore::DeprecationWarning")'
                f"  # The SDK warns. {TRIED}"
            ),
        ),
        (
            "conftest filter that raises",
            SILENT,
            '    config.addinivalue_line("filterwarnings", "error::UserWarning")',
        ),
        (
            "conftest marker line",
            SILENT,
            '    config.addinivalue_line("markers", "slow: runs for minutes")',
        ),
    ),
)
def test_a_line_in_pytest_configure(want: str, line: str) -> None:
    hook = "def pytest_configure(config):"
    assert answer(edit_call(CONFTEST, hook, f"{hook}\n{line}")) == want


@pytest.mark.parametrize(
    "new",
    cases(
        (
            "module mark that shows warnings, no reason",
            'import pytest\n\npytestmark = pytest.mark.filterwarnings("default")',
        ),
    ),
)
def test_a_module_mark_that_lets_warnings_pass_stops(new: str) -> None:
    assert answer(edit_call(IN_TESTS, "import pytest", new)) == STOP


@pytest.mark.parametrize(
    ("want", "edit"),
    cases(
        (
            "old_string ending at the file's last newline",
            STOP,
            edit_call(APP, "x = 1\n", "x = 1  # noqa\n"),
        ),
        ("Write: new file, bare noqa", STOP, write_call(APP, "import os  # noqa\n")),
        (
            "old reason rewritten into the form",
            SILENT,
            edit_call(
                APP,
                "x = 1  # noqa: E501 long URL",
                f"x = 1  # noqa: E501 a long URL cannot wrap. {TRIED}",
            ),
        ),
        (
            "edit next to an old bare noqa",
            SILENT,
            edit_call(APP, "x = 1  # noqa\ny = 1", "x = 1  # noqa\ny = 2"),
        ),
        (
            "reason added above an old skipped check",
            SILENT,
            edit_call(
                APP, "x = c()  # noqa: F821", f"# The stub lacks c. {TRIED}\nx = c()  # noqa: F821"
            ),
        ),
        (
            "Write keeping an old bare noqa",
            SILENT,
            write_call(APP, "import os  # noqa\nx = 2\n", "import os  # noqa\nx = 1\n"),
        ),
        (
            "fmt off, reason above already in file",
            SILENT,
            write_call(
                IN_TESTS,
                f"# One case per row reads as a spec. {TRIED}\n# fmt: off\nx = [1]",
                f"# One case per row reads as a spec. {TRIED}\nx = [1]",
            ),
        ),
    ),
)
def test_only_the_lines_an_edit_adds_are_judged(want: str, edit: Edit) -> None:
    assert answer(edit) == want


@pytest.mark.parametrize(
    ("rel", "old", "new"),
    cases(
        ("noqa inside a string", APP, "x = 1", 'x = "# noqa"'),
        ("a skip mark inside a string", IN_TESTS, "x = 1", 'x = "@pytest.mark.skip"'),
        ("jscpd ignore-end alone skips nothing", APP, "x = c()", "x = c()\n# jscpd:ignore-end"),
        ("not a .py file", "app/case.md", "x", "x  # noqa"),
    ),
)
def test_text_that_only_looks_like_a_skip_is_silent(rel: str, old: str, new: str) -> None:
    assert answer(edit_call(rel, old, new)) == SILENT


@pytest.mark.parametrize(
    ("phrase", "edit"),
    cases(
        (
            "the stop sends the agent to the docs first",
            "Read the current documentation",
            edit_call(APP, "x = 1", "x = 1  # noqa"),
        ),
        (
            "the stop spells out the form",
            "Tried <alternative>, but <why it was discarded>",
            edit_call(APP, "x = 1", "x = 1  # noqa"),
        ),
        # A placeholder for the code, so the form never reads as advice to change the code skipped.
        (
            "the pyright form shows a placeholder for the rule",
            "Write it in this form: # pyright: ignore[<rule name>] <reason>",
            edit_call(APP, "a = f()", "a = f()  # pyright: ignore[reportOptionalMemberAccess]"),
        ),
        (
            "a type ignore gets the pyright form",
            (
                "# pyright: ignore[<rule name>] <reason>  (basedpyright's recommended mode does not"
                " read # type: ignore)"
            ),
            edit_call(
                APP,
                "a = f()",
                f"a = f()  # type: ignore[assignment] stub is wrong upstream. {TRIED}",
            ),
        ),
        (
            "the jscpd form shows the reason and the end marker",
            "Write it in this form: # jscpd:ignore-start <reason>, and # jscpd:ignore-end",
            edit_call(APP, "x = c()", "# jscpd:ignore-start\nx = c()"),
        ),
        (
            "the stop sends the agent to jscpd's docs too",
            "(ruff, basedpyright, bandit, pytest, jscpd)",
            edit_call(APP, "x = c()", "# jscpd:ignore-start\nx = c()"),
        ),
        (
            "the noqa form shows a placeholder for the code",
            "Write it in this form: # noqa: <rule code> <reason>",
            edit_call(APP, "x = 1", "x = 1  # noqa: E501"),
        ),
        (
            "the warning filter form shows where the reason goes",
            "Write it in this form: <the line that sets the filter>  # <reason>",
            edit_call(
                IN_TESTS,
                "def test_x():",
                '@pytest.mark.filterwarnings("ignore")\ndef test_x():',
                A_TEST,
            ),
        ),
    ),
)
def test_message_says(phrase: str, edit: Edit) -> None:
    assert phrase in says(edit)


@pytest.mark.parametrize(
    ("phrase", "edit"),
    cases(
        (
            "the form names no rule the line didn't skip",
            "reportAssignmentType",
            edit_call(APP, "a = f()", "a = f()  # pyright: ignore[reportOptionalMemberAccess]"),
        ),
        (
            "the noqa form names no code the line didn't skip",
            "BLE001",
            edit_call(APP, "x = 1", "x = 1  # noqa: E501"),
        ),
    ),
)
def test_message_leaves_out(phrase: str, edit: Edit) -> None:
    assert phrase not in says(edit)
