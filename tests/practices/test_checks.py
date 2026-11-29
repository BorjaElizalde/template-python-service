import pytest

from guard import APP, REMIND, SILENT, answer, cases, edit_call, write_call

FIRST_CONFLICT = "<<<<<<< HEAD\nx = 1  # noqa\n=======\nx = 2  # noqa\n>>>>>>> branch\n"
LAST_CONFLICT = "<<<<<<< HEAD\ny = 1\n=======\ny = 2\n>>>>>>> branch\n"
TWO_CONFLICTS = FIRST_CONFLICT + LAST_CONFLICT
ONE_CONFLICT = "x = 2  # noqa\n" + LAST_CONFLICT


@pytest.mark.parametrize(
    "content", cases(("a Python file that does not parse after the edit", "x = (  # noqa\n"))
)
def test_a_new_file_that_does_not_parse_is_silent(content: str) -> None:
    assert answer(write_call(APP, content)) == SILENT


@pytest.mark.parametrize(
    ("want", "conflict", "resolution", "file"),
    cases(
        (
            "the first of two conflicts resolved",
            SILENT,
            FIRST_CONFLICT,
            "x = 2  # noqa\n",
            TWO_CONFLICTS,
        ),
        (
            "the last conflict resolved, to lines already in the file",
            SILENT,
            LAST_CONFLICT,
            "y = 2\n",
            ONE_CONFLICT,
        ),
        (
            "the last conflict resolved with a new line, which is judged",
            REMIND,
            LAST_CONFLICT,
            "y = 3  # the provider pads amounts\n",
            ONE_CONFLICT,
        ),
    ),
)
def test_a_merge_conflict_resolved(want: str, conflict: str, resolution: str, file: str) -> None:
    assert answer(edit_call(APP, conflict, resolution, file)) == want
