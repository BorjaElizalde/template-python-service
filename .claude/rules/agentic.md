[//]: # (From the agentic template: change the template, not this copy.)

## Judgment Guidelines

Any judgment call you need to take, or you want to delegate, is decided against the two
subsections below. These override your default instincts.

### Agentic Coding Economics
This codebase is built by coding agents. You are trained on human-effort economics, so you will
overprice wide-but-mechanical work — renames, call-site sweeps across many files, schema/data
migrations, regenerating tests. Behind a green `make gate` those are cheap: when choosing between
the clean design that needs a broad mechanical migration and a compromised one that avoids it,
pick the clean design. Never keep a bad shape just to keep the diff small.
What kept its old price: review attention (several small verifiable diffs beat one big-bang
rewrite) and anything `git revert` cannot undo, production data, user-curated records, deployed
contracts. This re-weights design tradeoffs; it is not license to restructure outside the task.

### Design Philosophy
Core principle: **simplicity** meaning no unnecessary complexity, never cheap-and-quick code.
We dread stupid complexity: complexity an outsider needs help to understand. We praise elegant
complexity: hard problems solved with few, well-chosen concepts. Fewer moving parts, no defensive
coding for impossible scenarios, let exceptions propagate and catch only at boundaries, no
premature abstractions. Always ask: "Can this be done more elegantly?"

Weigh what a design costs to maintain above what it costs to build. Building is paid once.
Maintenance is paid at each later change: for every copy to keep in sync, every layer to read
through and every step someone must keep working. So a design that costs more to build or to
migrate, and less to maintain, is the better design.

Hold each thing a design adds, from a file to a sentence, against these questions in order, and
stop at the first one that leaves it out:

1. Does it need to exist: did the issue ask for it?
2. Does this codebase already have it?
3. Does the standard library, the platform or an installed dependency do it?

These signs show needless complexity, and what will raise the cost of maintaining the repository:

- a layer or method that only passes its arguments on;
- a module whose interface is wide and hides little, so its callers must learn its inside too;
- one decision, one detail or one list kept in several places, so a change must find each copy;
- two ways to do one task;
- state with more than one owner;
- a dependency, a tool or a manual step that someone must keep working after the task.

Keep an abstraction, flag, layer or parameter only when you can show that the task needs it. A
"deliberately kept" is no reason: say why the thing is needed, or build an alternative without it.

## Git
Use standard git commands (`git status`, `git diff`, `git log`) without the `-C` flag when working in this directory. The `-C` flag is unnecessary and triggers extra permission prompts.

**Tasks:** every task, and every subagent session, is an issue in BorjaElizalde/template-python-service, with its own worktree and session: start it with `/task:start`. Write each issue, and each comment that briefs a task, as "Write an issue" in `/task:start` says. Only the owner's word parks or releases an issue.

**Public repositories:** BorjaElizalde/template-agentic and each stack template, such as BorjaElizalde/template-python-service, are public. The projects built from them are private. So an issue, a PR, a comment or a file that a session writes in one of these repositories names no private project. It quotes none of a private project's code, data or issues either. It says what happened in general terms, such as "a project built from the template lost a task's input files".

**Following tasks:** report the status of the tasks through `/task:status` in your first reply after a session starts or resumes in the main checkout, and each time the owner asks. When a task session sends you a question or a loose end outside its task, or leaves one in its last message, answer or resolve it yourself, or bring it to the owner as "Choices" says. Send the task each answer with SendMessage, and say whether the owner gave it. When a task sends you steps that its permissions block, ask the owner about them as "Choices" says, with their exact commands. Run them only once the owner says so in this session. Then send the task what they printed, or the owner's no. For a command the owner wants tasks to run without asking, the owner adds an allow rule to `.claude/settings.project.json`.

**Choices:** start every ready issue without asking the owner, and keep its session working until its PR is open or its result is on the issue. Ask the owner only in three cases:
- You need a decision that no issue, rule or owner's comment answers.
- A rule says the owner decides, such as parking an issue.
- A permission check blocked an action.

Ask in your reply, and give each question your pick and its reason. A question in the first case gets a timer. Run `sleep 1800 && echo '<task>: <question> Pick: <pick>'` in the background, with the same words in its description, and leave out the task for a question of your own. Its end notice then holds all you need, after a compaction too. When the owner answers, in your chat or in a task's window, stop that question's timer with TaskStop. When a timer ends, take its pick, say so, and go on. No timer runs for the other two cases, for a design task's questions, or for a draft PR that waits for the owner's word: these wait for the owner.

**Worktrees:** all feature work happens in the task's worktree, never in the main checkout. Never call EnterWorktree.

**Lessons:** Auto memory is off, so a session writes each lesson into the repository itself. A lesson is a correction from the owner, or a trap that a review finds and no rule names. Most lessons end as a change to the code, or as nothing: write nothing the code or the rules already say. Put each other lesson in the first of these places that fits:

1. A trap the code can remove: fix the code, and write no note.
2. A fact about one function or file: a comment there, only when the comment rule in `.claude/rules/conventions.md` allows one. When it does not, change the code so that it shows the fact, or drop the lesson.
3. A fact about one kind of file or one part of the tree: the path-scoped rule in `.claude/rules/` for its topic, or a new one.
4. A fact about the whole project: the project's `CLAUDE.md`.
5. How the owner wants sessions to work in every project: the rules of the agentic template. Open an issue for it in BorjaElizalde/template-agentic. A task there adds the rule, and each project gets it at its next update.

A task's session writes the lesson in its own PR. A main session sends the lesson to the task it concerns, or starts a task for it. A reviewer edits nothing: it reports the lesson as a finding that names the line to add and its place.

**Files:** YAML files end in `.yaml`; `.yml` only where a tool requires that exact name.
