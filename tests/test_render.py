import base64
import filecmp
import io
import json
import os
import re
import secrets
import shutil
import subprocess
import tarfile
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parents[1]
ANSWERS = ".copier-answers.python-service.yaml"
AGENTIC_ANSWERS = ("--data", "issues_repo=acme/tasks", "--data", "worktree_root=../trees")
PYTHON_ANSWERS = ("--data", "package_name=app")
EVERY_PART = ["api", "batch", "database"]
PART_RULES = (
    "services.md",
    "api/endpoints.md",
    "api/mcp.md",
    "batch/tasks.md",
    "database/orm.md",
    "database/migrations.md",
)

UNTYPED = "def f(x):\n    return x\n"
TYPED = "def g(x: int) -> int:\n    return x\n"
CAST = "from typing import cast\n\n\ndef k(x: int) -> int:\n    return cast(int, x)\n"
EXPLICIT_ANY = "from typing import Any\n\n\ndef echo(x: Any) -> Any:\n    return x\n"
EFFECT = 'def first(d: dict[str, int]) -> None:\n    d.setdefault("a", 0)\n'
TYPE_ALIAS = "from typing import TypeAlias\n\nNumber: TypeAlias = int\n"
ISINSTANCE = "def k(x: int) -> bool:\n    return isinstance(x, int)\n"
INSECURE = (
    "import hashlib\n\n\n"
    "def digest(data: bytes) -> str:\n    return hashlib.md5(data).hexdigest()\n"
)
NOTEBOOK = (
    '{"cells": [{"cell_type": "code", "execution_count": null, "metadata": {}, "outputs": [],\n'
    '  "source": ["import os\\n", "x: int = None\\n"]}], "metadata": {}, "nbformat": 4,'
    ' "nbformat_minor": 5}\n'
)
REVISION = '''"""add a price

Revision ID: b2c3
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b2c3"
down_revision: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table("price", sa.Column("amount", sa.Double(), nullable=False))


def downgrade() -> None:
    op.drop_table("price")
'''
OWN_HOOK = (
    "      - id: no-forbidden\n        name: no forbidden word\n        entry: forbidden\n"
    "        language: pygrep\n        types: [python]\n"
)
REASON = "A fixture GitHub never issued. Tried a stub, but it hides the token format."


@pytest.fixture
def git_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "t")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "t@t")


# Needs uv, git and jq, and the AGENTIC_SRC and AGENTIC_REF that make gate puts in the environment.
@pytest.mark.usefixtures("git_identity")
def test_render(subtests: pytest.Subtests, tmp_path: Path) -> None:
    agentic = agentic_template(tmp_path)
    versions = this_repository(tmp_path, agentic)
    build(tmp_path, versions, "v1")
    two_layers = two_layer_project(tmp_path, agentic, versions)
    project = project_copy(tmp_path, versions)
    check_copies_of_the_newest_release(subtests, tmp_path, agentic, versions, two_layers, project)
    check_an_update_across_releases(subtests, tmp_path, agentic, versions, project)
    check_the_rendered_harness(subtests, project)
    check_a_copy_for_each_parts_answer(subtests, tmp_path, versions, project)
    check_a_new_projects_gate(subtests, tmp_path, project)
    check_make_claude(subtests, tmp_path, project)
    check_the_python_version(subtests, tmp_path, project)
    check_a_projects_own_target(subtests, project)
    check_what_lint_check_and_typecheck_read(subtests, project)
    check_every_python_file_but_notebooks(subtests, project)
    check_an_alembic_revision(subtests, tmp_path, project)
    check_duplication(subtests, project)
    check_a_project_without_tests(subtests, tmp_path, project)
    check_the_commit_hooks(subtests, project)
    check_an_update_of_the_template_hooks(subtests, tmp_path, versions)
    check_what_git_ignores(subtests, project)
    check_a_first_copy_into_a_project(subtests, tmp_path, versions)
    check_the_agentic_version(subtests)
    check_the_harness_against_a_render(subtests, tmp_path, agentic)
    check_no_product_name(subtests)


def agentic_template(out: Path) -> Path:
    agentic = out / "agentic"
    version = ("--branch", os.environ["AGENTIC_REF"], os.environ["AGENTIC_SRC"])
    git(out, "-c", "advice.detachedHead=false", "clone", "--quiet", *version, agentic)
    return agentic


