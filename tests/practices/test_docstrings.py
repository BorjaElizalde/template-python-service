import pytest
from helpers import (
    APP,
    DOCSTRING,
    IN_TESTS,
    MIGRATION,
    PASSES,
    ROUTER,
    TOOL,
    broken_rules,
    cases,
)

COMMAND = "@click.command()\ndef run(task_name: str | None = None):"


@pytest.mark.parametrize(
    "docstring",
    cases(
        ("one line", '"""Do the thing."""'),
        ("several lines", '"""Do the thing.\n\n    Long story.\n    """'),
        ("three single quotes", "'''Do the thing.'''"),
        ("an r before it", 'r"""Match \\d+ digits."""'),
        ("plain quotes", '"Do the thing."'),
        ("a blank line above it", '\n    """Do the thing."""'),
    ),
)
def test_an_internal_docstring_in_any_form_fails(docstring: str) -> None:
    assert broken_rules(APP, f"def f():\n    {docstring}\n") == DOCSTRING


@pytest.mark.parametrize(
    ("path", "text"),
    cases(
        ("on a module", APP, '"""Service helpers."""\nimport os\n'),
        ("on a module of the API", ROUTER, '"""User endpoints."""\nimport os\n'),
        ("on a class", APP, 'class Plan:\n    """A plan."""\n'),
        ("on a test", IN_TESTS, 'def test_x():\n    """Checks x."""\n'),
        ("on a migration's function", MIGRATION, 'def upgrade():\n    """Add the table."""\n'),
        ("on a decorated function", APP, '@cache\ndef f():\n    """Do the thing."""\n'),
        ("on an attribute", APP, 'class Fee:\n    x: int\n    """The amount in cents."""\n'),
        (
            "in the middle of a body",
            APP,
            'def f():\n    x = 1\n    """Hold the lock."""\n    g(x)\n',
        ),
        ("above a function", APP, 'x = 1\n"""Callers must hold the lock."""\ndef f(): ...\n'),
        ("on a helper of the API", ROUTER, 'def _offer(load):\n    """Build the offer."""\n'),
        ("on a helper of the MCP tools", TOOL, 'def check(names):\n    """Refuse a name."""\n'),
    ),
)
def test_a_docstring_on_internal_code_fails(path: str, text: str) -> None:
    assert broken_rules(path, text) == DOCSTRING


@pytest.mark.parametrize(
    ("path", "header"),
    cases(
        ("endpoint", ROUTER, '@router.get("/me")\nasync def get_me():'),
        ("API response model", "app/api/v1/responses.py", "class UserResponse(APIBaseModel):"),
        ("API request model", "app/api/v1/core/schemas.py", "class TagCreate(APIBaseModel):"),
        ("API type", "app/api/v1/types.py", "class Locale(StrEnum):"),
        ("shared type", "commons/types.py", "class Currency(StrEnum):"),
        ("MCP tool", TOOL, "@mcp.tool\nasync def list_items():"),
        ("MCP tool in a subpackage", "app/api/mcp/tools/a/b.py", "@mcp.tool\ndef get_guide():"),
        ("MCP output model", "app/api/mcp/responses.py", "class Overview(MCPBaseModel):"),
        ("batch command", "app/batch/main.py", COMMAND),
        ("command in any other file", "tools/case.py", COMMAND),
        ("command group", "app/research/cli.py", '@cli.group("jobs")\ndef jobs():'),
        ("Typer app's callback", "tools/case.py", "@app.callback()\ndef main():"),
    ),
)
def test_a_docstring_with_a_reader_outside_the_code_passes(path: str, header: str) -> None:
    assert broken_rules(path, f'{header}\n    """List the items of the team."""\n') == PASSES


def test_the_message_of_a_migration_passes() -> None:
    assert broken_rules(MIGRATION, '"""add x\n\nRevision ID: abc123\n"""\nimport os\n') == PASSES


@pytest.mark.parametrize(
    "text",
    cases(
        ("assigned to a name", 'SQL = """\nSELECT 1\n"""'),
        ("passed to a call", 'cur.execute(\n    """\n    SELECT 1\n    """\n)'),
        ("an f-string where a docstring would go", 'def f(x):\n    f"""{x}"""'),
        ("bytes where a docstring would go", 'def f():\n    b"""raw"""'),
    ),
)
def test_any_other_string_passes(text: str) -> None:
    assert broken_rules(APP, text) == PASSES
