import pytest
from guard import (
    APP,
    IN_TESTS,
    REMIND,
    ROUTER,
    SILENT,
    STOP,
    TRIED,
    answer,
    cases,
    edit_call,
    says,
)

PYPROJECT = "pyproject.toml"
DEPENDENCIES = 'dependencies = [\n    "fastapi",\n]'
CFG = "configs/default/api.yaml"


@pytest.mark.parametrize(
    ("old", "new"),
    cases(
        ("one-line comment", "x = 1", "# Why: the provider pads amounts.\nx = 1"),
        (
            "two-line comment",
            "x = 1",
            "# First line of a story.\n# Second line of the story.\nx = 1",
        ),
        (
            "comment grows an old one",
            "# Old line.\nx = 1",
            "# Old line.\n# New second line.\nx = 1",
        ),
        ("old comment reworded", "# Old line.\nx = 1", "# Old line, reworded.\nx = 1"),
        ("trailing comment on new code", "x = 1", "x = 1\ny = 2  # the provider pads amounts"),
        ("comment added to old code", "x = 1", "x = 1  # the provider pads amounts"),
        ("comment that starts with a number", "x = 60", "x = 60  # 1 hour"),
        ("comment that starts with a backtick", "x = 1", "# `x` counts from one.\nx = 1"),
        ("comment that starts with a tool's word", "x = 1", "# Type of the account.\nx = 1"),
        ("divider", "x = 1", "# --------\nx = 1"),
        ("task tag", "x = 1", "# TODO: read it from the config.\nx = 1"),
        (
            "contract above a function",
            "def f(): ...",
            "# Callers must hold the user lock.\ndef f(): ...",
        ),
        (
            "contract between a decorator and its function",
            "@cache\ndef f(): ...",
            "@cache\n# Callers must hold the user lock.\ndef f(): ...",
        ),
        (
            "contract in the body",
            "def f():\n    return 1",
            "def f():\n    # Callers must hold the user lock.\n    return 1",
        ),
        (
            "docstring turned into a comment",
            'def f():\n    """Callers must hold the user lock."""\n    return 1',
            "def f():\n    # Callers must hold the user lock.\n    return 1",
        ),
        (
            "reason on a new except",
            "y = f()",
            "try:\n    y = f()\nexcept ValueError:  # the provider sends blanks\n    y = None",
        ),
        (
            "reason in the form of a skipped check, with no skipped check",
            "x = 1",
            f"# The provider pads amounts. {TRIED}\nx = 1",
        ),
        (
            "comment above a skipped check that has its own reason",
            "x = c()",
            f"# The provider pads amounts.\nx = c()  # noqa: F821 the stub lacks c. {TRIED}",
        ),
        (
            "comment above a pytest skip that has its own reason",
            "pytest.skip()",
            f'# Two providers.\npytest.skip("no fork on Windows")  # {TRIED}',
        ),
        (
            "reason apart from its skipped check",
            "x = c()",
            f"# The stub lacks c. {TRIED}\n\nx = c()  # noqa: F821 the stub lacks c. {TRIED}",
        ),
    ),
)
def test_a_new_comment_in_python_stops(old: str, new: str) -> None:
    assert answer(edit_call(APP, old, new)) == STOP


@pytest.mark.parametrize(
    "rel", cases(("in a test", IN_TESTS), ("beside the endpoints", ROUTER), ("in a script", "x.py"))
)
def test_a_new_comment_stops_in_any_python_file(rel: str) -> None:
    assert answer(edit_call(rel, "x = 1", "# The provider pads amounts.\nx = 1")) == STOP


def test_the_stop_names_each_comment() -> None:
    stop = says(edit_call(APP, "x = 1", "# The provider pads amounts.\nx = 1  # 1 hour"))
    assert "- `# The provider pads amounts.`\n- `# 1 hour`" in stop


@pytest.mark.parametrize(
    ("old", "new"),
    cases(
        (
            "old 2-line comment dedented",
            "if a:\n    # First line.\n    # Second line.\n    x = 1",
            "# First line.\n# Second line.\nx = 1",
        ),
        (
            "old comment moved to the end of a line",
            "# the provider pads amounts\nx = 1",
            "x = 1  # the provider pads amounts",
        ),
        (
            "code changed beside an old comment",
            "x = 1  # the provider pads amounts",
            "x = 2  # the provider pads amounts",
        ),
    ),
)
def test_an_old_comment_the_edit_moves_or_keeps_is_silent(old: str, new: str) -> None:
    assert answer(edit_call(APP, old, new)) == SILENT


