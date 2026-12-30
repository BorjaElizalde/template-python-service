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
from contextlib import AbstractContextManager, ExitStack, contextmanager
from fnmatch import fnmatch
from pathlib import Path
from typing import TypedDict

import pytest

ROOT = Path(__file__).parents[1]
ANSWERS = ".copier-answers.python-service.yaml"
AGENTIC_ANSWERS = ("--data", "issues_repo=acme/tasks", "--data", "worktree_root=../trees")
PYTHON_ANSWERS = ("--data", "package_name=app")
EVERY_PART = ["api", "batch", "database"]
PYTHON_RULES = (
    "python-conventions.md",
    "services.md",
    "api/endpoints.md",
    "api/mcp.md",
    "batch/tasks.md",
    "database/orm.md",
    "database/migrations.md",
)

UNFORMATTED = "x=1\n"
UNTYPED = "def f(x):\n    return x\n"
TYPED = "def g(x: int) -> int:\n    return x\n"
CAST = "from typing import cast\n\n\ndef k(x: int) -> int:\n    return cast(int, x)\n"
EXPLICIT_ANY = "from typing import Any\n\n\ndef echo(x: Any) -> Any:\n    return x\n"
NAMED_VALUE = (
    "def order(day: str) -> dict[str, str]:\n"
    '    fields = {\n        "day": day,\n    }\n    return fields\n'
)
TYPE_ALIAS = "from typing import TypeAlias\n\nNumber: TypeAlias = int\n"
INSECURE = (
    "import hashlib\n\n\n"
    "def digest(data: bytes) -> str:\n    return hashlib.md5(data).hexdigest()\n"
)
NOTEBOOK = (
    '{"cells": [{"cell_type": "code", "execution_count": null, "metadata": {}, "outputs": [],\n'
    '  "source": ["import os\\n", "x: int = None\\n", "/tmp/x"]}], "metadata": {},'
    ' "nbformat": 4, "nbformat_minor": 5}\n'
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
ORDERS = """from sqlalchemy import text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

import app.core  # noqa: F401 Importing the module registers its listeners.


class Base(DeclarativeBase):
    pass


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    amount: Mapped[float]


def paid(session: Session) -> float:
    total: float = session.execute(
        text(
            "SELECT sum(amount) FROM orders JOIN payments ON payments.order_id = orders.id "
            "WHERE payments.settled_at IS NOT NULL"
        )
    ).scalar_one()
    return total


def on_connect(connection: object, record: object) -> str:  # noqa: ARG001 The event passes both.
    return str(connection)
"""
UNSET = "class Order:\n    fee: int\n"
RETYPED = 'class Order:\n    fee = 1\n\n\nclass Refund(Order):\n    fee = "none"\n'
FORGIVING = "\nforgiving:\n\truff check || true\n"
OWN_HOOK = (
    "      - id: no-forbidden\n        name: no forbidden word\n        entry: forbidden\n"
    "        language: pygrep\n        types: [python]\n"
)
REASON = "A fixture GitHub never issued. Tried a stub, but it hides the token format."


class Jscpd(TypedDict):
    ignore: list[str]


@pytest.fixture
def git_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "t")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "t@t")


@pytest.mark.usefixtures("git_identity")
def test_render(subtests: pytest.Subtests, tmp_path: Path) -> None:
    agentic = agentic_template(tmp_path)
    versions = this_repository(tmp_path, agentic)
    run_the_build_workflow(tmp_path, versions, "v1")
    two_layers = two_layer_project(tmp_path, agentic, versions)
    project = project_copy(tmp_path, versions)
    check_copies_of_the_newest_release(subtests, tmp_path, agentic, versions, two_layers, project)
    check_an_update_across_releases(subtests, tmp_path, agentic, versions, project)
    check_the_rendered_harness(subtests, project)
    check_the_format_hook(subtests, tmp_path, project)
    check_a_copy_for_each_parts_answer(subtests, tmp_path, versions, project)
    check_a_new_projects_gate(subtests, tmp_path, project)
    check_the_practices_target(subtests, project)
    check_make_claude(subtests, tmp_path, project)
    check_the_python_version(subtests, tmp_path, project)
    check_a_projects_own_target(subtests, project)
    check_what_lint_check_reads(subtests, project)
    check_every_python_file_but_notebooks(subtests, project)
    check_the_type_rules(subtests, tmp_path, project)
    check_duplication(subtests, project)
    check_a_project_without_tests(subtests, tmp_path, project)
    check_the_commit_hooks(subtests, project)
    check_an_update_of_the_template_hooks(subtests, tmp_path, versions)
    check_what_git_ignores(subtests, project)
    check_a_first_copy_into_a_project(subtests, tmp_path, versions)
    check_the_agentic_version(subtests)
    check_the_harness_against_a_render(subtests, tmp_path, agentic)


