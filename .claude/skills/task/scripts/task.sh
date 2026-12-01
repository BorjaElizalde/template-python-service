#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# The task lifecycle: one issue, one worktree, one session. Each part of the lifecycle is a file
# beside this one, with its commands and the functions only they run: start.sh, follow.sh, finish.sh
# and issue.sh. lib.sh holds the functions that two or more parts run. Each part sets this file's
# options again, since shellcheck checks each file alone.
# shellcheck source-path=SCRIPTDIR
set -euo pipefail

USAGE="usage: task.sh start <issue> [type] | finish <issue> | park <issue> <reason> | plan <issue> <file> | cleanup | status | mark [<issue> 🟢|💬]... | reply | bar | on-pr-create | on-session-start"

CALLER=$(pwd -P)
HERE=$(cd "$(dirname "$0")" && pwd -P)
# git gives the top folder with its symbolic links resolved, as pwd -P does.
CHECKOUT=$(git -C "$HERE" rev-parse --show-toplevel)
cd "$CHECKOUT"
# Worktree paths resolve from the main checkout, even when this runs in a worktree. Its folder name
# names this repository's worktree inside each issue's folder, so a cross-repository task's
# worktrees sit side by side. git lists a submodule's git data folder as its main worktree, and only
# that folder's core.worktree names the main checkout; a normal repository's .git names none.
COMMON_DIR=$(git rev-parse --path-format=absolute --git-common-dir)
MAIN=$(git -C "$COMMON_DIR" rev-parse --show-toplevel 2>/dev/null) ||
  MAIN=$(git worktree list --porcelain | sed -n '1s/^worktree //p')
REPO_NAME=$(basename "$MAIN")
cd "$MAIN"
# The render's answers: KEY=VALUE lines, with no code in them to check. Tried pointing shellcheck
# at the file with source= and -x, but it would then check data, not code.
# shellcheck disable=SC1091
. .claude/agentic.conf

. "$HERE/lib.sh"
. "$HERE/start.sh"
. "$HERE/follow.sh"
. "$HERE/finish.sh"
. "$HERE/issue.sh"

case ${1:-} in
  start)
    [ $# -ge 2 ] || die "$USAGE"
    start_task "$2" "${3:-feat}"
    ;;
  finish)
    [ $# -ge 2 ] || die "$USAGE"
    finish_task "$2"
    ;;
  park)
    [ $# -ge 3 ] || die "$USAGE"
    park "$2" "$3"
    ;;
  plan)
    [ $# -ge 3 ] || die "$USAGE"
    plan "$2" "$3"
    ;;
  cleanup) cleanup ;;
  # The pull comes last: a fetch that fails ends the command with the tasks and the backlog printed.
  status)
    status
    pull_develop
    ;;
  mark)
    shift
    mark "$@"
    ;;
  reply) reply ;;
  bar) bar ;;
  on-pr-create) on_pr_create ;;
  on-session-start) on_session_start ;;
  *) die "$USAGE" ;;
esac
