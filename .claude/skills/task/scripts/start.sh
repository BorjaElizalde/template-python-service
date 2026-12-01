#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# The start of a task: task.sh start, and the functions only it runs.
set -euo pipefail

# Why issue $1 must not start yet, one line per reason, else nothing.
issue_holds() {
  gh issue view "$1" -R "$ISSUES_REPO" --json number,labels,blockedBy,comments | jq -r -L "$HERE" 'include "task"; issue_holds'
}

# The <type>/<issue>-<slug> branch an earlier start made: a local one first, else one only on origin.
issue_branch() {
  git for-each-ref --format='%(refname:lstrip=-2)' "refs/heads/*/$1-*" "refs/remotes/origin/*/$1-*" |
    awk 'NR == 1 { print } END { exit NR == 0 }'
}

has_session_transcript() {
  local transcripts
  transcripts=$(transcript_dir "$1")
  ls "$transcripts"/*.jsonl >/dev/null 2>&1
}

# autoMemoryDirectory takes only an absolute or ~/ path, so the main checkout's gitignored local
# settings point its own session at its committed store.
point_memory() {
  local checkout=$1 settings=$1/.claude/settings.local.json
  [ -f "$settings" ] || printf '{}\n' >"$settings"
  jq --arg dir "$checkout/.claude/memory" '.autoMemoryDirectory = $dir' "$settings" >"$settings.tmp"
  mv "$settings.tmp" "$settings"
}

# session_settings <worktree> <mode>: the settings of a task's session. An execution session's Stop
# hook sends it back to work when it ends its turn on a question; a design session asks the owner,
# so it drops the hook. Its memory store is its worktree's, so that a memory lands on the task's
# branch: Claude Code takes the store from --settings before any local settings.
# claude --settings takes one file or JSON string, so the project's own settings join these the way
# Claude Code joins its settings files: lists add up, and the project's other values win.
session_settings() {
  jq -c -L "$HERE" --arg mode "$2" --arg memory "$1/.claude/memory" --slurpfile project "$MAIN/.claude/settings.project.json" \
    'include "task"; session_settings($mode; $memory; $project[0])' "$MAIN/.claude/skills/task/session/settings.json"
}

# launch_command <worktree> <name> <issue> <mode> [--continue]: the command of a task's session.
launch_command() {
  # A session opened without a first prompt waits at an empty input, so this one sends it to its
  # issue. One prompt serves a new session and a resumed one.
  local first="Work on issue #$3 in $ISSUES_REPO. Read its title, body and comments: gh issue view $3 -R $ISSUES_REPO --json title,body,comments. Carry it out until it is done as the issue says; if this session already worked on it, go on from where it stopped."
  local files=$MAIN/.claude/skills/task/session settings command orchestrator
  # CLAUDE_PID is the pid of the Claude Code session that runs this start: several sessions can share a folder.
  if orchestrator=$(jq -re --argjson pid "${CLAUDE_PID:-0}" 'first(.[] | select(.pid == $pid) | .name)' <<<"$SESSIONS"); then
    first+=" Your orchestrator, the session that started this task, is \`$orchestrator\`."
  fi
  # Its own line, so that a failed join stops the start: claude ignores an empty --settings.
  settings=$(session_settings "$1" "$4")
  # Every session has its permission prompts denied, and AskUserQuestion goes through one, so no
  # session gets the tool. claude takes one appended system prompt, so the command joins the words
  # both modes share and the mode's own. The first prompt comes after -n: --disallowed-tools takes
  # every value up to the next option.
  command="exec claude ${5:+$5 }--settings $(printf %q "$settings")"
  command+=" --append-system-prompt \"\$(cat $(printf %q "$files/prompt.md") $(printf %q "$files/$4.md"))\""
  command+=" --disallowed-tools AskUserQuestion -n $(printf %q "$2") $(printf %q "$first")"
  printf '%s\n' "$command"
}

# The number of the newest PR from branch $1, or nothing.
branch_pr() {
  gh pr list --head "$1" --state all --json number | jq -r '.[0].number // empty'
}

# open_window <worktree> <issue> <launcher>: a new window of the repository's tmux, named after the
# issue and the PR of the worktree's branch, behind the window in view, whose own shell enters the
# worktree and runs the launcher there. So the folder hooks that shell runs on a cd (zsh's chpwd,
# direnv) give claude the environment of a claude typed there, and exec leaves claude the window's
# only process, so the window closes once it exits.
open_window() {
  local branch pr name pane
  branch=$(git -C "$1" branch --show-current)
  pr=$(branch_pr "$branch")
  name=$(window_name "$2" "$pr")
  # new-window starts no tmux server: one started here, from a Claude session's Bash tool, would
  # give every window that session's environment. The server holds one session, which new-window
  # opens in, and -d leaves the main session's window in view.
  pane=$(tmux -L "$REPO_NAME" new-window -d -P -F '#{pane_id}' -n "$name") ||
    die "no tmux runs for $REPO_NAME: start the main session with make claude, then start the task again"
  tmux -L "$REPO_NAME" send-keys -t "$pane" "cd $(printf %q "$1") && exec bash $(printf %q "$3")" Enter
}

# open_session <worktree> <name> <issue> <mode> [--continue]: returns once the session runs, in a
# new window of the repository's tmux.
open_session() {
  local launcher
  # The tty drops a typed line past 1024 bytes (MAX_CANON), so the window's shell is typed only the
  # line that runs a launcher. The launcher sits in the worktree's git dir, out of the work tree
  # that a finish needs clean.
  launcher=$(git -C "$1" rev-parse --absolute-git-dir)/task-session.sh
  launch_command "$@" >"$launcher"
  open_window "$1" "$3" "$launcher"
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
    feat | fix | refactor | chore | research | design) ;;
    *) die "unknown type $type: a task is feat, fix, refactor, chore or research, in execution mode, or design, in design mode" ;;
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
  point_memory "$MAIN"
  mode=$(task_mode "$branch")
  name="#$issue $REPO_NAME: $short"
  if running_session "$worktree" >/dev/null; then
    echo "✓ session already running in $mode mode: $name"
  elif has_session_transcript "$worktree"; then
    # claude --continue refuses to start where no session exists yet.
    open_session "$worktree" "$name" "$issue" "$mode" --continue
    echo "✓ session resumed in $mode mode: $name"
  else
    open_session "$worktree" "$name" "$issue" "$mode"
    echo "✓ session opened in $mode mode: $name"
  fi
}
