#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# Wait until one task's PR merges or closes, the owner comments on it, a check on its head fails or
# its hold is over, then say which. The PR is on hold while the task's issue is blocked or parked. It
# cannot merge then, so a failed up-to-date does not count.
#   0  the PR merged or closed
#   1  a check on its head failed
#   2  usage
#   3  the hold is over
#   4  a comment of the owner's waits for a reply, whose heading it prints
# It has no deadline: a ready PR waits for the owner's merge, which can take days.
set -u -o pipefail

pr=${1:-}
[[ -n "$pr" ]] || {
  printf 'Usage: %s <pr-number>\n' "$0" >&2
  exit 2
}
here="$(cd "$(dirname "$0")" && pwd)"
# The render's answers: KEY=VALUE lines, with no code in them to check. Tried pointing shellcheck
# at the file with source= and -x, but it would then check data, not code.
# shellcheck disable=SC1091
. "$here/../../../agentic.conf"

# Prints the PR's outcome, as pr_outcome in task.jq names it. Its branch is <type>/<issue>-<slug>.
read_outcome() {
  local view branch issue hold
  view=$(gh pr view "$pr" --json author,state,headRefName,statusCheckRollup,comments,reviews 2>/dev/null) || return
  branch=$(jq -r .headRefName <<<"$view")
  issue=${branch#*/}
  hold=$(gh issue view "${issue%%-*}" -R "$ISSUES_REPO" --json labels,blockedBy,comments 2>/dev/null |
    jq -r -L "$here" 'include "task"; task_hold') || return
  jq -r -L "$here" --arg hold "$hold" 'include "task"; pr_outcome($hold)' <<<"$view"
}

held=false
# Each read comes after a sleep: a PR read just after a push may still show its old head's checks.
while sleep 300; do
  outcome=$(read_outcome) || continue
  case $outcome in
    merged | closed)
      printf 'PR #%s %s.\n' "$pr" "$outcome"
      exit 0
      ;;
    "## "*)
      printf 'PR #%s: the owner commented. Head your reply: %s\n' "$pr" "$outcome"
      exit 4
      ;;
    "checks failed")
      printf 'PR #%s: checks failed.\n' "$pr"
      exit 1
      ;;
    "on hold") held=true ;;
    *)
      if $held; then
        printf 'PR #%s: its hold is over.\n' "$pr"
        exit 3
      fi
      ;;
  esac
done
