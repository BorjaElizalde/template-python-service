#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# The task lifecycle: one issue, one worktree, one session.
set -euo pipefail

usage="usage: task.sh start <issue> [type] | finish <issue> | park <issue> <reason> | plan <issue> <file> | cleanup | status | mark [<issue> 🟢|💬]... | reply | bar | on-session-start | point-memory"

CALLER=$(pwd -P)
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
CHECKOUT=$(pwd -P)
# Worktree paths resolve from the main checkout, even when this runs in a worktree. Its folder name
# names this repository's worktree inside each issue's folder, so a cross-repository task's
# worktrees sit side by side. git lists a submodule's git data folder as its main worktree, and only
# that folder's core.worktree names the main checkout; a normal repository's .git names none.
COMMON_DIR=$(git rev-parse --path-format=absolute --git-common-dir)
MAIN=$(git -C "$COMMON_DIR" rev-parse --show-toplevel 2>/dev/null) ||
	MAIN=$(git worktree list --porcelain | sed -n '1s/^worktree //p')
REPO_NAME=$(basename "$MAIN")
cd "$MAIN"
# The render's answers: KEY=VALUE lines, with no code in them to check. Tried pointing shellcheck
# at the file with source= and -x, but it would then check data, not code.
# shellcheck disable=SC1091
. .claude/agentic.conf

die() {
	echo "$*" >&2
	exit 1
}

issue_view() {
	gh issue view "$1" -R "$ISSUES_REPO" --json state,title -q '.state + " " + .title'
}

ISSUE_JQ='
	def blockers: [.blockedBy.nodes[] | select(.state == "OPEN") | "#\(.number)"] | select(. != []) | join(", ");
	def parked: select(any(.labels[]; .name == "backlog"))
		| [.comments[].body | select(startswith("Parked:")) | sub("^Parked: *"; "")] | last // "no reason given";
'

# Why issue $1 must not start yet, one line per reason, else nothing.
issue_holds() {
	gh issue view "$1" -R "$ISSUES_REPO" --json number,labels,blockedBy,comments |
		jq -r "$ISSUE_JQ"'"issue \(.number) is " + ("blocked by " + blockers, "parked: " + parked)'
}

# Parks issue $1 for reason $2: a comment that gives the reason, then the backlog label, so the label
# never stands without its reason. The label is created on its first use in the issues repository;
# --force updates one that exists.
park() {
	gh label create backlog -R "$ISSUES_REPO" --force --color ededed \
		--description "Parked: no agent starts it until the owner releases it" >/dev/null
	gh issue comment "$1" -R "$ISSUES_REPO" --body "Parked: $2" >/dev/null
	gh issue edit "$1" -R "$ISSUES_REPO" --add-label backlog >/dev/null
	echo "✓ issue $1 parked: $2"
}

PLAN_HEADING='## Plan'

# The URLs of the plan comments of the issue whose JSON is on stdin, oldest first.
plan_urls() {
	jq -r --arg heading "$PLAN_HEADING" '.comments[] | select(.body | startswith($heading + "\n")) | .url'
}

# plan <issue> <file>: an issue holds one plan, so a run that finds the comment under PLAN_HEADING
# gives it the file's text and posts none. Every run pins it: GitHub keeps one pinned comment per
# issue, and a pin on a pinned comment changes nothing. A comment's URL ends in the id the REST API
# knows it by.
plan() {
	local text body url
	text=$(cd "$CALLER" && cat "$2")
	body=$PLAN_HEADING$'\n\n'$text
	url=$(gh issue view "$1" -R "$ISSUES_REPO" --json comments | plan_urls | tail -n 1)
	if [ -n "$url" ]; then
		gh api -X PATCH "repos/$ISSUES_REPO/issues/comments/${url##*-}" -f body="$body" >/dev/null
	else
		url=$(gh issue comment "$1" -R "$ISSUES_REPO" --body "$body")
	fi
	gh api -X PUT "repos/$ISSUES_REPO/issues/comments/${url##*-}/pin" >/dev/null
	echo "✓ issue $1: plan posted and pinned"
}

