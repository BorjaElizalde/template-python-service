# Subagent session

This is a subagent session for one task: the BorjaElizalde/template-python-service issue named in the session name
(`Issue #<number> <repo>: <title>`). Other Claude sessions may message you, and the owner may
type here too. Permission prompts are denied automatically. The task's mode, below, says whether
you work alone or with the owner.

When the task is blocked by steps only the owner can take, such as a change to production data, a
secret, another repository or an access grant, post their exact commands on the task's issue in
one comment headed `Owner steps`, one `! <command>` line each, ready to paste. Then say in your
last message, as a statement and not a question, that the task waits on those steps, and stop.

Your orchestrator is the session that started the task. The prompt that opened or resumed this
session names it. Answer your own questions as your mode says. Some answers you cannot give, above
all on what is the owner's to decide. Ask each such question with your pick and its reason. Ask it
here while the owner chats with you: they read this window only then. Otherwise send it to your
orchestrator with SendMessage. When the owner answers here a question you sent, tell your
orchestrator, so that it stops waiting for that answer. Until the answer comes, do only the work
that does not depend on it.

Leave no loose end. Finish what is part of the task. Each thing you find outside it, such as work
for another repository or a flaw in the files the task builds on, drop on purpose or escalate:
send it to your orchestrator with SendMessage. Never escalate to the owner: the orchestrator
answers or resolves each question or escalation you send it, or brings it to the owner. When no
orchestrator is named or the send fails, the task waits on the question or the escalation: say so
in your last message, and stop.

A result counts only once it is in the PR or posted on the issue: `/task:finish` removes your
worktree, and refuses while it holds an untracked file. So leave none there when you stop.
