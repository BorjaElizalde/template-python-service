import pytest
from guard import REMIND, SILENT, STOP, TRIED, answer, cases, edit_call, says
from pyproject import LOWER_TYPE_CHECKING_MODES

PYPROJECT = "pyproject.toml"
SETTINGS = (
    '[project]\ndependencies = ["fastapi"]\n\n'
    '[tool.ruff.lint]\nselect = [\n    "F",  # Pyflakes\n    "E",  # pycodestyle\n]\n\n'
    '[tool.basedpyright]\ntypeCheckingMode = "recommended"\ninclude = ["app"]\n\n'
    '[tool.pytest.ini_options]\naddopts = "-v"\n'
)
ADDOPTS_ON_LINES = '[tool.pytest.ini_options]\naddopts = [\n    "-v",\n]\n'
FILTERS_ON_LINES = '[tool.pytest.ini_options]\nfilterwarnings = [\n    "error",\n]\n'
FILTERS_ON_ONE_LINE = '[tool.pytest.ini_options]\nfilterwarnings = ["error"]\n'
RUFF_EXTENDING_A_BASE = (
    '[tool.ruff]\nextend = "ruff.base.toml"\n\n[tool.ruff.lint]\nextend-select = ["B"]\n'
)
PYRIGHT_EXTENDING_A_BASE = (
    '[tool.basedpyright]\nextends = "basedpyright.base.json"\ninclude = ["app"]\n'
)
PRE_COMMIT = ".pre-commit-config.yaml"
HOOKS = (
    "repos:\n  - repo: local\n    hooks:\n      - id: ruff\n"
    '      - id: bandit\n        args: ["-ll"]\n'
)
TEMPLATE_HOOKS = (
    "repos:\n  - repo: local\n    hooks:\n      - id: template-hooks\n"
    "        entry: uv run pre-commit run --config pre-commit.base.yaml --files\n"
)
MAKEFILE = "Makefile"
LINT_AND_GATE = (
    "lint-check:\n\tuv run ruff check app\n\tuv run ruff format --check app\n\n"
    "gate: lint-check typecheck security test\n\t@echo ok\n"
)
DUPLICATION = "duplication:\n\tuv run jscpd .\n"
NESTED_FUNCTIONS = "\tuv run python .claude/nested_functions.py app/core.py\n"
PYTHON_MK = "python.mk"
BANDIT = "\tuv run bandit -r . -x ./.venv -ll -ii"
GATE = "gate: lint-check typecheck security duplication test"
SECURITY_AND_GATE = f"security:\n{BANDIT}\n\n{GATE}\n"


def conflict(ours: str, theirs: str) -> str:
    return f"<<<<<<< HEAD\n{ours}\n=======\n{theirs}\n>>>>>>> branch"


CONFLICTING_INCLUDES = conflict('include = ["app"]', 'include = ["app", "tests"]')
OURS_WITH_INCLUDE = '<<<<<<< HEAD\ninclude = ["app", "tests"]\n=======\n'
THEIRS_WITHOUT_INCLUDE = (
    "# No include, so basedpyright reads every folder. Tried listing them, but one gets missed.\n"
)


@pytest.mark.parametrize(
    ("want", "old", "new"),
    cases(
        ("ruff ignore added", STOP, "select = [", 'ignore = ["E501"]\nselect = ['),
        (
            "ignore with the reason on its line",
            REMIND,
            "select = [",
            f'ignore = ["E501"]  # E501: long URLs. {TRIED}\nselect = [',
        ),
        ("rule removed from select", STOP, '    "E",  # pycodestyle\n', ""),
        (
            "rule removed from select, reason where it was",
            REMIND,
            '    "E",  # pycodestyle\n',
            f"    # E: ruff format owns layout. {TRIED}\n",
        ),
        (
            "select entry comment reworded (no stop, the comment reminds)",
            REMIND,
            '    "E",  # pycodestyle',
            '    "E",  # pycodestyle errors',
        ),
        (
            "rule added to select",
            SILENT,
            '    "E",  # pycodestyle\n',
            '    "E",  # pycodestyle\n    "BLE001",\n',
        ),
        (
            "typed except check off",
            STOP,
            "[tool.basedpyright]",
            "[tool.ruff.lint.flake8-bandit]\ncheck-typed-exception = false\n\n[tool.basedpyright]",
        ),
        (
            "type-check report turned off",
            STOP,
            'typeCheckingMode = "recommended"',
            'typeCheckingMode = "recommended"\nreportUnusedImport = false',
        ),
        (
            "type-check warnings let pass",
            STOP,
            'typeCheckingMode = "recommended"',
            'typeCheckingMode = "recommended"\nfailOnWarnings = false',
        ),
        (
            "type-check mode lowered, reason above",
            REMIND,
            'typeCheckingMode = "recommended"',
            f'# This tool\'s generated stubs hold no types. {TRIED}\ntypeCheckingMode = "standard"',
        ),
        (
            "type-check mode raised",
            SILENT,
            'typeCheckingMode = "recommended"',
            'typeCheckingMode = "all"',
        ),
        ("type-check scope narrowed", STOP, 'include = ["app"]', "include = []"),
        ("type-check scope widened", SILENT, 'include = ["app"]', 'include = ["app", "tests"]'),
        (
            "unrelated section",
            SILENT,
            'dependencies = ["fastapi"]',
            'dependencies = ["fastapi", "exclude-me"]',
        ),
    ),
)
def test_a_setting_in_pyproject(want: str, old: str, new: str) -> None:
    assert answer(edit_call(PYPROJECT, old, new, SETTINGS)) == want