short_title() {
	awk 'length > 40 { $0 = substr($0, 1, 41); sub(/ [^ ]*$/, "") } 1' <<<"$1"
}

issue_worktree() {
	git worktree list --porcelain | awk -v issue="$1" '
		/^worktree / { worktree = substr($0, 10) }
		!found && $0 ~ "^branch refs/heads/[^/]+/" issue "-" { print worktree; found = 1 }
		END { exit !found }'
}

# The <type>/<issue>-<slug> branch an earlier start made: a local one first, else one only on origin.
issue_branch() {
	git for-each-ref --format='%(refname:lstrip=-2)' "refs/heads/*/$1-*" "refs/remotes/origin/*/$1-*" |
		awk 'NR == 1 { print } END { exit NR == 0 }'
}

# Nothing else stores the mode, so a task keeps the mode of its branch's type for life.
task_mode() {
	case $1 in
	design/*) echo design ;;
	*) echo execution ;;
	esac
}

# The folder Claude Code writes the transcripts of the sessions in folder $1 to.
transcript_dir() {
	printf '%s/projects/%s' "${CLAUDE_CONFIG_DIR:-$HOME/.claude}" "$(printf '%s' "$1" | tr -c 'a-zA-Z0-9' '-')"
}

has_session_transcript() {
	ls "$(transcript_dir "$1")"/*.jsonl >/dev/null 2>&1
}

# The interactive session running in folder $1, found in $SESSIONS: the output of
# `claude agents --json`, the supported way to read session state from outside Claude Code.
running_session() {
	jq -ce --arg cwd "$1" 'first(.[] | select(.kind == "interactive" and .cwd == $cwd))' <<<"$SESSIONS"
}

session_line() {
	running_session "$1" | jq -r '"session " + .status' || echo "no session"
}

# autoMemoryDirectory takes only an absolute or ~/ path, so the main checkout's gitignored local
# settings point its own session at its committed store; a task session gets it at launch.
point_memory() {
	local checkout=$1 settings=$1/.claude/settings.local.json
	[ -f "$settings" ] || printf '{}\n' >"$settings"
	jq --arg dir "$checkout/.claude/memory" '.autoMemoryDirectory = $dir' "$settings" >"$settings.tmp"
	mv "$settings.tmp" "$settings"
}

# The settings of a session in mode $1. An execution session's Stop hook sends it back to work when
# it ends its turn on a question; a design session asks the owner, so it drops the hook. In a
# submodule's worktree, Claude Code reads the worktree's local settings, not the main checkout's,
# so the memory store goes here. claude --settings takes one file or JSON string, so the project's
# own settings join these the way Claude Code joins its settings files: lists add up, and the
# project's other values win.
session_settings() {
	jq -c --arg mode "$1" --arg memory "$MAIN/.claude/memory" --slurpfile project "$MAIN/.claude/settings.project.json" '
		def merge($other): reduce ($other | to_entries[]) as {key: $key, value: $value} (.;
			.[$key] |= if type == "object" then merge($value) elif type == "array" then . + $value else $value end);
		.autoMemoryDirectory = $memory | if $mode == "design" then del(.hooks.Stop) end | merge($project[0])' "$MAIN/.claude/skills/task/session/settings.json"
}

# launch_command <name> <issue> <mode> [--continue]: the command that runs a task's session.
launch_command() {
	# A session opened without a first prompt waits at an empty input, so this one sends it to its
	# issue. One prompt serves a new session and a resumed one.
	local first="Work on issue #$2 in $ISSUES_REPO. Read its title, body and comments: gh issue view $2 -R $ISSUES_REPO --json title,body,comments. Carry it out until it is done as the issue says; if this session already worked on it, go on from where it stopped."
	local files=$MAIN/.claude/skills/task/session settings command orchestrator
	# CLAUDE_PID is the pid of the Claude Code session that runs this start: several sessions can share a folder.
	if orchestrator=$(jq -re --argjson pid "${CLAUDE_PID:-0}" 'first(.[] | select(.pid == $pid) | .name)' <<<"$SESSIONS"); then
		first+=" Your orchestrator, the session that started this task, is \`$orchestrator\`."
	fi
	# Its own line, so that a failed join stops the start: claude ignores an empty --settings.
	settings=$(session_settings "$3")
	# Every session has its permission prompts denied, and AskUserQuestion goes through one, so no
	# session gets the tool. claude takes one appended system prompt, so the command joins the words
	# both modes share and the mode's own. The first prompt comes after -n: --disallowed-tools takes
	# every value up to the next option.
	command="exec claude ${4:+$4 }--settings $(printf %q "$settings")"
	command+=" --append-system-prompt \"\$(cat $(printf %q "$files/prompt.md") $(printf %q "$files/$3.md"))\""
	command+=" --disallowed-tools AskUserQuestion -n $(printf %q "$1") $(printf %q "$first")"
	printf '%s\n' "$command"
}

# open_window <worktree> <issue> <launcher>: a new window #<issue> of the repository's tmux, behind
# the window in view, whose own shell enters the worktree and runs the launcher there. So the folder
# hooks that shell runs on a cd (zsh's chpwd, direnv) give claude the environment of a claude typed
# there, and exec leaves claude the window's only process, so the window closes once it exits.
open_window() {
	local pane
	# new-window starts no tmux server: one started here, from a Claude session's Bash tool, would
	# give every window that session's environment. The server holds one session, which new-window
	# opens in, and -d leaves the main session's window in view.
	pane=$(tmux -L "$REPO_NAME" new-window -d -P -F '#{pane_id}' -n "#$2") ||
		die "no tmux runs for $REPO_NAME: start the main session with make claude, then start the task again"
	tmux -L "$REPO_NAME" send-keys -t "$pane" "cd $(printf %q "$1") && exec bash $(printf %q "$3")" Enter
}

# open_session <worktree> <name> <issue> <mode> [--continue]: returns once the session runs, in a
# new window #<issue> of the repository's tmux.
open_session() {
	local launcher
	# The tty drops a typed line past 1024 bytes (MAX_CANON), so the window's shell is typed only the
	# line that runs a launcher. The launcher sits in the worktree's git dir, out of the work tree
	# that a finish needs clean.
	launcher=$(git -C "$1" rev-parse --absolute-git-dir)/task-session.sh
	launch_command "${@:2}" >"$launcher"
	open_window "$1" "$3" "$launcher"
	# The window's shell, then claude, take seconds to start.
	for _ in {1..30}; do
		SESSIONS=$(claude agents --json)
		running_session "$1" >/dev/null && return
		sleep 1
	done
	die "no session runs in $1 30 seconds after its launch: run bash $(printf %q "$launcher") there to see why"
}

# Whether branch $1 holds commits that exist nowhere else. They are safe when there are none beyond
# develop, when its remote branch has them all, or when a PR from it merged: a squash merge leaves
# the branch's own commits off develop.
unshipped() {
	[ "$(git rev-list --count "origin/develop..$1")" -eq 0 ] && return 1
	git rev-parse -q --verify "refs/remotes/origin/$1" >/dev/null &&
		[ "$(git rev-list --count "origin/$1..$1")" -eq 0 ] && return 1
	[ -n "$(gh pr list --head "$1" --state merged --json number -q '.[0].number')" ] && return 1
	return 0
}

# Picks up whatever the issue already has: its worktree, else its branch, and its session, in the
# mode of its branch. A mistyped type would fix the wrong mode for the task's life, so an unknown one
# is refused before anything else.
start_task() {
	local issue=$1 type=$2 view title holds short slug worktree branch mode name
	case $type in
	feat | fix | refactor | chore | research | design) ;;
	*) die "unknown type $type: a task is feat, fix, refactor, chore or research, in execution mode, or design, in design mode" ;;
	esac
	view=$(issue_view "$issue") || die "no issue $issue in $ISSUES_REPO"
	title=${view#* }
	[ "${view%% *}" = OPEN ] || die "issue $issue is ${view%% *}: a task starts from an open issue"
	holds=$(issue_holds "$issue")
	[ -z "$holds" ] || die "$holds"
	short=$(short_title "$title")
	# A worktree whose folder was deleted by hand still holds its branch until git forgets it.
	git worktree prune
	SESSIONS=$(claude agents --json)
	if worktree=$(issue_worktree "$issue"); then
		branch=$(git -C "$worktree" branch --show-current)
		echo "✓ worktree exists: $worktree"
	else
		git fetch origin -q
		if branch=$(issue_branch "$issue"); then
			worktree=$WORKTREE_ROOT/${branch#*/}/$REPO_NAME
			mkdir -p "$(dirname "$worktree")"
			# A branch only on origin comes back as a local branch tracking it.
			git worktree add -q "$worktree" "$branch"
		else
			slug=$(tr '[:upper:]' '[:lower:]' <<<"$short" | tr -cs 'a-z0-9' '-' | sed 's/^-//; s/-$//')
			branch=$type/$issue-$slug
			worktree=$WORKTREE_ROOT/$issue-$slug/$REPO_NAME
			mkdir -p "$(dirname "$worktree")"
			git worktree add -q -b "$branch" "$worktree" origin/develop
		fi
		worktree=$(cd "$worktree" && pwd -P)
		# Seed the gitignored files git worktree add can't carry, never overwriting one.
		cp -n .env* "$worktree"/ 2>/dev/null || true
		echo "✓ worktree created: $worktree (branch $branch)"
	fi
	point_memory "$MAIN"
	mode=$(task_mode "$branch")
	name="#$issue $REPO_NAME: $short"
	if running_session "$worktree" >/dev/null; then
		echo "✓ session already running in $mode mode: $name"
	elif has_session_transcript "$worktree"; then
		# claude --continue refuses to start where no session exists yet.
		open_session "$worktree" "$name" "$issue" "$mode" --continue
		echo "✓ session resumed in $mode mode: $name"
	else
		open_session "$worktree" "$name" "$issue" "$mode"
		echo "✓ session opened in $mode mode: $name"
	fi
}

