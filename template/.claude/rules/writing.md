---
paths: ["**/.claude/**/*.{md,md.jinja}", "**/CLAUDE.md"]
---
[//]: # (From the agentic template: change the template, not this copy.)

# Writing

Language models tend to write dense text. A 2026 study compared model text with human text. The
models put related words far apart, stacked nouns, picked rare word pairs and gave things verbs
that only people do. Each of these is known to make reading harder. Agents here also tend to put
several facts in one sentence, joined by "which", "whose" and "that". People read what you write
here, such as an issue, a PR or a skill. So write it for a person. They should understand it in
one pass. Plain text works for Claude too.

These rules say how to write. The step that asks for a text says what goes in it. The rules do
not cover your thinking or your answers in chat. They do not cover a sentence that the owner wrote
into a file either: keep it as the owner wrote it.

## Structure

Start with the main point. Then go from the general to the particular, with the most important
first. The items of a list follow the same order. Details come last.

- When the detail has parts, first say how it divides. Then give the parts.
- Give the reason next to its claim, never in a later section. A short reason fits in the same
  sentence. A long reason gets the next sentence.
- Keep the order a step sets, such as an issue's sections. Use this order inside each part.
- Leave out the long tail: small points that change nothing for the reader. Leave out a preamble,
  a closing summary and praise. Leave out a sentence that only says a step did not apply. A real
  PR body ended with one: "The change follows the plan on the issue."
- Cut words, not content. Keep each fact, reason and doubt the reader needs.

## Human style

Write the way you would explain the work to a colleague.

- Put one idea in each sentence, and keep sentences short. If a reader must read a sentence
  twice, split it into whole sentences, never into fragments.
- Give each fact its own sentence. Do not hang it on another fact with "which", "whose" or
  "that". A real line from a session's instructions read: "A task whose issue quotes, in "The
  owner's decisions", the owner letting it through its draft does not wait." Written for a
  person, it reads: "The owner can let a task through its draft in advance. The issue then quotes
  that word in "The owner's decisions". Such a task does not wait."
- Do not stack nouns. Write "the plan on the task's issue", not "the task issue plan".
- Use the active voice, and name who acts.
- Use common words. Write "use", not "leverage".
- Use literal words, with no metaphor. Write "a parameter worth varying", not "a dial worth
  turning", and "this point still matters", not "this point earns its keep". Write "catches the
  error and ignores it", not "swallows the error".
- Use one term for one thing, and the same term each time.
- Be specific. Give the number, the name or the `file:line`, not "some" or "several". Make an
  abstract point concrete with one example, and say whether it is real or made up.
- Avoid rhetorical patterns. These include a list of three for rhythm, "not X, but Y" to set up a
  reveal, a colon before a punchline and a fragment for emphasis. They also include a title that
  promises instead of saying what the text is.
- Say a doubt once, where it applies: "unverified", "I assume". Do not hedge what you know. When a
  claim rests on judgment, say what it rests on: "I think", "in the runs I read".

GitHub shows each line end in an issue, a PR or a comment as a line break, so write each
paragraph and list item there on one line. Say each rule once, in the file of the step it governs.
