#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# Wait until one PR merges or closes, or a check on its head fails, then say which.
#   0  the PR merged or closed
#   1  a check on its head failed
#   2  usage
# It has no deadline: a ready PR waits for the owner's merge, which can take days.
set -u -o pipefail

pr=${1:-}
[[ -n "$pr" ]] || {
  printf 'Usage: %s <pr-number>\n' "$0" >&2
  exit 2
}
hooks="$(cd "$(dirname "$0")/../../../hooks" && pwd)"

# Each read comes after a sleep: a PR read just after a push may still show its old head's checks.
while sleep 60; do
  outcome=$(gh pr view "$pr" --json state,statusCheckRollup 2>/dev/null |
    jq -r -L "$hooks" 'import "pr-checks" as checks; if .state == "OPEN" then checks::verdict else .state | ascii_downcase end') || continue
  case $outcome in
    merged | closed)
      printf 'PR #%s %s.\n' "$pr" "$outcome"
      exit 0
      ;;
    "checks failed")
      printf 'PR #%s: checks failed.\n' "$pr"
      exit 1
      ;;
  esac
done
