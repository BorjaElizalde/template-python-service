import pytest

from guard import APP, COMMONS, IN_TESTS, REMIND, SILENT, answer, cases, edit_call

BODY = "def f():\n    y = f()"
ASYNC_BODY = "async def f():\n    y = f()"


@pytest.mark.parametrize(
    ("want", "rel", "line"),
    cases(
        ("new info log", REMIND, APP, '    log.info("rows_loaded", count=len(y))'),
        ("logger name, not log", REMIND, APP, '    logger.error("boom")'),
        ("log in another top-level folder", REMIND, COMMONS, '    log.info("rows_loaded")'),
        ("log in tests", SILENT, IN_TESTS, '    log.info("rows_loaded")'),
        ("not a logger (catalog.info)", SILENT, APP, '    catalog.info("x")'),
    ),
)
def test_a_line_added_to_a_function(want: str, rel: str, line: str) -> None:
    assert answer(edit_call(rel, "    y = f()", f"    y = f()\n{line}", BODY)) == want


@pytest.mark.parametrize(
    "line",
    cases(
        ("new async debug log", '    await log.adebug("Lock user: Start")'),
        (
            "multi-line log call",
            '    await log.awarning(\n        "refresh_expired",\n        user_id=1,\n    )',
        ),
    ),
)
def test_a_log_added_to_an_async_function_reminds(line: str) -> None:
    assert answer(edit_call(APP, "    y = f()", f"    y = f()\n{line}", ASYNC_BODY)) == REMIND


@pytest.mark.parametrize(
    ("old", "new", "file"),
    cases(
        (
            "old log re-indented",
            'if a:\n    log.info("rows_loaded")',
            'log.info("rows_loaded")',
            None,
        ),
        (
            "old comment moved onto an old log",
            '    # sampled upstream\n    log.info("rows_loaded")',
            '    log.info("rows_loaded")  # sampled upstream',
            'def f():\n    # sampled upstream\n    log.info("rows_loaded")',
        ),
    ),
)
def test_an_old_log_that_the_edit_only_moves_is_silent(
    old: str, new: str, file: str | None
) -> None:
    assert answer(edit_call(APP, old, new, file)) == SILENT
