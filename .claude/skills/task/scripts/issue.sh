#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# The issue of a task: task.sh park, plan, label and on-issue-create.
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

# Gives issue $1 this workspace repository's label, so that this repository's backlog lists it. The
# label is created on its first use, as park creates its own.
label() {
  [ -n "$REPO_LABEL" ] || die "only a submodule of a parent that holds .claude/workspace.conf labels its issues"
  gh label create "$REPO_LABEL" -R "$ISSUES_REPO" --force --color c5def5 \
    --description "An issue for the $REPO_LABEL repository" >/dev/null
  gh issue edit "$1" -R "$ISSUES_REPO" --add-label "$REPO_LABEL" >/dev/null
}

# The project's PostToolUse hook runs this after each gh issue create that succeeds, with the hook's
# input on stdin. In a workspace, each new issue gets this repository's label. Claude Code also runs
# it after any Bash command it cannot split, whatever the command, so it reads the output only of a
# command that runs gh issue create. Each prints its issue's URL alone on its line. GitHub takes a
# repository's name in any case, and the same number in another repository is another issue.
on_issue_create() {
  local issues issue
  [ -n "$REPO_LABEL" ] || return 0
  issues=$(jq -r --arg repo "$ISSUES_REPO" 'select(.tool_input.command | test("\\bgh issue create\\b")) |
    .tool_response.stdout | capture("/\($repo)/issues/(?<number>[0-9]+)(?=\n|$)"; "gi").number')
  for issue in $issues; do
    label "$issue"
  done
}