def agentic_template(out: Path) -> Path:
    agentic = out / "agentic"
    version = ("--branch", os.environ["AGENTIC_REF"], os.environ["AGENTIC_SRC"])
    git(out, "-c", "advice.detachedHead=false", "clone", "--quiet", *version, agentic)
    return agentic


def this_repository(out: Path, agentic: Path) -> Path:
    versions = out / "versions.git"
    shutil.copytree(ROOT, versions, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    git(versions, "init", "-q", "-b", "main")
    tag_a_release_from_before_the_bundle(versions, agentic)
    commit(versions, "main")
    return versions


def tag_a_release_from_before_the_bundle(versions: Path, agentic: Path) -> None:
    answers_template = "template/{{ _copier_conf.answers_file }}.jinja"
    shutil.copy(agentic / answers_template, versions / answers_template)
    copier_yaml = (ROOT / "copier.yaml").read_text()
    branch_check = r"\{% if 'issues_repo'[^%]*%\}[^%]*\{% elif "
    (versions / "copier.yaml").write_text(re.sub(branch_check, "{% if ", copier_yaml))
    commit(versions, "v0")
    git(versions, "tag", "v0")
    (versions / answers_template).unlink()
    (versions / "copier.yaml").write_text(copier_yaml)


def run_the_build_workflow(out: Path, versions: Path, tag: str, *make_variables: str) -> None:
    clone = out / f"build-{tag}"
    git(out, "clone", "--quiet", "--depth", "1", "--branch", "main", f"file://{versions}", clone)
    run("make", "-s", "-C", clone, "release-tag", f"TAG={tag}", *make_variables)


def two_layer_project(out: Path, agentic: Path, versions: Path) -> Path:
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
    project = out / "project"
    address_that_uvx_can_fetch = f"file://{versions}"
    as_the_two_layers_record_it = ("--data", "gate_paths_ignore={}")
    answers = (*AGENTIC_ANSWERS, *PYTHON_ANSWERS, *as_the_two_layers_record_it)
    copier("copy", *answers, address_that_uvx_can_fetch, project)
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
        msg=(
            "a copy of this template's newest release gives the two layers' files, with one"
            " answers file"
        )
    ):
        excluded = (".git", ".copier-answers.*", "renovate.json")
        assert differences(two_layers, project, *excluded) == []
        assert sorted(path.name for path in project.glob(".copier-answers.*")) == [ANSWERS]
        assert same_bytes(project / "renovate.json", agentic / "template/renovate.json")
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
        msg=(
            "the README's steps move a two-layer project to one answers file, keeping its answers"
            " and seeded files"
        )
    ):
        agentic_answers = (two_layers / ".copier-answers.agentic.yaml").read_text()
        lines = agentic_answers.splitlines(keepends=True)
        kept = (line for line in lines if not line.startswith(("_", "#")))
        append(two_layers / ANSWERS, "".join(kept))
        git(two_layers, "rm", "-q", ".copier-answers.agentic.yaml")
        git(two_layers, "commit", "-qam", "Keep one answers file")
        copier("update", "-a", ANSWERS, "--vcs-ref", "v1", cwd=two_layers)
        excluded = (".git", "Makefile", "renovate.json")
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
    run_the_build_workflow(
        out, versions, "v2", f"AGENTIC_SRC=file://{agentic_next}", "AGENTIC_REF=next"
    )
    with subtests.test(
        "a release is a commit off main whose second parent is the release before it"
    ):
        parents = git(versions, "rev-parse", "v2^1", "v2^2")
        assert parents == git(versions, "rev-parse", "main", "v1")
        assert git(versions, "branch", "--contains", "v1") == ""

    git(project, "init", "-q")
    answers = project / ANSWERS
    answers.write_text(re.sub(r"^parts:\n(?:- .*\n)*", "", answers.read_text(), flags=re.M))
    commit(project, "copy")
    with subtests.test("copier update as Renovate runs it delivers a release's agentic change"):
        copier("update", "--skip-answered", "-a", ANSWERS, "--vcs-ref", "v2", cwd=project)
        assert (project / "update-probe.txt").is_file()
        assert "_commit: v2" in answers.read_text().splitlines()
    with subtests.test("an update gives a project whose answers hold no parts every part"):
        assert rule_folders(project) == EVERY_PART


