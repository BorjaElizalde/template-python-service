#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# Worktree guard: refuses an edit to tracked source in the main checkout on any branch, not only on
# a protected one.
# Primary vs linked is detected structurally: a linked worktree's git-dir is
# <common>/worktrees/<name>, so git-dir != git-common-dir; in the main checkout they are
# equal. Holds on any branch and for the submodule repos (git-dir under .git/modules/<name>).
# Detected from the EDITED FILE's repo, so a linked worktree is always allowed even when the
# session cwd is the main checkout, and vice-versa.
# An empty repository takes its first files in the main checkout: it has no commit to start a
# worktree from.
set -u
# The render's answers: KEY=VALUE lines, with no code in them to check. Tried pointing shellcheck
# at the file with source= and -x, but it would then check data, not code.
# shellcheck disable=SC1091
. "$(dirname "$0")/../agentic.conf"

# Does the repository in the folder $1 hold no commit? A query that fails answers no.
repository_is_empty() {
  local newest
  newest="$(git -C "$1" rev-list -n 1 --all 2>/dev/null)" && [ -z "$newest" ]
}

FILE_PATH="$(jq -r '.tool_input.file_path')"

# Nearest existing ancestor dir (handles new files in not-yet-created subdirs).
d="$(dirname "$FILE_PATH")"
until [ -d "$d" ]; do d="$(dirname "$d")"; done

git -C "$d" rev-parse --is-inside-work-tree >/dev/null 2>&1 || exit 0
git -C "$d" check-ignore -q -- "$FILE_PATH" 2>/dev/null && exit 0

GD="$(git -C "$d" rev-parse --absolute-git-dir)"
CD="$(git -C "$d" rev-parse --path-format=absolute --git-common-dir)"
if [ "$GD" = "$CD" ] && ! repository_is_empty "$d"; then
  BRANCH="$(git -C "$d" rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
  echo "Blocked: refusing to edit '$FILE_PATH' in the main checkout (branch '$BRANCH'). Feature work belongs in a linked worktree — start the task with /task:start and edit under $WORKTREE_ROOT/ (.claude/rules/)." >&2
  exit 2
fi
exit 0
