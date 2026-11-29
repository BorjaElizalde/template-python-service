import pytest
from guard import APP, COMMONS, REMIND, SILENT, STOP, TEST, TRIED, answer, edit
from practice import Edit

BODY = "def f():\n    y = f()"
TRY = "    try:\n        y = f()\n    except ValueError:"


@pytest.mark.parametrize(
    ("want", "change"),
    [
        pytest.param(
            REMIND,
            edit(APP, "    y = f()", f"{TRY}\n        y = None", BODY),
            id="new except without a reason",
        ),
        pytest.param(
            REMIND,
            edit(
                APP,
                "    y = f()",
                f"{TRY}  # the provider sends blanks for missing amounts\n        y = None",
                BODY,
            ),
            id="reason on the except line",
        ),
        pytest.param(
            REMIND,
            edit(
                APP,
                "    y = f()",
                f"{TRY}\n        # The provider sends blanks for missing amounts.\n        y = None",
                BODY,
            ),
            id="reason as the handler's first line",
        ),
        pytest.param(
            REMIND,
            edit(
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
            edit(
                APP,
                "    y = f()",
                f"{TRY}  # the provider sends blanks\n        y = None\n    except KeyError:\n        y = 0",
                BODY,
            ),
            id="two new excepts, one without a reason",
        ),
        pytest.param(
            REMIND,
            edit(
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
            edit(COMMONS, "    y = f()", f"{TRY}\n        y = None", BODY),
            id="new except in another top-level folder",
        ),
        pytest.param(
            SILENT,
            edit(TEST, "    y = f()", f"{TRY}\n        y = None", BODY),
            id="new except in tests",
        ),
        pytest.param(
            SILENT,
            edit(
                APP,
                "# the provider sends blanks\nexcept ValueError:",
                "except ValueError:  # the provider sends blanks",
                "try:\n    y = f()\n# the provider sends blanks\nexcept ValueError:\n    y = None",
            ),
            id="old comment moved onto an old except",
        ),
        pytest.param(
            SILENT,
            edit(
                APP,
                f"{TRY}\n        y = None",
                "try:\n    y = f()\nexcept ValueError:\n    y = None",
            ),
            id="old try/except re-indented",
        ),
        pytest.param(
            SILENT,
            edit(
                APP,
                "except Exception:",
                f"except Exception:  # noqa: BLE001 any failure is unhealthy. {TRIED}",
                "try:\n    y = f()\nexcept Exception:\n    y = None",
            ),
            id="reason added to an old except",
        ),
        pytest.param(
            SILENT,
            edit(APP, "if a:\n    y = f()  # noqa", "y = f()  # noqa"),
            id="old bare noqa re-indented",
        ),
        pytest.param(
            STOP,
            edit(
                APP,
                "    y = f()",
                "    try:\n        y = f()\n    except Exception:  # noqa: BLE001\n        y = None",
                BODY,
            ),
            id="a bare noqa still stops",
        ),
    ],
)
def test_answer(want: str, change: Edit) -> None:
    assert answer(change) == want