@pytest.mark.parametrize(
    ("old", "new", "file"),
    cases(
        ("directive: shebang", "import os", "#!/usr/bin/env python\nimport os", None),
        ("directive: type comment", "x = []", "x = []  # type: list[int]", None),
        ("# inside a string", "x = 1", 'x = 1\nURL = "https://x.test/#anchor"', None),
        (
            "# line inside a triple-quoted argument",
            "    y = f()",
            '    y = render(\n        """\n        # Steps\n        """\n    )',
            "def f():\n    y = f()",
        ),
    ),
)
def test_a_directive_or_a_hash_in_a_string_is_silent(old: str, new: str, file: str | None) -> None:
    assert answer(edit_call(APP, old, new, file)) == SILENT


@pytest.mark.parametrize(
    "new",
    cases(
        (
            "pyproject.toml comment",
            '    # Async sessions need greenlet in production.\n    "fastapi",',
        ),
        ("trailing pyproject comment", '    "fastapi",  # the API framework'),
    ),
)
def test_a_comment_on_a_dependency_reminds(new: str) -> None:
    assert answer(edit_call(PYPROJECT, '    "fastapi",', new, DEPENDENCIES)) == REMIND


@pytest.mark.parametrize(
    ("rel", "old", "new"),
    cases(
        (
            "YAML comment in configs",
            CFG,
            "ttl_minutes: 10",
            "ttl_minutes: 10  # the browser-binding cookie expires with it",
        ),
        (
            "gate.yaml comment",
            ".github/workflows/gate.yaml",
            "      - run: uv run pytest",
            "      # Runs the whole suite on every PR.\n      - run: uv run pytest",
        ),
        (
            "Makefile comment",
            "Makefile",
            "test:\n\tuv run pytest\n",
            "# The gate's test leg.\ntest:\n\tuv run pytest\n",
        ),
    ),
)
def test_a_new_comment_in_yaml_or_a_makefile_reminds(rel: str, old: str, new: str) -> None:
    assert answer(edit_call(rel, old, new)) == REMIND


@pytest.mark.parametrize(
    ("rel", "old", "new"),
    cases(
        (
            "# inside a TOML string",
            PYPROJECT,
            'name = "x"',
            'name = "x"\nurl = "https://x.test/#anchor"',
        ),
        ("# inside a quoted YAML value", CFG, "tag: a", "tag: '#a'"),
        ("# glued to a YAML value", CFG, "url: a", "url: https://x.test/#frag"),
        ("# inside a quoted recipe argument", "Makefile", "x:\n\t@echo a\n", 'x:\n\t@echo "# a"\n'),
    ),
)
def test_a_hash_inside_a_toml_yaml_or_makefile_value_is_silent(
    rel: str, old: str, new: str
) -> None:
    assert answer(edit_call(rel, old, new)) == SILENT


@pytest.mark.parametrize(
    ("old", "new"),
    cases(
        (
            "comment reminder asks the durability question",
            "ttl: 1",
            "# The cookie expires with it.\nttl: 1",
        ),
    ),
)
def test_the_reminder_asks_whether_it_holds_in_a_year(old: str, new: str) -> None:
    assert "in a year" in says(edit_call(CFG, old, new))


@pytest.mark.parametrize(
    "comment",
    cases(
        ("no longer", "# The provider no longer pads amounts."),
        ("since a version", "# Needed since 3.2."),
        ("removed in a version", "# The flag was removed in 2.0."),
    ),
)
def test_a_comment_that_reads_like_history_says_so(comment: str) -> None:
    assert "reads like history" in says(edit_call(CFG, "ttl: 1", f"{comment}\nttl: 1"))


@pytest.mark.parametrize(
    "comment",
    cases(
        (
            "a version that dropped something",
            (
                "    # 2.1 dropped greenlet from its default install; async sessions need it in"
                " production."
            ),
        ),
    ),
)
def test_a_version_that_dropped_a_dependency_reads_like_history(comment: str) -> None:
    edit = edit_call(PYPROJECT, '    "fastapi",', f'{comment}\n    "fastapi",', DEPENDENCIES)
    assert "reads like history" in says(edit)


@pytest.mark.parametrize(
    "comment",
    cases(
        ("a comment that says what holds", "# Async sessions need greenlet in production."),
        ("an RFC section number", "# RFC 8252 §7.3: native apps bind an ephemeral loopback port."),
        ("since as a cause", "# Since the lock is held, nothing else writes here."),
        ("a dropped connection", "# A dropped connection retries once."),
        ("balances as of a date", "# Balances as of the oldest snapshot."),
    ),
)
def test_comment_that_reads_like_no_history(comment: str) -> None:
    assert "reads like history" not in says(edit_call(CFG, "ttl: 1", f"{comment}\nttl: 1"))
