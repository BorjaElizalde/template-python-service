---
name: start
description: Use to start, open or resume the session of any task or subagent — a new task, or an existing issue with or without a worktree or a session. Finds or creates the issue, creates or reuses its worktree, and opens, resumes or brings forward its session. Also use to park, release or link an issue, and to plan a backlog.
allowed-tools: Bash(bash:*)
---

Every subagent session belongs to one issue in BorjaElizalde/template-python-service and works in its own worktree.
The same steps start a new task and pick up an existing one.

1. Find the issue. Given a number, use it. Otherwise search the open issues with
   `gh issue list -R BorjaElizalde/template-python-service --state open --search "<keywords>"` and reuse one that
   covers the task. Otherwise create one with `gh issue create -R BorjaElizalde/template-python-service`, written as
   "Write an issue" below says. On an existing issue, add what was settled since as a comment,
   written the same way.
2. Pick the branch type. It is the task's mode, for the task's life:
   - **Execution**, the default: `feat`, `fix`, `refactor` or `chore`. Its session works alone.
   - **Design**: `design`, only when the owner asks to work the task out together ("with me",
     "let's design", "let's discuss"), never on your own guess. Its session asks the owner
     what is the owner's to decide: in its window while the owner chats there, else through you.
     Then it builds what they decided itself, as an execution task does: it holds the context of
     the discussion.

   The type names a new branch only: an issue that has a branch keeps it, and its mode. To talk
   an execution task through, the owner uses its PR.
3. Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/task.sh" start <n> <type> --model <model>` at each
   start and resume, with your own model ID, as your system prompt names it, for `<model>`. The
   task's session and its agents then run on your model. Without `--model`, the session takes the
   model of the owner's user settings, which can stop at a limit that yours has not reached. Add
   `--chrome` when the task's work needs a browser; a running session gets it only at its next
   resume. Its session then works in Claude in Chrome only on the sites that a
   `ClaudeInChromeDomain(<host>)` rule allows. On a refusal, tell the owner why, and start nothing
   in its place. A session that was already running gets no prompt: send it what changed with
   SendMessage.
4. Return the issue URL and what the script printed. Then report the status through
   `/task:status`.

## Write an issue

An issue states the problem; the task that starts from it decides what solves the problem, finds
the solution and, before it builds, posts its plan as the issue's pinned comment, headed `Plan`;
the PR that closes the issue states the solution. A reader who has only the issue must see why the
work exists and whether it is worth doing. The session reads it to find the simplest design, and
to find its way back when a design fails: a problem leaves it free to do both, where a prescribed
solution ties it to one design.

So an issue holds no part of a solution and no outcome that the result must meet: no design, no
change to make, no option tried and no advice on how to build it. The owner's decisions are the
one exception.

A piece of a task's stack is no such issue: it is a sub-issue that holds part of the task's plan,
and the task's own session writes it.

The title names the problem in a few words and at most 40 characters, so that the task's branch,
session and status line show it whole, and leaves the description to the body: "A restart wipes a
task's input files", not the step "Move task inputs out of /tmp".

The body opens with the first part below. The other two follow, in this order, only when there is
something to put in them:

```markdown
## Problem
What is wrong or missing today, whom it costs and how, and the evidence: `file:line`, an issue,
an error, a number, the owner's words quoted.

## The owner's decisions
Only what the owner decided, quoted in the owner's words, which the session follows.

## Findings
What an earlier discussion found out about the problem, so the session does not find it again.
```

The issue is the session's whole brief: it sees nothing of the conversation that started it, so
every decision the owner took and every finding goes in the body. Never point a task at a
scratchpad, `/tmp` or `/private/tmp` path: a restart wipes them, and a consumer project lost a
task's input files that way. What a task needs goes in the issue, or the task rebuilds it.

Write an issue, or a comment written the same way, as the writing rule in `.claude/rules/` says.

## Issues that must wait

No agent starts an issue that is blocked or parked. GitHub holds both facts:

- **Blocked:** a "blocked by" link to an open issue. The link is the reason, and it clears itself
  when the blocker closes. Add one with
  `gh issue edit <n> -R BorjaElizalde/template-python-service --add-blocked-by <m>`, or with `--blocked-by <m>` on
  `gh issue create`; `--remove-blocked-by <m>` removes one.
- **Parked:** the `backlog` label, with a comment that starts with `Parked:` and gives the reason.
  Only the owner's word parks or releases an issue. Park it with
  `bash "${CLAUDE_PLUGIN_ROOT}/scripts/task.sh" park <n> "<reason>"`, which posts the comment,
  then adds the label, which it creates where it does not exist yet. Release it with
  `gh issue edit <n> -R BorjaElizalde/template-python-service --remove-label backlog`.

Both also put a task in progress on hold. Use a "blocked by" link when the owner decides that a
finished PR must merge after another task. `/task:status` then shows the task as on hold, and its
session leaves the PR as it is. The hold ends with the link's blocker or with the label.

## Plan a backlog

When the owner says "plan X", start a `chore` task for it, whose session works alone. When the
owner says "plan X with me", start a `design` task, whose session works the plan out with them.
Either issue's body asks its session to:

1. study the code and the open issues;
2. create one issue per problem, written as "Write an issue" in `/task:start` says, and none for
   a part of a solution: the task that takes a problem plans its solution, and cuts it into
   several PRs itself when one PR cannot hold it;
3. put them in order, creating each one `--blocked-by` the issues it waits for;
4. park each one with
   `bash .claude/skills/task/scripts/task.sh park <n> "planned in #<this issue>, waits for the owner's review"`;
5. post, as its result, a comment on this issue that lists them in order.

A `chore` session never waits for the owner, who corrects its plan afterwards. Either way, the
owner tells the main session which issues to release.
