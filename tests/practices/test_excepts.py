import pytest
from guard import APP, COMMONS, IN_TESTS, REMIND, SILENT, STOP, TRIED, answer, cases, edit_call

BODY = "def f():\n    y = f()"
TRY = "    try:\n        y = f()\n    except ValueError:"


@pytest.mark.parametrize(
    ("want", "rel"),
    cases(
        ("new except without a reason", REMIND, APP),
        ("new except in another top-level folder", REMIND, COMMONS),
        ("new except in tests", SILENT, IN_TESTS),
    ),
)
def test_a_new_except_reminds_outside_tests(want: str, rel: str) -> None:
    assert answer(edit_call(rel, "    y = f()", f"{TRY}\n        y = None", BODY)) == want


@pytest.mark.parametrize(
    "new",
    cases(
        (
            "reason on the except line",
            f"{TRY}  # the provider sends blanks for missing amounts\n        y = None",
        ),
        (
            "reason as the handler's first line",
            f"{TRY}\n        # The provider sends blanks for missing amounts.\n        y = None",
        ),
        (
            "reason on the line above",
            (
                "    try:\n        y = f()\n    # The provider sends blanks for missing amounts.\n"
                "    except ValueError:\n        y = None"
            ),
        ),
        (
            "two new excepts, one without a reason",
            (
                f"{TRY}  # the provider sends blanks\n        y = None\n"
                "    except KeyError:\n        y = 0"
            ),
        ),
    ),
)
def test_a_new_except_with_a_reason_still_reminds(new: str) -> None:
    assert answer(edit_call(APP, "    y = f()", new, BODY)) == REMIND


@pytest.mark.parametrize(
    ("want", "noqa"),
    cases(
        (
            "new except with a reasoned noqa",
            REMIND,
            f"# noqa: BLE001 if one provider fails, carry on. {TRIED}",
        ),
        ("a bare noqa still stops", STOP, "# noqa: BLE001"),
    ),
)
def test_a_noqa_on_a_new_except_stops_without_a_reason(want: str, noqa: str) -> None:
    new = f"    try:\n        y = f()\n    except Exception:  {noqa}\n        y = None"
    assert answer(edit_call(APP, "    y = f()", new, BODY)) == want


@pytest.mark.parametrize(
    ("old", "new", "file"),
    cases(
        (
            "old comment moved onto an old except",
            "# the provider sends blanks\nexcept ValueError:",
            "except ValueError:  # the provider sends blanks",
            "try:\n    y = f()\n# the provider sends blanks\nexcept ValueError:\n    y = None",
        ),
        (
            "old try/except re-indented",
            f"{TRY}\n        y = None",
            "try:\n    y = f()\nexcept ValueError:\n    y = None",
            None,
        ),
        (
            "reason added to an old except",
            "except Exception:",
            f"except Exception:  # noqa: BLE001 any failure is unhealthy. {TRIED}",
            "try:\n    y = f()\nexcept Exception:\n    y = None",
        ),
        ("old bare noqa re-indented", "if a:\n    y = f()  # noqa", "y = f()  # noqa", None),
    ),
)
def test_an_old_except_or_noqa_the_edit_keeps_is_silent(
    old: str, new: str, file: str | None
) -> None:
    assert answer(edit_call(APP, old, new, file)) == SILENT
