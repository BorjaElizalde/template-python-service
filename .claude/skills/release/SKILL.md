---
name: release
description: Use when `develop` is ready to ship to `main` — promotes it to `staging`, then to `main`, waiting on checks and merging each PR.
allowed-tools: Bash(bash:*), Bash(gh pr merge:*), Bash(gh api repos/{owner}/{repo}/git/refs -f ref=refs/heads/staging:*)
---

## Release context

- `staging` and `main` on GitHub: !`git ls-remote origin refs/heads/staging refs/heads/main`
- `develop` → `staging` pending: !`git fetch origin develop staging --quiet 2>/dev/null; git --no-pager log origin/staging..origin/develop --first-parent --oneline`
- `develop` → `staging` open PR: !`gh pr list --base staging --head develop --state open --json url --jq '.[].url'`
- `staging` → `main` pending: !`git fetch origin staging main --quiet 2>/dev/null; git --no-pager log origin/main..origin/staging --first-parent --oneline`
- `staging` → `main` open PR: !`gh pr list --base main --head staging --state open --json url --jq '.[].url'`

Every promotion PR carries the `branch-protection` check: it passes only a PR from the branch below
its base (`develop` into `staging`, `staging` into `main`). The project's checks don't run on a
promotion, whose code passed them before it reached its source branch: the gate shows as skipped
on the PR into `staging`, and no Gate run starts on the PR into `main`. The PR into `staging`
also shows `up-to-date`, the run that the last push to `develop` started to mark the PRs it left
behind. A failed `up-to-date` says nothing about a promotion, so it is no red and the wait script
passes it. Report it all the same: on the PR into `staging`, that marking run failed and needs a
re-run; on the PR into `main`, it is the verdict on a PR into `develop` that has the same head
commit.

Run every leg unattended for as long as everything is green: never pause to confirm a green step.
**Stop at the first red** — a failed or cancelled check, a merge that will not apply, a failed
deploy — and report what went red, its run URL, and which branches the release reached before it
stopped. Never continue past a red.

Every merge is `gh pr merge <pr> --merge`. Never squash, never rebase: a squash or rebase gives the
target commits the source never had, so the branches drift apart and the next promotion conflicts.

## 1. Pick the starting leg

No `staging` on GitHub → GitHub deleted it after the last release merged it into `main`. When
"Automatically delete head branches" is on, GitHub deletes the head branch of each merged PR,
unless a ruleset keeps the branch. Create `staging` at `main`'s commit from the first context line.
Run this command word for word, so that it runs without a prompt:
`gh api repos/{owner}/{repo}/git/refs -f ref=refs/heads/staging -f sha=<main's commit>`. Name the
creation in the closing report. The context's fetches failed without `staging`, so its pending
lists come from old refs. Fetch `develop`, `staging` and `main`, run the two pending `git log`
lines again, and pick the leg from their output.

Nothing pending on any leg → the release is already out; say so and stop. An empty earlier leg
with a later leg pending → an earlier release half-landed; resume at the first pending leg. An open
promotion PR for a leg → adopt it rather than opening a second.

## 2. Each leg in order, from `develop` to `main`

1. Fetch both branches and group the pending first-parent commits of `origin/<dst>..origin/<src>`
   into themes. Read each commit's PR (`gh pr view <n>`) for why it exists, and enough of the diff
   to say what it changes. A leg can span more than the previous merge when an earlier release
   stopped there.
2. `gh pr create --head <src> --base <dst>`, title at most 40 characters in the form
   `Release: <themes> to <dst>`, and a body a person can follow without the diffs open: first why
   these changes ship; then what each theme includes, in plain prose with its PR numbers. Leave out
   the checks and the merge method.
3. Run `bash "${CLAUDE_SKILL_DIR}/scripts/await-checks.sh" <pr>` in the background. Exit 3
   (`branch-protection` never registered) is a red.
4. Merge. After the last leg, read the merge commit:
   `gh pr view <pr> --json mergeCommit --jq .mergeCommit.oid`.

## 3. Deploy

The merge into `main` starts `Build`. Run
`bash "${CLAUDE_SKILL_DIR}/scripts/await-run.sh" Build <last-merge-sha>` in the background.

Either wait script may be cut short before it reaches a verdict; both resume, so start it again
rather than reading the truncated output as a result. Close with every PR URL, the check results,
and the deploy conclusion and URL.
