---
name: start
description: Use to start, open or resume the session of any task or subagent — a new task, or an existing issue with or without a worktree or a session. Finds or creates the issue, creates or reuses its worktree, and opens, resumes or brings forward its session. Also use to park, release or link an issue, and to plan a backlog.
allowed-tools: Bash(bash:*)
---

We use GitHub issues in BorjaElizalde/template-python-service to keep track of the work, and an issue is the smallest
piece of it. Each issue describes one problem. When somebody starts on that problem, the issue gets
its own agent, with its own session and its own worktree. That agent finds the solution, builds it
and opens the PR that closes the issue.

The steps below start that agent. They are the same for a new issue and for one that already has
some work done.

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

Two readers depend on your issue. The first is the owner, who reads it to decide whether the problem
is worth solving. The second is the agent that will solve it. It wasn't part of the conversation you
just had, so the issue is all it knows when it starts.

Write it for the owner, the way the writing rule in `.claude/rules/` explains. Tell them what the
thing is and what is wrong with it. Then tell them who that affects, what it costs them, and how you
know, for example from an error or a number you measured.

Describe the problem, and leave the solution to the agent. It will study the code and look for the
simplest design, and an issue that already proposes one makes it harder to find a better one. What
the owner has already decided is different, because the agent has to follow it. Quote that in the
owner's own words under the heading `## The owner's decisions`. Quote each decision once, and only
if it still holds.

Then think about what the agent can't find out by itself. It can read the code and search the web,
so you don't have to list files and lines for it. But it can't know what you learned when you tried
something, so write that down as well. The owner doesn't need it to decide, so put it at the very
end in a `<details>` block, which GitHub shows folded. Don't point to a file in a scratchpad, `/tmp`
or `/private/tmp`, because a restart deletes those files.

Give the issue a title of at most 40 characters, because the branch, the session and the status line
all show it. Let it name the problem and not the fix: "A restart wipes a task's input files", rather
than "Move task inputs out of /tmp".

When a solution is too large for one PR, the agent splits it and gives each part an issue of its
own. Those parts come from its plan, so they don't need any of this.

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
