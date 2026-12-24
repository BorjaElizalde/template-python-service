import pytest
from guard import (
    APP,
    EVERY_PART,
    IN_TESTS,
    MIGRATION,
    NO_PART,
    REMIND,
    ROUTER,
    SILENT,
    STOP,
    TOOL,
    TRIED,
    answer,
    cases,
    edit_call,
    says,
    write_call,
)
from practice import Stack

ARGS = '    """Do the thing.\n\n    Args:\n        x: the thing.\n    """'
BATCH_CLI = "app/batch/main.py"
RUN = "@click.command()\ndef run(task_name: str | None = None):"
GET_ME = '@router.get("/me")\nasync def get_me():'
LIST_ITEMS = "@mcp.tool\nasync def list_items():"
BATCH = Stack(package="app", parts=frozenset({"batch"}))
API = Stack(package="app", parts=frozenset({"api"}))
DATABASE = Stack(package="app", parts=frozenset({"database"}))


@pytest.mark.parametrize(
    "docstring",
    cases(
        ("one-line docstring", '    """Do the thing."""'),
        ("multi-line docstring", '    """Do the thing.\n\n    Long story.\n    """'),
        ("single-quote triple docstring", "    '''Do the thing.'''"),
        ("r-prefixed docstring", '    r"""Match \\d+ digits."""'),
        ("U-prefixed docstring", '    U"""Do the thing."""'),
        ("plain-quote docstring", '    "Do the thing."'),
        ("blank line between def and docstring", '\n    """Do the thing."""'),
        (
            "prose that starts with Returns",
            '    """Returns None when the user has no provider, so callers skip it."""',
        ),
    ),
)
def test_an_internal_function_docstring_in_any_form_stops(docstring: str) -> None:
    assert answer(edit_call(APP, "def f():", f"def f():\n{docstring}")) == STOP


@pytest.mark.parametrize(
    ("rel", "header", "docstring"),
    cases(
        ("class docstring", APP, "class Plan:", '    """A plan."""'),
        ("test docstring", IN_TESTS, "def test_x():", '    """Checks x."""'),
        (
            "migration function docstring",
            MIGRATION,
            "def upgrade() -> None:",
            '    """Upgrade schema."""',
        ),
        ("Args: on a function", APP, "def f(x):", ARGS),
        ("decorated function", APP, "@cache\ndef f():", '    """Do the thing."""'),
        (
            "helper beside the endpoints",
            ROUTER,
            "def _offer(load: Load) -> Offer:",
            '    """Build the offer."""',
        ),
        (
            "helper beside the MCP tools",
            TOOL,
            "def check_names(names: list[str]):",
            '    """Refuse an unknown name."""',
        ),
    ),
)
def test_a_docstring_on_internal_code_stops(rel: str, header: str, docstring: str) -> None:
    assert answer(edit_call(rel, header, f"{header}\n{docstring}")) == STOP


@pytest.mark.parametrize(
    ("old", "new"),
    cases(
        ("reworded", '    """Do the thing."""', '    """Do the thing well."""'),
        (
            "longer, its first line kept",
            '    """Do the thing.\n    """',
            '    """Do the thing.\n\n    Long story.\n    """',
        ),
    ),
)
def test_a_change_to_an_old_internal_docstring_stops(old: str, new: str) -> None:
    assert answer(edit_call(APP, old, new, f"def f():\n{old}\n    return 1")) == STOP