@pytest.mark.parametrize(
    ("want", "reason"),
    cases(
        ("per-file-ignores entry", STOP, ""),
        (
            "per-file-ignores reason with no Tried sentence",
            STOP,
            "# E501: the fixtures hold long URLs.\n",
        ),
        (
            "per-file-ignores reason above the entry",
            REMIND,
            f"# E501: the fixtures hold long URLs.\n# {TRIED}\n",
        ),
    ),
)
def test_a_per_file_ignores_entry_in_pyproject(want: str, reason: str) -> None:
    new = f'[tool.ruff.lint.per-file-ignores]\n{reason}"tests/**" = ["E501"]\n\n[tool.basedpyright]'
    assert answer(edit_call(PYPROJECT, "[tool.basedpyright]", new, SETTINGS)) == want


@pytest.mark.parametrize("mode", LOWER_TYPE_CHECKING_MODES)
def test_a_lower_type_check_mode_stops(mode: str) -> None:
    lowered = f'typeCheckingMode = "{mode}"'
    edit = edit_call(PYPROJECT, 'typeCheckingMode = "recommended"', lowered, SETTINGS)
    assert answer(edit) == STOP


@pytest.mark.parametrize(
    ("want", "new"),
    cases(
        ("pytest deselect", STOP, 'addopts = "-v --deselect tests/test_x.py::test_y"'),
        ("pytest plugin turned off, glued to its -p", STOP, 'addopts = "-v -pno:warnings"'),
        ("pytest plugin turned off, as list items", STOP, 'addopts = ["-v", "-p", "no:warnings"]'),
        ("tests selected by name, as list items", STOP, "addopts = ['-v', '-k', 'smoke']"),
        (
            "tests selected by name, at the start of a multi-line string's line",
            STOP,
            'addopts = """\n-k smoke\n"""',
        ),
        ("tests selected by mark", STOP, "addopts = \"-v -m 'not slow'\""),
        ("tests selected by mark, as list items", STOP, 'addopts = ["-v", "-m", "not slow"]'),
        ("tests selected by mark, glued to its -m", STOP, 'addopts = "-v -mslow"'),
        (
            "tests selected by mark, reason above",
            REMIND,
            f"# The nightly job runs the slow tests. {TRIED}\naddopts = \"-v -m 'not slow'\"",
        ),
        ("report chars that hold m", SILENT, 'addopts = "-v -rm"'),
        ("pytest option that tightens", SILENT, 'addopts = ["-v", "--strict-markers"]'),
        # A warning filter other than error lets a warning pass the tests.
        ("warning filter in addopts", STOP, 'addopts = "-v -W ignore::DeprecationWarning"'),
        ("warning filter in addopts, as list items", STOP, 'addopts = ["-v", "-W", "ignore"]'),
        ("warning filter in addopts, glued to its -W", STOP, 'addopts = "-v -Wignore"'),
        ("error filter in addopts", SILENT, 'addopts = "-v -W error::UserWarning"'),
        ("error filter in addopts, as list items", SILENT, 'addopts = ["-v", "-W", "error"]'),
    ),
)
def test_the_pytest_addopts_line_in_pyproject(want: str, new: str) -> None:
    assert answer(edit_call(PYPROJECT, 'addopts = "-v"', new, SETTINGS)) == want


