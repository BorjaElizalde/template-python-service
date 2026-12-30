import pytest
from helpers import PASSES, SKIPPED_CHECK, TRIED, broken_rules, cases
from practices.main import findings
from practices.pyproject import LOWER_TYPE_CHECKING_MODES


@pytest.mark.parametrize(
    ("want", "text"),
    cases(
        ("ignore", SKIPPED_CHECK, '[tool.ruff.lint]\nignore = ["E501"]'),
        ("empty ignore", PASSES, "[tool.ruff.lint]\nignore = []"),
        ("single quotes", SKIPPED_CHECK, "[tool.ruff.lint]\nextend-ignore = ['E501']"),
        ("dotted key", SKIPPED_CHECK, '[tool.ruff]\nlint.ignore = ["E501"]'),
        ("dotted key under [tool]", SKIPPED_CHECK, '[tool]\nruff.lint.ignore = ["E501"]'),
        ("omit", SKIPPED_CHECK, '[tool.coverage.run]\nomit = ["tests/*"]'),
        (
            "per-file ignore",
            SKIPPED_CHECK,
            '[tool.ruff.lint.per-file-ignores]\n"tests/**" = ["E501"]',
        ),
        (
            "typed except check off",
            SKIPPED_CHECK,
            "[tool.ruff.lint.flake8-bandit]\ncheck-typed-exception = false",
        ),
        ("report off", SKIPPED_CHECK, "[tool.basedpyright]\nreportUnusedImport = false"),
        ("report lowered", SKIPPED_CHECK, '[tool.basedpyright]\nreportAny = "warning"'),
        ("report raised", PASSES, '[tool.basedpyright]\nreportAny = "error"'),
        ("warnings let pass", SKIPPED_CHECK, "[tool.basedpyright]\nfailOnWarnings = false"),
        ("type-check mode raised", PASSES, '[tool.basedpyright]\ntypeCheckingMode = "all"'),
        ("a tool that checks nothing", PASSES, '[tool.other]\nignore = ["x"]'),
        (
            "a second environment",
            SKIPPED_CHECK,
            (
                '[[tool.basedpyright.executionEnvironments]]\nroot = "app"\n\n'
                '[[tool.basedpyright.executionEnvironments]]\nroot = "tests"\nreportAny = false'
            ),
        ),
        (
            "select beside a shared list",
            SKIPPED_CHECK,
            ('[tool.ruff]\nextend = "ruff.base.toml"\n\n[tool.ruff.lint]\nselect = ["F"]'),
        ),
        (
            "extend-select beside one",
            PASSES,
            ('[tool.ruff]\nextend = "ruff.base.toml"\n\n[tool.ruff.lint]\nextend-select = ["F"]'),
        ),
        ("select on its own", PASSES, '[tool.ruff.lint]\nselect = ["F"]'),
    ),
)
def test_a_setting_in_pyproject(want: set[str], text: str) -> None:
    assert broken_rules("pyproject.toml", text) == want


@pytest.mark.parametrize("mode", LOWER_TYPE_CHECKING_MODES)
def test_a_lower_type_check_mode_fails(mode: str) -> None:
    text = f'[tool.basedpyright]\ntypeCheckingMode = "{mode}"'
    assert broken_rules("pyproject.toml", text) == SKIPPED_CHECK