def check_the_rendered_harness(subtests: pytest.Subtests, project: Path) -> None:
    with subtests.test("every script parses"):
        for script in project.rglob("*.sh"):
            assert passes("bash", "-n", script)
    with subtests.test("shellcheck passes this template's scripts"):
        scripts = (path.relative_to(ROOT) for path in (ROOT / "template").rglob("*.sh"))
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
    with subtests.test("the Python rules and each part's rules load for every Python file"):
        rules = project / ".claude/rules"
        assert [
            rule for rule in PYTHON_RULES if front_matter_paths(rules / rule) != ["**/*.py"]
        ] == []
    with subtests.test("the configuration rule loads for config code and the deployment surface"):
        globs = front_matter_paths(project / ".claude/rules/configuration.md")
        governed_files = [
            "app/config.py",
            "app/utils/config.py",
            "shared/config.py",
            "shared/utils/config.py",
            "Dockerfile",
            "deploy/compose.yaml",
            "Makefile",
            ".github/workflows/build.yaml",
        ]
        assert [
            file
            for file in governed_files
            if not any(Path(file).full_match(glob) for glob in globs)
        ] == []
    with subtests.test("no rule file holds a Jinja condition: copier.yaml picks the rule files"):
        rules_texts = text_files(ROOT / "template/.claude/rules")
        assert [rule for rule, text in rules_texts if "{%" in text] == []


def check_the_format_hook(subtests: pytest.Subtests, out: Path, project: Path) -> None:
    places = out / "format"
    hook = format_hook_in_a_throwaway_project(places, project)
    formatted = {
        "in the project's checkout": "checkout/case.py",
        "in a linked worktree": "tree/case.py",
        "a stub": "checkout/case.pyi",
    }
    for case, file in formatted.items():
        with subtests.test(f"the format hook formats a file the gate formats: {case}"):
            assert after_an_edit(hook, places / file, UNFORMATTED) == "x = 1\n"
    left_as_written = {
        "a file that is not Python": ("checkout/case.txt", UNFORMATTED),
        "a notebook, which the gate skips": ("checkout/case.ipynb", NOTEBOOK),
        "a Python file in another repo": ("other/case.py", UNFORMATTED),
        "a Python file outside any repo": ("outside/case.py", UNFORMATTED),
        "a Python file ruff cannot parse": ("checkout/broken.py", "x=(\n"),
    }
    for case, (file, content) in left_as_written.items():
        with subtests.test(f"the format hook leaves any other file as written: {case}"):
            assert after_an_edit(hook, places / file, content) == content


def check_a_copy_for_each_parts_answer(
    subtests: pytest.Subtests, out: Path, versions: Path, project: Path
) -> None:
    no_part = part_copy(versions, out / "no-part", "[]")
    api = part_copy(versions, out / "api", "[api]")
    batch = part_copy(versions, out / "batch", "[batch]")
    database = part_copy(versions, out / "database", "[database]")
    with subtests.test(
        msg=(
            "a new project's Gate workflow takes this template's gate_paths_ignore default, not"
            " template-agentic's empty one"
        )
    ):
        paths_ignore = '.on.pull_request["paths-ignore"] | length > 0'
        gate = no_part / ".github/workflows/gate.yaml"
        assert passes("uvx", "--quiet", "yq", "-e", paths_ignore, gate)
    copies: tuple[tuple[str, Path, list[str]], ...] = (
        ("a copy with no part gets the Python layer alone", no_part, []),
        ("a copy with the API gets its rules and settings alone", api, ["api"]),
        ("a copy with batch tasks gets their rules alone", batch, ["batch"]),
        ("a copy with a database gets its rules and settings alone", database, ["database"]),
        ("a copy with every part gets every part's rules and settings", project, EVERY_PART),
    )
    for name, copy, parts in copies:
        with subtests.test(name):
            assert_has_parts(copy, parts)
            assert rules_it_names_but_lacks(copy) == []
            assert files_with_jinja(copy) == []
    with subtests.test(
        msg=(
            "an update that changes the parts adds the files of the part added and deletes those"
            " of the part dropped"
        )
    ):
        commit(api, "copy")
        copier("update", "-a", ANSWERS, "--data", "parts=[database]", cwd=api)
        assert_has_parts(api, ["database"])
    with subtests.test("no .yml file in the template or the project"):
        yml = (path for folder in (ROOT, project) for path in folder.rglob("*.yml"))
        assert [path for path in yml if ".git" not in path.parts] == []


