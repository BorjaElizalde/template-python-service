import pytest
from practice import Edit

from guard import APP, REMIND, SILENT, answer, edit_call, write_call

TWO_CONFLICTS = (
    "<<<<<<< HEAD\nx = 1  # noqa\n=======\nx = 2  # noqa\n>>>>>>> branch\n"
    "<<<<<<< HEAD\ny = 1\n=======\ny = 2\n>>>>>>> branch\n"
)
ONE_CONFLICT = "x = 2  # noqa\n<<<<<<< HEAD\ny = 1\n=======\ny = 2\n>>>>>>> branch\n"


@pytest.mark.parametrize(
    ("want", "edit"),
    [
        pytest.param(
            SILENT,
            write_call(APP, "x = (  # noqa\n"),
            id="a Python file that does not parse after the edit",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                "<<<<<<< HEAD\nx = 1  # noqa\n=======\nx = 2  # noqa\n>>>>>>> branch\n",
                "x = 2  # noqa\n",
                TWO_CONFLICTS,
            ),
            id="the first of two conflicts resolved",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                "<<<<<<< HEAD\ny = 1\n=======\ny = 2\n>>>>>>> branch\n",
                "y = 2\n",
                ONE_CONFLICT,
            ),
            id="the last conflict resolved, to lines already in the file",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "<<<<<<< HEAD\ny = 1\n=======\ny = 2\n>>>>>>> branch\n",
                "y = 3  # the provider pads amounts\n",
                ONE_CONFLICT,
            ),
            id="the last conflict resolved with a new line, which is judged",
        ),
    ],
)
def test_answer(want: str, edit: Edit) -> None:
    assert answer(edit) == want
