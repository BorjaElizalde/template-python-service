import pytest
from guard import REMIND, SILENT, STOP, TRIED, answer, edit, says
from practice import Edit

PY = "pyproject.toml"
BASE = (
    '[project]\ndependencies = ["fastapi"]\n\n'
    '[tool.ruff.lint]\nselect = [\n    "F",  # Pyflakes\n    "E",  # pycodestyle\n]\n\n'
    '[tool.basedpyright]\ntypeCheckingMode = "recommended"\ninclude = ["app"]\n\n'
    '[tool.pytest.ini_options]\naddopts = "-v"\n'
)
ADDOPTS_LIST = '[tool.pytest.ini_options]\naddopts = [\n    "-v",\n]\n'
FW = '[tool.pytest.ini_options]\nfilterwarnings = [\n    "error",\n]\n'
FW1 = '[tool.pytest.ini_options]\nfilterwarnings = ["error"]\n'
EXT = '[tool.ruff]\nextend = "ruff.base.toml"\n\n[tool.ruff.lint]\nextend-select = ["B"]\n'
EXTS = '[tool.basedpyright]\nextends = "basedpyright.base.json"\ninclude = ["app"]\n'
PC = ".pre-commit-config.yaml"
PCBASE = 'repos:\n  - repo: local\n    hooks:\n      - id: ruff\n      - id: bandit\n        args: ["-ll"]\n'
PCTEMPLATE = (
    "repos:\n  - repo: local\n    hooks:\n      - id: template-hooks\n"
    "        entry: uv run pre-commit run --config pre-commit.base.yaml --files\n"
)
MK = "Makefile"
MKBASE = (
    "lint-check:\n\tuv run ruff check app\n\tuv run ruff format --check app\n\n"
    "gate: lint-check typecheck security test\n\t@echo ok\n"
)
MKDUP = "duplication:\n\tuv run jscpd .\n"


def conflict(ours: str, theirs: str) -> str:
    return f"<<<<<<< HEAD\n{ours}\n=======\n{theirs}\n>>>>>>> branch"


INCLUDES = conflict('include = ["app"]', 'include = ["app", "tests"]')


