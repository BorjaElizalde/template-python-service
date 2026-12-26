---
name: status
description: Use when the owner asks for the status of the tasks, in words or with /task:status, and in the first reply after a session start in the main checkout. Runs the cleanup and the status, acts on each task that needs it, marks the tasks that need the owner, and answers with a table of one row per task, those that need the owner first.
allowed-tools: Bash(bash:*)
---

1. Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/task.sh" cleanup`, then
   `bash "${CLAUDE_PLUGIN_ROOT}/scripts/task.sh" status`. A finish that the cleanup refused for
   commits that no merged PR holds waits for your decision, as `/task:finish` says.
2. Read each task's issue with `gh issue view <n> -R BorjaElizalde/template-python-service --json title,body,comments`,
   for any `Owner steps` comment, and the last message of each session that is idle or waiting.
3. A line that ends in `needs attention` asks for a move. Make it by the first case that fits. A
   case that leaves the next move to the owner gives the task its mark:
   - a design task idle with questions for the owner, in its last message or sent to you: the
     owner answers them to you. Pass on with SendMessage what the owner answers, as the owner's,
     and never send the session back to work without it. 💬
   - idle, PR draft, and its last message says that the draft waits for the owner's word: the
     owner gives it to you. Pass on with SendMessage what the owner tells you, as the owner's, and
     never send the session back to work without it. 💬
   - PR closed: read in the PR and the issue why it was closed. Close the issue when its work is not
     wanted any more, or send the session back to work when it is. When neither says why, the owner
     decides. 💬
   - idle or busy, PR open and checks passed: review the PR; the owner merges it. 🟢
   - checks failed: send the session back to work with SendMessage, saying what failed.
   - idle or busy, PR open, gate not run, and every file the PR changes
     (`gh pr diff <n> --name-only`) is on the `Gate` workflow's `paths-ignore` list: no gate runs
     on this PR. Review it; the owner merges it. 🟢
   - idle or busy, PR open, gate not run, and `gh pr checks <n> --json name,bucket` gives the `gate`
     check the bucket `cancel`: the gate stopped, and no new run took its place. A gate that runs
     past its time limit does this. Send the session back with SendMessage to find out why, and to
     fix it.
   - idle or busy, PR open and gate not run: send the session back with SendMessage to mark the PR
     draft, then ready, which starts the gate on its head.
   - idle, PR draft: its review steps have not ended, and it marks the PR ready when they do.
     Send the session back to them with SendMessage.
   - idle, no PR: its last message holds a result to close the issue on, a blocker, or a
     question. Pick what to do. A decision that is the owner's to take: 💬
   - waiting: the owner answers it in its tmux window, `Issue #<n>`. 💬
   - no session: resume it with `/task:start <n>`.

   `Owner steps` the owner has not taken yet make the mark 💬.
4. Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/task.sh" mark <n> <mark>...` with each task you gave a
   mark, then `bash "${CLAUDE_PLUGIN_ROOT}/scripts/task.sh" reply`.
5. Reply in plain words: short sentences, the answer first, and no hashes, file paths or commands
   unless the owner needs one to act.
   - Open with the first line that `reply` printed.
   - Then the table that `reply` printed, in a code block.
   - Then one line for each task that needs the owner, in the table's order: what to do, with your
     pick, the `Owner steps` or what the session's last message asks, and the PR or issue link.
   - Then one line: how many backlog issues are ready, blocked and parked, then each task the
     cleanup finished since your last status reply, and each finish it refused, with why.
   - Then, when `status` printed that the main checkout lacks commits of `origin/develop`, one
     line: that the checkout is behind, and why.
   - End with the legend, the last line that `reply` printed.

   A reply the owner did not ask for, when no task needs them, is only that first line, then the
   line on the checkout when there is one.
