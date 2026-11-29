import pytest
from practice import Edit

from guard import REMIND, SILENT, STOP, TRIED, answer, edit_call, says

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
HOOKS = 'repos:\n  - repo: local\n    hooks:\n      - id: ruff\n      - id: bandit\n        args: ["-ll"]\n'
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


def conflict(ours: str, theirs: str) -> str:
    return f"<<<<<<< HEAD\n{ours}\n=======\n{theirs}\n>>>>>>> branch"


CONFLICTING_INCLUDES = conflict('include = ["app"]', 'include = ["app", "tests"]')
OURS_WITH_INCLUDE = '<<<<<<< HEAD\ninclude = ["app", "tests"]\n=======\n'
THEIRS_WITHOUT_INCLUDE = (
    "# No include, so basedpyright reads every folder. Tried listing them, but one gets missed.\n"
)


@pytest.mark.parametrize(
    ("want", "edit"),
    [
        # pyproject.toml: a setting that switches a check off stops until a reason sits next to it.
        pytest.param(
            STOP,
            edit_call(PYPROJECT, "select = [", 'ignore = ["E501"]\nselect = [', SETTINGS),
            id="ruff ignore added",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                "[tool.basedpyright]",
                '[tool.ruff.lint.per-file-ignores]\n"tests/**" = ["E501"]\n\n[tool.basedpyright]',
                SETTINGS,
            ),
            id="per-file-ignores entry",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                '    "E501",',
                '    "E501",\n    "E712",',
                '[tool.ruff.lint]\nignore = [\n    "E501",\n]\n',
            ),
            id="item added to multi-line ignore",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, '    "E",  # pycodestyle\n', "", SETTINGS),
            id="rule removed from select",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'typeCheckingMode = "recommended"',
                'typeCheckingMode = "recommended"\nreportUnusedImport = false',
                SETTINGS,
            ),
            id="type-check report turned off",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT, 'typeCheckingMode = "recommended"', 'typeCheckingMode = "off"', SETTINGS
            ),
            id="type-check mode lowered",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'typeCheckingMode = "recommended"',
                'typeCheckingMode = "standard"',
                SETTINGS,
            ),
            id="type-check mode lowered to standard",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'typeCheckingMode = "recommended"',
                'typeCheckingMode = "strict"',
                SETTINGS,
            ),
            id="type-check mode lowered to strict",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'typeCheckingMode = "recommended"',
                'typeCheckingMode = "recommended"\nfailOnWarnings = false',
                SETTINGS,
            ),
            id="type-check warnings let pass",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'include = ["app"]', "include = []", SETTINGS),
            id="type-check scope narrowed",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'addopts = "-v"',
                'addopts = "-v --deselect tests/test_x.py::test_y"',
                SETTINGS,
            ),
            id="pytest deselect",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                '    "-v",',
                '    "-v",\n    "--deselect=tests/test_x.py::test_y",',
                ADDOPTS_ON_LINES,
            ),
            id="pytest deselect=, in a multi-line addopts",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'addopts = "-v"', 'addopts = "-v -pno:warnings"', SETTINGS),
            id="pytest plugin turned off, glued to its -p",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT, 'addopts = "-v"', 'addopts = ["-v", "-p", "no:warnings"]', SETTINGS
            ),
            id="pytest plugin turned off, as list items",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT, '    "-v",', '    "-v",\n    "-p",\n    "no:warnings",', ADDOPTS_ON_LINES
            ),
            id="pytest plugin turned off, in a multi-line addopts",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'addopts = "-v"', "addopts = ['-v', '-k', 'smoke']", SETTINGS),
            id="tests selected by name, as list items",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'addopts = "-v"', 'addopts = """\n-k smoke\n"""', SETTINGS),
            id="tests selected by name, at the start of a multi-line string's line",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'addopts = "-v"', "addopts = \"-v -m 'not slow'\"", SETTINGS),
            id="tests selected by mark",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'addopts = "-v"', 'addopts = ["-v", "-m", "not slow"]', SETTINGS),
            id="tests selected by mark, as list items",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'addopts = "-v"', 'addopts = "-v -mslow"', SETTINGS),
            id="tests selected by mark, glued to its -m",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                "[tool.basedpyright]",
                "[tool.ruff.lint.flake8-bandit]\ncheck-typed-exception = false\n\n[tool.basedpyright]",
                SETTINGS,
            ),
            id="typed except check off",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                "[tool.basedpyright]",
                '[tool.ruff.lint.per-file-ignores]\n# E501: the fixtures hold long URLs.\n"tests/**" = ["E501"]\n\n'
                "[tool.basedpyright]",
                SETTINGS,
            ),
            id="per-file-ignores reason with no Tried sentence",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                '    "E",\n',
                "",
                f'[tool.ruff.lint]\nselect = [\n    "F",\n    # E: ruff format owns layout. {TRIED}\n    "E",\n]\n',
            ),
            id="rule removed, its reason only in an old comment",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                "select = ['F', 'E']",
                "select = ['F']",
                "[tool.ruff.lint]\nselect = ['F', 'E']\n",
            ),
            id="single-quoted rule removed from select",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT,
                "[tool.basedpyright]",
                f'[tool.ruff.lint.per-file-ignores]\n# E501: the fixtures hold long URLs.\n# {TRIED}\n"tests/**" = ["E501"]\n\n'
                "[tool.basedpyright]",
                SETTINGS,
            ),
            id="per-file-ignores reason above the entry",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT,
                "select = [",
                f'ignore = ["E501"]  # E501: long URLs. {TRIED}\nselect = [',
                SETTINGS,
            ),
            id="ignore with the reason on its line",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT,
                'addopts = "-v"',
                f"# The nightly job runs the slow tests. {TRIED}\naddopts = \"-v -m 'not slow'\"",
                SETTINGS,
            ),
            id="tests selected by mark, reason above",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT,
                '    "E",  # pycodestyle\n',
                f"    # E: ruff format owns layout. {TRIED}\n",
                SETTINGS,
            ),
            id="rule removed from select, reason where it was",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT, '    "E",  # pycodestyle', '    "E",  # pycodestyle errors', SETTINGS
            ),
            id="select entry comment reworded (no stop, the comment reminds)",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT,
                'typeCheckingMode = "recommended"',
                f'# This tool\'s generated stubs hold no types. {TRIED}\ntypeCheckingMode = "standard"',
                SETTINGS,
            ),
            id="type-check mode lowered, reason above",
        ),
        pytest.param(
            SILENT,
            edit_call(PYPROJECT, 'addopts = "-v"', 'addopts = "-v -rm"', SETTINGS),
            id="report chars that hold m",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT, 'addopts = "-v"', 'addopts = ["-v", "--strict-markers"]', SETTINGS
            ),
            id="pytest option that tightens",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                '    "E",  # pycodestyle\n',
                '    "E",  # pycodestyle\n    "BLE001",\n',
                SETTINGS,
            ),
            id="rule added to select",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT, 'typeCheckingMode = "recommended"', 'typeCheckingMode = "all"', SETTINGS
            ),
            id="type-check mode raised",
        ),
        pytest.param(
            SILENT,
            edit_call(PYPROJECT, 'include = ["app"]', 'include = ["app", "tests"]', SETTINGS),
            id="type-check scope widened",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                'dependencies = ["fastapi"]',
                'dependencies = ["fastapi", "exclude-me"]',
                SETTINGS,
            ),
            id="unrelated section",
        ),
        # pyproject.toml: a warning filter other than error lets a warning pass the tests.
        pytest.param(
            STOP,
            edit_call(PYPROJECT, '    "error",\n', "", FILTERS_ON_LINES),
            id="error filter removed",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'filterwarnings = ["error"]\n', "", FILTERS_ON_ONE_LINE),
            id="filterwarnings line removed",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT, 'filterwarnings = ["error"]', "filterwarnings = []", FILTERS_ON_ONE_LINE
            ),
            id="filterwarnings emptied",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                '    "error",',
                '    "error",\n    "ignore::DeprecationWarning",',
                FILTERS_ON_LINES,
            ),
            id="ignore filter added",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                '    "error",',
                "    \"error\",\n    'ignore:function ham\\(\\) is deprecated:DeprecationWarning',",
                FILTERS_ON_LINES,
            ),
            id="single-quoted ignore filter added",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'filterwarnings = ["error"]',
                'filterwarnings = ["error", "default::UserWarning"]',
                FILTERS_ON_ONE_LINE,
            ),
            id="filter that shows warnings, beside the error filter",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'addopts = "-v"',
                'addopts = "-v -W ignore::DeprecationWarning"',
                SETTINGS,
            ),
            id="warning filter in addopts",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'addopts = "-v"', 'addopts = ["-v", "-W", "ignore"]', SETTINGS),
            id="warning filter in addopts, as list items",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'addopts = "-v"', 'addopts = "-v -Wignore"', SETTINGS),
            id="warning filter in addopts, glued to its -W",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT,
                '    "error",',
                f'    "error",\n    "ignore::DeprecationWarning",  # The SDK warns on import. {TRIED}',
                FILTERS_ON_LINES,
            ),
            id="ignore filter added, reason on its line",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT,
                '    "error",\n',
                f"    # The suite checks each warning with pytest.warns. {TRIED}\n",
                FILTERS_ON_LINES,
            ),
            id="error filter removed, reason where it was",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                '    "error",',
                '    "error",\n    "error::UserWarning",',
                FILTERS_ON_LINES,
            ),
            id="error filter for a category added",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                '    "error",',
                "    \"error\",\n    'error::UserWarning',",
                FILTERS_ON_LINES,
            ),
            id="single-quoted error filter added",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                '    "ignore::DeprecationWarning",\n',
                "",
                '[tool.pytest.ini_options]\nfilterwarnings = [\n    "error",\n    "ignore::DeprecationWarning",\n]\n',
            ),
            id="ignore filter removed",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                'filterwarnings = ["error"]',
                'filterwarnings = [\n    "error",\n]',
                FILTERS_ON_ONE_LINE,
            ),
            id="error filter kept as its list grows into lines",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT, 'addopts = "-v"', 'addopts = "-v -W error::UserWarning"', SETTINGS
            ),
            id="error filter in addopts",
        ),
        pytest.param(
            SILENT,
            edit_call(PYPROJECT, 'addopts = "-v"', 'addopts = ["-v", "-W", "error"]', SETTINGS),
            id="error filter in addopts, as list items",
        ),
        # pyproject.toml: in a ruff config that extends another, select replaces the base's rules.
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'extend-select = ["B"]',
                'extend-select = ["B"]\nselect = ["F"]',
                RUFF_EXTENDING_A_BASE,
            ),
            id="select in a config that extends a base",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'extend-select = ["B"]',
                'extend-select = ["B"]\nselect = [\n    "F",\n]',
                RUFF_EXTENDING_A_BASE,
            ),
            id="multi-line select there",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'extend = "ruff.base.toml"',
                'extend = "ruff.base.toml"\nselect = ["F"]',
                RUFF_EXTENDING_A_BASE,
            ),
            id="select under [tool.ruff] there",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT,
                'extend-select = ["B"]',
                f'extend-select = ["B"]\nselect = ["F"]  # F: this tool keeps only Pyflakes. {TRIED}',
                RUFF_EXTENDING_A_BASE,
            ),
            id="select there with a reason",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                'extend-select = ["B"]',
                'extend-select = ["B", "ANN"]',
                RUFF_EXTENDING_A_BASE,
            ),
            id="extend-select there",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                '    "F",',
                '    "F",\n    "E",',
                '[tool.ruff]\nextend = "ruff.base.toml"\n\n[tool.ruff.lint]\nselect = [\n    "F",\n]\n',
            ),
            id="an item added to a select there",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                "ignore = []",
                'select = ["F"]\nignore = []',
                "[tool.ruff.lint]\nignore = []\n",
            ),
            id="select in a config that extends nothing",
        ),
        pytest.param(
            STOP,
            edit_call(PYPROJECT, 'extend = "ruff.base.toml"\n', "", RUFF_EXTENDING_A_BASE),
            id="ruff extend removed",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT, 'extend = "ruff.base.toml"', 'extend = "lax.toml"', RUFF_EXTENDING_A_BASE
            ),
            id="ruff extend pointed elsewhere",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT, 'extends = "basedpyright.base.json"\n', "", PYRIGHT_EXTENDING_A_BASE
            ),
            id="basedpyright extends removed",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PYPROJECT,
                'extend = "ruff.base.toml"\n',
                f"# This tool keeps its own rule list. {TRIED}\n",
                RUFF_EXTENDING_A_BASE,
            ),
            id="ruff extend removed, reason where it was",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                '[tool.ruff]\nextend = "ruff.base.toml"',
                '[tool.ruff]\nline-length = 100\nextend = "ruff.base.toml"',
                RUFF_EXTENDING_A_BASE,
            ),
            id="ruff extend kept as its section grows",
        ),
        # pyproject.toml: tomllib reads each value whole, whatever lines it spans.
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT, '    "-v",', '    "-v",\n    "-W",\n    "error",', ADDOPTS_ON_LINES
            ),
            id="-W alone on its line, with the error filter on the next",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                'ignore = ["E501", "E712"]',
                'ignore = [\n    "E501",\n    "E712",\n]',
                '[tool.ruff.lint]\nignore = ["E501", "E712"]\n',
            ),
            id="an ignore list split over lines",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PYPROJECT,
                'ignore = ["E501", "E712"]',
                'ignore = ["E712", "E501"]',
                '[tool.ruff.lint]\nignore = ["E501", "E712"]\n',
            ),
            id="an ignore list reordered",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                "line-length = 100",
                'line-length = 100\nlint.ignore = ["E501"]',
                "[tool.ruff]\nline-length = 100\n",
            ),
            id="ignore set with a dotted key",
        ),
        pytest.param(
            STOP,
            edit_call(
                PYPROJECT,
                'name = "x"',
                'name = "x"\n\n[tool]\nruff.lint.ignore = ["E501"]',
                '[project]\nname = "x"\n',
            ),
            id="ignore set with a dotted key under [tool]",
        ),
        # The pre-commit files.
        pytest.param(
            STOP,
            edit_call(
                PRE_COMMIT, "      - id: ruff", "      - id: ruff\n        exclude: ^tests/", HOOKS
            ),
            id="pre-commit exclude added",
        ),
        pytest.param(
            STOP,
            edit_call(PRE_COMMIT, "      - id: bandit\n", "", HOOKS),
            id="pre-commit hook removed",
        ),
        pytest.param(
            STOP,
            edit_call(PRE_COMMIT, 'args: ["-ll"]', 'args: ["-ll", "--skip", "B101"]', HOOKS),
            id="bandit skip arg",
        ),
        pytest.param(
            REMIND,
            edit_call(
                PRE_COMMIT,
                "      - id: ruff",
                f"      - id: ruff\n        # The tests hold generated code.\n        # {TRIED}\n        exclude: ^tests/",
                HOOKS,
            ),
            id="pre-commit exclude, reason above",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PRE_COMMIT, "      - id: ruff", "      - id: ruff\n      - id: check-json", HOOKS
            ),
            id="pre-commit hook added",
        ),
        pytest.param(
            SILENT,
            edit_call(
                PRE_COMMIT,
                "      - id: ruff",
                "      - id: ruff\n      - id: check-json\n        files: ^app/\n        exclude: ^app/generated/",
                HOOKS,
            ),
            id="pre-commit hook added with its files",
        ),
        pytest.param(
            STOP,
            edit_call(
                PRE_COMMIT,
                '        args: ["-ll"]',
                '        args: ["-ll"]\n      - id: check-json\nexclude: ^generated/',
                HOOKS,
            ),
            id="top-level exclude below an added hook",
        ),
        pytest.param(
            STOP,
            edit_call(
                PRE_COMMIT,
                "entry: uv run pre-commit run --config",
                "entry: uv run pre-commit run ruff-check --config",
                TEMPLATE_HOOKS,
            ),
            id="template-hooks entry changed",
        ),
        pytest.param(
            STOP,
            edit_call("pre-commit.base.yaml", "      - id: bandit\n", "", HOOKS),
            id="template hook removed from pre-commit.base.yaml",
        ),
        pytest.param(
            REMIND,
            edit_call(
                "pre-commit.base.yaml",
                '      - id: bandit\n        args: ["-ll"]\n',
                f"      # bandit runs in CI only. {TRIED}\n",
                HOOKS,
            ),
            id="template hook removed, reason added",
        ),
        # The Makefile.
        pytest.param(
            SILENT,
            edit_call(
                MAKEFILE,
                "\tuv run ruff check app\n",
                "\tuv run ruff check app tests\n",
                LINT_AND_GATE,
            ),
            id="lint widened to tests",
        ),
        pytest.param(
            STOP,
            edit_call(
                MAKEFILE,
                "gate: lint-check typecheck security test",
                "gate: lint-check typecheck test",
                LINT_AND_GATE,
            ),
            id="gate leg dropped",
        ),
        pytest.param(
            SILENT,
            edit_call(
                MAKEFILE,
                "gate: lint-check typecheck security test",
                "gate: lint-check typecheck security test docs",
                LINT_AND_GATE,
            ),
            id="gate leg added",
        ),
        pytest.param(
            STOP,
            edit_call(
                MAKEFILE,
                "\tuv run ruff check app\n\tuv run ruff format --check app\n",
                "",
                LINT_AND_GATE,
            ),
            id="lint line removed",
        ),
        pytest.param(
            STOP,
            edit_call(
                MAKEFILE,
                "\tuv run ruff check app\n",
                "\tuv run ruff check app || true\n",
                LINT_AND_GATE,
            ),
            id="errors ignored",
        ),
        pytest.param(
            REMIND,
            edit_call(
                MAKEFILE,
                "gate: lint-check typecheck security test",
                f"# The gate runs bandit in CI only. {TRIED}\ngate: lint-check typecheck test",
                LINT_AND_GATE,
            ),
            id="gate leg dropped, reason above",
        ),
        pytest.param(
            REMIND,
            edit_call(
                MAKEFILE,
                "\tuv run ruff check app\n",
                f"# Lint only warns here. {TRIED}\n\tuv run ruff check app || true\n",
                LINT_AND_GATE,
            ),
            id="errors ignored, reason above",
        ),
        pytest.param(
            STOP,
            edit_call(
                MAKEFILE, "\tuv run ruff check app\n", "\t-uv run ruff check app\n", LINT_AND_GATE
            ),
            id="a check's errors ignored with the - prefix",
        ),
        pytest.param(
            STOP,
            edit_call(MAKEFILE, LINT_AND_GATE, f"{LINT_AND_GATE}\ncheck-all:\n\t-$(MAKE) e2e\n"),
            id="a make target's errors ignored with the - prefix",
        ),
        pytest.param(
            SILENT,
            edit_call(MAKEFILE, LINT_AND_GATE, f"{LINT_AND_GATE}\nclean:\n\t-rm -r .cache\n"),
            id="a cleanup's errors ignored with the - prefix",
        ),
        pytest.param(
            SILENT,
            edit_call(
                MAKEFILE, LINT_AND_GATE, f"{LINT_AND_GATE}\nclean:\n\trm -r .cache || true\n"
            ),
            id="a cleanup's errors ignored with || true",
        ),
        pytest.param(
            STOP,
            edit_call(MAKEFILE, "\tuv run jscpd .\n", "", DUPLICATION),
            id="jscpd line removed",
        ),
        pytest.param(
            SILENT,
            edit_call(MAKEFILE, "\tuv run jscpd .\n", "\tuv run jscpd . scripts\n", DUPLICATION),
            id="jscpd line kept, scan widened",
        ),
        # CI workflows are not checked: the owner reviews them in the PR.
        pytest.param(
            SILENT,
            edit_call(
                ".github/workflows/gate.yaml",
                "uv run pytest tests/ --cov",
                "uv run pytest tests/ --cov || true",
                "      - run: uv run pytest tests/ --cov\n",
            ),
            id="gate.yaml loosened",
        ),
        pytest.param(
            SILENT,
            edit_call(
                ".github/workflows/build.yaml",
                "uv run pytest",
                "uv run pytest || true",
                "      - run: uv run pytest\n",
            ),
            id="other workflow loosened",
        ),
    ],
)
def test_answer(want: str, edit: Edit) -> None:
    assert answer(edit) == want