@pytest.mark.parametrize(
    ("want", "items"),
    cases(
        (
            "pytest deselect=, in a multi-line addopts",
            STOP,
            '    "--deselect=tests/test_x.py::test_y",',
        ),
        (
            "pytest plugin turned off, in a multi-line addopts",
            STOP,
            '    "-p",\n    "no:warnings",',
        ),
        (
            "-W alone on its line, with the error filter on the next",
            SILENT,
            '    "-W",\n    "error",',
        ),
    ),
)
def test_items_added_to_a_multi_line_addopts(want: str, items: str) -> None:
    verbose = '    "-v",'
    assert answer(edit_call(PYPROJECT, verbose, f"{verbose}\n{items}", ADDOPTS_ON_LINES)) == want


@pytest.mark.parametrize(
    ("want", "line"),
    cases(
        ("ignore filter added", STOP, '    "ignore::DeprecationWarning",'),
        (
            "single-quoted ignore filter added",
            STOP,
            "    'ignore:function ham\\(\\) is deprecated:DeprecationWarning',",
        ),
        (
            "ignore filter added, reason on its line",
            REMIND,
            f'    "ignore::DeprecationWarning",  # The SDK warns on import. {TRIED}',
        ),
        ("error filter for a category added", SILENT, '    "error::UserWarning",'),
        ("single-quoted error filter added", SILENT, "    'error::UserWarning',"),
    ),
)
def test_a_filter_added_below_the_error_filter(want: str, line: str) -> None:
    error = '    "error",'
    assert answer(edit_call(PYPROJECT, error, f"{error}\n{line}", FILTERS_ON_LINES)) == want


@pytest.mark.parametrize(
    ("want", "new"),
    cases(
        ("error filter removed", STOP, ""),
        (
            "error filter removed, reason where it was",
            REMIND,
            f"    # The suite checks each warning with pytest.warns. {TRIED}\n",
        ),
    ),
)
def test_the_error_filter_removed(want: str, new: str) -> None:
    assert answer(edit_call(PYPROJECT, '    "error",\n', new, FILTERS_ON_LINES)) == want


@pytest.mark.parametrize(
    ("want", "old", "new"),
    cases(
        ("filterwarnings line removed", STOP, 'filterwarnings = ["error"]\n', ""),
        ("filterwarnings emptied", STOP, 'filterwarnings = ["error"]', "filterwarnings = []"),
        (
            "filter that shows warnings, beside the error filter",
            STOP,
            'filterwarnings = ["error"]',
            'filterwarnings = ["error", "default::UserWarning"]',
        ),
        (
            "error filter kept as its list grows into lines",
            SILENT,
            'filterwarnings = ["error"]',
            'filterwarnings = [\n    "error",\n]',
        ),
    ),
)
def test_a_filterwarnings_on_one_line_edited(want: str, old: str, new: str) -> None:
    assert answer(edit_call(PYPROJECT, old, new, FILTERS_ON_ONE_LINE)) == want


@pytest.mark.parametrize(
    ("want", "old", "new"),
    cases(
        # Here select replaces the base's whole rule list.
        (
            "select in a config that extends a base",
            STOP,
            'extend-select = ["B"]',
            'extend-select = ["B"]\nselect = ["F"]',
        ),
        (
            "multi-line select there",
            STOP,
            'extend-select = ["B"]',
            'extend-select = ["B"]\nselect = [\n    "F",\n]',
        ),
        (
            "select under [tool.ruff] there",
            STOP,
            'extend = "ruff.base.toml"',
            'extend = "ruff.base.toml"\nselect = ["F"]',
        ),
        (
            "select there with a reason",
            REMIND,
            'extend-select = ["B"]',
            f'extend-select = ["B"]\nselect = ["F"]  # F: this tool keeps only Pyflakes. {TRIED}',
        ),
        ("extend-select there", SILENT, 'extend-select = ["B"]', 'extend-select = ["B", "ANN"]'),
        ("ruff extend removed", STOP, 'extend = "ruff.base.toml"\n', ""),
        ("ruff extend pointed elsewhere", STOP, 'extend = "ruff.base.toml"', 'extend = "lax.toml"'),
        (
            "ruff extend removed, reason where it was",
            REMIND,
            'extend = "ruff.base.toml"\n',
            f"# This tool keeps its own rule list. {TRIED}\n",
        ),
        (
            "ruff extend kept as its section grows",
            SILENT,
            '[tool.ruff]\nextend = "ruff.base.toml"',
            '[tool.ruff]\nline-length = 100\nextend = "ruff.base.toml"',
        ),
    ),
)
def test_a_ruff_config_that_extends_a_base(want: str, old: str, new: str) -> None:
    assert answer(edit_call(PYPROJECT, old, new, RUFF_EXTENDING_A_BASE)) == want


