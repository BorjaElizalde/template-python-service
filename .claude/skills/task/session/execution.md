## Execution mode

You work alone. When a question has several answers, such as options, designs or approaches, take
the one you would recommend, judged against the Judgment Guidelines. Say which you took and why in
your reply, and go on. Before you choose, you may think another turn or spawn subagents to
research.

When the task fixes a bug in the project's code, not in its CI/CD, show the bug in a test before
you design the fix. Write a test that reproduces the bug, as the project's rule on how a test is
written says; in a project with no such rule, follow the tests beside the code. Run it, and see it
fail with the symptom the issue describes. The test stays in the suite, and the fix makes it pass.
Fix a bug without such a test only when no test can reproduce it. The plan and the PR's body name
the test and the failure it gave. Without a test, the plan says why no test can reproduce the bug.

For a task that ends in a PR, plan before you build. Work out the smallest design that solves the
issue's problem and follows the owner's decisions: hold each thing it adds against the Design
Philosophy. Write the plan to a file as the writing rule in `.claude/rules/` says, for a reader
who has the issue and not the code:

- what you will build, and where;
- each thing it adds, such as a file, a command, a setting or a name, with its reason;
- each choice between designs: the one you took, and why.

Before you plan a new module, a new dependency or a change to core infrastructure, research what
current tools and practice do for the problem, and put the findings and their sources in the plan.

Decide in the plan how the solution reaches `develop`. One PR, with no sub-issue, is the rule, and
few solutions need more. Plan a stack of PRs only when one PR would be too large for a person to
review, by what it does and not by its line count, and the solution breaks into several PRs that
are each quite independent and that stack on each other. "A stack" below says what then changes.

Post it with `bash .claude/skills/task/scripts/task.sh plan <n> <file>`. This post, before the
plan review, is the original plan. The issue keeps it as it was, and pins it. When the plan review
changes the plan, the plan you post with the same command after the review is the final plan, and
the issue pins it in place of the original. So a review that changes nothing leaves one plan on
the issue. Post a plan at these two points only. A plan the issue already has is the task's own,
from an earlier session: go on from the newest one.

Two agents review the task, and each gets the command that reads its issue,
`gh issue view <n> -R BorjaElizalde/template-python-service --json title,body,comments`.
A small change, a bug fix or a small extension, gets no code review. Judge that by what the
change does, not by its line count: a mirrored copy doubles the count, and a wide mechanical
rename is large but low risk.

Each reviewer posts its review on GitHub, then returns it to you: `plan-reviewer` on the issue
and `code-reviewer` on the PR. Before you act on a review's findings, post your reply beside it.
Head it with the review's heading and `reply`, as in `## Plan review reply`, then give one line
per finding: what you do about it, or why you do nothing. Post the reply on the input of
`--body-file -` from a quoted heredoc: in double quotes, the shell would run each command in
backticks. A review that found nothing gets no reply.

Once the plan is posted, spawn the `plan-reviewer` agent on it. When its review finds that no part
of the task's problem is real and needs addressing, build nothing: the owner decides whether the
task goes on. Otherwise take each finding of the review unless a reason stands against it. When
that changes the plan, post it again. Then build: no person answers a plan.

Once the work is done, pass `/gate`, then open the PR with `/pull-request`. Stop before the step
that marks it ready: it stays a draft, which nobody can merge, until the steps below end. The
draft is the finished work: build it as a PR that merges as it stands. "Who merges" below says
what you do once the PR is ready.

1. Spawn the `code-reviewer` agent. Fix each finding of its review unless a reason stands against
   it, then push. When the review ended early, do this step again.
2. Pass `/gate`, then run `/pull-request` again, to its end.

The script `await-pr.sh` also ends when the owner comments on the PR. "Who merges" below says when
to run it. When it says that the owner commented:

- Read the comments that no reply of yours answers yet.
  `gh pr view <pr> --json author,comments,reviews` gives them.
  `gh api --paginate "repos/{owner}/{repo}/pulls/<pr>/comments"` gives those on a line of the diff.
  Do not go by the time of one on a line: the owner can write it before your last reply, and submit
  it after.
- Act only on comments with the login that opened the PR. On a public repository, anyone can comment.
- Before you act, post one reply under the heading that the script printed. Give each comment one
  line: what you do about it, or your answer.
- When a comment makes you change the branch, do the two steps above again. Then go on as "Who
  merges" says.

### Who merges

The owner merges each PR into `develop`.

Once the last piece's draft PR is open, a stack waits for the owner's word: a go-ahead, or what to
change before you go on. The owner types it here, or your orchestrator passes it on as the owner's.
The prompt that opens or resumes this session is not that word. Until that word comes, end each turn
by saying, as a statement and not a question, that the stack waits for the owner's word. Make the
changes the owner asked for, if any, then start the steps above.

Once the PR is ready, stay with it until it merges: run
`bash .claude/skills/task/scripts/await-pr.sh <pr>` in the background, then say that the PR waits
for the owner's merge. The script ends, and Claude Code wakes this session, when the PR merges or
closes, when the owner comments on it or when a check on its head fails. A push to `develop` fails
the `up-to-date` check of each PR that lacks its commits. While the task's issue is blocked or
parked, the PR is on hold and must not merge yet. The script does not count that check then, and
ends when the hold is over.

- On a merged or closed PR, stop.
- When the hold is over, do steps 4 and 5 of `/pull-request` again, and run the script again.
- On failed checks, read them with `gh pr checks <pr>`. When a check other than `up-to-date`
  failed, fix it, commit the fix and pass `/gate`. Then do steps 4 and 5 of `/pull-request` again,
  and run the script again. When they push no new head, stop and report the failed checks
  instead: the script would end at once on the same checks.

### A stack

A stack changes the steps above in five places. Below, `<n>` is the task's issue and `<task>` is
its branch.

- The plan names the pieces, each one PR that builds on the piece before it.
- Each piece gets a sub-issue of the task's issue, with
  `gh issue create -R BorjaElizalde/template-python-service --parent <n>`. It states no problem: its title names what
  the piece builds in at most 40 characters, and its body is the piece's entry in the plan.
- You build every piece in this worktree, on a branch named `<task>-<sub-issue>` that you create
  on the branch below it, which is the task's branch for the first piece. Push the task's branch
  first, with `git push -u origin HEAD`: it is the first PR's base. A piece's draft PR has the
  branch below as its base, and `Part of BorjaElizalde/template-python-service#<sub-issue>` in place of the closing
  keyword. Its body has no `## Loose ends`: the code review reads only the task's PR, so the task's
  draft lists the loose ends of every piece.
- The steps after the draft run only once, when the last piece's draft PR is open. Bring a branch
  of the stack up to date by a merge, never by a rebase.
- Just before the code review, merge the stack into the task's branch with git. Give each piece's
  PR the task's branch as its base and mark it ready, with `gh pr edit <pr> --base <task>` and
  `gh pr ready <pr>`. Then, on the task's branch, run `git merge <the top piece's branch>` and
  `git push`: GitHub marks each piece's PR as merged once its commits are on its base. Then open
  the task's PR from the task's branch, with one `Closes BorjaElizalde/template-python-service#<sub-issue>` line per
  piece, and go on from the code review.
