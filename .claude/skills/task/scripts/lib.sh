#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# The functions of task.sh that two or more parts of the task lifecycle run.
set -euo pipefail

die() {
  echo "$*" >&2
  exit 1
}

issue_view() {
  gh issue view "$1" -R "$ISSUES_REPO" --json state,title -q '.state + " " + .title'
}

PLAN_HEADING='## Plan'

# The URLs of the plan comments of the issue whose JSON is on stdin, oldest first.
plan_urls() {
  jq -r --arg heading "$PLAN_HEADING" '.comments[] | select(.body | startswith($heading + "\n")) | .url'
}

short_title() {
  awk 'length > 40 { $0 = substr($0, 1, 41); sub(/ [^ ]*$/, "") } 1' <<<"$1"
}

# One line per task in progress: "<issue> <branch> <worktree>". A branch name holds no space, so the
# worktree's path, which can, comes last.
task_worktrees() {
  git worktree list --porcelain | awk '
    /^worktree / { worktree = substr($0, 10) }
    /^branch refs\/heads\/[^\/]+\/[0-9]+-/ {
      branch = substr($0, 19)
      issue = substr(branch, index(branch, "/") + 1)
      sub(/-.*/, "", issue)
      print issue, branch, worktree
    }'
}

task_issues() {
  task_worktrees | cut -d ' ' -f 1
}

issue_worktree() {
  # Joined to "", issue compares as a string: awk compares numbers as numbers, and 011 is 11.
  task_worktrees | awk -v issue="$1" '
    !found && $1 == issue "" { sub(/^[^ ]+ [^ ]+ /, ""); print; found = 1 }
    END { exit !found }'
}

# window_name <issue> [<PR>]: the name of a task's window in the repository's tmux, so that tmux's
# window picker finds the task's session by its issue or its PR.
window_name() {
  echo "#$1${2:+ PR #$2}"
}

# Nothing else stores the mode, so a task keeps the mode of its branch's type for life.
task_mode() {
  case $1 in
    design/*) echo design ;;
    *) echo execution ;;
  esac
}

# The folder Claude Code writes the transcripts of the sessions in folder $1 to.
transcript_dir() {
  local project
  project=$(printf '%s' "$1" | tr -c 'a-zA-Z0-9' '-')
  printf '%s/projects/%s' "${CLAUDE_CONFIG_DIR:-$HOME/.claude}" "$project"
}

# `claude agents --json` is the supported way to read session state from outside Claude Code.
list_sessions() {
  SESSIONS=$(claude agents --json)
}

# The interactive session running in folder $1, found in the sessions list_sessions read last.
running_session() {
  jq -ce --arg cwd "$1" 'first(.[] | select(.kind == "interactive" and .cwd == $cwd))' <<<"$SESSIONS"
}