@pytest.mark.parametrize(
    ("want", "old", "new", "file"),
    cases(
        (
            "an item added to a select there",
            SILENT,
            '    "F",',
            '    "F",\n    "E",',
            '[tool.ruff]\nextend = "ruff.base.toml"\n\n[tool.ruff.lint]\nselect = [\n    "F",\n]\n',
        ),
        (
            "select in a config that extends nothing",
            SILENT,
            "ignore = []",
            'select = ["F"]\nignore = []',
            "[tool.ruff.lint]\nignore = []\n",
        ),
        (
            "basedpyright extends removed",
            STOP,
            'extends = "basedpyright.base.json"\n',
            "",
            PYRIGHT_EXTENDING_A_BASE,
        ),
        (
            "item added to multi-line ignore",
            STOP,
            '    "E501",',
            '    "E501",\n    "E712",',
            '[tool.ruff.lint]\nignore = [\n    "E501",\n]\n',
        ),
        (
            "rule removed, its reason only in an old comment",
            STOP,
            '    "E",\n',
            "",
            (
                '[tool.ruff.lint]\nselect = [\n    "F",\n'
                f'    # E: ruff format owns layout. {TRIED}\n    "E",\n]\n'
            ),
        ),
        (
            "single-quoted rule removed from select",
            STOP,
            "select = ['F', 'E']",
            "select = ['F']",
            "[tool.ruff.lint]\nselect = ['F', 'E']\n",
        ),
        (
            "ignore set with a dotted key",
            STOP,
            "line-length = 100",
            'line-length = 100\nlint.ignore = ["E501"]',
            "[tool.ruff]\nline-length = 100\n",
        ),
        (
            "ignore set with a dotted key under [tool]",
            STOP,
            'name = "x"',
            'name = "x"\n\n[tool]\nruff.lint.ignore = ["E501"]',
            '[project]\nname = "x"\n',
        ),
        (
            "ignore filter removed",
            SILENT,
            '    "ignore::DeprecationWarning",\n',
            "",
            (
                '[tool.pytest.ini_options]\nfilterwarnings = [\n    "error",\n'
                '    "ignore::DeprecationWarning",\n]\n'
            ),
        ),
    ),
)
def test_a_setting_in_a_minimal_pyproject(want: str, old: str, new: str, file: str) -> None:
    assert answer(edit_call(PYPROJECT, old, new, file)) == want


def test_a_report_level_dropped_from_one_of_two_environments_stops() -> None:
    level = 'reportMissingImports = "error"'
    environments = (
        f'[[tool.basedpyright.executionEnvironments]]\nroot = "app"\n{level}\n\n'
        f'[[tool.basedpyright.executionEnvironments]]\nroot = "tests"\n{level}\n'
    )
    edit = edit_call(PYPROJECT, f'root = "tests"\n{level}\n', 'root = "tests"\n', environments)
    assert answer(edit) == STOP


@pytest.mark.parametrize(
    "new",
    cases(
        ("an ignore list split over lines", 'ignore = [\n    "E501",\n    "E712",\n]'),
        ("an ignore list reordered", 'ignore = ["E712", "E501"]'),
    ),
)
def test_an_ignore_list_rewritten_with_the_same_rules_goes_on(new: str) -> None:
    ignore = 'ignore = ["E501", "E712"]'
    assert answer(edit_call(PYPROJECT, ignore, new, f"[tool.ruff.lint]\n{ignore}\n")) == SILENT


@pytest.mark.parametrize(
    ("want", "lines"),
    cases(
        ("pre-commit exclude added", STOP, "        exclude: ^tests/"),
        (
            "pre-commit exclude, reason above",
            REMIND,
            (
                f"        # The tests hold generated code.\n        # {TRIED}\n"
                "        exclude: ^tests/"
            ),
        ),
        ("pre-commit hook added", SILENT, "      - id: check-json"),
        (
            "pre-commit hook added with its files",
            SILENT,
            "      - id: check-json\n        files: ^app/\n        exclude: ^app/generated/",
        ),
    ),
)
def test_lines_added_below_the_ruff_hook(want: str, lines: str) -> None:
    ruff = "      - id: ruff"
    assert answer(edit_call(PRE_COMMIT, ruff, f"{ruff}\n{lines}", HOOKS)) == want