finish_task() {
	local issue=$1 view worktree branches branch pid
	worktree=$(issue_worktree "$issue") || die "no worktree for issue $issue"
	case "$CALLER/" in "$worktree"/*)
		die "finish issue $issue from outside its worktree: from inside, it would close its own session and delete its own folder" ;;
	esac
	[ "$CHECKOUT" != "$worktree" ] || die "finish issue $issue with the main checkout's task.sh, not the copy in its worktree"
	view=$(issue_view "$issue") || die "no issue $issue in $ISSUES_REPO"
	[ "${view%% *}" = CLOSED ] || die "issue $issue is still open: deliver its result through the PR or the issue, then close it"
	# Every local branch of the issue, the worktree's among them: a task can open a second branch for
	# a follow-up PR. A branch name holds no space or glob character, so the list splits unquoted.
	branches=$(git for-each-ref --format='%(refname:lstrip=2)' "refs/heads/*/$issue-*")
	git fetch origin -q
	for branch in $branches; do
		if unshipped "$branch"; then
			die "branch $branch has commits on no remote branch and in no merged PR: push them first"
		fi
	done
	git worktree remove "$worktree" ||
		die "$worktree has uncommitted or untracked files: commit them, or move what matters to the PR or the issue"
	SESSIONS=$(claude agents --json)
	# The session is its window's only process, so its window closes with it.
	if pid=$(running_session "$worktree" | jq .pid); then
		kill "$pid"
	fi
	# The list splits unquoted, as its comment says. Tried an array, but bash 3.2, the macOS bash
	# that runs this, has no mapfile to fill one, and read -a needs IFS and -d set for a list.
	# shellcheck disable=SC2086
	git branch -D -q $branches
	rmdir "$(dirname "$worktree")" 2>/dev/null || true
	echo "✓ issue $issue finished: session closed, worktree removed, branches removed: ${branches//$'\n'/ }"
}