@pytest.mark.parametrize(
    ("rel", "header", "docstring"),
    cases(
        ("endpoint", ROUTER, GET_ME, '    """Return the signed-in user."""'),
        (
            "API response model",
            "app/api/v1/responses.py",
            "class UserResponse(APIBaseModel):",
            '    """A user of the team."""',
        ),
        (
            "API request model",
            "app/api/v1/core/schemas.py",
            "class TagCreate(APIBaseModel):",
            '    """A tag to add to an item."""',
        ),
        (
            "enum on the wire",
            "app/types.py",
            "class Status(str, Enum):",
            '    """How urgent an item is."""',
        ),
        ("MCP tool", TOOL, LIST_ITEMS, '    """List the team\'s items."""'),
        (
            "MCP tool in a subpackage",
            "app/api/mcp/tools/guides/case.py",
            "@mcp.tool\nasync def get_guide():",
            '    """Call this first."""',
        ),
        (
            "MCP output model",
            "app/api/mcp/responses.py",
            "class OverviewResponse(MCPBaseModel):",
            '    """Current net position."""',
        ),
        (
            "API type",
            "app/api/v1/types.py",
            "class Locale(StrEnum):",
            '    """The language of the answer."""',
        ),
        ("batch CLI command", BATCH_CLI, RUN, '    """Run the named batch task."""'),
        ("command in any other file", "tools/case.py", RUN, '    """Serve the app locally."""'),
        (
            "command group",
            "app/research/cli.py",
            '@cli.group("jobs")\ndef jobs():',
            '    """Work with the queue."""',
        ),
        (
            "Typer app's callback",
            "tools/case.py",
            "@app.callback()\ndef main():",
            '    """Manage the local app."""',
        ),
        (
            "enum on the wire in a shared package",
            "commons/types.py",
            "class Currency(StrEnum):",
            '    """The currency of an amount."""',
        ),
        (
            "Returns: on an MCP tool",
            TOOL,
            LIST_ITEMS,
            '    """List them.\n\n    Returns:\n        The items.\n    """',
        ),
    ),
)
def test_a_docstring_on_the_outside_surface_reminds(rel: str, header: str, docstring: str) -> None:
    assert answer(edit_call(rel, header, f"{header}\n{docstring}")) == REMIND


@pytest.mark.parametrize(
    ("want", "old", "new", "file"),
    cases(
        (
            "under a multi-line signature",
            STOP,
            ") -> int:",
            ') -> int:\n    """Return x."""',
            "async def f(\n    x: int,\n) -> int:\n    return x",
        ),
        (
            "bare opening quote already in the file",
            STOP,
            "def f():\n    pass",
            'def f():\n    """\n    Do the thing.\n    """\n    pass',
            'SQL = """\nSELECT 1\n"""\n\ndef f():\n    pass',
        ),
        (
            "module docstring under a leading comment",
            STOP,
            "import os",
            '"""Service helpers."""\nimport os',
            "# Generated by tools/x.py.\nimport os\n",
        ),
    ),
)
def test_a_docstring_is_found_among_the_lines_around_it(
    want: str, old: str, new: str, file: str
) -> None:
    assert answer(edit_call(APP, old, new, file)) == want


@pytest.mark.parametrize(
    ("want", "old", "new"),
    cases(
        (
            "contract moved into the docstring",
            STOP,
            "# Callers must hold the user lock.\ndef f():",
            'def f():\n    """Callers must hold the user lock."""',
        ),
        (
            "old docstring moves into a class",
            SILENT,
            'def f():\n    """Do the thing."""\n    pass',
            'class A:\n    def f():\n        """Do the thing."""\n        pass',
        ),
    ),
)
def test_moved_text_stops_only_when_it_becomes_a_docstring(want: str, old: str, new: str) -> None:
    assert answer(edit_call(APP, old, new)) == want


@pytest.mark.parametrize(
    ("rel", "above", "below"),
    cases(
        ("above a function", APP, "", "def f():"),
        ("above a class", APP, "", "class Plan:"),
        ("above a decorator", APP, "", "@cache\ndef f():"),
        ("between a decorator and its function", APP, "@cache\n", "def f():"),
        (
            "below the decorator of a class's first method",
            APP,
            "class Plan:\n    @property\n",
            "    def f(self):",
        ),
        ("above a helper beside the endpoints", ROUTER, "", "def _offer(load: Load) -> Offer:"),
        ("above a test", IN_TESTS, "", "def test_x():"),
    ),
)
def test_a_comment_above_an_internal_definition_stops(rel: str, above: str, below: str) -> None:
    commented = f"# Callers must hold the user lock.\n{below}"
    assert answer(edit_call(rel, below, commented, f"{above}{below}\n        pass")) == STOP