def check_a_new_projects_gate(subtests: pytest.Subtests, out: Path, project: Path) -> None:
    (project / "app").mkdir()
    (project / "tests").mkdir()
    (project / "app/__init__.py").write_text("")
    (project / "app/core.py").write_text("def double(x: int) -> int:\n    return x * 2\n")
    (project / "tests/test_core.py").write_text(
        "from app.core import double\n\n\ndef test_double():\n    assert double(2) == 4\n"
    )
    with subtests.test("a new project passes make gate, its untyped test exempt from ANN"):
        assert make(project, "gate")
    practices = (ROOT / "practices/src", ROOT / "tests/practices")
    pyright = {
        "extends": f"{project}/basedpyright.base.json",
        "venvPath": str(project),
        "venv": ".venv",
        "extraPaths": [str(folder) for folder in practices],
    }
    pyright_settings = out / "practices-pyright.json"
    pyright_settings.write_text(json.dumps(pyright))
    in_project = ("uv", "run", "--quiet", "--project", project)
    no_bytecode_in_this_repository = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    with subtests.test("practice checks suite"):
        suite = ("pytest", "-q", "-p", "no:cacheprovider", ROOT / "tests/practices")
        assert passes(*in_project, *suite, env=no_bytecode_in_this_repository)
    settings = ("--config", project / "pyproject.toml")
    python_files = [
        path for folder in (*practices, ROOT / "tests") for path in folder.glob("**/*.py")
    ]
    with subtests.test("this repository's Python passes ruff's rules with a project's settings"):
        assert passes(*in_project, "ruff", "check", *settings, *python_files)
    with subtests.test("this repository's Python passes ruff's format with a project's settings"):
        assert passes(*in_project, "ruff", "format", "--check", *settings, *python_files)
    with subtests.test("this repository's Python passes basedpyright with a project's settings"):
        assert passes(*in_project, "basedpyright", "-p", pyright_settings, *python_files)
    with subtests.test("this repository's Python passes the practice checks"):
        assert passes("uvx", "--quiet", ROOT / "practices", *python_files)


def check_the_practices_target(subtests: pytest.Subtests, project: Path) -> None:
    with subtests.test("make practices runs its release's checks on the project's own Python"):
        command = run("make", "-n", "-C", project, "practices")
        assert "--python '==3.14.*'" in command
        assert "versions.git@v2#subdirectory=practices" in command
    with subtests.test("make practices fails on a comment, a docstring and an unexplained setting"):
        commented = written(project / "app/commented.py", "x = 1  # the provider pads amounts\n")
        assert not make_with(project, "practices", commented)
        documented = written(project / "app/documented.py", '"""Order helpers."""\n')
        assert not make_with(project, "practices", documented)
        assert not make_with(project, "practices", appended(project / "Makefile", FORGIVING))
    with subtests.test("make practices passes a migration that Alembic wrote"):
        (project / "database/versions").mkdir(parents=True)
        revision = written(project / "database/versions/b2c3_add_a_price.py", REVISION)
        assert make_with(project, "practices", revision)
        shutil.rmtree(project / "database")


def check_make_claude(subtests: pytest.Subtests, out: Path, project: Path) -> None:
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
            msg=(
                "make claude in a worktree of a submodule installs hooks that run the main"
                " checkout's .venv"
            )
        ),
        worktree(submodule, out / "worktree") as checkout,
    ):
        assert_installs_hooks(submodule, submodule_hook, checkout, stand_ins)


def check_the_python_version(subtests: pytest.Subtests, out: Path, project: Path) -> None:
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
        msg=(
            "bare make lists the project's own target, then python.mk's gate, and claude from the"
            " agentic fragment"
        )
    ):
        layers = ["Makefile own", "python.mk gate", ".claude/agentic.mk claude"]
        assert [target for target in listed_targets(project) if target in layers] == layers
    with subtests.test("make gate runs the check a project's Makefile adds as its prerequisite"):
        assert "own ran" in run("make", "-s", "-C", project, "gate").splitlines()