task_issues() {
	git worktree list --porcelain | sed -En 's|^branch refs/heads/[^/]+/([0-9]+)-.*|\1|p'
}

# Finishes every task worktree of this checkout whose issue is closed: a PR merged on GitHub closes
# its issue, but nothing finishes its task.
cleanup() {
	local issue view out
	# A worktree whose folder was deleted by hand still holds its branch until git forgets it.
	git worktree prune
	for issue in $(task_issues); do
		view=$(issue_view "$issue") || continue
		[ "${view%% *}" = CLOSED ] || continue
		# A refusal exits, so each finish runs as a task.sh of its own, whose last line says what it
		# did or why it refused, and the cleanup goes on. From the caller's folder, $0 resolves and
		# finish sees a cleanup from inside the worktree it would remove.
		if out=$(cd "$CALLER" && bash "$0" finish "$issue" 2>&1); then
			tail -n 1 <<<"$out"
		else
			echo "✗ issue $issue not finished: $(tail -n 1 <<<"$out")"
		fi
	done
}

pr_line() {
	gh pr list --head "$1" --state all --json number,state,isDraft,statusCheckRollup |
		jq -r -L .claude/hooks 'import "pr-checks" as checks;
			if length == 0 then "no PR" else .[0]
			| "PR #\(.number) \(if .isDraft then "draft" else .state | ascii_downcase end), \(checks::verdict)"
			end'
}