@pytest.mark.parametrize(
    "comment",
    cases(
        ("a backtick", "# `rows` must be sorted by time."),
        ("two backticks", "# ``rows`` must be sorted by time."),
        ("a quote", '# "rows" must be sorted by time.'),
        ("a bracket", "# (Callers hold the user lock.)"),
    ),
)
def test_a_comment_above_that_starts_with_a_mark_stops(comment: str) -> None:
    assert answer(edit_call(APP, "def f():", f"{comment}\ndef f():", "def f():\n    pass")) == STOP


@pytest.mark.parametrize(
    ("rel", "old", "new"),
    cases(
        ("above an endpoint", ROUTER, GET_ME, f"# The provider retries for a day.\n{GET_ME}"),
        (
            "first in the body",
            APP,
            "def f():",
            "def f():\n    # Callers must hold the user lock.",
        ),
        (
            "first in the body of a class that starts with a method",
            APP,
            "class Plan:\n    def f(self):",
            "class Plan:\n    # One per user: the provider refuses a second.\n    def f(self):",
        ),
        (
            "apart from the function below it",
            APP,
            "x = 1\n\ndef f():",
            "x = 1\n# The provider pads amounts.\n\ndef f():",
        ),
        (
            "the reason of a skipped check",
            APP,
            "def f(a):",
            f"# The provider passes one argument. {TRIED}\ndef f(a):  # noqa: ARG001",
        ),
        (
            "the reason of a copy that jscpd skips",
            APP,
            "def f():",
            f"# Each provider changes alone. {TRIED}\n# jscpd:ignore-start\ndef f():",
        ),
    ),
)
def test_a_comment_where_the_rule_allows_it_reminds(rel: str, old: str, new: str) -> None:
    assert answer(edit_call(rel, old, new, f"{old}\n        pass")) == REMIND


@pytest.mark.parametrize(
    ("old", "new"),
    cases(
        ("a cell marker", "def f():", "# %%\ndef f():"),
        (
            "an old comment above a function whose signature changes",
            "# The provider pads amounts.\ndef f():",
            "# The provider pads amounts.\ndef f(x):",
        ),
    ),
)
def test_no_new_prose_above_a_function_is_silent(old: str, new: str) -> None:
    assert answer(edit_call(APP, old, new, f"{old}\n    pass")) == SILENT


@pytest.mark.parametrize(
    ("want", "rel", "content"),
    cases(
        ("module docstring, new file", STOP, APP, '"""Service helpers."""\nimport os\n'),
        (
            "module docstring in a router",
            STOP,
            ROUTER,
            '"""User endpoints."""\nfrom fastapi import APIRouter\n',
        ),
        (
            "migration module docstring (Alembic's message)",
            SILENT,
            MIGRATION,
            '"""add x\n\nRevision ID: abc123\nRevises: def456\n"""\nfrom alembic import op\n',
        ),
    ),
)
def test_a_module_docstring_stops_unless_the_file_is_a_migration(
    want: str, rel: str, content: str
) -> None:
    assert answer(write_call(rel, content)) == want


@pytest.mark.parametrize(
    ("want", "stack"),
    cases(
        ("no part: a module docstring in database/versions", STOP, NO_PART),
        ("database alone: a migration module docstring", SILENT, DATABASE),
    ),
)
def test_a_migration_module_docstring_needs_the_database_part(want: str, stack: Stack) -> None:
    migration = '"""add x\n\nRevision ID: abc123\n"""\nfrom alembic import op\n'
    assert answer(write_call(MIGRATION, migration), stack) == want