@pytest.mark.parametrize(
    ("old", "new"),
    cases(
        ("pre-commit hook removed", "      - id: bandit\n", ""),
        ("bandit skip arg", 'args: ["-ll"]', 'args: ["-ll", "--skip", "B101"]'),
        (
            "top-level exclude below an added hook",
            '        args: ["-ll"]',
            '        args: ["-ll"]\n      - id: check-json\nexclude: ^generated/',
        ),
    ),
)
def test_a_pre_commit_check_switched_off_stops(old: str, new: str) -> None:
    assert answer(edit_call(PRE_COMMIT, old, new, HOOKS)) == STOP


@pytest.mark.parametrize(
    ("want", "rel", "old", "new", "file"),
    cases(
        (
            "template-hooks entry changed",
            STOP,
            PRE_COMMIT,
            "entry: uv run pre-commit run --config",
            "entry: uv run pre-commit run ruff-check --config",
            TEMPLATE_HOOKS,
        ),
        (
            "template hook removed from pre-commit.base.yaml",
            STOP,
            "pre-commit.base.yaml",
            "      - id: bandit\n",
            "",
            HOOKS,
        ),
        (
            "template hook removed, reason added",
            REMIND,
            "pre-commit.base.yaml",
            '      - id: bandit\n        args: ["-ll"]\n',
            f"      # bandit runs in CI only. {TRIED}\n",
            HOOKS,
        ),
    ),
)
def test_a_template_hook_edited(want: str, rel: str, old: str, new: str, file: str) -> None:
    assert answer(edit_call(rel, old, new, file)) == want


@pytest.mark.parametrize(
    ("want", "new"),
    cases(
        ("gate leg dropped", STOP, "gate: lint-check typecheck test"),
        ("gate leg added", SILENT, "gate: lint-check typecheck security test docs"),
        (
            "gate leg dropped, reason above",
            REMIND,
            f"# The gate runs bandit in CI only. {TRIED}\ngate: lint-check typecheck test",
        ),
    ),
)
def test_the_gate_target_rewritten(want: str, new: str) -> None:
    gate = "gate: lint-check typecheck security test"
    assert answer(edit_call(MAKEFILE, gate, new, LINT_AND_GATE)) == want


@pytest.mark.parametrize(
    ("want", "new"),
    cases(
        ("lint widened to tests", SILENT, "\tuv run ruff check app tests\n"),
        ("errors ignored", STOP, "\tuv run ruff check app || true\n"),
        (
            "errors ignored, reason above",
            REMIND,
            f"# Lint only warns here. {TRIED}\n\tuv run ruff check app || true\n",
        ),
        ("a check's errors ignored with the - prefix", STOP, "\t-uv run ruff check app\n"),
    ),
)
def test_the_ruff_check_recipe_line_rewritten(want: str, new: str) -> None:
    assert answer(edit_call(MAKEFILE, "\tuv run ruff check app\n", new, LINT_AND_GATE)) == want


@pytest.mark.parametrize(
    ("want", "target"),
    cases(
        ("a make target's errors ignored with the - prefix", STOP, "check-all:\n\t-$(MAKE) e2e\n"),
        ("a cleanup's errors ignored with the - prefix", SILENT, "clean:\n\t-rm -r .cache\n"),
        ("a cleanup's errors ignored with || true", SILENT, "clean:\n\trm -r .cache || true\n"),
    ),
)
def test_a_target_added_to_the_makefile(want: str, target: str) -> None:
    assert answer(edit_call(MAKEFILE, LINT_AND_GATE, f"{LINT_AND_GATE}\n{target}")) == want


@pytest.mark.parametrize(
    ("want", "old", "new", "file"),
    cases(
        (
            "lint line removed",
            STOP,
            "\tuv run ruff check app\n\tuv run ruff format --check app\n",
            "",
            LINT_AND_GATE,
        ),
        ("jscpd line removed", STOP, "\tuv run jscpd .\n", "", DUPLICATION),
        (
            "nested functions line removed",
            STOP,
            NESTED_FUNCTIONS,
            "",
            f"lint-check:\n{NESTED_FUNCTIONS}",
        ),
        (
            "jscpd line kept, scan widened",
            SILENT,
            "\tuv run jscpd .\n",
            "\tuv run jscpd . scripts\n",
            DUPLICATION,
        ),
    ),
)
def test_a_recipe_line_that_runs_a_check_removed(want: str, old: str, new: str, file: str) -> None:
    assert answer(edit_call(MAKEFILE, old, new, file)) == want


