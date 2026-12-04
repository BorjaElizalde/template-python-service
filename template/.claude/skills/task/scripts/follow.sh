#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# Following the tasks in progress: task.sh status, mark, reply, bar, main-session, on-pr-create and
# on-session-start, and the functions only they run.
set -euo pipefail

session_line() {
  running_session "$1" | jq -r '"session " + .status' || echo "no session"
}

pr_line() {
  gh pr list --head "$1" --state all --json number,state,isDraft,statusCheckRollup | jq -r -L "$HERE" 'include "task"; pr_line'
}

# The number of the PR that PR line $1 names, or nothing for no PR.
pr_number() {
  sed -n 's/^PR #\([0-9]*\) .*/\1/p' <<<"$1"
}

# The time a session in folder $1 last wrote, in seconds since the epoch.
last_write() {
  local transcript newest=
  # Any file is newer than no file. In a folder with no transcript, the pattern stays as it is and
  # names no file.
  for transcript in "$(transcript_dir "$1")"/*.jsonl; do
    if [ "$transcript" -nt "$newest" ]; then newest=$transcript; fi
  done
  [ -z "$newest" ] || date -r "$newest" +%s
}

# The seconds since time $1, a time in seconds since the epoch, or nothing for no time.
seconds_since() {
  local now
  [ -n "$1" ] || return 0
  now=$(date +%s)
  echo $((now - $1))
}

active_line() {
  local age=$1
  if [ -z "$age" ]; then
    echo "no transcript"
  elif [ "$age" -lt 3600 ]; then
    echo "active $((age / 60)) min ago"
  elif [ "$age" -lt 86400 ]; then
    echo "active $((age / 3600)) h ago"
  else
    echo "active $((age / 86400)) d ago"
  fi
}

status() {
  local issues
  issues=$(task_issues)
  if [ -n "$issues" ]; then
    echo "In progress:"
    each_task status_line title
  fi
  backlog_lines
}

# A line keeps the whole title, so the reply can say what the issue is: the backlog never goes
# through the hook, whose bound the task lines' cut is for. gh lists 30 issues unless told more.
backlog_lines() {
  local tasks
  tasks=$(task_issues | paste -sd , -)
  gh issue list -R "$ISSUES_REPO" --state open --limit 1000 ${REPO_LABEL:+--label "$REPO_LABEL"} \
    --json number,title,labels,blockedBy,comments |
    jq -r -L "$HERE" --argjson tasks "[$tasks]" 'include "task"; backlog_lines($tasks)'
}

# A session idle or gone for less than this many minutes since it last wrote is left alone.
QUIET_MINUTES=10

# needs_attention <session_line> <transcript_age> <PR line>. A session that ends its turn on a
# background command reads busy, and the command wakes it when it ends. So a busy session is left
# alone, unless its PR is ready and its checks passed or ran no gate: its command then waits for
# the owner's merge, and the session counts as idle.
needs_attention() {
  case $1,$3 in
    "session waiting,"*) return 0 ;;
    "session busy,"*" open, checks passed" | "session busy,"*" open, gate not run") ;;
    "session busy,"*) return 1 ;;
  esac
  [ -z "$2" ] || [ "$2" -ge $((QUIET_MINUTES * 60)) ]
}

# each_task <function> <issue fields> [open]: runs the function once per task in progress, with
# the task's state as its arguments: <issue> <issue JSON> <branch> <PR line> <session line>
# <last write>. The issue JSON holds only the fields named, since each field costs GitHub time.
# With open, the fields name state, and a task whose issue is closed is skipped before its PR is
# read. bash runs a command substitution without errexit, and ignores errexit in a function whose
# caller tests it, so each read returns its own failure: else a read that fails would leave tasks
# out. A here-string of nothing still gives the loop one empty line, so no task returns before it.
each_task() {
  local worktrees issue branch worktree view state pr session write
  list_sessions || return
  worktrees=$(task_worktrees) || return
  [ -n "$worktrees" ] || return 0
  while read -r issue branch worktree; do
    view=$(gh issue view "$issue" -R "$ISSUES_REPO" --json "$2") || return
    if [ "${3:-}" = open ]; then
      state=$(jq -r .state <<<"$view") || return
      [ "$state" = OPEN ] || continue
    fi
    pr=$(pr_line "$branch") || return
    session=$(session_line "$worktree") || return
    write=$(last_write "$worktree") || return
    "$1" "$issue" "$view" "$branch" "$pr" "$session" "$write" || return
  done <<<"$worktrees"
}

status_line() {
  local issue=$1 view=$2 branch=$3 pr=$4 session=$5 age mode design mark name title activity
  age=$(seconds_since "$6")
  mode=$(task_mode "$branch")
  design=
  if [ "$mode" = design ]; then design="design mode, "; fi
  mark=
  if needs_attention "$session" "$age" "$pr"; then mark=", needs attention"; fi
  title=$(jq -r .title <<<"$view") || return
  title=$(short_title "$title")
  activity=$(active_line "$age")
  name=$(task_name "$issue")
  echo "$name $title: $design$session, $pr, $activity$mark"
}

pull_develop() {
  local missing refusal
  git fetch origin develop -q
  missing=$(git rev-list --count HEAD..origin/develop)
  [ "$missing" -gt 0 ] || return 0
  refusal=$(fast_forward_develop 2>&1) ||
    echo "The main checkout lacks origin/develop's newest commits ($missing): $refusal"
}

# The merge's options make git refuse to overwrite any uncommitted, untracked or ignored file.
fast_forward_develop() {
  local branch
  branch=$(git branch --show-current)
  if [ "$branch" = develop ]; then
    git merge --ff-only --no-overwrite-ignore --no-autostash -q origin/develop
  else
    # The merge would move another branch to develop.
    echo "it is on ${branch:-no branch}, not on develop"
    return 1
  fi
}

# The marks the main session gave, one line each: "<issue> <mark> <state>". It gives 🟢 and 💬 from
# its reading of the issues and the sessions' last messages; a task's state gives 🛑 and ⏳.
MARKS_FILE=$COMMON_DIR/task-marks

# task_state <session line> <PR line> <last write>: what a mark the main session gives holds for.
task_state() {
  echo "$1, $2, $3"
}

# task_mark <issue> <session line> <PR line> <last write>: the mark the main session gave, while the
# task's state is the one it was given in; else 🛑 while the task needs attention, else ⏳.
task_mark() {
  local state mark age
  state=$(task_state "$2" "$3" "$4")
  for mark in 🟢 💬; do
    if grep -qsxF "$1 $mark $state" "$MARKS_FILE"; then
      echo "$mark"
      return
    fi
  done
  age=$(seconds_since "$4")
  if needs_attention "$2" "$age" "$3"; then echo 🛑; else echo ⏳; fi
}

# steps_done <branch> <PR line> <issue JSON>: how many of the steps plan, build, review and merge
# the task has done. A design task has no steps, so its mark sits in the first column.
steps_done() {
  local plans
  case $1,$2 in
    design/*) echo 0 ;;
    *,"no PR")
      plans=$(plan_urls <<<"$3") || return
      if [ -n "$plans" ]; then echo 1; else echo 0; fi
      ;;
    *" draft,"*) echo 2 ;;
    *) echo 3 ;;
  esac
}

open_task() {
  local issue=$1 view=$2 branch=$3 pr=$4 mark steps number name title
  mark=$(task_mark "$issue" "$5" "$pr" "$6")
  steps=$(steps_done "$branch" "$pr" "$view") || return
  number=$(pr_number "$pr")
  name=$(task_name "$issue" "$number")
  title=$(jq -r .title <<<"$view") || return
  title=$(short_title "$title")
  jq -cn --argjson issue "$issue" --arg mark "$mark" --argjson steps "$steps" --arg name "$name" --arg title "$title" \
    '{$issue, $mark, $steps, $name, $title}'
}

# One JSON object per task whose issue is open: its issue, mark, steps done, name and title. A
# merged PR closes its issue, and its task then waits only for the cleanup.
open_tasks() {
  each_task open_task state,title,comments open
}

# The bar of the repository's tmux: each mark with its tasks' names, then how many tasks need the
# owner.
# tmux shows only what the command prints, so a read that fails says so there.
bar() {
  local tasks
  if ! tasks=$(open_tasks); then
    echo "The bar could not read the tasks."
    return
  fi
  printf '%s' "$tasks" | jq -rs -L "$HERE" 'include "task"; bar'
}

# The lines the status reply takes from the marks: how many tasks need the owner; the table, a row
# per task in the bar's order, with its name and title, a ✓ under each step done and the mark under
# the step the task is at; and the legend.
reply() {
  local tasks
  tasks=$(open_tasks)
  printf '%s' "$tasks" | jq -rs -L "$HERE" 'include "task"; reply'
}

# mark [<issue> 🟢|💬]...: the marks the main session gives, which replace those it gave before.
# The bar shows them at once.
mark() {
  local worktree branch pr session write state given=
  list_sessions
  while [ $# -ge 2 ]; do
    case $2 in 🟢 | 💬) ;; *) die "the main session gives 🟢 or 💬, not $2: a task's state gives 🛑 and ⏳" ;; esac
    worktree=$(issue_worktree "$1") || die "issue $1 has no task in progress"
    branch=$(git -C "$worktree" branch --show-current)
    pr=$(pr_line "$branch")
    session=$(session_line "$worktree")
    write=$(last_write "$worktree")
    state=$(task_state "$session" "$pr" "$write")
    given+="$1 $2 $state"$'\n'
    shift 2
  done
  [ $# -eq 0 ] || die "$USAGE"
  printf '%s' "$given" >"$MARKS_FILE"
  refresh_bar
}

# Each terminal attached to the repository's tmux runs the bar's command again. Where no tmux runs,
# no bar shows.
refresh_bar() {
  local client
  for client in $(tmux -L "$TMUX_SOCKET" list-clients -F '#{client_name}' 2>/dev/null); do
    tmux -L "$TMUX_SOCKET" refresh-client -S -t "$client"
  done
}

# main_session <command...>: what make claude runs. Where the repository's tmux does not run, it
# starts that tmux with the command in the main session's window: main, or main <folder make claude
# runs in> in a tmux that a parent's submodules share. The parent, which holds no task scripts, runs
# a submodule's, so its window takes the parent's folder name. In a shared tmux that runs, it opens
# that window when none has its name, and brings it into view. It then attaches the terminal to the
# tmux. tmux refuses a client nested into its own server, so inside that tmux the command runs in
# place. A closed
# terminal window only detaches tmux, so it stops neither claude nor the keep-awake that wraps it.
main_session() {
  local name="main${WORKSPACE:+ ${CALLER##*/}}"
  cd "$CALLER"
  # Inside tmux, TMUX holds "<socket path>,<pid>,<session>".
  if [[ ${TMUX:-} == *"/$TMUX_SOCKET,"* ]]; then
    load_tmux_options
    tmux -L "$TMUX_SOCKET" rename-window -t "$TMUX_PANE" "$name"
    exec "$@"
  fi
  # The server starts from this shell, so its first window's command gets this shell's environment.
  tmux -L "$TMUX_SOCKET" has-session 2>/dev/null ||
    tmux -L "$TMUX_SOCKET" new-session -d -s "$TMUX_SOCKET" -n "$name" "$@"
  load_tmux_options
  if [ -n "$WORKSPACE" ]; then show_main_window "$name" "$@"; fi
  exec tmux -L "$TMUX_SOCKET" attach-session
}