@pytest.mark.parametrize(
    "assignment",
    cases(
        ("SQL assigned to a name", 'SQL = """\nSELECT 1\n"""'),
        ("text ending on a colon line", 'GUIDE = """\\\nSteps:\n"""'),
        ("text with a markdown heading", 'GUIDE = """\n# Heading\n"""'),
        ("text with a Returns: line", 'GUIDE = """\nReturns:\n"""'),
    ),
)
def test_a_string_assigned_to_a_name_is_silent(assignment: str) -> None:
    assert answer(edit_call(APP, "x = 1", f"{assignment}\nx = 1")) == SILENT


@pytest.mark.parametrize(
    ("rel", "old", "new", "file"),
    cases(
        (
            "string argument on its own line",
            APP,
            "    y = f()",
            '    y = cur.execute(\n        """\n        SELECT 1\n        """\n    )',
            "def f():\n    y = f()",
        ),
        (
            "f-string argument",
            APP,
            "    y = f()",
            '    raise ValueError(\n        f"""bad {y}"""\n    )',
            "def f():\n    y = f()",
        ),
        (
            "test data string",
            IN_TESTS,
            "    rows = parse(x)",
            '    rows = parse("""\n    a,b\n    """)',
            "def test_x():\n    rows = parse(x)",
        ),
    ),
)
def test_a_string_passed_to_a_call_is_silent(rel: str, old: str, new: str, file: str) -> None:
    assert answer(edit_call(rel, old, new, file)) == SILENT


@pytest.mark.parametrize(
    ("header", "string"),
    cases(
        ("f-string where a docstring would go", "def f(x):", '    f"""{x}"""'),
        ("bytes where a docstring would go", "def f():", '    b"""raw"""'),
    ),
)
def test_an_f_string_or_bytes_under_a_def_line_is_silent(header: str, string: str) -> None:
    assert answer(edit_call(APP, header, f"{header}\n{string}")) == SILENT


@pytest.mark.parametrize(
    ("phrase", "stack", "rel", "old", "new"),
    cases(
        (
            "Args: on an MCP tool, which fastmcp reads",
            "the Args: section becomes the parameter descriptions",
            EVERY_PART,
            TOOL,
            LIST_ITEMS,
            f"{LIST_ITEMS}\n{ARGS}",
        ),
        (
            "no part: an endpoint's docstring is internal",
            "Internal code has neither",
            NO_PART,
            ROUTER,
            GET_ME,
            f'{GET_ME}\n    """Return the signed-in user."""',
        ),
        (
            "the stop names the definition",
            "- `def f():`",
            EVERY_PART,
            APP,
            "def f():",
            'def f():\n    """Do the thing."""',
        ),
        (
            "the stop says what a body left empty gets",
            "`pass`, or `...`",
            EVERY_PART,
            APP,
            "class CaseError(Exception): ...",
            'class CaseError(Exception):\n    """The case failed."""',
        ),
        (
            "batch: the CLI docstring's reader is --help",
            "(--help)",
            BATCH,
            BATCH_CLI,
            RUN,
            f'{RUN}\n    """Run the named batch task."""',
        ),
        (
            "api: the MCP tool's reader is the MCP client",
            "(the MCP client)",
            API,
            TOOL,
            LIST_ITEMS,
            f'{LIST_ITEMS}\n    """List the team\'s items."""',
        ),
    ),
)
def test_message_says(phrase: str, stack: Stack, rel: str, old: str, new: str) -> None:
    assert phrase in says(edit_call(rel, old, new), stack)


@pytest.mark.parametrize(
    ("phrase", "stack", "rel", "old", "new"),
    cases(
        (
            "batch: the CLI docstring's reminder asks for no API error code",
            "ERR_",
            BATCH,
            BATCH_CLI,
            RUN,
            f'{RUN}\n    """Run the named batch task."""',
        ),
        (
            "Args: on an endpoint gets no word on fastmcp",
            "the Args: section",
            EVERY_PART,
            ROUTER,
            GET_ME,
            f"{GET_ME}\n{ARGS}",
        ),
    ),
)
def test_message_leaves_out(phrase: str, stack: Stack, rel: str, old: str, new: str) -> None:
    assert phrase not in says(edit_call(rel, old, new), stack)
