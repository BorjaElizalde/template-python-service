import pytest
from practice import Edit

from guard import APP, IN_TESTS, REMIND, SILENT, answer, edit_call, says

PYPROJECT = "pyproject.toml"
DEPENDENCIES = 'dependencies = [\n    "fastapi",\n]'
CFG = "configs/default/api.yaml"


@pytest.mark.parametrize(
    ("want", "edit"),
    [
        # Python: every new prose comment reminds.
        pytest.param(
            REMIND,
            edit_call(APP, "x = 1", "# Why: the provider pads amounts.\nx = 1"),
            id="one-line comment",
        ),
        pytest.param(
            REMIND,
            edit_call(APP, "x = 1", "# First line of a story.\n# Second line of the story.\nx = 1"),
            id="two-line comment",
        ),
        pytest.param(
            REMIND,
            edit_call(APP, "# Old line.\nx = 1", "# Old line.\n# New second line.\nx = 1"),
            id="comment grows an old one",
        ),
        pytest.param(
            REMIND,
            edit_call(APP, "# Old line.\nx = 1", "# Old line, reworded.\nx = 1"),
            id="old comment reworded",
        ),
        pytest.param(
            REMIND,
            edit_call(APP, "x = 1", "x = 1\ny = 2  # the provider pads amounts"),
            id="trailing comment on new code",
        ),
        pytest.param(
            REMIND,
            edit_call(APP, "x = 1", "x = 1  # the provider pads amounts"),
            id="comment added to old code",
        ),
        pytest.param(
            REMIND,
            edit_call(
                IN_TESTS,
                "    y = f()",
                "    # The fixture holds two providers.\n    y = f()",
                "def test_x():\n    y = f()",
            ),
            id="new comment in a test",
        ),
        pytest.param(
            REMIND,
            edit_call(APP, "x = 60", "x = 60  # 1 hour"),
            id="comment that starts with a number",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                "if a:\n    # First line.\n    # Second line.\n    x = 1",
                "# First line.\n# Second line.\nx = 1",
            ),
            id="old 2-line comment dedented",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP, "# the provider pads amounts\nx = 1", "x = 1  # the provider pads amounts"
            ),
            id="old comment moved to the end of a line",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP, "x = 1  # the provider pads amounts", "x = 2  # the provider pads amounts"
            ),
            id="code changed beside an old comment",
        ),
        pytest.param(
            SILENT,
            edit_call(APP, "import os", "#!/usr/bin/env python\nimport os"),
            id="directive: shebang",
        ),
        pytest.param(
            SILENT,
            edit_call(APP, "x = []", "x = []  # type: list[int]"),
            id="directive: type comment",
        ),
        pytest.param(
            SILENT,
            edit_call(APP, "x = 1", 'x = 1\nURL = "https://x.test/#anchor"'),
            id="# inside a string",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                "    y = f()",
                '    y = render(\n        """\n        # Steps\n        """\n    )',
                "def f():\n    y = f()",
            ),
            id="# line inside a triple-quoted argument",
        ),
        # TOML, YAML and the Makefile: the same reminder.
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT,
                '    "fastapi",',
                '    # Async sessions need greenlet in production.\n    "fastapi",',
                DEPENDENCIES,
            ),
            id="pyproject.toml comment",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT, '    "fastapi",', '    "fastapi",  # the API framework', DEPENDENCIES
            ),
            id="trailing pyproject comment",
        ),
        pytest.param(
            SILENT,
            edit_call(PYPROJECT, 'name = "x"', 'name = "x"\nurl = "https://x.test/#anchor"'),
            id="# inside a TOML string",
        ),
        pytest.param(
            REMIND,
            edit_call(
                CFG,
                "ttl_minutes: 10",
                "ttl_minutes: 10  # the browser-binding cookie expires with it",
            ),
            id="YAML comment in configs",
        ),
        pytest.param(
            SILENT, edit_call(CFG, "tag: a", "tag: '#a'"), id="# inside a quoted YAML value"
        ),
        pytest.param(
            SILENT,
            edit_call(CFG, "url: a", "url: https://x.test/#frag"),
            id="# glued to a YAML value",
        ),
        pytest.param(
            REMIND,
            edit_call(
                ".github/workflows/gate.yaml",
                "      - run: uv run pytest",
                "      # Runs the whole suite on every PR.\n      - run: uv run pytest",
            ),
            id="gate.yaml comment",
        ),
        pytest.param(
            REMIND,
            edit_call(
                "Makefile",
                "test:\n\tuv run pytest\n",
                "# The gate's test leg.\ntest:\n\tuv run pytest\n",
            ),
            id="Makefile comment",
        ),
        pytest.param(
            SILENT,
            edit_call("Makefile", "x:\n\t@echo a\n", 'x:\n\t@echo "# a"\n'),
            id="# inside a quoted recipe argument",
        ),
    ],
)
def test_answer(want: str, edit: Edit) -> None:
    assert answer(edit) == want


@pytest.mark.parametrize(
    ("phrase", "edit"),
    [
        pytest.param(
            "in a year",
            edit_call(APP, "x = 1", "# The provider pads amounts.\nx = 1"),
            id="comment reminder asks the durability question",
        ),
        pytest.param(
            "in a year",
            edit_call(APP, "def f():", 'def f():\n    """Callers must hold the user lock."""'),
            id="docstring reminder asks it too",
        ),
        pytest.param(
            "reads like history",
            edit_call(
                PYPROJECT,
                '    "fastapi",',
                "    # 2.1 dropped greenlet from its default install; async sessions need it in production.\n"
                '    "fastapi",',
                DEPENDENCIES,
            ),
            id="a version that dropped something",
        ),
        pytest.param(
            "reads like history",
            edit_call(APP, "x = 1", "# The provider no longer pads amounts.\nx = 1"),
            id="no longer",
        ),
        pytest.param(
            "reads like history",
            edit_call(APP, "x = 1", "# Needed since 3.2.\nx = 1"),
            id="since a version",
        ),
        pytest.param(
            "reads like history",
            edit_call(APP, "x = 1", "# The flag was removed in 2.0.\nx = 1"),
            id="removed in a version",
        ),
    ],
)
def test_message_says(phrase: str, edit: Edit) -> None:
    assert phrase in says(edit)


@pytest.mark.parametrize(
    "comment",
    [
        pytest.param(
            "# Async sessions need greenlet in production.", id="a comment that says what holds"
        ),
        pytest.param(
            "# RFC 8252 §7.3: native apps bind an ephemeral loopback port.",
            id="an RFC section number",
        ),
        pytest.param("# Since the lock is held, nothing else writes here.", id="since as a cause"),
        pytest.param("# A dropped connection retries once.", id="a dropped connection"),
        pytest.param("# Balances as of the oldest snapshot.", id="balances as of a date"),
    ],
)
def test_comment_that_reads_like_no_history(comment: str) -> None:
    assert "reads like history" not in says(edit_call(APP, "x = 1", f"{comment}\nx = 1"))
