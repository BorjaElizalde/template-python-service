#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# The issue of a task: task.sh park and plan.
set -euo pipefail

# Parks issue $1 for reason $2: a comment that gives the reason, then the backlog label, so the label
# never stands without its reason. The label is created on its first use in the issues repository;
# --force updates one that exists.
park() {
  gh label create backlog -R "$ISSUES_REPO" --force --color ededed \
    --description "Parked: no agent starts it until the owner releases it" >/dev/null
  gh issue comment "$1" -R "$ISSUES_REPO" --body "Parked: $2" >/dev/null
  gh issue edit "$1" -R "$ISSUES_REPO" --add-label backlog >/dev/null
  echo "✓ issue $1 parked: $2"
}

# plan <issue> <file>: an issue holds one plan, so a run that finds the comment under PLAN_HEADING
# gives it the file's text and posts none. Every run pins it: GitHub keeps one pinned comment per
# issue, and a pin on a pinned comment changes nothing. A comment's URL ends in the id the REST API
# knows it by.
plan() {
  local text body url
  text=$(cd "$CALLER" && cat "$2")
  body=$PLAN_HEADING$'\n\n'$text
  url=$(gh issue view "$1" -R "$ISSUES_REPO" --json comments | plan_urls | tail -n 1)
  if [ -n "$url" ]; then
    gh api -X PATCH "repos/$ISSUES_REPO/issues/comments/${url##*-}" -f body="$body" >/dev/null
  else
    url=$(gh issue comment "$1" -R "$ISSUES_REPO" --body "$body")
  fi
  gh api -X PUT "repos/$ISSUES_REPO/issues/comments/${url##*-}/pin" >/dev/null
  echo "✓ issue $1: plan posted and pinned"
}
