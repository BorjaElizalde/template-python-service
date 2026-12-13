<!-- This README says only what a person runs, edits and deletes to use the template. How a
template file works inside goes in that file's header comment. -->
# template-python-service

A [Copier](https://copier.readthedocs.io/) template that sets up agentic coding in a Python
service. Each release bundles the Claude Code harness of `template-agentic` and adds the Python
layer: the Python rules and practice checks, a ruff format hook, `make gate`, which CI runs,
commit hooks, and the ruff, basedpyright and jscpd settings every Python service shares.

## Set up the machine

Set up each machine once, before the first copy. Windows works through WSL2 only.

On a Mac, install [Homebrew](https://brew.sh), which also installs Apple's command line tools with
git and make, then:

```bash
brew install jq gh tmux
```

On Windows, install WSL2 with Ubuntu from a PowerShell run as administrator, then restart:

```powershell
wsl --install
```

On Ubuntu, or in WSL2's Ubuntu, install these, with tmux 3.2 or later, then gh from
[GitHub's apt repository](https://github.com/cli/cli/blob/trunk/docs/install_linux.md#debian):
Ubuntu's own `gh` package is too old.

```bash
sudo apt update && sudo apt install -y git make jq tmux
```

In WSL2, keep repositories in the Linux home folder, such as `~/projects`: under `/mnt/c` every
tool is slow. Keep Windows awake while sessions run: in Settings > System > Power & battery >
Screen, sleep & hibernate timeouts, set it never to sleep when plugged in, or use
[PowerToys Awake](https://learn.microsoft.com/windows/powertoys/awake).

Then, on every machine, install uv and Claude Code, give git your name and email, and sign in to
GitHub:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://claude.ai/install.sh | bash
git config --global user.name "Your Name"
git config --global user.email you@example.com
gh auth login
```

## Apply and update

Apply this template alone, never `template-agentic` beside it. Copy the newest release, then update
to each new one:

```bash
uvx copier copy https://github.com/BorjaElizalde/template-python-service.git .
uvx copier update -a .copier-answers.python-service.yaml
```

With Renovate, each release comes as an update PR.

The template writes these files once and never updates them, so they are the project's: `Makefile`,
`pyproject.toml`, `.gitignore`, `renovate.json` and `.claude/settings.project.json`. A first copy
keeps the ones the repository already has. Merge the template's copy into each, from `template/` at
the release's tag. Then delete each target and setting that the template already defines. Do the
same when an update brings a target the `Makefile` already has. A first copy writes the template's
`.pre-commit-config.yaml`: put the repository's own hooks back after `template-hooks`, and leave out
those it already runs.

Once per repository, make the settings on GitHub that `template-agentic`'s README lists in
[Set up the repository on GitHub](https://github.com/BorjaElizalde/template-agentic#set-up-the-repository-on-github).

By default, the owner merges each task's pull request into `develop`. The `agent_merges` answer
can let the task's own session merge it instead, once every check on it passes, the `Gate` check
among them. Set it as `template-agentic`'s README says in
[Let the agent merge its pull requests](https://github.com/BorjaElizalde/template-agentic#let-the-agent-merge-its-pull-requests).

### Move a project from two answers files to one

Pick a release of this template, then:

1. Update the agentic layer to the version the release bundles, which is the `_commit` of this
   repository's `.copier-answers.agentic.yaml` at the release's tag. Copier refuses a downgrade, so
   a project past that version uses a release that bundles its version or a newer one. Commit the
   update.

   ```bash
   uvx copier update --defaults -a .copier-answers.agentic.yaml --vcs-ref <agentic-version>
   ```

2. Move the agentic answers into this template's answers file, then update to the release:

   ```bash
   grep -v '^[_#]' .copier-answers.agentic.yaml >>.copier-answers.python-service.yaml
   git rm -q .copier-answers.agentic.yaml
   git commit -qam 'Keep one answers file'
   uvx copier update --defaults -a .copier-answers.python-service.yaml --vcs-ref <release>
   ```

## Run the sessions

Start the main session with `make claude` in the repository. It runs in the repository's own tmux,
and each task's session runs in another window of it. Press `Ctrl-b`, then `w` to pick any window
from a list, or `n` and `p` for the next and the previous one.

In a git submodule of a parent repository that holds `.claude/workspace.conf`, the sessions run in
the parent's tmux instead, which every submodule of the parent shares. Each window's name there
ends with its repository's folder.

Closing the terminal stops no session: `make claude` in the repository brings them back. On WSL2,
if they stop anyway, set `instanceIdleTimeout=-1` under `[general]` in `%UserProfile%\.wslconfig`.
If the main session exits while task windows remain, open a window with `Ctrl-b`, then `c`, and
run `make claude` in the repository.

## Extend

Apart from the files it writes once and the project's hooks in `.pre-commit-config.yaml`, every file
the template writes is the template's: change it there, not in the project. A file the project adds
under a name the template doesn't use is the project's, and an update keeps it.

- **ruff** and **basedpyright**: their settings go in `pyproject.toml`.
- **jscpd**: a copy that must stay goes between `# jscpd:ignore-start` and `# jscpd:ignore-end`,
  with the reason the rules in `.claude/rules/` ask for.
- **gitleaks**: a finding that holds no secret goes in `.gitleaksignore` as the fingerprint gitleaks
  prints, with the reason the rules in `.claude/rules/` ask for.
- **The gate**, in the `Makefile`: add a check as one more prerequisite, `gate: my-check`, without
  redefining `gate`. When the check reads a file that a pattern of the `gate_paths_ignore` answer
  matches, take that pattern off: answer the question again on `uvx copier update`.
- **Commit hooks**, in `.pre-commit-config.yaml`: add the project's hooks after `template-hooks`.
- **Agents, skills and rules**: add the project's own in `.claude/agents/`, `.claude/skills/` and
  `.claude/rules/`. The main session and each task session load them. A step of the project's own
  in the task flow, such as one more reviewer, is an agent and a rule without `paths:` that tells a
  task session when to run it.
- **`CLAUDE.md`**: the project's. The template writes none.
- **Claude Code settings and hooks**, in `.claude/settings.project.json`: its permissions and hooks
  add to the template's. `make claude` and the task sessions load it. A session started with plain
  `claude` or from an IDE does not, and `.claude/settings.local.json` can't override its values. A
  hook that must run in every session, however it starts, goes in a plugin of the project's own: a
  folder under `.claude/skills/` with `.claude-plugin/plugin.json` and `hooks/hooks.json`.
- **Practice checks**: a project can't add its own yet. Ask for it in the template.