def check_what_lint_check_reads(subtests: pytest.Subtests, project: Path) -> None:
    app = project / "app"
    with subtests.test("lint-check applies the base's ban on typing.cast"):
        assert not make_with(project, "lint-check", written(app / "cast.py", CAST))
    with subtests.test("lint-check passes a long value that gets a name before its return"):
        assert make_with(project, "lint-check", written(app / "order.py", NAMED_VALUE))
    with subtests.test("lint-check checks a committed file that .gitignore and .ignore list"):
        gitignored = written(app / ".gitignore", "untyped.py\n")
        ignored = written(project / ".ignore", "app/untyped.py\n")
        committed = staged(project, "app/untyped.py", UNTYPED)
        assert not make_with(project, "lint-check", gitignored, ignored, committed)
    with subtests.test(
        "lint-check skips a committed file in dist/, which ruff excludes by default"
    ):
        (project / "dist").mkdir()
        assert make_with(project, "lint-check", staged(project, "dist/untyped.py", UNTYPED))
    with subtests.test("make lint-check checks ruff's rules for the project's Python version"):
        assert not make_with(project, "lint-check", written(app / "alias.py", TYPE_ALIAS))


def check_every_python_file_but_notebooks(subtests: pytest.Subtests, project: Path) -> None:
    commons = project / "commons"
    commons.mkdir()
    with subtests.test("ruff checks a stub file in a second top-level folder"):
        assert not make_with(project, "lint-check", written(commons / "untyped.pyi", UNTYPED))
    with subtests.test(
        "basedpyright's recommended mode refuses an Any in a second top-level folder"
    ):
        explicit_any = written(commons / "explicit_any.py", EXPLICIT_ANY)
        assert not make_with(project, "typecheck", explicit_any)
    with subtests.test("bandit checks a second top-level folder"):
        assert not make_with(project, "security", written(commons / "insecure.py", INSECURE))
    with subtests.test("bandit checks a file whose name its default excludes hold or git quotes"):
        for name in ("CVS.py", "año.py"):
            assert not make_with(project, "security", written(commons / name, INSECURE)), name
    with subtests.test("bandit reads the project's .bandit"):
        skips = written(project / ".bandit", "[bandit]\nskips = B324\n")
        assert make_with(project, "security", skips, written(commons / "insecure.py", INSECURE))
    with subtests.test("make gate skips a file that .gitignore lists and git holds no copy of"):
        ignored = written(commons / ".gitignore", "scratch.py\n")
        untracked = written(commons / "scratch.py", f"{UNTYPED}\n\n{INSECURE}")
        assert make_with(project, "gate", ignored, untracked)
    with subtests.test("a notebook that breaks every tool's rules leaves make gate green"):
        assert make_with(project, "gate", written(project / "explore.ipynb", NOTEBOOK))


def check_the_type_rules(subtests: pytest.Subtests, out: Path, project: Path) -> None:
    for name in ("pyproject.toml", "uv.lock"):
        shutil.copy(project / name, out)
    run("uv", "add", "--quiet", "sqlalchemy", "alembic", cwd=project)
    (project / "database/versions").mkdir(parents=True)
    revision = project / "database/versions/b2c3_add_a_price.py"
    with subtests.test("an Alembic revision passes make gate, and basedpyright still checks it"):
        assert make_with(project, "gate", written(revision, REVISION))
        misspelt = REVISION.replace("drop_table", "drop_tabel", 1)
        assert not make_with(project, "typecheck", written(revision, misspelt))
    models = project / "app/models"
    models.mkdir()
    with subtests.test("code with no fault passes make gate with no skipped type check"):
        assert make_with(project, "gate", written(models / "orders.py", ORDERS))
    with subtests.test("typecheck stops a class outside the models that never sets an attribute"):
        assert not make_with(project, "typecheck", written(project / "app/unset.py", UNSET))
    with subtests.test("typecheck stops a subclass that gives an attribute another type"):
        assert not make_with(project, "typecheck", written(project / "app/retyped.py", RETYPED))
    shutil.rmtree(models)
    shutil.rmtree(project / "database")
    for name in ("pyproject.toml", "uv.lock"):
        shutil.copy(out / name, project)