@pytest.mark.parametrize(
    ("old", "new"),
    cases(
        ("gate leg dropped", GATE, "gate: lint-check typecheck duplication test"),
        ("bandit's errors ignored", BANDIT, f"{BANDIT} || true"),
    ),
)
def test_a_check_switched_off_in_python_mk(old: str, new: str) -> None:
    assert answer(edit_call(PYTHON_MK, old, new, SECURITY_AND_GATE)) == STOP


@pytest.mark.parametrize(
    ("rel", "command"),
    cases(
        # The owner reviews CI workflows in the PR.
        ("gate.yaml loosened", ".github/workflows/gate.yaml", "uv run pytest tests/ --cov"),
        ("other workflow loosened", ".github/workflows/build.yaml", "uv run pytest"),
    ),
)
def test_a_ci_workflow_is_not_checked(rel: str, command: str) -> None:
    edit = edit_call(rel, command, f"{command} || true", f"      - run: {command}\n")
    assert answer(edit) == SILENT


@pytest.mark.parametrize(
    ("rel", "ours", "theirs"),
    cases(
        (
            "a gate line resolved to the side that keeps every check",
            MAKEFILE,
            "gate: lint test",
            "gate: lint test own",
        ),
        (
            "a recipe line resolved to the side that keeps every check",
            MAKEFILE,
            "\tuv run pytest tests/own",
            "\tuv run pytest tests/own -x",
        ),
        (
            "a pre-commit hook resolved to the side that keeps every check",
            PRE_COMMIT,
            "      - id: ruff",
            "      - id: ruff-check",
        ),
    ),
)
def test_a_conflict_resolved_to_one_side_goes_on(rel: str, ours: str, theirs: str) -> None:
    assert answer(edit_call(rel, conflict(ours, theirs), theirs)) == SILENT


@pytest.mark.parametrize(
    ("old", "new", "file"),
    cases(
        (
            "a pyproject.toml setting resolved to one side",
            CONFLICTING_INCLUDES,
            'include = ["app", "tests"]',
            f"[tool.basedpyright]\n{CONFLICTING_INCLUDES}\n",
        ),
        (
            "a pyproject.toml setting dropped by taking the side that gives its reason",
            OURS_WITH_INCLUDE,
            "",
            f"[tool.basedpyright]\n{OURS_WITH_INCLUDE}{THEIRS_WITHOUT_INCLUDE}>>>>>>> branch\n",
        ),
        (
            "that setting dropped after an earlier edit took out the closing marker",
            OURS_WITH_INCLUDE,
            "",
            f"[tool.basedpyright]\n{OURS_WITH_INCLUDE}{THEIRS_WITHOUT_INCLUDE}",
        ),
    ),
)
def test_a_pyproject_conflict_resolved_one_edit_at_a_time_goes_on(
    old: str, new: str, file: str
) -> None:
    assert answer(edit_call(PYPROJECT, old, new, file)) == SILENT


def test_a_pyproject_that_does_not_parse_after_the_edit_gets_no_finding() -> None:
    assert (
        answer(
            edit_call(
                PYPROJECT,
                'ignore = ["E501"]',
                'ignore = ["E501", "E712"',
                '[tool.ruff.lint]\nignore = ["E501"]\n',
            )
        )
        == SILENT
    )


def test_a_config_stop_sends_the_agent_to_the_docs_first() -> None:
    edit = edit_call(
        PYPROJECT, "[tool.ruff.lint]\nignore = []", '[tool.ruff.lint]\nignore = ["E501"]'
    )
    assert "Read the current documentation" in says(edit)


def test_the_select_stop_names_extend_select() -> None:
    assert "extend-select adds to it" in says(
        edit_call(PYPROJECT, RUFF_EXTENDING_A_BASE, f'{RUFF_EXTENDING_A_BASE}select = ["F"]\n')
    )


def test_a_pyproject_with_crlf_line_endings_stops_as_with_lf() -> None:
    file = '[project]\r\nname = "app"\r\n\r\n[tool.coverage.run]\r\nomit = ["tests/*"]\r\n'
    assert (
        answer(edit_call(PYPROJECT, 'omit = ["tests/*"]', 'omit = ["tests/*", "app/x.py"]', file))
        == STOP
    )
