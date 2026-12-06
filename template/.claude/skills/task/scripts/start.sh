#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# The start of a task.
set -euo pipefail

issue_holds() {
  gh issue view "$1" -R "$ISSUES_REPO" --json number,labels,blockedBy,comments,subIssuesSummary |
    jq -r -L "$HERE" --arg label "$REPO_LABEL" 'include "task"; issue_holds($label)'
}

# The <type>/<issue>-<slug> branch an earlier start made: a local one first, else one only on origin.
issue_branch() {
  git for-each-ref --format='%(refname:lstrip=-2)' "refs/heads/*/$1-*" "refs/remotes/origin/*/$1-*" |
    awk 'NR == 1 { print } END { exit NR == 0 }'
}

session_name() {
  local name short
  name=$(task_name "$1")
  short=$(short_title "$2")
  echo "$name $3: $short"
}

# In a workspace's submodule, an issue with a parent is a piece of the parent's task. That task runs
# in the workspace's parent repository. Prints the name of its session, else nothing.
parent_task_session() {
  local parent
  [ -n "$REPO_LABEL" ] || return 0
  parent=$(gh issue view "$1" -R "$ISSUES_REPO" --json parent -q '.parent // empty | "\(.number) \(.title)"') || return
  [ -n "$parent" ] || return 0
  session_name "${parent%% *}" "${parent#* }" "$(basename "$WORKSPACE")"
}

has_session_transcript() {
  local transcripts
  transcripts=$(transcript_dir "$1")
  ls "$transcripts"/*.jsonl >/dev/null 2>&1
}

# session_settings <mode>: the settings of a task's session. An execution session's Stop hook sends
# it back to work when it ends its turn on a question; a design session asks the owner, so it drops
# the hook.
# claude --settings takes one file or JSON string, so the project's own settings join these the way
# Claude Code joins its settings files: lists add up, and the project's other values win.
session_settings() {
  jq -c -L "$HERE" --arg mode "$1" --slurpfile project "$MAIN/.claude/settings.project.json" \
    'include "task"; session_settings($mode; $project[0])' "$MAIN/.claude/skills/task/session/settings.json"
}

# launch_command <worktree> <name> <issue> <mode> [<claude option>...]: the command of a task's
# session.
launch_command() {
  # A session opened without a first prompt waits at an empty input, so this one sends it to its
  # issue. One prompt serves a new session and a resumed one.
  local first="Work on issue #$3 in $ISSUES_REPO. Read its title, body and comments: gh issue view $3 -R $ISSUES_REPO --json title,body,comments. Carry it out until it is done as the issue says; if this session already worked on it, go on from where it stopped."
  local files=$MAIN/.claude/skills/task/session settings command orchestrator
  orchestrator=$(parent_task_session "$3")
  if [ -n "$orchestrator" ]; then
    first+=" Your orchestrator, the session of the task your issue is a piece of, is \`$orchestrator\`."
  # CLAUDE_PID is the pid of the Claude Code session that runs this start: several sessions can share a folder.
  elif orchestrator=$(jq -re --argjson pid "${CLAUDE_PID:-0}" 'first(.[] | select(.pid == $pid) | .name)' <<<"$SESSIONS"); then
    first+=" Your orchestrator, the session that started this task, is \`$orchestrator\`."
  fi
  # Its own line, so that a failed join stops the start: claude ignores an empty --settings.
  settings=$(session_settings "$4")
  # Every session has its permission prompts denied, and AskUserQuestion goes through one, so no
  # session gets the tool. claude takes one appended system prompt, so the command joins the words
  # both modes share and the mode's own. The first prompt comes after -n: --disallowed-tools takes
  # every value up to the next option.
  command="exec claude ${5:+$(printf '%q ' "${@:5}")}--settings $(printf %q "$settings")"
  command+=" --append-system-prompt \"\$(cat $(printf %q "$files/prompt.md") $(printf %q "$files/$4.md"))\""
  command+=" --disallowed-tools AskUserQuestion -n $(printf %q "$2") $(printf %q "$first")"
  printf '%s\n' "$command"
}

open_session() {
  local launcher branch pr name
  # The tty drops a typed line past 1024 bytes (MAX_CANON), so the window's shell is typed only the
  # line that runs a launcher. The launcher sits in the worktree's git dir, out of the work tree
  # that a finish needs clean.
  launcher=$(git -C "$1" rev-parse --absolute-git-dir)/task-session.sh
  launch_command "$@" >"$launcher"
  branch=$(git -C "$1" branch --show-current)
  pr=$(branch_pr "$branch")
  name=$(window_name "$3" "$pr")
  open_window "$1" "$name" "bash $(printf %q "$launcher")"
  # The window's shell, then claude, take seconds to start.
  for _ in {1..30}; do
    list_sessions
    running_session "$1" >/dev/null && return
    sleep 1
  done
  die "no session runs in $1 30 seconds after its launch: run bash $(printf %q "$launcher") there to see why"
}

# Picks up whatever the issue already has: its worktree, else its branch, and its session, in the
# mode of its branch. A mistyped type would fix the wrong mode for the task's life, so an unknown one
# is refused before anything else.
start_task() {
  local issue=$1 type=$2 view title holds short slug worktree branch mode name
  case $type in
    feat | fix | refactor | chore | design) ;;
    *) die "unknown type $type: a task is feat, fix, refactor or chore, in execution mode, or design, in design mode" ;;
  esac
  view=$(issue_view "$issue") || die "no issue $issue in $ISSUES_REPO"
  title=${view#* }
  [ "${view%% *}" = OPEN ] || die "issue $issue is ${view%% *}: a task starts from an open issue"
  holds=$(issue_holds "$issue")
  [ -z "$holds" ] || die "$holds"
  short=$(short_title "$title")
  # A worktree whose folder was deleted by hand still holds its branch until git forgets it.
  git worktree prune
  list_sessions
  if worktree=$(issue_worktree "$issue"); then
    branch=$(git -C "$worktree" branch --show-current)
    echo "✓ worktree exists: $worktree"
  else
    git fetch origin -q
    if branch=$(issue_branch "$issue"); then
      worktree=$WORKTREE_ROOT/${branch#*/}/$REPO_NAME
      mkdir -p "$(dirname "$worktree")"
      # A branch only on origin comes back as a local branch tracking it.
      git worktree add -q "$worktree" "$branch"
    else
      slug=$(tr '[:upper:]' '[:lower:]' <<<"$short" | tr -cs 'a-z0-9' '-' | sed 's/^-//; s/-$//')
      branch=$type/$issue-$slug
      worktree=$WORKTREE_ROOT/$issue-$slug/$REPO_NAME
      mkdir -p "$(dirname "$worktree")"
      git worktree add -q -b "$branch" "$worktree" origin/develop
    fi
    worktree=$(cd "$worktree" && pwd -P)
    # Seed the gitignored files git worktree add can't carry, never overwriting one.
    cp -n .env* "$worktree"/ 2>/dev/null || true
    echo "✓ worktree created: $worktree (branch $branch)"
  fi
  mode=$(task_mode "$branch")
  name=$(session_name "$issue" "$title" "$REPO_NAME")
  if running_session "$worktree" >/dev/null; then
    echo "✓ session already running in $mode mode: $name"
  elif has_session_transcript "$worktree"; then
    # claude --continue refuses to start where no session exists yet.
    open_session "$worktree" "$name" "$issue" "$mode" "${@:3}" --continue
    echo "✓ session resumed in $mode mode: $name"
  else
    open_session "$worktree" "$name" "$issue" "$mode" "${@:3}"
    echo "✓ session opened in $mode mode: $name"
  fi
}