def check_duplication(subtests: pytest.Subtests, project: Path) -> None:
    copies = twice(10)
    reason = "the totals change apart. Tried calling total_a, but its fees differ."
    marked = (
        block("total_a", 10, "totals")
        + f"\n\n# jscpd:ignore-start {reason}\n"
        + block("total_b", 10, "dict(totals)")
        + "\n\n# jscpd:ignore-end\n"
    )
    app_copies = project / "app/copies.py"
    with subtests.test(
        "a 10-line block written twice fails make duplication, and a 9-line one passes make gate"
    ):
        assert not make_with(project, "duplication", written(app_copies, copies))
        assert make_with(project, "gate", written(app_copies, twice(9)))
    with subtests.test("the same file passes make gate with its copy between the markers"):
        assert make_with(project, "gate", written(app_copies, marked))
    with subtests.test("a block written twice in tests/ passes make gate"):
        assert make_with(project, "gate", written(project / "tests/copies.py", copies))
    with subtests.test("duplication checks a committed file that .gitignore and .ignore list"):
        gitignored = written(project / "app/.gitignore", "copies.py\n")
        ignored = written(project / ".ignore", "app/copies.py\n")
        committed = staged(project, "app/copies.py", copies)
        assert not make_with(project, "duplication", gitignored, ignored, committed)
    with (
        subtests.test("duplication passes while git holds a Python file that is gone from disk"),
        staged(project, "app/gone.py", "x = 1\n"),
    ):
        (project / "app/gone.py").unlink()
        assert make(project, "duplication")


def check_a_project_without_tests(subtests: pytest.Subtests, out: Path, project: Path) -> None:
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
    git(project, "add", "-A")
    with subtests.test("pre-commit passes on a new project"):
        assert passes("uv", "run", "pre-commit", "run", "--all-files", cwd=project)
    whitespace = ("--config", "pre-commit.base.yaml", "trailing-whitespace")
    with subtests.test("pre-commit trims trailing whitespace"):
        assert pre_commit_with(project, "app/trimmed.py", "x = 1\n", *whitespace)
        assert not pre_commit_with(project, "app/spaced.py", "x = 1   \n", *whitespace)
    token = f"ghp_{secrets.token_hex(18)}"
    leaked = f'TOKEN = "{token}"\n'
    key = base64.encodebytes(secrets.token_bytes(900)).decode()
    private_key = f"-----BEGIN RSA PRIVATE KEY-----\n{key}-----END RSA PRIVATE KEY-----\n"
    gitleaks = ("--config", "pre-commit.base.yaml", "gitleaks")
    with subtests.test(
        "pre-commit's gitleaks stops a secret in a Python file and in a file of another type"
    ):
        assert pre_commit_with(project, "app/typed.py", TYPED, *gitleaks)
        assert not pre_commit_with(project, "app/settings.py", leaked, *gitleaks)
        assert not pre_commit_with(project, "deploy.pem", private_key, *gitleaks)
    with subtests.test(
        "pre-commit's gitleaks skips a secret given a reason on its line or in .gitleaksignore"
    ):
        allowed = f'TOKEN = "{token}"  # gitleaks:allow {REASON}\n'
        assert pre_commit_with(project, "app/fixture.py", allowed, *gitleaks)
        with written(project / ".gitleaksignore", f"# {REASON}\napp/fixture.py:github-pat:1\n"):
            assert pre_commit_with(project, "app/fixture.py", leaked, *gitleaks)

    append(project / ".pre-commit-config.yaml", OWN_HOOK)
    with subtests.test("a commit runs the template's hooks and the project's own"):
        assert pre_commit_with(project, "app/allowed.py", 'x = "allowed"\n')
        assert not pre_commit_with(project, "app/untyped.py", UNTYPED)
        assert not pre_commit_with(project, "app/word.py", 'x = "forbidden"\n')


def check_an_update_of_the_template_hooks(
    subtests: pytest.Subtests, out: Path, versions: Path
) -> None:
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
    check_ignore = ("git", "-C", project, "check-ignore", "-q")
    with subtests.test("git ignores .env files and what the gate leaves, but tracks .env.example"):
        ignored = (".env", ".env.local", ".coverage", "app/__pycache__/core.pyc")
        assert [path for path in ignored if not passes(*check_ignore, path)] == []
        assert not passes(*check_ignore, ".env.example")