# show_main_window <name> <command...>: brings the window of that name into view, and first opens it
# with the command when no window has that name, so that the command gets this repository's folder
# environment, not that of the shell that started the shared tmux.
show_main_window() {
  local window
  window_id "$1" >/dev/null || open_window "$CALLER" "$1" "$(printf '%q ' "${@:2}")"
  window=$(window_id "$1")
  tmux -L "$TMUX_SOCKET" select-window -t "$window"
}

# window_id <name>: the id of the first window of the repository's tmux that has that name. A tmux
# target cuts a name at its first dot, and fails on a name two windows share, so this matches names.
window_id() {
  tmux -L "$TMUX_SOCKET" list-windows -F '#{window_id} #{window_name}' |
    awk -v name="$1" '!found && substr($0, index($0, " ") + 1) == name { print $1; found = 1 } END { exit !found }'
}

# The options of the repository's tmux: those of tmux.conf, and status lines that hold the bars
# alone, one per repository whose tasks the tmux holds, after the repository's folder name in a tmux
# that a parent's submodules share. tmux starts an ended status command again at any redraw, such as
# a window switch, so status-interval cannot hold the bar to a read every 5 minutes: the command is
# a loop that never ends. tmux shows the last line it printed, runs it only while a terminal is
# attached, and kills and starts it again on refresh-client -S.
load_tmux_options() {
  local repositories repository bar options=() lines=0 status
  repositories=$(tmux_repositories)
  while IFS= read -r repository; do
    bar="#(while :; do bash $(printf %q "$repository/.claude/skills/task/scripts/task.sh") bar; sleep 300; done)"
    options+=(set -g "status-format[$lines]" " ${WORKSPACE:+${repository##*/}: }$bar" ';')
    lines=$((lines + 1))
  done <<<"$repositories"
  # tmux's status option takes on for one line, and the count of lines from 2.
  status=$lines
  [ "$lines" -gt 1 ] || status=on
  tmux -L "$TMUX_SOCKET" source-file "$CHECKOUT/.claude/tmux.conf" ';' "${options[@]}" set -g status "$status"
}

