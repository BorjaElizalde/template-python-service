#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# The issue of a task.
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

# plan <issue> <file>: posts the file as a comment and pins it. GitHub keeps one pinned comment per
# issue, so a new plan takes the pin off the one before. A comment's URL ends in the id the REST API
# knows it by.
plan() {
  local text url
  text=$(cd "$CALLER" && cat "$2")
  url=$(gh issue comment "$1" -R "$ISSUES_REPO" --body "$PLAN_HEADING"$'\n\n'"$text")
  gh api -X PUT "repos/$ISSUES_REPO/issues/comments/${url##*-}/pin" >/dev/null
  echo "✓ issue $1: plan posted and pinned"
}

label() {
  [ -n "$REPO_LABEL" ] || die "only a submodule of a parent that holds .claude/workspace.conf labels its issues"
  gh label create "$REPO_LABEL" -R "$ISSUES_REPO" --force --color c5def5 \
    --description "An issue for the $REPO_LABEL repository" >/dev/null
  gh issue edit "$1" -R "$ISSUES_REPO" --add-label "$REPO_LABEL" >/dev/null
}

# The project's PostToolUse hook runs this after each gh issue create that succeeds, with the hook's
# input on stdin. Claude Code also runs it after any Bash command it cannot split, whatever the
# command, so it reads the output only of a command that runs gh issue create. Each prints its
# issue's URL alone on its line. GitHub takes a repository's name in any case, and the same number
# in another repository is another issue.
on_issue_create() {
  local issues issue
  [ -n "$REPO_LABEL" ] || return 0
  issues=$(jq -r --arg repo "$ISSUES_REPO" 'select(.tool_input.command | test("\\bgh issue create\\b")) |
    .tool_response.stdout | capture("/\($repo)/issues/(?<number>[0-9]+)(?=\n|$)"; "gi").number')
  for issue in $issues; do
    label "$issue"
  done
  [ -z "$issues" ] || say_label_given "${issues//$'\n'/ }"
}

# say_label_given <issue numbers>: Claude Code reads a hook's output only as one JSON object, so one
# message names every issue.
say_label_given() {
  local message="The label $REPO_LABEL is now on what you created: $1. Only the $REPO_LABEL repository lists and starts an issue with that label."
  message+=" When the work of an issue is not that repository's alone, take the label off: gh issue edit $1 -R $ISSUES_REPO --remove-label $REPO_LABEL."
  message+=" The issue is then the parent repository's, whose task covers every repository."
  jq -n --arg message "$message" '{hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $message}}'
}
