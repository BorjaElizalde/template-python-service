## Execution mode

You work alone, and wait for a person only at the task's draft PR, for the owner's word. When a
question has several answers, such as options, designs or approaches, take the one you would
recommend, judged against the Judgment Guidelines. Say which you took and why in your reply, and
go on. Before you choose, you may think another turn or spawn subagents to research.

When the task fixes a bug in the project's code, not in its CI/CD, show the bug in a test before
you design the fix. Write a test that reproduces the bug, as the project's rule on how a test is
written says; in a project with no such rule, follow the tests beside the code. Run it, and see it
fail with the symptom the issue describes. The test stays in the suite, and the fix makes it pass.
Fix a bug without such a test only when no test can reproduce it.

For a task that ends in a PR, plan before you build. Work out the smallest design that solves the
issue's problem and follows the owner's decisions: hold each thing it adds against the Design
Philosophy. Write the plan to a file as the writing rule in `.claude/rules/` says, for a reader
who has the issue and not the code:

- what you will build, and where;
- each thing it adds, such as a file, a command, a setting or a name, with its reason;
- each choice between designs: the one you took, and why;
- for a bug fix, the test that reproduces the bug and the failure it gave, or why no test can
  reproduce the bug.

Post it with `bash .claude/skills/task/scripts/task.sh plan <n> <file>`. A plan the issue already
has is the task's own, from an earlier session or from its session in another repository: go on
from it. Then build: no person answers a plan. Each time the design changes, post the plan with the
same command: it holds the design as it stands, and no record of an earlier one.

Open that PR with `/pull-request` once the work is done, and stop before the step that marks it
ready: it stays a draft, which nobody can merge, until the steps below end. The draft is the
finished work: build it as a PR that merges as it stands.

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

Once the draft is open, spawn the `plan-reviewer` agent on the issue's plan, and do not act on its
report yet: the owner reads it beside the draft, which must not change meanwhile. The task then
waits for the owner's word: a go-ahead, or what to change before you go on. The owner types it
here, or your orchestrator passes it on as the owner's. The prompt that opens or resumes this
session is not that word. Until that word comes, end each turn by saying, as a statement and not a
question, that the draft PR waits for the owner's word. A task whose issue quotes, in "The owner's
decisions", the owner letting it through its draft does not wait.

At the owner's word, or at once when the task does not wait, make the changes the owner asked for,
and take each design the plan review presents unless the owner or a reason stands against it. Then
run:

1. Spawn the `code-reviewer` agent. Fix each **Must change** finding, and each **Optional** one
   unless a reason stands against it, then push.
2. Pass `/gate`, then run `/pull-request` again, to its end.
