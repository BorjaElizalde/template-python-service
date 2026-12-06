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
the test and the failure it gave, or why no test can reproduce the bug.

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

Post it with `bash .claude/skills/task/scripts/task.sh plan <n> <file>`. A plan the issue already
has is the task's own, from an earlier session: go on from it. Each time the design changes, post
the plan with the same command: it holds the design as it stands, and no record of an earlier one.

Two agents review the task, and each gets the command that reads its issue,
`gh issue view <n> -R BorjaElizalde/template-python-service --json title,body,comments`.
A small change, a bug fix or a small extension, gets none of them. Judge that by what the change
does, not by its line count: a mirrored copy doubles the count, and a wide mechanical rename is
large but low risk.

Each reviewer posts its report as a comment, then returns it to you: `plan-reviewer` on the issue
and `code-reviewer` on the PR. Before you act on a review's findings, post your reply beside it.
Head it with the review's heading and `reply`, as in `## Plan review reply`, then give one line
per finding: what you do about it, or why you do nothing. Post the reply from a file with
`--body-file <file>`: the Bash guard reads a heredoc as part of the command, and blocks a git
command it finds there. A review that found nothing gets no reply.

Once the plan is posted, spawn the `plan-reviewer` agent on it. Take each design its report
presents unless a reason stands against it, and post the plan again. Then build: no person answers
a plan.

Open the PR with `/pull-request` once the work is done, and stop before the step that marks it
ready: it stays a draft, which nobody can merge, until the steps below end. The draft is the
finished work: build it as a PR that merges as it stands. "Who merges" below says when you start
these steps, and what you do once the PR is ready.

1. Spawn the `code-reviewer` agent. Fix each **Must change** finding, and each **Optional** one
   unless a reason stands against it, then push.
2. Pass `/gate`, then run `/pull-request` again, to its end.

### Who merges

The owner merges each PR into `develop`.

Once the draft is open, the task waits for the owner's word: a go-ahead, or what to change before
you go on. The owner types it here, or your orchestrator passes it on as the owner's. The prompt
that opens or resumes this session is not that word. Until that word comes, end each turn by
saying, as a statement and not a question, that the draft PR waits for the owner's word. The owner
can let a task through its draft in advance. The issue then quotes that word in "The owner's
decisions". Such a task does not wait. Make the changes the owner asked for, if any, then start
the steps above.

Once the PR is ready, stay with it until it merges: run
`bash .claude/skills/task/scripts/await-pr.sh <pr>` in the background, then say that the PR waits
for the owner's merge. The script ends, and Claude Code wakes this session, when the PR merges or
closes or a check on its head fails. A push to `develop` fails the `up-to-date` check of each PR
that lacks its commits.

- On a merged or closed PR, stop.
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
  keyword.
- The steps after the draft run only once, when the last piece's draft PR is open. Bring a branch
  of the stack up to date by a merge, never by a rebase.
- Just before the code review, merge the stack into the task's branch with git. Give each piece's
  PR the task's branch as its base and mark it ready, with `gh pr edit <pr> --base <task>` and
  `gh pr ready <pr>`. Then, on the task's branch, run `git merge <the top piece's branch>` and
  `git push`: GitHub marks each piece's PR as merged once its commits are on its base. Then open
  the task's PR from the task's branch, with one `Closes BorjaElizalde/template-python-service#<sub-issue>` line per
  piece, and go on from the code review.
