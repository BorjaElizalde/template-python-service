import pytest
from helpers import APP, COMMENT, IN_TESTS, PASSES, ROUTER, TRIED, broken_rules, cases


@pytest.mark.parametrize(
    "text",
    cases(
        ("above a line", "# Why: the provider pads amounts.\nx = 1"),
        ("at the end of a line", "x = 1  # the provider pads amounts"),
        ("that starts with a number", "x = 60  # 1 hour"),
        ("that starts with a tool's word", "# Type of the account.\nx = 1"),
        ("divider", "# --------\nx = 1"),
        ("task tag", "# TODO: read it from the config.\nx = 1"),
        ("contract above a function", "# Callers must hold the user lock.\ndef f(): ..."),
        ("between a decorator and its function", "@cache\n# Callers hold the lock.\ndef f(): ..."),
        ("in a body", "def f():\n    # Callers must hold the user lock.\n    return 1"),
        ("why an except", "try:\n    y = f()\nexcept ValueError:  # it sends blanks\n    y = None"),
        ("in the form of a reason, with no skip", f"# The provider pads amounts. {TRIED}\nx = 1"),
        (
            "above a skipped check that has its own reason",
            f"# The provider pads amounts.\nx = c()  # noqa: F821 the stub lacks c. {TRIED}",
        ),
        (
            "above a pytest skip that has its own reason",
            f'# Two providers.\npytest.skip("no fork on Windows")  # {TRIED}',
        ),
        (
            "a reason apart from its skipped check",
            f"# The stub lacks c. {TRIED}\n\nx = c()  # noqa: F821 the stub lacks c. {TRIED}",
        ),
    ),
)
def test_a_comment_fails(text: str) -> None:
    assert broken_rules(APP, text) == COMMENT


@pytest.mark.parametrize(
    "path", cases(("a test", IN_TESTS), ("an API file", ROUTER), ("a script", "x.py"))
)
def test_a_comment_fails_in_any_python_file(path: str) -> None:
    assert broken_rules(path, "x = 1  # the provider pads amounts") == COMMENT


@pytest.mark.parametrize(
    "text",
    cases(
        ("shebang", "#!/usr/bin/env python\nimport os"),
        ("type comment", "x = []  # type: list[int]"),
        ("# inside a string", 'URL = "https://x.test/#anchor"'),
        ("# line inside a triple-quoted argument", 'y = render("""\n# Steps\n""")'),
    ),
)
def test_a_directive_or_a_hash_in_a_string_passes(text: str) -> None:
    assert broken_rules(APP, text) == PASSES
