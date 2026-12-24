# From the python-service template: change the template, not this copy.
# The gate, included by the project's Makefile: /gate and CI run make gate.
# The include is here, not in the project's Makefile, which an update never changes.
# A clone runs nothing extra for its setup. Each setup step, such as the commit hook, is a
# prerequisite of the target that runs when the need arises, here claude. A target of its own
# would wait for someone to remember it. In the gate, the setup would repeat at each run, and it
# would run in CI too, which needs none of it.
include .claude/agentic.mk

# The clone's commit hook, which its worktrees share, and its main checkout; empty outside git.
COMMIT_HOOK := $(shell git rev-parse --git-path hooks/pre-commit 2>/dev/null)
# git lists a submodule's git data folder as its first worktree; that folder records the checkout
# in core.worktree, which --show-toplevel reads there. A repository's .git records none.
MAIN_CHECKOUT := $(shell common=$$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) && \
  { git -C "$$common" rev-parse --show-toplevel 2>/dev/null || \
  git worktree list --porcelain | sed -n '1s/^worktree //p'; })

.PHONY: lint lint-check typecheck security duplication test gate

# A Copier task would install the hooks on copy, but Copier then refuses each Renovate update:
# Mend's Renovate app never passes --trust. The hook runs the .venv of the checkout it was
# installed from, and a worktree's goes with it.
$(COMMIT_HOOK):
	uv run --directory '$(MAIN_CHECKOUT)' pre-commit install

claude: $(COMMIT_HOOK)

# The project's Python files: the ones git holds or would add, and that are on disk. Each tool takes
# them by name, because in a folder it walks it would pick others: ruff and jscpd skip a file git
# holds when a .gitignore or .ignore lists it, and basedpyright and bandit read what git ignores.
# Without core.quotePath=false, git quotes a name that is not ASCII, and wildcard then drops it.
# --force-exclude keeps ruff's excludes for a named file.
PYTHON_FILES = $(wildcard $(shell git -c core.quotePath=false ls-files --cached --others \
  --exclude-standard -- '*.py' '*.pyi'))

lint: ## Fix what ruff can fix, and format every file.
	uv run ruff check --fix --force-exclude $(PYTHON_FILES)
	uv run ruff format --force-exclude $(PYTHON_FILES)

lint-check: ## Check ruff's rules and the format, and change no file.
	uv run ruff check --force-exclude $(PYTHON_FILES)
	uv run ruff format --check --force-exclude $(PYTHON_FILES)

typecheck: ## Check the types with basedpyright.
	uv run basedpyright $(PYTHON_FILES)

# bandit finds .bandit only in a folder it walks, so --ini names it. -x '' drops bandit's default
# excludes, which match any part of a path: in a worktree, its .git matches .github/.
security: ## Scan for security issues with bandit.
	uv run bandit $(addprefix --ini ,$(wildcard .bandit)) -x '' -ll -ii $(PYTHON_FILES)

# jscpd reads .jscpd.json.
duplication: ## Fail on a block of code written twice, with jscpd.
	@uv run jscpd $(PYTHON_FILES) || { echo "For each copy jscpd lists: delete the copy that should not exist" \
	  "first; else call the code's existing owner; extract a shared function only last. A copy" \
	  "that must stay goes between # jscpd:ignore-start and # jscpd:ignore-end, with its reason" \
	  "(.claude/rules/). No jscpd? uv add --dev jscpd"; exit 1; }

# No tests/ skips pytest. An empty tests/ still fails it, with exit 5: a mistake, not a choice.
test: ## Run pytest with coverage, or skip it when there is no tests/ folder.
ifeq ($(wildcard tests),)
	@echo "pytest skipped: no tests/ folder"
else
	uv run pytest tests/ -v --cov
endif

gate: lint-check typecheck security duplication test ## Run every local check.
	@echo "All gate checks passed!"
