---
name: finish
description: Use when a task is done — closes its issue once the result is delivered, closes its session, and removes its worktree and branches. With no task named, finishes every task whose issue is closed.
allowed-tools: Bash(gh issue close:*), Bash(bash:*)
---

Run this from the main checkout's session, never from the task's own session: it closes that
session and deletes its folder.

Given no issue number, run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/task.sh" cleanup` in place of the
steps below, and return what it finished and each refusal.

1. Read the issue with `gh issue view <n> -R BorjaElizalde/template-python-service --json state,title,comments` and its
   PRs with `gh pr list --state all --search "BorjaElizalde/template-python-service#<n>"`.
2. An open issue closes only once its result is delivered: a merged PR that names it, or, for a
   task with nothing to build, a result comment on the issue. Close it with
   `gh issue close <n> -R BorjaElizalde/template-python-service`. When the result is not delivered, stop and say what
   is missing.
3. Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/task.sh" finish <n>`. On a refusal, report it and
   stop: never remove a worktree or a branch by hand, and leave moving the work to the task's own
   session.
4. A refusal for commits that no merged PR holds waits for a decision. The task's session or you
   take it. Ask the session about the commits when it runs. Keep them, and the session opens a PR
   for them. Or drop them: run the finish again with `--force` after `<n>`. `--force` skips only
   the check of the commits. git then prints the last commit of each branch it deletes. Report
   each one: `git branch <branch> <commit>` brings it back until git's garbage collection prunes
   it. That can happen as soon as two weeks after the commit was made.
5. Return what was closed and removed.
