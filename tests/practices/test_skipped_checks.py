import pytest
from practice import Edit

from guard import (
    APP,
    CONFTEST,
    IN_TESTS,
    REMIND,
    SILENT,
    STOP,
    TRIED,
    answer,
    edit_call,
    says,
    write_call,
)

FUNCTION = "def f():\n    pass"
A_TEST = "def test_x():\n    pass"


@pytest.mark.parametrize(
    ("want", "edit"),
    [
        # A skipped check with no rule code, or no reason in the form.
        pytest.param(STOP, edit_call(APP, "x = 1", "x = 1  # noqa"), id="bare noqa"),
        pytest.param(
            STOP, edit_call(APP, "x = c()", "x = c()  # noqa: F821"), id="noqa code, no reason"
        ),
        pytest.param(
            STOP,
            edit_call(APP, "import x", "# ruff: noqa: E501\nimport x"),
            id="file-level ruff noqa",
        ),
        pytest.param(
            STOP,
            edit_call(
                APP,
                "a = f()",
                f"a = f()  # type: ignore[assignment] stub is wrong upstream. {TRIED}",
            ),
            id="type ignore, even with a reason",
        ),
        pytest.param(
            STOP,
            edit_call(APP, "a = f()", "a = f()  # pyright: ignore[reportAssignmentType]"),
            id="pyright ignore, no reason",
        ),
        pytest.param(
            STOP,
            edit_call(APP, "import x", "# pyright: basic\nimport x"),
            id="pyright directive, no reason",
        ),
        pytest.param(
            STOP,
            edit_call(APP, "y = load(f)", "y = load(f)  # nosec B506"),
            id="nosec code, no reason",
        ),
        pytest.param(
            STOP,
            edit_call(APP, "def f():", "def f():  # pragma: no cover", FUNCTION),
            id="pragma no cover",
        ),
        pytest.param(
            STOP,
            edit_call(APP, "x = [1]", f"x = [1]  # fmt: skip keep aligned. {TRIED}"),
            id="fmt skip, reason w/o 2nd #",
        ),
        pytest.param(
            STOP,
            edit_call(APP, "x = [1]", f"# fmt: off  # aligned table. {TRIED}\nx = [1]"),
            id="fmt off, trailing reason",
        ),
        pytest.param(
            STOP, edit_call(APP, "x = [1]", "# fmt: off\nx = [1]"), id="fmt off, nothing above"
        ),
        pytest.param(
            STOP,
            edit_call(IN_TESTS, "def test_x():", "@pytest.mark.skip\ndef test_x():", A_TEST),
            id="mark.skip, no reason",
        ),
        pytest.param(
            STOP,
            edit_call(
                IN_TESTS,
                "def test_x():",
                '@pytest.mark.skipif(sys.platform == "win32")\ndef test_x():',
                A_TEST,
            ),
            id="skipif, no reason",
        ),
        pytest.param(
            STOP, edit_call(IN_TESTS, "    pass", "    pytest.skip()", A_TEST), id="pytest.skip()"
        ),
        pytest.param(
            STOP,
            edit_call(
                IN_TESTS,
                "def test_x():",
                '@pytest.mark.filterwarnings("ignore::DeprecationWarning")\ndef test_x():',
                A_TEST,
            ),
            id="filterwarnings mark that ignores, no reason",
        ),
        pytest.param(
            STOP,
            edit_call(
                IN_TESTS,
                "import pytest",
                'import pytest\n\npytestmark = pytest.mark.filterwarnings("default")',
            ),
            id="module mark that shows warnings, no reason",
        ),
        pytest.param(
            STOP,
            edit_call(
                IN_TESTS,
                "def test_x():",
                '@pytest.mark.filterwarnings("error", "ignore::UserWarning")\ndef test_x():',
                A_TEST,
            ),
            id="mark with error and another filter",
        ),
        pytest.param(
            STOP,
            edit_call(
                IN_TESTS,
                "def test_x():",
                '@pytest.mark.filterwarnings("ignore::DeprecationWarning")  # the SDK warns on import\n'
                "def test_x():",
                A_TEST,
            ),
            id="filterwarnings mark, no Tried",
        ),
        pytest.param(
            STOP,
            edit_call(
                CONFTEST,
                "def pytest_configure(config):",
                "def pytest_configure(config):\n"
                '    config.addinivalue_line("filterwarnings", "ignore::DeprecationWarning")',
            ),
            id="conftest filter that ignores, no reason",
        ),
        pytest.param(
            STOP,
            edit_call(
                CONFTEST,
                "def pytest_configure(config):",
                "def pytest_configure(config):\n    config.addinivalue_line(\n"
                '        "filterwarnings", "ignore::DeprecationWarning"\n    )',
            ),
            id="conftest filter split before its name, no reason",
        ),
        pytest.param(
            STOP,
            edit_call(APP, "x = c()", "# jscpd:ignore-start\nx = c()\n# jscpd:ignore-end"),
            id="jscpd ignore-start, no reason",
        ),
        pytest.param(
            STOP,
            edit_call(APP, "x = c()", "# keep this jscpd:ignore-start\nx = c()"),
            id="jscpd marker inside prose",
        ),
        pytest.param(STOP, write_call(APP, "import os  # noqa\n"), id="Write: new file, bare noqa"),
        pytest.param(
            STOP,
            edit_call(APP, "x = c()", "x = c()  # noqa: F821 defined by the plugin loader"),
            id="a why, no Tried sentence",
        ),
        pytest.param(
            STOP,
            edit_call(
                APP,
                "x = c()",
                "x = c()  # noqa: F821 defined by the plugin loader. Tried importing it.",
            ),
            id="Tried with no but",
        ),
        pytest.param(
            STOP,
            edit_call(
                APP, "x = c()", "x = c()  # noqa: F821 Tried importing it, but the import cycles."
            ),
            id="Tried with no why before it",
        ),
        pytest.param(
            STOP,
            edit_call(
                APP,
                "x = c()",
                f"x = c()  # noqa: F821 defined by the plugin loader. {TRIED} Tried a stub.",
            ),
            id="second Tried with no but",
        ),
        pytest.param(
            STOP,
            edit_call(
                APP, "x = c()", f"# Defined by the plugin loader.\n# {TRIED}\nx = c()  # noqa"
            ),
            id="reason above a bare noqa",
        ),
        pytest.param(
            STOP,
            edit_call(
                APP,
                "x = c()",
                f"# Defined by the plugin loader. {TRIED}\ny = 1\nx = c()  # noqa: F821",
            ),
            id="reason above, code in between",
        ),
        pytest.param(
            STOP,
            edit_call(
                IN_TESTS,
                "def test_x():",
                '@pytest.mark.skipif(sys.platform == "win32", reason="no fork on Windows")\ndef test_x():',
                A_TEST,
            ),
            id="skipif reason, no Tried",
        ),
        pytest.param(
            STOP,
            edit_call(
                IN_TESTS,
                "    pass",
                '    pytest.skip(f"Lucide icon source unreachable: {exc}")',
                A_TEST,
            ),
            id="pytest.skip reason, no Tried",
        ),
        pytest.param(
            STOP,
            edit_call(APP, "x = 1\n", "x = 1  # noqa\n"),
            id="old_string ending at the file's last newline",
        ),
        pytest.param(
            STOP,
            edit_call(APP, "a = 1\nb = 1", "# A comment.\na = 1\nb = 1  # noqa"),
            id="stop wins over a reminder",
        ),
        # A rule code and a reason in the form, on the line or above.
        pytest.param(
            SILENT,
            edit_call(
                APP, "x = c()", f"x = c()  # noqa: F821 defined by the plugin loader. {TRIED}"
            ),
            id="noqa code + reason",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP, "q = c == True", f"q = c == True  # noqa: E712  # SQLAlchemy needs ==. {TRIED}"
            ),
            id="noqa code + 2nd-hash reason",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                "a = f()",
                f"a = f()  # pyright: ignore[reportAssignmentType]  # stub bug. {TRIED}",
            ),
            id="pyright ignore + reason",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP, "y = load(f)", f"y = load(f)  # nosec B506 config file is ours. {TRIED}"
            ),
            id="nosec code + reason",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                "def f():",
                f"def f():  # pragma: no cover runs only on the host. {TRIED}",
                FUNCTION,
            ),
            id="pragma no cover + reason",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                "x = c()",
                f"# jscpd:ignore-start the two totals change apart. {TRIED}\nx = c()\n# jscpd:ignore-end",
            ),
            id="jscpd ignore-start + reason",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "x = c()",
                f"# The two totals change apart.\n# {TRIED}\n# jscpd:ignore-start\nx = c()\n# jscpd:ignore-end",
            ),
            id="jscpd ignore-start + reason above",
        ),
        pytest.param(
            SILENT,
            edit_call(APP, "x = c()", "x = c()\n# jscpd:ignore-end"),
            id="jscpd ignore-end alone skips nothing",
        ),
        pytest.param(
            SILENT,
            edit_call(APP, "x = [1]", f"x = [1]  # fmt: skip  # keep aligned. {TRIED}"),
            id="fmt skip + 2nd-hash reason",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP, "x = c()", f"# Defined by the plugin loader.\n# {TRIED}\nx = c()  # noqa: F821"
            ),
            id="reason on the lines above",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "x = c()",
                "# Defined by the plugin loader.\n# Tried importing it, but the import\n"
                "#   cycles back into this module.\nx = c()  # noqa: F821",
            ),
            id="a Tried sentence wrapped over two lines",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "import x",
                f"# Generated module; types come from the wire.\n# {TRIED}\n# pyright: basic\nimport x",
            ),
            id="pyright directive + reason above",
        ),
        pytest.param(
            REMIND,
            edit_call(
                IN_TESTS,
                "x = [1]",
                f"# One case per row reads as a spec.\n# {TRIED}\n# fmt: off\nx = [1]",
            ),
            id="fmt off + reason above",
        ),
        pytest.param(
            SILENT,
            write_call(
                IN_TESTS,
                f"# One case per row reads as a spec. {TRIED}\n# fmt: off\nx = [1]",
                f"# One case per row reads as a spec. {TRIED}\nx = [1]",
            ),
            id="fmt off, reason above already in file",
        ),
        pytest.param(
            REMIND,
            edit_call(
                IN_TESTS,
                "def test_x():",
                f'@pytest.mark.skipif(sys.platform == "win32", reason="no fork on Windows")  # {TRIED}\n'
                "def test_x():",
                A_TEST,
            ),
            id="skipif + reason + Tried comment",
        ),
        pytest.param(
            REMIND,
            edit_call(
                IN_TESTS,
                "    pass",
                f"    # The icon list lives only upstream.\n    # {TRIED}\n"
                '    pytest.skip(f"Lucide icon source unreachable: {exc}")',
                A_TEST,
            ),
            id="pytest.skip + reason above",
        ),
        pytest.param(
            REMIND,
            edit_call(
                IN_TESTS,
                "def test_x():",
                f'@pytest.mark.filterwarnings("ignore::DeprecationWarning")  # The SDK warns on import. {TRIED}\n'
                "def test_x():",
                A_TEST,
            ),
            id="filterwarnings mark + reason",
        ),
        pytest.param(
            REMIND,
            edit_call(
                IN_TESTS,
                "def test_x():",
                f"# The SDK warns on import.\n# {TRIED}\n"
                '@pytest.mark.filterwarnings(\n    "ignore::DeprecationWarning"\n)\ndef test_x():',
                A_TEST,
            ),
            id="mark with its filter on the next line + reason above",
        ),
        pytest.param(
            SILENT,
            edit_call(
                IN_TESTS,
                "def test_x():",
                '@pytest.mark.filterwarnings("error::UserWarning")\ndef test_x():',
                A_TEST,
            ),
            id="filterwarnings mark that raises",
        ),
        pytest.param(
            REMIND,
            edit_call(
                CONFTEST,
                "def pytest_configure(config):",
                "def pytest_configure(config):\n"
                f'    config.addinivalue_line("filterwarnings", "ignore::DeprecationWarning")  # The SDK warns. {TRIED}',
            ),
            id="conftest filter + reason",
        ),
        pytest.param(
            SILENT,
            edit_call(
                CONFTEST,
                "def pytest_configure(config):",
                'def pytest_configure(config):\n    config.addinivalue_line("filterwarnings", "error::UserWarning")',
            ),
            id="conftest filter that raises",
        ),
        pytest.param(
            SILENT,
            edit_call(
                CONFTEST,
                "def pytest_configure(config):",
                'def pytest_configure(config):\n    config.addinivalue_line("markers", "slow: runs for minutes")',
            ),
            id="conftest marker line",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                "x = 1  # noqa: E501 long URL",
                f"x = 1  # noqa: E501 a long URL cannot wrap. {TRIED}",
            ),
            id="old reason rewritten into the form",
        ),
        pytest.param(
            SILENT,
            edit_call(APP, "x = 1  # noqa\ny = 1", "x = 1  # noqa\ny = 2"),
            id="edit next to an old bare noqa",
        ),
        pytest.param(
            SILENT,
            write_call(APP, "import os  # noqa\nx = 2\n", "import os  # noqa\nx = 1\n"),
            id="Write keeping an old bare noqa",
        ),
        pytest.param(SILENT, edit_call("app/case.md", "x", "x  # noqa"), id="not a .py file"),
        # The parser reads each call and each comment whole, whatever lines it spans.
        pytest.param(
            SILENT,
            edit_call(
                IN_TESTS,
                "def test_x():",
                '@pytest.mark.filterwarnings(\n    "error::UserWarning"\n)\ndef test_x():',
                A_TEST,
            ),
            id="mark with its error filter on the next line",
        ),
        pytest.param(
            REMIND,
            edit_call(
                IN_TESTS,
                "def test_x():",
                '@pytest.mark.skipif(\n    sys.platform == "win32",\n    reason="no fork on Windows",\n'
                f")  # {TRIED}\ndef test_x():",
                A_TEST,
            ),
            id="skipif split over lines, its reason inside the call",
        ),
        pytest.param(SILENT, edit_call(APP, "x = 1", 'x = "# noqa"'), id="noqa inside a string"),
        pytest.param(
            SILENT,
            edit_call(IN_TESTS, "x = 1", 'x = "@pytest.mark.skip"'),
            id="a skip mark inside a string",
        ),
    ],
)
def test_answer(want: str, edit: Edit) -> None:
    assert answer(edit) == want