def this_repository(out: Path, agentic: Path) -> Path:
    # v0 a release from before the bundle, which had no guard, and main the working tree, committed
    # or not.
    versions = out / "versions"
    shutil.copytree(ROOT, versions, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    git(versions, "init", "-q", "-b", "main")
    answers_template = "template/{{ _copier_conf.answers_file }}.jinja"
    shutil.copy(agentic / answers_template, versions / answers_template)
    copier_yaml = (ROOT / "copier.yaml").read_text()
    branch_check = r"\{% if 'issues_repo'[^%]*%\}[^%]*\{% elif "
    (versions / "copier.yaml").write_text(re.sub(branch_check, "{% if ", copier_yaml))
    commit(versions, "v0")
    git(versions, "tag", "v0")
    (versions / answers_template).unlink()
    (versions / "copier.yaml").write_text(copier_yaml)
    commit(versions, "main")
    return versions


def build(out: Path, versions: Path, tag: str, *make_variables: str) -> None:
    # What the Build workflow does on a merge to main.
    clone = out / f"build-{tag}"
    git(out, "clone", "--quiet", "--depth", "1", "--branch", "main", f"file://{versions}", clone)
    run("make", "-s", "-C", clone, "release-tag", f"TAG={tag}", *make_variables)


def two_layer_project(out: Path, agentic: Path, versions: Path) -> Path:
    # A two-layer project on an earlier agentic release, which the README's first step brings
    # forward.
    two_layers = out / "two-layers"
    earlier = git(agentic, "describe", "--tags", "--abbrev=0", "HEAD~1").strip()
    copier("copy", "--vcs-ref", earlier, *AGENTIC_ANSWERS, agentic, two_layers)
    copier("copy", "--vcs-ref", "v0", *PYTHON_ANSWERS, versions, two_layers)
    git(two_layers, "init", "-q")
    commit(two_layers, "two-layers")
    copier("update", "-a", ".copier-answers.agentic.yaml", "--vcs-ref", "HEAD", cwd=two_layers)
    commit(two_layers, "agentic")
    return two_layers


def project_copy(out: Path, versions: Path) -> Path:
    # The two-layer project's agentic layer records gate_paths_ignore as empty, so this project
    # answers the same.
    project = out / "project"
    empty_gate_paths_ignore = ("--data", "gate_paths_ignore={}")
    copier("copy", *AGENTIC_ANSWERS, *PYTHON_ANSWERS, *empty_gate_paths_ignore, versions, project)
    return project


def check_copies_of_the_newest_release(
    subtests: pytest.Subtests,
    out: Path,
    agentic: Path,
    versions: Path,
    two_layers: Path,
    project: Path,
) -> None:
    with subtests.test(
        "a copy of this template's newest release gives the two layers' files, with one answers file"
    ):
        excluded = (".git", ".copier-answers.*", "renovate.json", "MEMORY.md")
        assert differences(two_layers, project, *excluded) == []
        assert sorted(path.name for path in project.glob(".copier-answers.*")) == [ANSWERS]
        assert same_bytes(project / "renovate.json", agentic / "template/renovate.json")
        memory = ".claude/memory/MEMORY.md"
        assert same_bytes(project / memory, agentic / "template" / memory)
        answers = (project / ANSWERS).read_text().splitlines()
        assert "_commit: v1" in answers
        assert "worktree_root: ../trees" in answers
        assert "package_name: app" in answers
    with subtests.test(
        "a copy of a branch fails and says to copy a release, even given the agentic answers"
    ):
        copy = ("uvx", "--quiet", "copier", "copy", "--quiet", "--defaults", "--vcs-ref", "main")
        branch_copy = subprocess.run(
            [*copy, *AGENTIC_ANSWERS, *PYTHON_ANSWERS, versions, out / "branch"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
        assert branch_copy.returncode != 0
        assert "Copy a release tag" in branch_copy.stdout
    with subtests.test(
        "this template's gate_paths_ignore has the type and help of template-agentic's"
    ):
        assert type_and_help(ROOT / "copier.yaml") == type_and_help(agentic / "copier.yaml")

    append(two_layers / "Makefile", "own:\n\t@echo own\n")
    (two_layers / "renovate.json").write_text("{}\n")
    commit(two_layers, "own")
    with subtests.test(
        "the README's steps move a two-layer project to one answers file, keeping its answers and seeded files"
    ):
        agentic_answers = (two_layers / ".copier-answers.agentic.yaml").read_text()
        lines = agentic_answers.splitlines(keepends=True)
        kept = (line for line in lines if not line.startswith(("_", "#")))
        append(two_layers / ANSWERS, "".join(kept))
        git(two_layers, "rm", "-q", ".copier-answers.agentic.yaml")
        git(two_layers, "commit", "-qam", "Keep one answers file")
        copier("update", "-a", ANSWERS, "--vcs-ref", "v1", cwd=two_layers)
        excluded = (".git", "Makefile", "renovate.json", "MEMORY.md")
        assert differences(two_layers, project, *excluded) == []
        assert "own:" in (two_layers / "Makefile").read_text().splitlines()
        assert (two_layers / "renovate.json").read_text() == "{}\n"


def check_an_update_across_releases(
    subtests: pytest.Subtests, out: Path, agentic: Path, versions: Path, project: Path
) -> None:
    agentic_next = out / "agentic-next"
    shutil.copytree(agentic, agentic_next, symlinks=True)
    (agentic_next / "template/update-probe.txt").write_text("probe\n")
    commit(agentic_next, "next")
    git(agentic_next, "tag", "next")
    build(out, versions, "v2", f"AGENTIC_SRC=file://{agentic_next}", "AGENTIC_REF=next")
    with subtests.test(
        "a release is a commit off main whose second parent is the release before it"
    ):
        parents = git(versions, "rev-parse", "v2^1", "v2^2")
        assert parents == git(versions, "rev-parse", "main", "v1")
        assert git(versions, "branch", "--contains", "v1") == ""

    git(project, "init", "-q")
    # The answers of a project copied before the parts question hold none.
    answers = project / ANSWERS
    answers.write_text(re.sub(r"^parts:\n(?:- .*\n)*", "", answers.read_text(), flags=re.M))
    commit(project, "copy")
    # Renovate's update PR runs copier update with --skip-answered --defaults, as this one does.
    with subtests.test("copier update across a release that bundles an agentic change delivers it"):
        copier("update", "--skip-answered", "-a", ANSWERS, "--vcs-ref", "v2", cwd=project)
        assert (project / "update-probe.txt").is_file()
        assert "_commit: v2" in answers.read_text().splitlines()
    with subtests.test("an update gives a project whose answers hold no parts every part"):
        assert rule_folders(project) == stack_parts(project) == EVERY_PART


def check_the_rendered_harness(subtests: pytest.Subtests, project: Path) -> None:
    with subtests.test("stack.json names the package"):
        assert stack(project)["package"] == "app"
    with subtests.test("every script parses"):
        for script in project.rglob("*.sh"):
            assert passes("bash", "-n", script)
    with subtests.test("shellcheck passes this template's scripts and the tests'"):
        folders = (ROOT / "template", ROOT / "tests")
        scripts = (path.relative_to(ROOT) for folder in folders for path in folder.rglob("*.sh"))
        command = ("uvx", "--quiet", "--from", "shellcheck-py", "shellcheck", "-f", "gcc")
        assert passes(*command, *scripts, cwd=ROOT)
    with subtests.test("a project gets no test suite"):
        suites = [
            path
            for path in project.rglob("*")
            if path.name.endswith(".test.sh")
            or (".claude" in path.parts and fnmatch(path.name, "test_*.py"))
        ]
        assert suites == []
    with subtests.test("format hook suite"):
        assert passes("bash", ROOT / "tests/format.test.sh", project)
    rules = project / ".claude/rules"
    with subtests.test("the Python rules load for every Python file"):
        assert loaded_for(rules / "python-conventions.md") == ["**/*.py"]
    # A part's rule file is in a project only when it picked the part: copier.yaml decides that, so
    # its paths need not.
    for rule in PART_RULES:
        with subtests.test(f"the part rules of {rule} load for every Python file"):
            assert loaded_for(rules / rule) == ["**/*.py"]
    with subtests.test("no rule file holds a Jinja condition: copier.yaml picks the rule files"):
        rules_texts = text_files(ROOT / "template/.claude/rules")
        assert [rule for rule, text in rules_texts if "{%" in text] == []


def check_a_copy_for_each_parts_answer(
    subtests: pytest.Subtests, out: Path, versions: Path, project: Path
) -> None:
    # A copy for each answer to the parts question: no part, each part alone, and all three (the
    # project above). Each gets the rules, hook checks and tool settings of its parts alone.
    no_part = part_copy(versions, out / "no-part", "[]")
    api = part_copy(versions, out / "api", "[api]")
    batch = part_copy(versions, out / "batch", "[batch]")
    database = part_copy(versions, out / "database", "[database]")
    with subtests.test(
        "a new project's Gate workflow takes this template's gate_paths_ignore default, not template-agentic's empty one"
    ):
        paths_ignore = '.on.pull_request["paths-ignore"] | length > 0'
        gate = no_part / ".github/workflows/gate.yaml"
        assert passes("uvx", "--quiet", "yq", "-e", paths_ignore, gate)
    copies = (
        (
            "a copy with no part gets the Python layer alone, and its hook, with no .venv, stops a migration's module docstring",
            no_part,
            [],
        ),
        ("a copy with the API gets its rules, checks and settings alone", api, ["api"]),
        ("a copy with batch tasks gets their rules and checks alone", batch, ["batch"]),
        (
            "a copy with a database gets its rules, checks and settings alone, and its hook lets a migration's module docstring through",
            database,
            ["database"],
        ),
        (
            "a copy with every part gets every part's rules, checks and settings",
            project,
            EVERY_PART,
        ),
    )
    for name, copy, parts in copies:
        with subtests.test(name):
            assert_has_parts(copy, parts)
            assert rules_it_names_but_lacks(copy) == []
            assert files_with_jinja(copy) == []
            want = "none" if "database" in parts else "deny"
            assert decision_on_a_migration_docstring(copy) == want
    with subtests.test(
        "an update that changes the parts adds the files of the part added and deletes those of the part dropped"
    ):
        commit(api, "copy")
        copier("update", "-a", ANSWERS, "--data", "parts=[database]", cwd=api)
        assert_has_parts(api, ["database"])
    with subtests.test("no .yml file in the template or the project"):
        yml = (path for folder in (ROOT, project) for path in folder.rglob("*.yml"))
        assert [path for path in yml if ".git" not in path.parts] == []


def check_a_new_projects_gate(subtests: pytest.Subtests, out: Path, project: Path) -> None:
    # The seeded pyproject.toml extends the template's base files, so a new project's package and
    # test pass the whole gate, and each shared setting reaches the project through it.
    (project / "app").mkdir()
    (project / "tests").mkdir()
    (project / "app/__init__.py").write_text("")
    (project / "app/core.py").write_text("def double(x: int) -> int:\n    return x * 2\n")
    (project / "tests/test_core.py").write_text(
        "from app.core import double\n\n\ndef test_double():\n    assert double(2) == 4\n"
    )
    with subtests.test("a new project passes make gate, its untyped test exempt from ANN"):
        assert make(project, "gate")
    # A project's basedpyright skips .claude/, and the checks import the modules beside them by
    # name.
    practices = (project / ".claude/hooks/stack/practices", ROOT / "tests/practices")
    pyright = {
        "extends": f"{project}/basedpyright.base.json",
        "venvPath": str(project),
        "venv": ".venv",
        "extraPaths": [str(folder) for folder in practices],
    }
    pyright_settings = out / "practices-pyright.json"
    pyright_settings.write_text(json.dumps(pyright))
    in_project = ("uv", "run", "--quiet", "--project", project)
    # On the project's Python, and with no cache, which would land in the template.
    with subtests.test("practice checks suite"):
        no_bytecode = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        suite = ("pytest", "-q", "-p", "no:cacheprovider", ROOT / "tests/practices")
        assert passes(*in_project, *suite, env=no_bytecode)
    settings = ("--config", project / "pyproject.toml")
    with subtests.test(
        "the practice checks and their tests pass ruff's rules with a project's settings"
    ):
        assert passes(*in_project, "ruff", "check", *settings, *practices)
    with subtests.test(
        "the practice checks and their tests pass ruff's format with a project's settings"
    ):
        assert passes(*in_project, "ruff", "format", "--check", *settings, *practices)
    with subtests.test(
        "the practice checks and their tests pass basedpyright with a project's settings"
    ):
        assert passes(*in_project, "basedpyright", "-p", pyright_settings, *practices)


def check_make_claude(subtests: pytest.Subtests, out: Path, project: Path) -> None:
    # Stand-ins for claude and tmux let make claude run here without starting either.
    stand_ins = out / "stand-ins"
    stand_ins.mkdir()
    for tool in ("claude", "tmux"):
        (stand_ins / tool).write_text("#!/bin/sh\n")
        (stand_ins / tool).chmod(0o755)
    hook = project / ".git/hooks/pre-commit"
    with subtests.test("make claude installs the commit hooks in a clone that has none"):
        assert_installs_hooks(project, hook, project, stand_ins)
    with (
        subtests.test(
            "make claude in a worktree installs hooks that run the main checkout's .venv"
        ),
        worktree(project, out / "worktree") as checkout,
    ):
        assert_installs_hooks(project, hook, checkout, stand_ins)
    # git submodule add makes a fresh clone of the project, with no .venv and its git data in the
    # parent's .git.
    parent = out / "parent"
    git(out, "init", "-q", parent)
    git(parent, "-c", "protocol.file.allow=always", "submodule", "add", "-q", project, "backend")
    submodule = parent / "backend"
    submodule_hook = parent / ".git/modules/backend/hooks/pre-commit"
    with subtests.test(
        "make claude in a fresh clone of a submodule installs hooks that run its .venv"
    ):
        assert_installs_hooks(submodule, submodule_hook, submodule, stand_ins)
    with (
        subtests.test(
            "make claude in a worktree of a submodule installs hooks that run the main checkout's .venv"
        ),
        worktree(submodule, out / "worktree") as checkout,
    ):
        assert_installs_hooks(submodule, submodule_hook, checkout, stand_ins)


def check_the_python_version(subtests: pytest.Subtests, out: Path, project: Path) -> None:
    # uv sees only the Pythons it installs, and none is installed, as on a new CI runner: it
    # downloads the newest one the project allows, whatever this machine has. The environment goes
    # outside the project, so the checks below keep make gate's.
    with subtests.test(
        "a new project's environment runs Python 3.14, even where uv can download a newer one"
    ):
        new_runner = {
            **os.environ,
            "UV_PYTHON_INSTALL_DIR": str(out / "pythons"),
            "UV_PYTHON_PREFERENCE": "only-managed",
            "UV_PROJECT_ENVIRONMENT": str(out / "venv"),
        }
        version = "import sys; assert sys.version_info[:2] == (3, 14), sys.version"
        assert passes("uv", "run", "--quiet", "python", "-c", version, cwd=project, env=new_runner)


def check_a_projects_own_target(subtests: pytest.Subtests, project: Path) -> None:
    own = "own: ## Check what only this project checks.\n\t@echo own ran\n\ngate: own\n"
    append(project / "Makefile", own)
    with subtests.test(
        "bare make lists the project's own target, then python.mk's gate, and claude from the agentic fragment"
    ):
        layers = ["Makefile own", "python.mk gate", ".claude/agentic.mk claude"]
        assert [target for target in listed_targets(project) if target in layers] == layers
    with subtests.test("make gate runs the check a project's Makefile adds as its prerequisite"):
        assert "own ran" in run("make", "-s", "-C", project, "gate").splitlines()


def check_what_lint_check_and_typecheck_read(subtests: pytest.Subtests, project: Path) -> None:
    app = project / "app"
    with subtests.test("lint-check applies the base's rules"), written(app / "untyped.py", UNTYPED):
        assert not make(project, "lint-check")
    with subtests.test("lint-check reads a stub file"), written(app / "untyped.pyi", UNTYPED):
        assert not make(project, "lint-check")
    # Ruff takes any module path as a banned-api key, so only a banned call shows that the key is
    # right.
    with (
        subtests.test("lint-check applies the base's ban on typing.cast"),
        written(app / "cast.py", CAST),
    ):
        assert not make(project, "lint-check")
    # Strict mode passes an explicit Any; recommended warns, and a warning fails the check.
    with (
        subtests.test("make typecheck checks types in basedpyright's recommended mode"),
        written(app / "explicit_any.py", EXPLICIT_ANY),
    ):
        assert not make(project, "typecheck")
    with (
        subtests.test("a call made only for its effect passes make gate"),
        written(app / "effect.py", EFFECT),
    ):
        assert make(project, "gate")
    with (
        subtests.test("lint-check checks a committed file that .gitignore lists"),
        written(app / ".gitignore", "untyped.py\n"),
        staged(project, "app/untyped.py", UNTYPED),
    ):
        assert not make(project, "lint-check")
    with (
        subtests.test("lint-check checks a committed file that .ignore lists"),
        written(project / ".ignore", "app/untyped.py\n"),
        staged(project, "app/untyped.py", UNTYPED),
    ):
        assert not make(project, "lint-check")
    with (
        subtests.test("lint-check skips a file that .gitignore lists and git holds no copy of"),
        written(app / ".gitignore", "untyped.py\n"),
        written(app / "untyped.py", UNTYPED),
    ):
        assert make(project, "lint-check")
    # ruff takes the Python version from pyproject.toml's requires-python, and UP040 applies from
    # 3.12.
    with (
        subtests.test("make lint-check checks ruff's rules for the project's Python version"),
        written(app / "alias.py", TYPE_ALIAS),
    ):
        assert not make(project, "lint-check")


def check_every_python_file_but_notebooks(subtests: pytest.Subtests, project: Path) -> None:
    # make gate checks every Python file in the repository, not only the package: in a second
    # top-level folder, each tool fails the file that breaks its rule.
    commons = project / "commons"
    commons.mkdir()
    with (
        subtests.test("ruff checks a second top-level folder"),
        written(commons / "untyped.py", UNTYPED),
    ):
        assert not make(project, "lint-check")
    with (
        subtests.test("basedpyright checks a second top-level folder"),
        written(commons / "isinstance.py", ISINSTANCE),
    ):
        assert not make(project, "typecheck")
    with (
        subtests.test("bandit checks a second top-level folder"),
        written(commons / "insecure.py", INSECURE),
    ):
        assert not make(project, "security")
    # The one exclusion: a notebook that breaks ruff's and basedpyright's rules passes make gate.
    notebook = project / "explore.ipynb"
    with subtests.test("a bad notebook leaves make gate green"), written(notebook, NOTEBOOK):
        assert make(project, "gate")
    with (
        subtests.test("ruff.base.toml's exclude is what keeps the notebook out of lint-check"),
        relaxed(project / "ruff.base.toml", 'extend-exclude = ["*.ipynb"]', ""),
        written(notebook, NOTEBOOK),
    ):
        assert not make(project, "lint-check")
    with (
        subtests.test(
            "basedpyright.base.json's exclude is what keeps the notebook out of typecheck"
        ),
        relaxed(project / "basedpyright.base.json", '"exclude": ["**/*.ipynb"],', ""),
        written(notebook, NOTEBOOK),
    ):
        assert not make(project, "typecheck")


def check_an_alembic_revision(subtests: pytest.Subtests, out: Path, project: Path) -> None:
    # make gate checks an Alembic revision against the SQLAlchemy and Alembic the project installs.
    # The revision is as Alembic writes it once ruff has fixed it, and its sa.Double() is
    # Double[Unknown].
    for name in ("pyproject.toml", "uv.lock"):
        shutil.copy(project / name, out)
    run("uv", "add", "--quiet", "sqlalchemy", "alembic", cwd=project)
    (project / "database/versions").mkdir(parents=True)
    revision = project / "database/versions/b2c3_add_a_price.py"
    with subtests.test("an Alembic revision passes make gate"), written(revision, REVISION):
        assert make(project, "gate")
    with (
        subtests.test("basedpyright checks an Alembic revision"),
        written(revision, REVISION.replace("drop_table", "drop_tabel", 1)),
    ):
        assert not make(project, "typecheck")
    shutil.rmtree(project / "database")
    for name in ("pyproject.toml", "uv.lock"):
        shutil.copy(out / name, project)


def check_duplication(subtests: pytest.Subtests, project: Path) -> None:
    # make gate fails a block of 10 lines or more written twice, and only that: every other check
    # passes the same file once its copy sits between the ignore markers. The two returns differ,
    # so each copy ends inside its return line: jscpd at times counts the blank lines after a copy
    # too.
    copies = twice(10)
    reason = "the totals change apart. Tried calling total_a, but its fees differ."
    marked = (
        block("total_a", 10, "totals")
        + f"\n\n# jscpd:ignore-start {reason}\n"
        + block("total_b", 10, "dict(totals)")
        + "\n\n# jscpd:ignore-end\n"
    )
    app_copies = project / "app/copies.py"
    with (
        subtests.test("a 10-line block written twice fails make duplication"),
        written(app_copies, copies),
    ):
        assert not make(project, "duplication")
    with (
        subtests.test("the same file passes make gate with its copy between the markers"),
        written(app_copies, marked),
    ):
        assert make(project, "gate")
    with (
        subtests.test("a 9-line block written twice passes make gate"),
        written(app_copies, twice(9)),
    ):
        assert make(project, "gate")
    with (
        subtests.test("a block written twice in tests/ passes make gate"),
        written(project / "tests/copies.py", copies),
    ):
        assert make(project, "gate")
    (project / "database").mkdir()
    with (
        subtests.test("a block written twice in database/ passes make gate"),
        written(project / "database/copies.py", copies),
    ):
        assert make(project, "gate")
    (project / "database").rmdir()
    with (
        subtests.test("duplication checks a committed file that .gitignore lists"),
        written(project / "app/.gitignore", "copies.py\n"),
        staged(project, "app/copies.py", copies),
    ):
        assert not make(project, "duplication")
    with (
        subtests.test("duplication checks a committed file that .ignore lists"),
        written(project / ".ignore", "app/copies.py\n"),
        staged(project, "app/copies.py", copies),
    ):
        assert not make(project, "duplication")
    with (
        subtests.test("duplication passes while git holds a Python file that is gone from disk"),
        staged(project, "app/gone.py", "x = 1\n"),
    ):
        (project / "app/gone.py").unlink()
        assert make(project, "duplication")
    with (
        subtests.test("ruff.base.toml's jscpd task tag is what keeps the markers out of ERA001"),
        relaxed(project / "ruff.base.toml", ', "jscpd"]', "]"),
        written(app_copies, marked),
    ):
        assert not make(project, "lint-check")


def check_a_project_without_tests(subtests: pytest.Subtests, out: Path, project: Path) -> None:
    # A project may have no tests/: make gate skips pytest, with the seeded pyproject.toml
    # unchanged. An empty tests/ fails it; the passing run before it shows that pytest is what
    # fails it.
    tests = project / "tests"
    tests.rename(out / "tests")
    with subtests.test("a project with no tests/ passes make gate, which says it skipped pytest"):
        assert "pytest skipped" in run("make", "-s", "-C", project, "gate")
    tests.mkdir()
    with subtests.test("make gate fails a project with an empty tests/"):
        assert not make(project, "gate")
    shutil.rmtree(tests)
    (out / "tests").rename(tests)


def check_the_commit_hooks(subtests: pytest.Subtests, project: Path) -> None:
    # The shared pre-commit hooks run the project's own tools, so they read the same base settings.
    git(project, "add", "-A")
    with subtests.test("pre-commit passes on a new project"):
        assert passes("uv", "run", "pre-commit", "run", "--all-files", cwd=project)
    # Each check stages its file, as a commit would: gitleaks reads only what is staged. Each
    # template hook passes a clean file first: a hook id that names no hook fails too.
    base = ("--config", "pre-commit.base.yaml")
    with (
        subtests.test("pre-commit's ruff passes a typed file"),
        staged(project, "app/typed.py", TYPED),
    ):
        assert pre_commit(project, "app/typed.py", *base, "ruff-check")
    with (
        subtests.test("pre-commit's ruff applies the base's rules"),
        staged(project, "app/untyped.py", UNTYPED),
    ):
        assert not pre_commit(project, "app/untyped.py", *base, "ruff-check")
    with (
        subtests.test("pre-commit passes a trimmed file"),
        staged(project, "app/trimmed.py", "x = 1\n"),
    ):
        assert pre_commit(project, "app/trimmed.py", *base, "trailing-whitespace")
    with (
        subtests.test("pre-commit trims trailing whitespace"),
        staged(project, "app/spaced.py", "x = 1   \n"),
    ):
        assert not pre_commit(project, "app/spaced.py", *base, "trailing-whitespace")
    # The secrets are made at run time, so this file holds none for a scanner to find.
    token = f"ghp_{secrets.token_hex(18)}"
    key = base64.encodebytes(secrets.token_bytes(900)).decode()
    private_key = f"-----BEGIN RSA PRIVATE KEY-----\n{key}-----END RSA PRIVATE KEY-----\n"
    with (
        subtests.test("pre-commit's gitleaks passes a file with no secret"),
        staged(project, "app/typed.py", TYPED),
    ):
        assert pre_commit(project, "app/typed.py", *base, "gitleaks")
    with (
        subtests.test("pre-commit's gitleaks stops a token in a Python file"),
        staged(project, "app/settings.py", f'TOKEN = "{token}"\n'),
    ):
        assert not pre_commit(project, "app/settings.py", *base, "gitleaks")
    with (
        subtests.test("pre-commit's gitleaks stops a private key in a file of another type"),
        staged(project, "deploy.pem", private_key),
    ):
        assert not pre_commit(project, "deploy.pem", *base, "gitleaks")
    # The skipped-check rule puts a skip's reason in these places, so gitleaks must still skip
    # there.
    with (
        subtests.test(
            "pre-commit's gitleaks skips a line that holds gitleaks:allow and its reason"
        ),
        staged(project, "app/fixture.py", f'TOKEN = "{token}"  # gitleaks:allow {REASON}\n'),
    ):
        assert pre_commit(project, "app/fixture.py", *base, "gitleaks")
    with (
        subtests.test("pre-commit's gitleaks skips a fingerprint listed under its reason"),
        written(project / ".gitleaksignore", f"# {REASON}\napp/fixture.py:github-pat:1\n"),
        staged(project, "app/fixture.py", f'TOKEN = "{token}"\n'),
    ):
        assert pre_commit(project, "app/fixture.py", *base, "gitleaks")

    # A commit runs every hook in .pre-commit-config.yaml: the template's, through template-hooks,
    # then the project's own, which go after it.
    append(project / ".pre-commit-config.yaml", OWN_HOOK)
    with (
        subtests.test("a commit's hooks pass a file that none of them rejects"),
        staged(project, "app/allowed.py", 'x = "allowed"\n'),
    ):
        assert pre_commit(project, "app/allowed.py")
    with (
        subtests.test("a commit runs the template's hooks"),
        staged(project, "app/untyped.py", UNTYPED),
    ):
        assert not pre_commit(project, "app/untyped.py")
    with (
        subtests.test("a commit runs the project's own hook"),
        staged(project, "app/word.py", 'x = "forbidden"\n'),
    ):
        assert not pre_commit(project, "app/word.py")


def check_an_update_of_the_template_hooks(
    subtests: pytest.Subtests, out: Path, versions: Path
) -> None:
    # Copier updates .pre-commit-config.yaml, so a service made while every template hook sat there
    # moves them to pre-commit.base.yaml on its next update. releases holds three releases of the
    # Python layer: v1 with that layout, v2 the current tree, v3 a change to a template hook.
    releases = out / "releases"
    releases.mkdir()
    hook_files = ("template/.pre-commit-config.yaml", "template/pre-commit.base.yaml")
    hooks, base_hooks = (releases / file for file in hook_files)
    unpack(versions, "v0", releases)
    git(releases, "init", "-q", "-b", "main")
    base_hooks.rename(hooks)
    commit(releases, "v1")
    git(releases, "tag", "v1")
    unpack(versions, "v0", releases, *hook_files)
    commit(releases, "v2")
    git(releases, "tag", "v2")
    service = out / "service"
    copier("copy", "--vcs-ref", "v1", *PYTHON_ANSWERS, releases, service)
    git(service, "init", "-q")
    with subtests.test("an update moves an older service's template hooks to pre-commit.base.yaml"):
        update_without_conflict(service, "v2")
        assert same_bytes(service / ".pre-commit-config.yaml", hooks)
        assert same_bytes(service / "pre-commit.base.yaml", base_hooks)
    markdown_breaks = r"\g<0> --markdown-linebreak-ext=md"
    base_hooks.write_text(
        re.sub(r"trailing-whitespace-fixer$", markdown_breaks, base_hooks.read_text(), flags=re.M)
    )
    commit(releases, "v3")
    git(releases, "tag", "v3")
    with subtests.test(
        "an update that changes a template hook keeps the project's own hook, with no conflict"
    ):
        append(service / ".pre-commit-config.yaml", OWN_HOOK)
        update_without_conflict(service, "v3")
        unchanged = ("diff", "--quiet", "HEAD", "--", ".pre-commit-config.yaml")
        assert passes("git", "-C", service, *unchanged)
        fixed = "trailing-whitespace-fixer --markdown-linebreak-ext=md"
        service_base_hooks = (service / "pre-commit.base.yaml").read_text().splitlines()
        assert any(line.endswith(fixed) for line in service_base_hooks)


def check_what_git_ignores(subtests: pytest.Subtests, project: Path) -> None:
    # The seeded .gitignore keeps secrets and the gate's output out of git; the gate above left
    # both.
    with subtests.test("git ignores .env files and what the gate leaves"):
        ignored = (".env", ".env.local", ".coverage", "app/__pycache__/core.pyc")
        check_ignore = ("git", "-C", project, "check-ignore", "-q")
        assert [path for path in ignored if not passes(*check_ignore, path)] == []
    with subtests.test("git still tracks .env.example"):
        assert not passes(*check_ignore, ".env.example")
    with subtests.test("git add -A staged none of what the gate left"):
        assert (project / ".coverage").is_file()
        assert (project / "app/__pycache__").is_dir()
        status = git(project, "status", "--porcelain", "--untracked-files=all").splitlines()
        gate_output = re.compile(r"__pycache__|\.py[cod]$|\.coverage$")
        assert [line for line in status if gate_output.search(line)] == []


def check_a_first_copy_into_a_project(subtests: pytest.Subtests, out: Path, versions: Path) -> None:
    # A first copy into a project that has its own Makefile, pyproject.toml and .gitignore keeps
    # them.
    existing = out / "existing"
    existing.mkdir()
    own = {
        "Makefile": "run:\n\t@echo run\n",
        "pyproject.toml": '[project]\nname = "svc"\n',
        ".gitignore": ".idea/\n",
    }
    for name, text in own.items():
        (existing / name).write_text(text)
    answers = ("--data", "issues_repo=acme/tasks", "--data", "package_name=svc")
    copier("copy", *answers, versions, existing)
    with subtests.test("a first copy keeps the project's Makefile, pyproject.toml and .gitignore"):
        assert {name: (existing / name).read_text() for name in own} == own
        seeded = ("python.mk", "ruff.base.toml", "basedpyright.base.json")
        assert [name for name in seeded if not (existing / name).is_file()] == []


def check_the_agentic_version(subtests: pytest.Subtests) -> None:
    with subtests.test(
        "make takes the agentic version from the answers or its command line, never from a session's environment"
    ):
        stale = {**os.environ, "AGENTIC_SRC": "stale", "AGENTIC_REF": "stale"}
        printing = "agentic-version: ; @echo $(AGENTIC_SRC) $(AGENTIC_REF)\n"
        command = ("make", "-s", "-C", ROOT, "-f", "Makefile", "-f", "-", "agentic-version")
        printed = run(*command, env=stale, stdin=printing)
        assert printed.splitlines() == [f"{os.environ['AGENTIC_SRC']} {os.environ['AGENTIC_REF']}"]


def check_the_harness_against_a_render(subtests: pytest.Subtests, out: Path, agentic: Path) -> None:
    # A fresh render of this repository's own answers must reproduce every file template-agentic
    # owns here; the files it seeds once (_skip_if_exists) and the answers file are the project's.
    # Every answer the file records goes in, so a question a release adds renders as answered, not
    # default.
    recorded = (ROOT / ".copier-answers.agentic.yaml").read_text().splitlines(keepends=True)
    answers = out / "self-answers.yaml"
    answers.write_text("".join(line for line in recorded if not line.startswith("_")))
    render = out / "self"
    copier("copy", "--vcs-ref", "HEAD", "--data-file", answers, agentic, render)
    with subtests.test("this repository's harness matches a render of its agentic answers"):
        seeded = {Path(".claude/memory/MEMORY.md"), Path("renovate.json")}
        owned = files(render, ".copier-answers.agentic.yaml") - seeded
        assert sorted(path for path in owned if not same_bytes(render / path, ROOT / path)) == []


def check_no_product_name(subtests: pytest.Subtests) -> None:
    # The product names the template was extracted from; bracketed so this line never matches
    # itself.
    names = re.compile(r"fire[b]rain|monar[d]it|aer[i]s|truela[y]er|cloudwa[t]ch", re.IGNORECASE)
    with subtests.test("no product name in the template"):
        assert [path for path, text in text_files(ROOT) if names.search(text)] == []


def run(
    *command: str | Path,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    stdin: str | None = None,
) -> str:
    # A step or a command that must pass: its stdout comes back, and its stderr goes to pytest,
    # which shows it beside the check that failed.
    return subprocess.run(
        command, cwd=cwd, env=env, input=stdin, stdout=subprocess.PIPE, text=True, check=True
    ).stdout


def passes(
    *command: str | Path, cwd: Path | None = None, env: dict[str, str] | None = None
) -> bool:
    # Its output goes to pytest, which shows it beside the check that failed.
    return subprocess.run(command, cwd=cwd, env=env, check=False).returncode == 0


def git(repository: Path, *arguments: str | Path) -> str:
    return run("git", "-C", repository, *arguments)


def commit(repository: Path, message: str) -> None:
    git(repository, "add", "-A")
    git(repository, "commit", "-qm", message)


def copier(command: str, *arguments: str | Path, cwd: Path | None = None) -> None:
    run("uvx", "--quiet", "copier", command, "--quiet", "--defaults", *arguments, cwd=cwd)


def make(project: Path, target: str) -> bool:
    return passes("make", "-s", "-C", project, target)


def pre_commit(project: Path, file: str, *arguments: str) -> bool:
    return passes("uv", "run", "pre-commit", "run", *arguments, "--files", file, cwd=project)


def append(path: Path, text: str) -> None:
    with path.open("a") as file:
        file.write(text)


@contextmanager
def written(path: Path, content: str) -> Generator[None]:
    path.write_text(content)
    try:
        yield
    finally:
        path.unlink()


@contextmanager
def staged(project: Path, file: str, content: str) -> Generator[None]:
    # git's index holds the file even when a .gitignore lists it.
    (project / file).write_text(content)
    git(project, "add", "-f", file)
    try:
        yield
    finally:
        git(project, "rm", "-qf", file)


@contextmanager
def relaxed(path: Path, text: str, replacement: str) -> Generator[None]:
    original = path.read_text()
    path.write_text(original.replace(text, replacement))
    try:
        yield
    finally:
        path.write_text(original)


@contextmanager
def worktree(repository: Path, checkout: Path) -> Generator[Path]:
    git(repository, "worktree", "add", "-q", "--detach", checkout)
    try:
        yield checkout
    finally:
        git(repository, "worktree", "remove", checkout)


def files(root: Path, *excluded: str) -> set[Path]:
    # Each file under root, relative to it, unless its name or a folder's above it matches an
    # excluded pattern.
    found = (path.relative_to(root) for path in root.rglob("*") if not path.is_dir())
    return {
        path
        for path in found
        if not any(fnmatch(part, glob) for part in path.parts for glob in excluded)
    }


def differences(left: Path, right: Path, *excluded: str) -> list[Path]:
    # The files only one tree holds or that the two hold with other bytes, as diff -rq lists them.
    left_files, right_files = files(left, *excluded), files(right, *excluded)
    both = left_files & right_files
    differing = {path for path in both if not same_bytes(left / path, right / path)}
    return sorted((left_files ^ right_files) | differing)


def same_bytes(left: Path, right: Path) -> bool:
    return filecmp.cmp(left, right, shallow=False)


def text_files(root: Path) -> Iterator[tuple[Path, str]]:
    # Each file outside .git that holds no NUL byte, which grep -rI reads as text, with its text.
    for path in files(root, ".git"):
        data = (root / path).read_bytes()
        if b"\0" not in data:
            yield path, data.decode(errors="replace")


def type_and_help(copier_yaml: Path) -> list[str]:
    # gate_paths_ignore's lines, from its name to its help.
    lines = copier_yaml.read_text().splitlines()
    start = lines.index("gate_paths_ignore:")
    end = next(at for at in range(start, len(lines)) if lines[at].startswith("  help:"))
    return lines[start : end + 1]


def stack(project: Path) -> dict[str, Any]:
    return json.loads((project / ".claude/hooks/stack/stack.json").read_text())


def stack_parts(project: Path) -> list[str]:
    return sorted(stack(project)["parts"])


def rule_folders(project: Path) -> list[str]:
    return sorted(path.name for path in (project / ".claude/rules").rglob("*") if path.is_dir())


def loaded_for(rule: Path) -> list[str]:
    # The paths in the rule's front matter.
    lines = rule.read_text().splitlines()
    front_matter = lines[1 : lines.index("---", 1)]
    return [match[1] for line in front_matter if (match := re.fullmatch(r'  - "(.*)"', line))]


def part_copy(versions: Path, project: Path, parts: str) -> Path:
    # The newest release, copied with this parts answer into a git repository.
    copier("copy", *AGENTIC_ANSWERS, *PYTHON_ANSWERS, "--data", f"parts={parts}", versions, project)
    git(project, "init", "-q")
    return project


def assert_has_parts(project: Path, parts: list[str]) -> None:
    # Its rule folders, stack.json, services rule and tool settings are those of these parts alone.
    assert rule_folders(project) == stack_parts(project) == parts
    services = "api" in parts or "batch" in parts
    assert (project / ".claude/rules/services.md").is_file() == services
    from_api = ["FAST"] if "api" in parts else []
    from_database = ["revisions", "jscpd"] if "database" in parts else []
    assert tool_settings(project) == from_api + from_database


def tool_settings(project: Path) -> list[str]:
    # The settings a part adds: FAST to ruff from the API, and from the database, a basedpyright
    # environment for the revisions and a jscpd ignore. basedpyright's settings are JSON with
    # comments, each on a line of its own.
    pyright_lines = (project / "basedpyright.base.json").read_text().splitlines(keepends=True)
    pyright = json.loads("".join(line for line in pyright_lines if not re.match(" *//", line)))
    jscpd = json.loads((project / ".jscpd.json").read_text())
    added = {
        "FAST": '"FAST"' in (project / "ruff.base.toml").read_text(),
        "revisions": "executionEnvironments" in pyright,
        "jscpd": "database/**" in jscpd["ignore"],
    }
    return [setting for setting, is_there in added.items() if is_there]


def rules_it_names_but_lacks(project: Path) -> list[str]:
    rule_path = re.compile(r"\.claude/rules/[A-Za-z0-9_/-]+\.md")
    named = {rule for _, text in text_files(project) for rule in rule_path.findall(text)}
    return sorted(rule for rule in named if not (project / rule).is_file())


def files_with_jinja(project: Path) -> list[Path]:
    jinja = re.compile(r"(^|[^$])\{\{|\{%", re.M)
    return [path for path, text in text_files(project) if jinja.search(text)]


def decision_on_a_migration_docstring(project: Path) -> str:
    # What the practices hook answers to a write of a migration with a module docstring.
    settings = json.loads((project / ".claude/settings.json").read_text())
    hooks = (hook for entry in settings["hooks"]["PreToolUse"] for hook in entry["hooks"])
    (guard,) = (hook["command"] for hook in hooks if "practices/guard.sh" in hook["command"])
    write = {
        "tool_input": {
            "file_path": str(project / "database/versions/a1_add_x.py"),
            "content": '"""add x\n\nRevision ID: a1\n"""\n',
        }
    }
    answer = subprocess.run(
        ["sh", "-c", guard],
        input=json.dumps(write),
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(project)},
        check=False,
    ).stdout
    if not answer.strip():
        return "none"
    return json.loads(answer).get("hookSpecificOutput", {}).get("permissionDecision", "none")


def assert_installs_hooks(main: Path, hook: Path, checkout: Path, stand_ins: Path) -> None:
    # make claude in the checkout installs the missing hook, which runs the main checkout's .venv.
    hook.unlink(missing_ok=True)
    with_stand_ins = {**os.environ, "PATH": f"{stand_ins}:{os.environ['PATH']}"}
    assert passes("make", "-s", "-C", checkout, "claude", env=with_stand_ins)
    assert f"{main}/.venv/" in hook.read_text()


def listed_targets(project: Path) -> list[str]:
    # Each target bare make lists, after the file it is listed under.
    listed: list[str] = []
    file = ""
    for line in run("make", "-s", "-C", project).splitlines():
        if line.startswith("  "):
            listed.append(f"{file} {line.split()[0]}")
        elif line:
            file = line
    return listed


def block(name: str, lines: int, returned: str) -> str:
    # A block of this many lines, from the def to the return.
    adds = ("amount", "tax", "fee", "tip")[: lines - 6]
    return (
        f"def {name}(orders: list[dict[str, int]]) -> dict[int, int]:\n"
        "    totals: dict[int, int] = {}\n"
        "    for order in orders:\n"
        '        key = order["customer"]\n'
        "        totals.setdefault(key, 0)\n"
        + "".join(f'        totals[key] += order["{add}"]\n' for add in adds)
        + f"    return {returned}\n"
    )


def twice(lines: int) -> str:
    # The block written twice in one file.
    return block("total_a", lines, "totals") + "\n\n" + block("total_b", lines, "dict(totals)")


def unpack(repository: Path, ref: str, folder: Path, *paths: str) -> None:
    # The files of the ref, or only these paths of it, written into the folder.
    archive = subprocess.run(
        ["git", "-C", repository, "archive", ref, *paths], stdout=subprocess.PIPE, check=True
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(folder, filter="data")


def update_without_conflict(service: Path, release: str) -> None:
    # Commits the service as it is, since Copier updates only a clean tree, then updates it to the
    # release.
    commit(service, f"before {release}")
    copier("update", "-a", ANSWERS, "--vcs-ref", release, cwd=service)
    conflict = re.compile(r"^<<<<<<< ", re.M)
    assert [path for path, text in text_files(service) if conflict.search(text)] == []