# The main checkout of each repository whose tasks the repository's tmux holds: in a workspace, each
# submodule of the parent that holds the task scripts, else this repository alone.
tmux_repositories() {
  if [ -n "$WORKSPACE" ]; then
    git -C "$WORKSPACE" submodule foreach --quiet 'if [ -f .claude/skills/task/scripts/task.sh ]; then pwd -P; fi'
  else
    echo "$MAIN"
  fi
}

# A task session's PostToolUse hook runs this after each of its gh pr create calls that succeeds,
# with the hook's input on stdin, so that the session's window shows the PR from the moment it
# opens. Claude Code also runs it after any Bash command it cannot split, whatever the command, and
# the output of one that names gh pr create can hold another PR's link, so the PR comes from GitHub.
on_pr_create() {
  local branch issue pr name
  jq -e '.tool_input.command | contains("gh pr create")' >/dev/null || return 0
  branch=$(git -C "$CHECKOUT" branch --show-current)
  issue=${branch#*/}
  pr=$(branch_pr "$branch")
  name=$(window_name "${issue%%-*}" "$pr")
  # A pane id is unique only in its own server, which TMUX names as "<socket path>,<pid>,<session>".
  tmux -S "${TMUX%%,*}" rename-window -t "$TMUX_PANE" "$name"
}

# A hook can't call a skill, only add to the context. It says nothing in a task worktree, so task
# sessions start untouched.
on_session_start() {
  local git_dir issues
  git_dir=$(git -C "$CHECKOUT" rev-parse --absolute-git-dir)
  [ "$git_dir" = "$COMMON_DIR" ] || return 0
  issues=$(task_issues)
  [ -n "$issues" ] || return 0
  echo "In your first reply, report the status to the owner through /task:status."
}