@pytest.mark.parametrize(
    ("phrase", "edit"),
    [
        pytest.param(
            "Read the current documentation",
            edit_call(APP, "x = 1", "x = 1  # noqa"),
            id="the stop sends the agent to the docs first",
        ),
        pytest.param(
            "Tried <alternative>, but <why it was discarded>",
            edit_call(APP, "x = 1", "x = 1  # noqa"),
            id="the stop spells out the form",
        ),
        # A placeholder for the code, so the form never reads as advice to change the code skipped.
        pytest.param(
            "Write it in this form: # pyright: ignore[<rule name>] <reason>",
            edit_call(APP, "a = f()", "a = f()  # pyright: ignore[reportOptionalMemberAccess]"),
            id="the pyright form shows a placeholder for the rule",
        ),
        pytest.param(
            "# pyright: ignore[<rule name>] <reason>  (basedpyright's recommended mode does not read # type: ignore)",
            edit_call(
                APP,
                "a = f()",
                f"a = f()  # type: ignore[assignment] stub is wrong upstream. {TRIED}",
            ),
            id="a type ignore gets the pyright form",
        ),
        pytest.param(
            "Write it in this form: # jscpd:ignore-start <reason>, and # jscpd:ignore-end",
            edit_call(APP, "x = c()", "# jscpd:ignore-start\nx = c()"),
            id="the jscpd form shows the reason and the end marker",
        ),
        pytest.param(
            "(ruff, basedpyright, bandit, pytest, jscpd)",
            edit_call(APP, "x = c()", "# jscpd:ignore-start\nx = c()"),
            id="the stop sends the agent to jscpd's docs too",
        ),
        pytest.param(
            "Write it in this form: # noqa: <rule code> <reason>",
            edit_call(APP, "x = 1", "x = 1  # noqa: E501"),
            id="the noqa form shows a placeholder for the code",
        ),
        pytest.param(
            "Write it in this form: <the line that sets the filter>  # <reason>",
            edit_call(
                IN_TESTS,
                "def test_x():",
                '@pytest.mark.filterwarnings("ignore")\ndef test_x():',
                A_TEST,
            ),
            id="the warning filter form shows where the reason goes",
        ),
    ],
)
def test_message_says(phrase: str, edit: Edit) -> None:
    assert phrase in says(edit)


@pytest.mark.parametrize(
    ("phrase", "edit"),
    [
        pytest.param(
            "reportAssignmentType",
            edit_call(APP, "a = f()", "a = f()  # pyright: ignore[reportOptionalMemberAccess]"),
            id="the form names no rule the line didn't skip",
        ),
        pytest.param(
            "BLE001",
            edit_call(APP, "x = 1", "x = 1  # noqa: E501"),
            id="the noqa form names no code the line didn't skip",
        ),
    ],
)
def test_message_leaves_out(phrase: str, edit: Edit) -> None:
    assert phrase not in says(edit)
