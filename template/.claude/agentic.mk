# From the agentic template: change the template, not this copy.
# The project's Makefile, or the stack template's fragment it includes, includes this file. A
# project extends it with its own targets, prerequisites and variables set after the include,
# never with a second recipe for a target here.
.DEFAULT_GOAL := help

# Claude Code keeps a Mac awake only while a session is busy, and never against system sleep.
KEEP_AWAKE ?= $(if $(shell command -v caffeinate 2>/dev/null),caffeinate -is)
CLAUDE_FLAGS ?= --remote-control
# The main session's command. Claude Code reads the template's .claude/settings.json by itself,
# and the project's own settings only through --settings.
MAIN_SESSION = $(KEEP_AWAKE) claude --settings .claude/settings.project.json $(CLAUDE_FLAGS) $(args)
# The variables GNU make adds to a recipe's environment: its own, and those its command line sets.
MAKE_VARS = MAKEFLAGS MAKELEVEL MFLAGS MAKEOVERRIDES MAKE_TERMOUT MAKE_TERMERR \
  $(foreach v,$(.VARIABLES),$(if $(findstring command line,$(origin $v)),$v))

.PHONY: help claude
help: ## List every target, under the file that defines it.
	@awk -F ':.*## ' '/^[a-zA-Z0-9_-]+:.*## / { if (FILENAME != f) { f = FILENAME; printf "\n%s\n", f } printf "  %-14s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

# The task scripts that run make claude: the repository's own, or in a parent, which holds none, its
# first submodule's that holds them, since every submodule's run the parent's tmux alike.
TASK_SH = $(or $(firstword $(wildcard .claude/skills/task/scripts/task.sh \
  $(shell git submodule foreach --quiet 'echo "$$sm_path/.claude/skills/task/scripts/task.sh"'))), \
  $(error no checked-out submodule holds the task scripts: run git submodule update --init))

# claude and the repository's tmux start without make's variables: every make that claude runs, or
# that runs in a window of that tmux, would read them.
claude: ## Start Claude in its window of this repository's tmux, or attach to it, kept awake until Claude exits; inside that tmux, start it in place: args="--continue"
	@env $(addprefix -u ,$(MAKE_VARS)) bash $(TASK_SH) main-session $(MAIN_SESSION)