@pytest.mark.parametrize(
    ("want", "change"),
    [
        # pyproject.toml: a setting that switches a check off stops until a reason sits next to it.
        pytest.param(
            STOP,
            edit(PY, "select = [", 'ignore = ["E501"]\nselect = [', BASE),
            id="ruff ignore added",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                "[tool.basedpyright]",
                '[tool.ruff.lint.per-file-ignores]\n"tests/**" = ["E501"]\n\n[tool.basedpyright]',
                BASE,
            ),
            id="per-file-ignores entry",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                '    "E501",',
                '    "E501",\n    "E712",',
                '[tool.ruff.lint]\nignore = [\n    "E501",\n]\n',
            ),
            id="item added to multi-line ignore",
        ),
        pytest.param(
            STOP, edit(PY, '    "E",  # pycodestyle\n', "", BASE), id="rule removed from select"
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                'typeCheckingMode = "recommended"',
                'typeCheckingMode = "recommended"\nreportUnusedImport = false',
                BASE,
            ),
            id="type-check report turned off",
        ),
        pytest.param(
            STOP,
            edit(PY, 'typeCheckingMode = "recommended"', 'typeCheckingMode = "off"', BASE),
            id="type-check mode lowered",
        ),
        pytest.param(
            STOP,
            edit(PY, 'typeCheckingMode = "recommended"', 'typeCheckingMode = "standard"', BASE),
            id="type-check mode lowered to standard",
        ),
        pytest.param(
            STOP,
            edit(PY, 'typeCheckingMode = "recommended"', 'typeCheckingMode = "strict"', BASE),
            id="type-check mode lowered to strict",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                'typeCheckingMode = "recommended"',
                'typeCheckingMode = "recommended"\nfailOnWarnings = false',
                BASE,
            ),
            id="type-check warnings let pass",
        ),
        pytest.param(
            STOP,
            edit(PY, 'include = ["app"]', "include = []", BASE),
            id="type-check scope narrowed",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', 'addopts = "-v --deselect tests/test_x.py::test_y"', BASE),
            id="pytest deselect",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                '    "-v",',
                '    "-v",\n    "--deselect=tests/test_x.py::test_y",',
                ADDOPTS_LIST,
            ),
            id="pytest deselect=, in a multi-line addopts",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', 'addopts = "-v -pno:warnings"', BASE),
            id="pytest plugin turned off, glued to its -p",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', 'addopts = ["-v", "-p", "no:warnings"]', BASE),
            id="pytest plugin turned off, as list items",
        ),
        pytest.param(
            STOP,
            edit(PY, '    "-v",', '    "-v",\n    "-p",\n    "no:warnings",', ADDOPTS_LIST),
            id="pytest plugin turned off, in a multi-line addopts",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', "addopts = ['-v', '-k', 'smoke']", BASE),
            id="tests selected by name, as list items",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', 'addopts = """\n-k smoke\n"""', BASE),
            id="tests selected by name, at the start of a multi-line string's line",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', "addopts = \"-v -m 'not slow'\"", BASE),
            id="tests selected by mark",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', 'addopts = ["-v", "-m", "not slow"]', BASE),
            id="tests selected by mark, as list items",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', 'addopts = "-v -mslow"', BASE),
            id="tests selected by mark, glued to its -m",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                "[tool.basedpyright]",
                "[tool.ruff.lint.flake8-bandit]\ncheck-typed-exception = false\n\n[tool.basedpyright]",
                BASE,
            ),
            id="typed except check off",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                "[tool.basedpyright]",
                '[tool.ruff.lint.per-file-ignores]\n# E501: the fixtures hold long URLs.\n"tests/**" = ["E501"]\n\n'
                "[tool.basedpyright]",
                BASE,
            ),
            id="per-file-ignores reason with no Tried sentence",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                '    "E",\n',
                "",
                f'[tool.ruff.lint]\nselect = [\n    "F",\n    # E: ruff format owns layout. {TRIED}\n    "E",\n]\n',
            ),
            id="rule removed, its reason only in an old comment",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                "select = ['F', 'E']",
                "select = ['F']",
                "[tool.ruff.lint]\nselect = ['F', 'E']\n",
            ),
            id="single-quoted rule removed from select",
        ),
        pytest.param(
            REMIND,
            edit(
                PY,
                "[tool.basedpyright]",
                f'[tool.ruff.lint.per-file-ignores]\n# E501: the fixtures hold long URLs.\n# {TRIED}\n"tests/**" = ["E501"]\n\n'
                "[tool.basedpyright]",
                BASE,
            ),
            id="per-file-ignores reason above the entry",
        ),
        pytest.param(
            REMIND,
            edit(
                PY, "select = [", f'ignore = ["E501"]  # E501: long URLs. {TRIED}\nselect = [', BASE
            ),
            id="ignore with the reason on its line",
        ),
        pytest.param(
            REMIND,
            edit(
                PY,
                'addopts = "-v"',
                f"# The nightly job runs the slow tests. {TRIED}\naddopts = \"-v -m 'not slow'\"",
                BASE,
            ),
            id="tests selected by mark, reason above",
        ),
        pytest.param(
            REMIND,
            edit(
                PY,
                '    "E",  # pycodestyle\n',
                f"    # E: ruff format owns layout. {TRIED}\n",
                BASE,
            ),
            id="rule removed from select, reason where it was",
        ),
        pytest.param(
            REMIND,
            edit(PY, '    "E",  # pycodestyle', '    "E",  # pycodestyle errors', BASE),
            id="select entry comment reworded (no stop, the comment reminds)",
        ),
        pytest.param(
            REMIND,
            edit(
                PY,
                'typeCheckingMode = "recommended"',
                f'# This tool\'s generated stubs hold no types. {TRIED}\ntypeCheckingMode = "standard"',
                BASE,
            ),
            id="type-check mode lowered, reason above",
        ),
        pytest.param(
            SILENT,
            edit(PY, 'addopts = "-v"', 'addopts = "-v -rm"', BASE),
            id="report chars that hold m",
        ),
        pytest.param(
            SILENT,
            edit(PY, 'addopts = "-v"', 'addopts = ["-v", "--strict-markers"]', BASE),
            id="pytest option that tightens",
        ),
        pytest.param(
            SILENT,
            edit(PY, '    "E",  # pycodestyle\n', '    "E",  # pycodestyle\n    "BLE001",\n', BASE),
            id="rule added to select",
        ),
        pytest.param(
            SILENT,
            edit(PY, 'typeCheckingMode = "recommended"', 'typeCheckingMode = "all"', BASE),
            id="type-check mode raised",
        ),
        pytest.param(
            SILENT,
            edit(PY, 'include = ["app"]', 'include = ["app", "tests"]', BASE),
            id="type-check scope widened",
        ),
        pytest.param(
            SILENT,
            edit(
                PY, 'dependencies = ["fastapi"]', 'dependencies = ["fastapi", "exclude-me"]', BASE
            ),
            id="unrelated section",
        ),
        # pyproject.toml: a warning filter other than error lets a warning pass the tests.
        pytest.param(STOP, edit(PY, '    "error",\n', "", FW), id="error filter removed"),
        pytest.param(
            STOP,
            edit(PY, 'filterwarnings = ["error"]\n', "", FW1),
            id="filterwarnings line removed",
        ),
        pytest.param(
            STOP,
            edit(PY, 'filterwarnings = ["error"]', "filterwarnings = []", FW1),
            id="filterwarnings emptied",
        ),
        pytest.param(
            STOP,
            edit(PY, '    "error",', '    "error",\n    "ignore::DeprecationWarning",', FW),
            id="ignore filter added",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                '    "error",',
                "    \"error\",\n    'ignore:function ham\\(\\) is deprecated:DeprecationWarning',",
                FW,
            ),
            id="single-quoted ignore filter added",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                'filterwarnings = ["error"]',
                'filterwarnings = ["error", "default::UserWarning"]',
                FW1,
            ),
            id="filter that shows warnings, beside the error filter",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', 'addopts = "-v -W ignore::DeprecationWarning"', BASE),
            id="warning filter in addopts",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', 'addopts = ["-v", "-W", "ignore"]', BASE),
            id="warning filter in addopts, as list items",
        ),
        pytest.param(
            STOP,
            edit(PY, 'addopts = "-v"', 'addopts = "-v -Wignore"', BASE),
            id="warning filter in addopts, glued to its -W",
        ),
        pytest.param(
            REMIND,
            edit(
                PY,
                '    "error",',
                f'    "error",\n    "ignore::DeprecationWarning",  # The SDK warns on import. {TRIED}',
                FW,
            ),
            id="ignore filter added, reason on its line",
        ),
        pytest.param(
            REMIND,
            edit(
                PY,
                '    "error",\n',
                f"    # The suite checks each warning with pytest.warns. {TRIED}\n",
                FW,
            ),
            id="error filter removed, reason where it was",
        ),
        pytest.param(
            SILENT,
            edit(PY, '    "error",', '    "error",\n    "error::UserWarning",', FW),
            id="error filter for a category added",
        ),
        pytest.param(
            SILENT,
            edit(PY, '    "error",', "    \"error\",\n    'error::UserWarning',", FW),
            id="single-quoted error filter added",
        ),
        pytest.param(
            SILENT,
            edit(
                PY,
                '    "ignore::DeprecationWarning",\n',
                "",
                '[tool.pytest.ini_options]\nfilterwarnings = [\n    "error",\n    "ignore::DeprecationWarning",\n]\n',
            ),
            id="ignore filter removed",
        ),
        pytest.param(
            SILENT,
            edit(PY, 'filterwarnings = ["error"]', 'filterwarnings = [\n    "error",\n]', FW1),
            id="error filter kept as its list grows into lines",
        ),
        pytest.param(
            SILENT,
            edit(PY, 'addopts = "-v"', 'addopts = "-v -W error::UserWarning"', BASE),
            id="error filter in addopts",
        ),
        pytest.param(
            SILENT,
            edit(PY, 'addopts = "-v"', 'addopts = ["-v", "-W", "error"]', BASE),
            id="error filter in addopts, as list items",
        ),
        # pyproject.toml: in a ruff config that extends another, select replaces the base's rules.
        pytest.param(
            STOP,
            edit(PY, 'extend-select = ["B"]', 'extend-select = ["B"]\nselect = ["F"]', EXT),
            id="select in a config that extends a base",
        ),
        pytest.param(
            STOP,
            edit(
                PY, 'extend-select = ["B"]', 'extend-select = ["B"]\nselect = [\n    "F",\n]', EXT
            ),
            id="multi-line select there",
        ),
        pytest.param(
            STOP,
            edit(PY, 'extend = "ruff.base.toml"', 'extend = "ruff.base.toml"\nselect = ["F"]', EXT),
            id="select under [tool.ruff] there",
        ),
        pytest.param(
            REMIND,
            edit(
                PY,
                'extend-select = ["B"]',
                f'extend-select = ["B"]\nselect = ["F"]  # F: this tool keeps only Pyflakes. {TRIED}',
                EXT,
            ),
            id="select there with a reason",
        ),
        pytest.param(
            SILENT,
            edit(PY, 'extend-select = ["B"]', 'extend-select = ["B", "ANN"]', EXT),
            id="extend-select there",
        ),
        pytest.param(
            SILENT,
            edit(
                PY,
                '    "F",',
                '    "F",\n    "E",',
                '[tool.ruff]\nextend = "ruff.base.toml"\n\n[tool.ruff.lint]\nselect = [\n    "F",\n]\n',
            ),
            id="an item added to a select there",
        ),
        pytest.param(
            SILENT,
            edit(
                PY, "ignore = []", 'select = ["F"]\nignore = []', "[tool.ruff.lint]\nignore = []\n"
            ),
            id="select in a config that extends nothing",
        ),
        pytest.param(
            STOP, edit(PY, 'extend = "ruff.base.toml"\n', "", EXT), id="ruff extend removed"
        ),
        pytest.param(
            STOP,
            edit(PY, 'extend = "ruff.base.toml"', 'extend = "lax.toml"', EXT),
            id="ruff extend pointed elsewhere",
        ),
        pytest.param(
            STOP,
            edit(PY, 'extends = "basedpyright.base.json"\n', "", EXTS),
            id="basedpyright extends removed",
        ),
        pytest.param(
            REMIND,
            edit(
                PY,
                'extend = "ruff.base.toml"\n',
                f"# This tool keeps its own rule list. {TRIED}\n",
                EXT,
            ),
            id="ruff extend removed, reason where it was",
        ),
        pytest.param(
            SILENT,
            edit(
                PY,
                '[tool.ruff]\nextend = "ruff.base.toml"',
                '[tool.ruff]\nline-length = 100\nextend = "ruff.base.toml"',
                EXT,
            ),
            id="ruff extend kept as its section grows",
        ),
        # pyproject.toml: tomllib reads each value whole, whatever lines it spans.
        pytest.param(
            SILENT,
            edit(PY, '    "-v",', '    "-v",\n    "-W",\n    "error",', ADDOPTS_LIST),
            id="-W alone on its line, with the error filter on the next",
        ),
        pytest.param(
            SILENT,
            edit(
                PY,
                'ignore = ["E501", "E712"]',
                'ignore = [\n    "E501",\n    "E712",\n]',
                '[tool.ruff.lint]\nignore = ["E501", "E712"]\n',
            ),
            id="an ignore list split over lines",
        ),
        pytest.param(
            SILENT,
            edit(
                PY,
                'ignore = ["E501", "E712"]',
                'ignore = ["E712", "E501"]',
                '[tool.ruff.lint]\nignore = ["E501", "E712"]\n',
            ),
            id="an ignore list reordered",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                "line-length = 100",
                'line-length = 100\nlint.ignore = ["E501"]',
                "[tool.ruff]\nline-length = 100\n",
            ),
            id="ignore set with a dotted key",
        ),
        pytest.param(
            STOP,
            edit(
                PY,
                'name = "x"',
                'name = "x"\n\n[tool]\nruff.lint.ignore = ["E501"]',
                '[project]\nname = "x"\n',
            ),
            id="ignore set with a dotted key under [tool]",
        ),
        # The pre-commit files.
        pytest.param(
            STOP,
            edit(PC, "      - id: ruff", "      - id: ruff\n        exclude: ^tests/", PCBASE),
            id="pre-commit exclude added",
        ),
        pytest.param(
            STOP, edit(PC, "      - id: bandit\n", "", PCBASE), id="pre-commit hook removed"
        ),
        pytest.param(
            STOP,
            edit(PC, 'args: ["-ll"]', 'args: ["-ll", "--skip", "B101"]', PCBASE),
            id="bandit skip arg",
        ),
        pytest.param(
            REMIND,
            edit(
                PC,
                "      - id: ruff",
                f"      - id: ruff\n        # The tests hold generated code.\n        # {TRIED}\n        exclude: ^tests/",
                PCBASE,
            ),
            id="pre-commit exclude, reason above",
        ),
        pytest.param(
            SILENT,
            edit(PC, "      - id: ruff", "      - id: ruff\n      - id: check-json", PCBASE),
            id="pre-commit hook added",
        ),
        pytest.param(
            SILENT,
            edit(
                PC,
                "      - id: ruff",
                "      - id: ruff\n      - id: check-json\n        files: ^app/\n        exclude: ^app/generated/",
                PCBASE,
            ),
            id="pre-commit hook added with its files",
        ),
        pytest.param(
            STOP,
            edit(
                PC,
                '        args: ["-ll"]',
                '        args: ["-ll"]\n      - id: check-json\nexclude: ^generated/',
                PCBASE,
            ),
            id="top-level exclude below an added hook",
        ),
        pytest.param(
            STOP,
            edit(
                PC,
                "entry: uv run pre-commit run --config",
                "entry: uv run pre-commit run ruff-check --config",
                PCTEMPLATE,
            ),
            id="template-hooks entry changed",
        ),
        pytest.param(
            STOP,
            edit("pre-commit.base.yaml", "      - id: bandit\n", "", PCBASE),
            id="template hook removed from pre-commit.base.yaml",
        ),
        pytest.param(
            REMIND,
            edit(
                "pre-commit.base.yaml",
                '      - id: bandit\n        args: ["-ll"]\n',
                f"      # bandit runs in CI only. {TRIED}\n",
                PCBASE,
            ),
            id="template hook removed, reason added",
        ),
        # The Makefile.
        pytest.param(
            SILENT,
            edit(MK, "\tuv run ruff check app\n", "\tuv run ruff check app tests\n", MKBASE),
            id="lint widened to tests",
        ),
        pytest.param(
            STOP,
            edit(
                MK,
                "gate: lint-check typecheck security test",
                "gate: lint-check typecheck test",
                MKBASE,
            ),
            id="gate leg dropped",
        ),
        pytest.param(
            SILENT,
            edit(
                MK,
                "gate: lint-check typecheck security test",
                "gate: lint-check typecheck security test docs",
                MKBASE,
            ),
            id="gate leg added",
        ),
        pytest.param(
            STOP,
            edit(MK, "\tuv run ruff check app\n\tuv run ruff format --check app\n", "", MKBASE),
            id="lint line removed",
        ),
        pytest.param(
            STOP,
            edit(MK, "\tuv run ruff check app\n", "\tuv run ruff check app || true\n", MKBASE),
            id="errors ignored",
        ),
        pytest.param(
            REMIND,
            edit(
                MK,
                "gate: lint-check typecheck security test",
                f"# The gate runs bandit in CI only. {TRIED}\ngate: lint-check typecheck test",
                MKBASE,
            ),
            id="gate leg dropped, reason above",
        ),
        pytest.param(
            REMIND,
            edit(
                MK,
                "\tuv run ruff check app\n",
                f"# Lint only warns here. {TRIED}\n\tuv run ruff check app || true\n",
                MKBASE,
            ),
            id="errors ignored, reason above",
        ),
        pytest.param(STOP, edit(MK, "\tuv run jscpd .\n", "", MKDUP), id="jscpd line removed"),
        pytest.param(
            SILENT,
            edit(MK, "\tuv run jscpd .\n", "\tuv run jscpd . scripts\n", MKDUP),
            id="jscpd line kept, scan widened",
        ),
        # CI workflows are not checked: the owner reviews them in the PR.
        pytest.param(
            SILENT,
            edit(
                ".github/workflows/gate.yaml",
                "uv run pytest tests/ --cov",
                "uv run pytest tests/ --cov || true",
                "      - run: uv run pytest tests/ --cov\n",
            ),
            id="gate.yaml loosened",
        ),
        pytest.param(
            SILENT,
            edit(
                ".github/workflows/build.yaml",
                "uv run pytest",
                "uv run pytest || true",
                "      - run: uv run pytest\n",
            ),
            id="other workflow loosened",
        ),
    ],
)
def test_answer(want: str, change: Edit) -> None:
    assert answer(change) == want


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(
            edit(MK, conflict("gate: lint test", "gate: lint test own"), "gate: lint test own"),
            id="a gate line resolved to the side that keeps every check",
        ),
        pytest.param(
            edit(
                MK,
                conflict("\tuv run pytest tests/own", "\tuv run pytest tests/own -x"),
                "\tuv run pytest tests/own -x",
            ),
            id="a recipe line resolved to the side that keeps every check",
        ),
        pytest.param(
            edit(
                PC, conflict("      - id: ruff", "      - id: ruff-check"), "      - id: ruff-check"
            ),
            id="a pre-commit hook resolved to the side that keeps every check",
        ),
        pytest.param(
            edit(PY, INCLUDES, 'include = ["app", "tests"]', f"[tool.basedpyright]\n{INCLUDES}\n"),
            id="a pyproject.toml setting resolved to one side",
        ),
    ],
)
def test_a_conflict_resolved_one_edit_at_a_time_goes_on(change: Edit) -> None:
    assert answer(change) == SILENT


def test_a_pyproject_that_does_not_parse_after_the_edit_gets_no_finding() -> None:
    assert (
        answer(
            edit(
                PY,
                'ignore = ["E501"]',
                'ignore = ["E501", "E712"',
                '[tool.ruff.lint]\nignore = ["E501"]\n',
            )
        )
        == SILENT
    )


def test_a_config_stop_sends_the_agent_to_the_docs_first() -> None:
    change = edit(PY, "[tool.ruff.lint]\nignore = []", '[tool.ruff.lint]\nignore = ["E501"]')
    assert "Read the current documentation" in says(change)


def test_the_select_stop_names_extend_select() -> None:
    assert "extend-select adds to it" in says(edit(PY, EXT, f'{EXT}select = ["F"]\n'))


def test_a_pyproject_with_crlf_line_endings_stops_as_with_lf() -> None:
    file = '[project]\r\nname = "app"\r\n\r\n[tool.coverage.run]\r\nomit = ["tests/*"]\r\n'
    assert answer(edit(PY, 'omit = ["tests/*"]', 'omit = ["tests/*", "app/x.py"]', file)) == STOP
