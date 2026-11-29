import pytest
from practice import Edit

from guard import APP, COMMONS, IN_TESTS, REMIND, SILENT, answer, edit_call

BODY = "def f():\n    y = f()"
ASYNC_BODY = "async def f():\n    y = f()"


@pytest.mark.parametrize(
    ("want", "edit"),
    [
        pytest.param(
            REMIND,
            edit_call(
                APP, "    y = f()", '    y = f()\n    log.info("rows_loaded", count=len(y))', BODY
            ),
            id="new info log",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "    y = f()",
                '    y = f()\n    await log.adebug("Lock user: Start")',
                ASYNC_BODY,
            ),
            id="new async debug log",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "    y = f()",
                '    y = f()\n    await log.awarning(\n        "refresh_expired",\n        user_id=1,\n    )',
                ASYNC_BODY,
            ),
            id="multi-line log call",
        ),
        pytest.param(
            REMIND,
            edit_call(APP, "    y = f()", '    y = f()\n    logger.error("boom")', BODY),
            id="logger name, not log",
        ),
        pytest.param(
            REMIND,
            edit_call(COMMONS, "    y = f()", '    y = f()\n    log.info("rows_loaded")', BODY),
            id="log in another top-level folder",
        ),
        pytest.param(
            SILENT,
            edit_call(IN_TESTS, "    y = f()", '    y = f()\n    log.info("rows_loaded")', BODY),
            id="log in tests",
        ),
        pytest.param(
            SILENT,
            edit_call(APP, 'if a:\n    log.info("rows_loaded")', 'log.info("rows_loaded")'),
            id="old log re-indented",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                '    # sampled upstream\n    log.info("rows_loaded")',
                '    log.info("rows_loaded")  # sampled upstream',
                'def f():\n    # sampled upstream\n    log.info("rows_loaded")',
            ),
            id="old comment moved onto an old log",
        ),
        pytest.param(
            SILENT,
            edit_call(APP, "    y = f()", '    y = f()\n    catalog.info("x")', BODY),
            id="not a logger (catalog.info)",
        ),
    ],
)
def test_answer(want: str, edit: Edit) -> None:
    assert answer(edit) == want