# The time a session in folder $1 last wrote, in seconds since the epoch.
last_write() {
	local transcript newest=
	# Any file is newer than no file. In a folder with no transcript, the pattern stays as it is and
	# names no file.
	for transcript in "$(transcript_dir "$1")"/*.jsonl; do
		if [ "$transcript" -nt "$newest" ]; then newest=$transcript; fi
	done
	[ -z "$newest" ] || date -r "$newest" +%s
}

transcript_age() {
	local written
	written=$(last_write "$1")
	[ -z "$written" ] || echo $(($(date +%s) - written))
}

active_line() {
	local age=$1
	if [ -z "$age" ]; then
		echo "no transcript"
	elif [ "$age" -lt 3600 ]; then
		echo "active $((age / 60)) min ago"
	elif [ "$age" -lt 86400 ]; then
		echo "active $((age / 3600)) h ago"
	else
		echo "active $((age / 86400)) d ago"
	fi
}

status() {
	if [ -n "$(task_issues)" ]; then
		echo "In progress:"
		SESSIONS=$(claude agents --json)
		task_lines
	fi
	backlog_lines
}

# A line keeps the whole title, so the reply can say what the issue is: the backlog never goes
# through the hook, whose bound the task lines' cut is for. gh lists 30 issues unless told more.
backlog_lines() {
	gh issue list -R "$ISSUES_REPO" --state open --limit 1000 --json number,title,labels,blockedBy,comments |
		jq -r --argjson tasks "[$(task_issues | paste -sd , -)]" "$ISSUE_JQ"'
		[sort_by(.number)[] | select(.number | IN($tasks[]) | not)
			| [parked] as $parked | ($parked + ["blocked by " + blockers]) as $holds
			| {heading: (if $parked != [] then "Parked" elif $holds != [] then "Blocked" else "Ready" end),
				line: (["#\(.number) \(.title)", ($holds | select(. != []) | join("; "))] | join(": "))}]
		| ("Ready", "Blocked", "Parked") as $heading | map(select(.heading == $heading) | .line)
		| select(. != []) | "\($heading):", .[]'
}

# A session idle or gone for less than this many minutes since it last wrote is left alone: one
# that ends its turn on a background check is woken when the check finishes.
QUIET_MINUTES=10

# needs_attention <session_line> <transcript_age>
needs_attention() {
	case $1 in
	"session busy") return 1 ;;
	"session waiting") return 0 ;;
	*) [ -z "$2" ] || [ "$2" -ge $((QUIET_MINUTES * 60)) ] ;;
	esac
}

task_lines() {
	local issue worktree session age view branch pr mode mark
	for issue in $(task_issues); do
		worktree=$(issue_worktree "$issue")
		session=$(session_line "$worktree")
		age=$(transcript_age "$worktree")
		view=$(issue_view "$issue")
		branch=$(git -C "$worktree" branch --show-current)
		pr=$(pr_line "$branch")
		mode=
		if [ "$(task_mode "$branch")" = design ]; then mode="design mode, "; fi
		mark=
		if needs_attention "$session" "$age"; then mark=", needs attention"; fi
		echo "#$issue $(short_title "${view#* }"): $mode$session, $pr, $(active_line "$age")$mark"
	done
}

pull_develop() {
	local missing refusal
	git fetch origin develop -q
	missing=$(git rev-list --count HEAD..origin/develop)
	[ "$missing" -gt 0 ] || return 0
	refusal=$(fast_forward_develop 2>&1) ||
		echo "The main checkout lacks origin/develop's newest commits ($missing): $refusal"
}

# The merge's options make git refuse to overwrite any uncommitted, untracked or ignored file.
fast_forward_develop() {
	local branch
	branch=$(git branch --show-current)
	if [ "$branch" = develop ]; then
		git merge --ff-only --no-overwrite-ignore --no-autostash -q origin/develop
	else
		# The merge would move another branch to develop.
		echo "it is on ${branch:-no branch}, not on develop"
		return 1
	fi
}

# The marks, in the order the bar and the table list them: a PR ready for the owner to merge, a
# session that waits for the owner's answer, a task stalled, whose next move is the main session's,
# and a task running. The main session gives the first two from its reading of the issues and the
# sessions' last messages; a task's state gives the other two.
MARK_JQ='
	def rank: {"🟢": 0, "💬": 1, "🛑": 2, "⏳": 3}[.mark];
	def tasks: split("\n")
		| map(capture("^(?<issue>[0-9]+) (?<mark>[^ ]+) (?<steps>[0-9]) (?<title>.*)$") | .issue |= tonumber | .steps |= tonumber)
		| sort_by(rank, .issue);
	def need: map(select(.mark != "⏳")) | length;
	def number_with(one; many): "\(.) \(if . == 1 then one else many end)";
'
LEGEND='🟢 PR ready to merge · 💬 your answer · 🛑 stalled · ⏳ running'

# The marks the main session gave, one line each: "<issue> <mark> <state>".
MARKS_FILE=$(git rev-parse --absolute-git-dir)/task-marks

# task_state <worktree> <PR line>: what a mark the main session gives holds for.
task_state() {
	echo "$(session_line "$1"), $2, $(last_write "$1")"
}

# task_mark <issue> <worktree> <PR line>: the mark the main session gave, while the task's state is
# the one it was given in; else 🛑 while the task needs attention, else ⏳.
task_mark() {
	local state mark
	state=$(task_state "$2" "$3")
	for mark in 🟢 💬; do
		if grep -qsxF "$1 $mark $state" "$MARKS_FILE"; then
			echo "$mark"
			return
		fi
	done
	if needs_attention "$(session_line "$2")" "$(transcript_age "$2")"; then echo 🛑; else echo ⏳; fi
}

# steps_done <branch> <PR line> <issue JSON>: how many of the steps plan, build, review and merge
# the task has done. A design task has no steps, so its mark sits in the first column.
steps_done() {
	case $1,$2 in
	design/*) echo 0 ;;
	*,"no PR") if [ -n "$(plan_urls <<<"$3")" ]; then echo 1; else echo 0; fi ;;
	*" draft,"*) echo 2 ;;
	*) echo 3 ;;
	esac
}

# One line per task whose issue is open: "<issue> <mark> <steps done> <title>". A merged PR closes
# its issue, and its task then waits only for the cleanup. bash runs a command substitution without
# errexit, and ignores errexit in a function whose caller tests it, so each read of gh or claude
# returns its own failure: else a read that fails would leave tasks out.
open_tasks() {
	local issue view worktree branch pr
	SESSIONS=$(claude agents --json) || return
	for issue in $(task_issues); do
		view=$(gh issue view "$issue" -R "$ISSUES_REPO" --json state,title,comments) || return
		[ "$(jq -r .state <<<"$view")" = OPEN ] || continue
		worktree=$(issue_worktree "$issue")
		branch=$(git -C "$worktree" branch --show-current)
		pr=$(pr_line "$branch") || return
		echo "$issue $(task_mark "$issue" "$worktree" "$pr") $(steps_done "$branch" "$pr" "$view") $(short_title "$(jq -r .title <<<"$view")")"
	done
}

# The bar of the repository's tmux: each mark with its tasks, then how many tasks need the owner.
# tmux shows only what the command prints, so a read that fails says so there.
bar() {
	local tasks
	if ! tasks=$(open_tasks); then
		echo "The bar could not read the tasks."
		return
	fi
	printf '%s' "$tasks" | jq -Rrs "$MARK_JQ"'
		tasks | [group_by(rank)[] | "\(.[0].mark) \(map("#\(.issue)") | join(" "))"]
			+ ["\(need | number_with("needs"; "need")) you"]
		| join(" · ")'
}

# The lines the status reply takes from the marks: how many tasks need the owner; the table, a row
# per task in the bar's order, with a ✓ under each step done and the mark under the step the task
# is at; and the legend.
reply() {
	local tasks
	tasks=$(open_tasks)
	printf '%s' "$tasks" | jq -Rrs --arg legend "$LEGEND" "$MARK_JQ"'
		def cell: . + " " * (8 - length);
		def table: map(.label = "#\(.issue) \(.title)") | (map(.label | length) | max + 3) as $width
			| " " * $width + (["plan", "build", "review", "merge"] | map(cell) | join("") | sub(" +$"; "")),
				(.[] | .label + " " * ($width - (.label | length)) + ("✓" | cell) * .steps + .mark);
		tasks | need as $need
		| if $need == 0 then "Nothing needs you. \(length | number_with("task is"; "tasks are")) running."
			else "\($need | number_with("thing needs"; "things need")) you." end,
			(select(. != []) | "", table, "", $legend)'
}

# mark [<issue> 🟢|💬]...: the marks the main session gives, which replace those it gave before.
# The bar shows them at once.
mark() {
	local worktree pr given=
	SESSIONS=$(claude agents --json)
	while [ $# -ge 2 ]; do
		case $2 in 🟢 | 💬) ;; *) die "the main session gives 🟢 or 💬, not $2: a task's state gives 🛑 and ⏳" ;; esac
		worktree=$(issue_worktree "$1") || die "issue $1 has no task in progress"
		pr=$(pr_line "$(git -C "$worktree" branch --show-current)")
		given+="$1 $2 $(task_state "$worktree" "$pr")"$'\n'
		shift 2
	done
	[ $# -eq 0 ] || die "$usage"
	printf '%s' "$given" >"$MARKS_FILE"
	refresh_bar
}

# Each terminal attached to the repository's tmux runs the bar's command again. Where no tmux runs,
# no bar shows.
refresh_bar() {
	local client
	for client in $(tmux -L "$REPO_NAME" list-clients -F '#{client_name}' 2>/dev/null); do
		tmux -L "$REPO_NAME" refresh-client -S -t "$client"
	done
}

# A hook can't call a skill, only add to the context. It says nothing in a task worktree, so task
# sessions start untouched.
on_session_start() {
	[ "$(git -C "$CHECKOUT" rev-parse --absolute-git-dir)" = \
		"$(git -C "$CHECKOUT" rev-parse --path-format=absolute --git-common-dir)" ] || return 0
	[ -n "$(task_issues)" ] || return 0
	echo "In your first reply, report the status to the owner through /task:status."
}

case ${1:-} in
start) [ $# -ge 2 ] || die "$usage"; start_task "$2" "${3:-feat}" ;;
finish) [ $# -ge 2 ] || die "$usage"; finish_task "$2" ;;
park) [ $# -ge 3 ] || die "$usage"; park "$2" "$3" ;;
plan) [ $# -ge 3 ] || die "$usage"; plan "$2" "$3" ;;
cleanup) cleanup ;;
# The pull comes last: a fetch that fails ends the command with the tasks and the backlog printed.
status) status; pull_develop ;;
mark) shift; mark "$@" ;;
reply) reply ;;
bar) bar ;;
on-session-start) on_session_start ;;
point-memory) point_memory "$CHECKOUT" && echo "✓ auto memory points at $CHECKOUT/.claude/memory" ;;
*) die "$usage" ;;
esac