@pytest.mark.parametrize(
    ("want", "addopts"),
    cases(
        ("a deselected test", SKIPPED_CHECK, '"-v --deselect tests/test_x.py::test_y"'),
        ("one glued to its option", SKIPPED_CHECK, '["--deselect=tests/test_x.py::test_y"]'),
        ("a plugin off", SKIPPED_CHECK, '["-v", "-p", "no:warnings"]'),
        ("a plugin off, glued", SKIPPED_CHECK, '"-v -pno:warnings"'),
        ("tests by name", SKIPPED_CHECK, '"""\n-k smoke\n"""'),
        ("tests by mark", SKIPPED_CHECK, "\"-v -m 'not slow'\""),
        ("a filter that ignores", SKIPPED_CHECK, '"-v -W ignore::DeprecationWarning"'),
        ("a filter that ignores, glued", SKIPPED_CHECK, '"-v -Wignore"'),
        ("a filter that raises", PASSES, '["-v", "-W", "error"]'),
        ("report letters that hold m", PASSES, '"-v -rm"'),
        ("an option that tightens", PASSES, '["-v", "--strict-markers"]'),
    ),
)
def test_the_addopts_of_pytest(want: set[str], addopts: str) -> None:
    text = f"[tool.pytest.ini_options]\naddopts = {addopts}"
    assert broken_rules("pyproject.toml", text) == want


@pytest.mark.parametrize(
    ("want", "text"),
    cases(
        ("on its line", PASSES, f'ignore = ["E501"]  # E501: long URLs. {TRIED}'),
        ("above it", PASSES, f'# E501: long URLs.\n# {TRIED}\nignore = ["E501"]'),
        ("with no Tried sentence", SKIPPED_CHECK, '# E501: long URLs.\nignore = ["E501"]'),
        ("above a list", PASSES, f'# Long URLs. {TRIED}\nignore = [\n    "E501",\n    "E712",\n]'),
        ("on each item", PASSES, f'ignore = [\n    "E501",  # Long URLs. {TRIED}\n]'),
        (
            "on one item of two",
            SKIPPED_CHECK,
            f'ignore = [\n    "E501",  # Long URLs. {TRIED}\n    "E712",\n]',
        ),
    ),
)
def test_the_reason_of_a_setting(want: set[str], text: str) -> None:
    assert broken_rules("pyproject.toml", f"[tool.ruff.lint]\n{text}\n") == want


def test_only_the_filters_that_let_a_warning_pass_need_a_reason() -> None:
    filters = 'filterwarnings = [\n    "error",\n    "ignore::DeprecationWarning",\n]'
    (finding,) = findings("pyproject.toml", f"[tool.pytest.ini_options]\n{filters}\n")
    assert finding.code == '"ignore::DeprecationWarning",'


@pytest.mark.parametrize(
    ("want", "lines"),
    cases(
        ("the template's hooks", PASSES, ""),
        ("a filter on them", SKIPPED_CHECK, "        exclude: ^tests/\n"),
        (
            "a filter on them, reason above",
            PASSES,
            f"        # Old. {TRIED}\n        exclude: ^x/\n",
        ),
        ("a hook with its own filter", PASSES, "      - id: own\n        files: ^app/\n"),
        (
            "a hook that skips a rule",
            SKIPPED_CHECK,
            '      - id: own\n        args: ["--skip", "B1"]\n',
        ),
        ("a filter on every hook", SKIPPED_CHECK, "      - id: own\nexclude: ^generated/\n"),
    ),
)
def test_a_pre_commit_config(want: set[str], lines: str) -> None:
    hooks = "repos:\n  - repo: local\n    hooks:\n      - id: template-hooks\n"
    assert broken_rules(".pre-commit-config.yaml", hooks + lines) == want


@pytest.mark.parametrize(
    ("want", "recipe"),
    cases(
        ("a check", PASSES, "\tuv run ruff check app"),
        ("a check that can't fail", SKIPPED_CHECK, "\tuv run ruff check app || true"),
        ("with the - prefix", SKIPPED_CHECK, "\t-$(MAKE) e2e"),
        ("with --exit-zero", SKIPPED_CHECK, "\t$(LINT) --exit-zero"),
        ("with its reason", PASSES, f"# It only warns. {TRIED}\n\truff check || true"),
        ("a cleanup that can't fail", PASSES, "\t-rm -r .cache\n\trm x || true"),
        ("the words in a comment", PASSES, "# Never write ruff || true.\n\truff check"),
    ),
)
def test_a_makefile_recipe(want: set[str], recipe: str) -> None:
    assert broken_rules("Makefile", f"own:\n{recipe}\n") == want