def check_a_first_copy_into_a_project(subtests: pytest.Subtests, out: Path, versions: Path) -> None:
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
        msg=(
            "make takes the agentic version from the answers or its command line, never from a"
            " session's environment"
        )
    ):
        stale = {**os.environ, "AGENTIC_SRC": "stale", "AGENTIC_REF": "stale"}
        printing = "agentic-version: ; @echo $(AGENTIC_SRC) $(AGENTIC_REF)\n"
        command = ("make", "-s", "-C", ROOT, "-f", "Makefile", "-f", "-", "agentic-version")
        printed = run(*command, env=stale, stdin=printing)
        assert printed.splitlines() == [f"{os.environ['AGENTIC_SRC']} {os.environ['AGENTIC_REF']}"]


def check_the_harness_against_a_render(subtests: pytest.Subtests, out: Path, agentic: Path) -> None:
    recorded = (ROOT / ".copier-answers.agentic.yaml").read_text().splitlines(keepends=True)
    answers = out / "self-answers.yaml"
    answers.write_text("".join(line for line in recorded if not line.startswith("_")))
    render = out / "self"
    copier("copy", "--vcs-ref", "HEAD", "--data-file", answers, agentic, render)
    with subtests.test("this repository's harness matches a render of its agentic answers"):
        owned = files(render, ".copier-answers.agentic.yaml", "renovate.json")
        assert sorted(path for path in owned if not same_bytes(render / path, ROOT / path)) == []


def run(
    *command: str | Path,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    stdin: str | None = None,
) -> str:
    done = subprocess.run(
        command, cwd=cwd, env=env, input=stdin, stdout=subprocess.PIPE, text=True, check=True
    )
    return done.stdout


def passes(
    *command: str | Path, cwd: Path | None = None, env: dict[str, str] | None = None
) -> bool:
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


def make_with(project: Path, target: str, *changes: AbstractContextManager[object]) -> bool:
    with ExitStack() as stack:
        for change in changes:
            stack.enter_context(change)
        return make(project, target)


def pre_commit_with(project: Path, file: str, content: str, *arguments: str) -> bool:
    with staged(project, file, content):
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
def appended(path: Path, content: str) -> Generator[None]:
    before = path.read_text()
    path.write_text(before + content)
    try:
        yield
    finally:
        path.write_text(before)


@contextmanager
def staged(project: Path, file: str, content: str) -> Generator[None]:
    (project / file).write_text(content)
    git(project, "add", "-f", file)
    try:
        yield
    finally:
        git(project, "rm", "-qf", file)


@contextmanager
def worktree(repository: Path, checkout: Path) -> Generator[Path]:
    git(repository, "worktree", "add", "-q", "--detach", checkout)
    try:
        yield checkout
    finally:
        git(repository, "worktree", "remove", checkout)


def files(root: Path, *excluded: str) -> set[Path]:
    found = (path.relative_to(root) for path in root.rglob("*") if not path.is_dir())
    kept = {
        path
        for path in found
        if not any(fnmatch(part, glob) for part in path.parts for glob in excluded)
    }
    return kept


def differences(left: Path, right: Path, *excluded: str) -> list[Path]:
    left_files, right_files = files(left, *excluded), files(right, *excluded)
    both = left_files & right_files
    differing = {path for path in both if not same_bytes(left / path, right / path)}
    return sorted((left_files ^ right_files) | differing)


def same_bytes(left: Path, right: Path) -> bool:
    return filecmp.cmp(left, right, shallow=False)


def text_files(root: Path) -> Iterator[tuple[Path, str]]:
    for path in files(root, ".git"):
        data = (root / path).read_bytes()
        is_binary = b"\0" in data
        if not is_binary:
            yield path, data.decode(errors="replace")


def type_and_help(copier_yaml: Path) -> list[str]:
    lines = copier_yaml.read_text().splitlines()
    start = lines.index("gate_paths_ignore:")
    end = next(at for at in range(start, len(lines)) if lines[at].startswith("  help:"))
    return lines[start : end + 1]


def rule_folders(project: Path) -> list[str]:
    rules = (project / ".claude/rules").rglob("*")
    return sorted(path.name for path in rules if path.is_dir())


def front_matter_paths(rule: Path) -> list[str]:
    lines = rule.read_text().splitlines()
    front_matter = lines[1 : lines.index("---", 1)]
    return [match[1] for line in front_matter if (match := re.fullmatch(r'  - "(.*)"', line))]


