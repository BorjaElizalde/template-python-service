#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# The end of a task.
set -euo pipefail

# Stops the finish when branch $1 holds commits that develop and its merged PRs lack: a squash merge
# leaves the branch's own commits off develop. A merged PR holds them all when it holds the tip.
require_shipped() {
  local beyond_develop tip merged
  beyond_develop=$(git rev-list --count "origin/develop..$1")
  [ "$beyond_develop" -gt 0 ] || return 0
  tip=$(git rev-parse "$1")
  merged=$(gh pr list --head "$1" --state merged --json commits -q "any(.[].commits[]; .oid == \"$tip\")")
  [ "$merged" = true ] || die "branch $1 has commits that no merged PR holds"
}

# finish_task <issue> [--force]: --force drops the commits that no merged PR holds.
finish_task() {
  local issue=$1 force=$2 view worktree branches branch pid leftover=
  worktree=$(issue_worktree "$issue") || die "no worktree for issue $issue"
  case "$CALLER/" in
    "$worktree"/*)
      die "finish issue $issue from outside its worktree: from inside, it would close its own session and delete its own folder"
      ;;
  esac
  [ "$CHECKOUT" != "$worktree" ] || die "finish issue $issue with the main checkout's task.sh, not the copy in its worktree"
  view=$(issue_view "$issue") || die "no issue $issue in $ISSUES_REPO"
  [ "${view%% *}" = CLOSED ] || die "issue $issue is still open: deliver its result through the PR or the issue, then close it"
  # Every local branch of the issue, the worktree's among them: a task can open a second branch for
  # a follow-up PR. A branch name holds no space or glob character, so the list splits unquoted.
  branches=$(git for-each-ref --format='%(refname:lstrip=2)' "refs/heads/*/$issue-*")
  git fetch origin -q
  if [ "$force" != --force ]; then
    for branch in $branches; do
      require_shipped "$branch"
    done
  fi
  if ! git worktree remove "$worktree"; then
    # Git drops a worktree from its list once it begins to delete it, even when files stay.
    issue_worktree "$issue" >/dev/null &&
      die "$worktree has uncommitted or untracked files: commit them, or move what matters to the PR or the issue"
    leftover="; delete by hand what is left of $worktree"
  fi
  list_sessions
  # The session is its window's only process, so its window closes with it.
  if pid=$(running_session "$worktree" | jq .pid); then
    kill "$pid"
  fi
  # git prints each branch's last commit: the way back to the commits that --force drops.
  # The list splits unquoted, as its comment says. Tried an array, but bash 3.2, the macOS bash
  # that runs this, has no mapfile to fill one, and read -a needs IFS and -d set for a list.
  # shellcheck disable=SC2086
  git branch -D $branches
  rmdir "$(dirname "$worktree")" 2>/dev/null || true
  echo "✓ issue $issue finished: session closed, worktree removed, branches removed: ${branches//$'\n'/ }$leftover"
}

# Finishes every task worktree of this checkout whose issue is closed: a PR merged on GitHub closes
# its issue, but nothing finishes its task.
cleanup() {
  local issue view out
  # A worktree whose folder was deleted by hand still holds its branch until git forgets it.
  git worktree prune
  for issue in $(task_issues); do
    view=$(issue_view "$issue") || continue
    [ "${view%% *}" = CLOSED ] || continue
    # A refusal exits, so each finish runs as a task.sh of its own, whose last line says what it
    # did or why it refused, and the cleanup goes on. From the caller's folder, $0 resolves and
    # finish sees a cleanup from inside the worktree it would remove.
    if out=$(cd "$CALLER" && bash "$0" finish "$issue" 2>&1); then
      echo "${out##*$'\n'}"
    else
      echo "✗ issue $issue not finished: ${out##*$'\n'}"
    fi
  done
}
