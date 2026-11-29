import pytest
from guard import APP, REMIND, SILENT, answer, edit, write
from practice import Edit

TWO_CONFLICTS = (
    "<<<<<<< HEAD\nx = 1  # noqa\n=======\nx = 2  # noqa\n>>>>>>> branch\n"
    "<<<<<<< HEAD\ny = 1\n=======\ny = 2\n>>>>>>> branch\n"
)
ONE_CONFLICT = "x = 2  # noqa\n<<<<<<< HEAD\ny = 1\n=======\ny = 2\n>>>>>>> branch\n"


@pytest.mark.parametrize(
    ("want", "change"),
    [
        pytest.param(
            SILENT,
            write(APP, "x = (  # noqa\n"),
            id="a Python file that does not parse after the edit",
        ),
        pytest.param(
            SILENT,
            edit(
                APP,
                "<<<<<<< HEAD\nx = 1  # noqa\n=======\nx = 2  # noqa\n>>>>>>> branch\n",
                "x = 2  # noqa\n",
                TWO_CONFLICTS,
            ),
            id="the first of two conflicts resolved",
        ),
        pytest.param(
            SILENT,
            edit(
                APP,
                "<<<<<<< HEAD\ny = 1\n=======\ny = 2\n>>>>>>> branch\n",
                "y = 2\n",
                ONE_CONFLICT,
            ),
            id="the last conflict resolved, to lines already in the file",
        ),
        pytest.param(
            REMIND,
            edit(
                APP,
                "<<<<<<< HEAD\ny = 1\n=======\ny = 2\n>>>>>>> branch\n",
                "y = 3  # the provider pads amounts\n",
                ONE_CONFLICT,
            ),
            id="the last conflict resolved with a new line, which is judged",
        ),
    ],
)
def test_answer(want: str, change: Edit) -> None:
    assert answer(change) == want