def format_hook_in_a_throwaway_project(places: Path, project: Path) -> Path:
    checkout = places / "checkout"
    hook = Path(".claude/hooks/stack/format.sh")
    hook_copy = checkout / hook
    hook_copy.parent.mkdir(parents=True)
    shutil.copy(project / hook, hook_copy)
    (checkout / "pyproject.toml").write_text('[dependency-groups]\ndev = ["ruff"]\n')
    git(checkout, "init", "-q")
    commit(checkout, "project")
    git(checkout, "worktree", "add", "-q", "--detach", places / "tree")
    git(places, "init", "-q", "other")
    (places / "outside").mkdir()
    return hook_copy


def after_an_edit(hook: Path, file: Path, content: str) -> str:
    file.write_text(content)
    run("bash", hook, stdin=json.dumps({"tool_input": {"file_path": str(file)}}))
    return file.read_text()


def part_copy(versions: Path, project: Path, parts: str) -> Path:
    copier("copy", *AGENTIC_ANSWERS, *PYTHON_ANSWERS, "--data", f"parts={parts}", versions, project)
    git(project, "init", "-q")
    return project


def assert_has_parts(project: Path, parts: list[str]) -> None:
    assert rule_folders(project) == parts
    services = "api" in parts or "batch" in parts
    assert (project / ".claude/rules/services.md").is_file() == services
    from_api = ["FAST"] if "api" in parts else []
    from_database = ["revisions", "jscpd"] if "database" in parts else []
    assert tool_settings(project) == from_api + from_database


def tool_settings(project: Path) -> list[str]:
    pyright_lines = (project / "basedpyright.base.json").read_text().splitlines(keepends=True)
    pyright_json = "".join(line for line in pyright_lines if not re.match(" *//", line))
    pyright: dict[str, object] = json.loads(pyright_json)
    jscpd: Jscpd = json.loads((project / ".jscpd.json").read_text())
    added = {
        "FAST": '"FAST"' in (project / "ruff.base.toml").read_text(),
        "revisions": "executionEnvironments" in pyright,
        "jscpd": "database/**" in jscpd["ignore"],
    }
    return [setting for setting, is_there in added.items() if is_there]


def rules_it_names_but_lacks(project: Path) -> list[str]:
    rule_path = re.compile(r"\.claude/rules/[A-Za-z0-9_/-]+\.md")
    named = {rule.group() for _, text in text_files(project) for rule in rule_path.finditer(text)}
    lacking = (rule for rule in named if not (project / rule).is_file())
    return sorted(lacking)


def files_with_jinja(project: Path) -> list[Path]:
    jinja = re.compile(r"(^|[^$])\{\{|\{%", re.M)
    return [path for path, text in text_files(project) if jinja.search(text)]


def assert_installs_hooks(main: Path, hook: Path, checkout: Path, stand_ins: Path) -> None:
    hook.unlink(missing_ok=True)
    with_stand_ins = {**os.environ, "PATH": f"{stand_ins}:{os.environ['PATH']}"}
    assert passes("make", "-s", "-C", checkout, "claude", env=with_stand_ins)
    assert f"{main}/.venv/" in hook.read_text()


def listed_targets(project: Path) -> list[str]:
    listed: list[str] = []
    file = ""
    for line in run("make", "-s", "-C", project).splitlines():
        if line.startswith("  "):
            listed.append(f"{file} {line.split()[0]}")
        elif line:
            file = line
    return listed


def block(name: str, lines: int, returned: str) -> str:
    adds = ("amount", "tax", "fee", "tip")[: lines - 6]
    code = [
        f"def {name}(orders: list[dict[str, int]]) -> dict[int, int]:",
        "    totals: dict[int, int] = {}",
        "    for order in orders:",
        '        key = order["customer"]',
        "        totals.setdefault(key, 0)",
        *(f'        totals[key] += order["{add}"]' for add in adds),
        f"    return {returned}",
    ]
    return "".join(f"{line}\n" for line in code)


def twice(lines: int) -> str:
    return block("total_a", lines, "totals") + "\n\n" + block("total_b", lines, "dict(totals)")


def unpack(repository: Path, ref: str, folder: Path, *paths: str) -> None:
    archive = subprocess.run(
        ["git", "-C", repository, "archive", ref, *paths], stdout=subprocess.PIPE, check=True
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(folder, filter="data")


def update_without_conflict(service: Path, release: str) -> None:
    commit(service, f"before {release}")
    copier("update", "-a", ANSWERS, "--vcs-ref", release, cwd=service)
    conflict = re.compile(r"^<<<<<<< ", re.M)
    assert [path for path, text in text_files(service) if conflict.search(text)] == []
