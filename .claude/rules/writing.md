---
paths: ["**/.claude/**/*.{md,md.jinja}", "**/CLAUDE.md"]
---
[//]: # (From the agentic template: change the template, not this copy.)

# Writing

Language models tend to write dense text that makes it hard to read for humans. A 2026 study
compared model text with human text. The models put related words far apart, stacked nouns, picked
rare word pairs and gave things verbs that only people do. Each of these is known to make reading
harder. Agents here also tend to put several facts in one sentence, joined by "which", "whose" and
"that".

Text like that is hard work for the person on the other side. They open your issue, your plan or
your PR in between other things. They haven't seen the code you have just read, and they weren't
there while you worked it out. Still, they have to decide something from your text, such as whether
a problem is worth solving or whether a change can be merged.

So put extra care into it. Explain it as you would to a colleague when you want them to fully
understand what you have done. Before you start, think about how to write for them: what they
already know, and what they will ask first. Care for them in your writing.

**Go from what matters most to what matters least.** Start with the big picture: what this is
about, and why it matters. Somebody who stops after the first paragraph should already have the
point. Then go down step by step into how it works, and keep the small details for the end.

**Choose what to tell them.** Explaining something with care doesn't mean telling everything you
know about it. Ask of each thing whether the reader needs it to understand you or to decide, and
leave it out if they don't. Then give what is left the room it needs. There is no fixed length,
because a hard problem takes more words than an easy one.

**Say what a thing is before you say what is wrong with it.** "Renovate skips our `package.json`"
means nothing to somebody who has never heard of Renovate. "Renovate, the bot that opens a PR when a
new version comes out, skips our list of versions" does.

**Let each sentence follow from the one before it.** A row of short facts is easy to write and hard
to read, because the reader has to work out how they belong together. You already know how, so tell
them: this happens because of that, so we do this.

**Use the words you would say out loud.** Say "the plan on the task's issue", not "the task issue
plan". Say who does what, call a thing by the same name each time, and give the real number or name
when you have it. If there is something you haven't checked, say so.

## Practical details

GitHub shows every line end in an issue, a PR or a comment as a line break, so write each paragraph
and each list item there on one line. If the owner wrote a sentence in a file, leave it the way they
wrote it. And when you write instructions for other sessions, say each thing in one place only, in
the file of the step that needs it.
