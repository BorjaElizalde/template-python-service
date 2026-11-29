import pytest
from practice import Edit

from guard import APP, COMMONS, IN_TESTS, REMIND, SILENT, STOP, TRIED, answer, edit_call

BODY = "def f():\n    y = f()"
TRY = "    try:\n        y = f()\n    except ValueError:"


@pytest.mark.parametrize(
    ("want", "edit"),
    [
        pytest.param(
            REMIND,
            edit_call(APP, "    y = f()", f"{TRY}\n        y = None", BODY),
            id="new except without a reason",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "    y = f()",
                f"{TRY}  # the provider sends blanks for missing amounts\n        y = None",
                BODY,
            ),
            id="reason on the except line",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "    y = f()",
                f"{TRY}\n        # The provider sends blanks for missing amounts.\n        y = None",
                BODY,
            ),
            id="reason as the handler's first line",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "    y = f()",
                "    try:\n        y = f()\n    # The provider sends blanks for missing amounts.\n"
                "    except ValueError:\n        y = None",
                BODY,
            ),
            id="reason on the line above",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "    y = f()",
                f"{TRY}  # the provider sends blanks\n        y = None\n    except KeyError:\n        y = 0",
                BODY,
            ),
            id="two new excepts, one without a reason",
        ),
        pytest.param(
            REMIND,
            edit_call(
                APP,
                "    y = f()",
                "    try:\n        y = f()\n"
                f"    except Exception:  # noqa: BLE001 if one provider fails, carry on. {TRIED}\n        y = None",
                BODY,
            ),
            id="new except with a reasoned noqa",
        ),
        pytest.param(
            REMIND,
            edit_call(COMMONS, "    y = f()", f"{TRY}\n        y = None", BODY),
            id="new except in another top-level folder",
        ),
        pytest.param(
            SILENT,
            edit_call(IN_TESTS, "    y = f()", f"{TRY}\n        y = None", BODY),
            id="new except in tests",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                "# the provider sends blanks\nexcept ValueError:",
                "except ValueError:  # the provider sends blanks",
                "try:\n    y = f()\n# the provider sends blanks\nexcept ValueError:\n    y = None",
            ),
            id="old comment moved onto an old except",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                f"{TRY}\n        y = None",
                "try:\n    y = f()\nexcept ValueError:\n    y = None",
            ),
            id="old try/except re-indented",
        ),
        pytest.param(
            SILENT,
            edit_call(
                APP,
                "except Exception:",
                f"except Exception:  # noqa: BLE001 any failure is unhealthy. {TRIED}",
                "try:\n    y = f()\nexcept Exception:\n    y = None",
            ),
            id="reason added to an old except",
        ),
        pytest.param(
            SILENT,
            edit_call(APP, "if a:\n    y = f()  # noqa", "y = f()  # noqa"),
            id="old bare noqa re-indented",
        ),
        pytest.param(
            STOP,
            edit_call(
                APP,
                "    y = f()",
                "    try:\n        y = f()\n    except Exception:  # noqa: BLE001\n        y = None",
                BODY,
            ),
            id="a bare noqa still stops",
        ),
    ],
)
def test_answer(want: str, edit: Edit) -> None:
    assert answer(edit) == want