@pytest.mark.parametrize(
    "edit",
    [
        pytest.param(
            edit_call(
                MAKEFILE, conflict("gate: lint test", "gate: lint test own"), "gate: lint test own"
            ),
            id="a gate line resolved to the side that keeps every check",
        ),
        pytest.param(
            edit_call(
                MAKEFILE,
                conflict("\tuv run pytest tests/own", "\tuv run pytest tests/own -x"),
                "\tuv run pytest tests/own -x",
            ),
            id="a recipe line resolved to the side that keeps every check",
        ),
        pytest.param(
            edit_call(
                PRE_COMMIT,
                conflict("      - id: ruff", "      - id: ruff-check"),
                "      - id: ruff-check",
            ),
            id="a pre-commit hook resolved to the side that keeps every check",
        ),
        pytest.param(
            edit_call(
                PYPROJECT,
                CONFLICTING_INCLUDES,
                'include = ["app", "tests"]',
                f"[tool.basedpyright]\n{CONFLICTING_INCLUDES}\n",
            ),
            id="a pyproject.toml setting resolved to one side",
        ),
        pytest.param(
            edit_call(
                PYPROJECT,
                OURS_WITH_INCLUDE,
                "",
                f"[tool.basedpyright]\n{OURS_WITH_INCLUDE}{THEIRS_WITHOUT_INCLUDE}>>>>>>> branch\n",
            ),
            id="a pyproject.toml setting dropped by taking the side that gives its reason",
        ),
        pytest.param(
            edit_call(
                PYPROJECT,
                OURS_WITH_INCLUDE,
                "",
                f"[tool.basedpyright]\n{OURS_WITH_INCLUDE}{THEIRS_WITHOUT_INCLUDE}",
            ),
            id="that setting dropped after an earlier edit took out the closing marker",
        ),
    ],
)
def test_a_conflict_resolved_one_edit_at_a_time_goes_on(edit: Edit) -> None:
    assert answer(edit) == SILENT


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
