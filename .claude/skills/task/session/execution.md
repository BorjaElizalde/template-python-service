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

If the task ends in a PR, write a plan before you build. First work out the smallest design that
solves the problem in the issue and follows what the owner decided. The Design Philosophy tells you
how to question each thing that you want to add.

Then explain that design to the owner in a file, the way the writing rule in `.claude/rules/`
describes. They have read the issue, but they don't know the code. Start with what you are going to
do and why, because that is what they want to know first. Then tell them how you know that it will
work. After that, tell them what else you considered and why you decided against it, so that they
don't have to wonder whether you thought of it. End with what they will notice once it is merged,
and with anything they have to do themselves.

Before you plan a new module, a new dependency or a change to core infrastructure, research what
current tools and practice do for the problem, and link the sources that decided the design.

Decide in the plan how the solution reaches `develop`. One PR, with no sub-issue, is the rule, and
few solutions need more. Plan a stack of PRs only when one PR would be too large for a person to
review, by what it does and not by its line count, and the solution breaks into several PRs that
are each quite independent and that stack on each other. "A stack" below says what then changes.

Post it with `bash .claude/skills/task/scripts/task.sh plan <n> <file>`, which pins it on the issue.
A plan the issue already has is the task's own, from an earlier session: go on from the newest one.
Then build: no person answers a plan.

Once the work is done, pass `/gate`, then open the PR with `/pull-request`. "Who merges" below says
what you do next.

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
- When a comment makes you change the branch, pass `/gate`, then run `/pull-request` again. Then go
  on as "Who merges" says.

### Who merges

The owner merges each PR into `develop`.

Once the last piece's draft PR is open, a stack waits for the owner's word: a go-ahead, or what to
change before you go on. The owner types it here, or your orchestrator passes it on as the owner's.
The prompt that opens or resumes this session is not that word. Until that word comes, end each turn
by saying, as a statement and not a question, that the stack waits for the owner's word. Make the
changes the owner asked for, if any, then merge the stack as "A stack" below says.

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

A stack changes the steps above as follows. Below, `<n>` is the task's issue and `<task>` is its
branch.

- The plan names the pieces, each one PR that builds on the piece before it.
- Each piece gets a sub-issue of the task's issue, with
  `gh issue create -R BorjaElizalde/template-python-service --parent <n>`. It states no problem: its title names what
  the piece builds in at most 40 characters, and its body is the piece's entry in the plan.
- You build every piece in this worktree, on a branch named `<task>-<sub-issue>` that you create
  on the branch below it, which is the task's branch for the first piece. Push the task's branch
  first, with `git push -u origin HEAD`: it is the first PR's base. A piece's draft PR has the
  branch below as its base, and `Part of BorjaElizalde/template-python-service#<sub-issue>` in place of the closing
  keyword.
- Bring a branch of the stack up to date by a merge, never by a rebase.
- Merge the finished stack into the task's branch with git. Give each piece's PR the task's branch
  as its base and mark it ready, with `gh pr edit <pr> --base <task>` and `gh pr ready <pr>`. Then,
  on the task's branch, run `git merge <the top piece's branch>` and `git push`: GitHub marks each
  piece's PR as merged once its commits are on its base. Then open the task's PR from the task's
  branch, with one `Closes BorjaElizalde/template-python-service#<sub-issue>` line per piece.
