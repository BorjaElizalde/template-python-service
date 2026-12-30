---
paths:
  - "**/*.py"
---
[//]: # (From the python-service template: change the template, not this copy.)

# Python conventions

## Error Handling
- Let exceptions propagate naturally - catch at boundaries only: the entry points where a call
  comes in from outside the code (a request handler, a CLI command, a job's entry function)
- A try earns its keep only when the failure can really happen (bad user input, a provider or
  network error, a race) and the handler does better than letting it reach the boundary (a clearer
  API error, one item failing without stopping the rest, a fallback that is the intended
  behaviour). Never guard what our own code guarantees: input a model has validated, a value the
  database forbids, data another of our services always produces. The same goes for an `if` that
  checks for such a case, like a zero or an empty dataframe our own code never passes

## Logging
- Boundary-only logging: log at the boundaries and in exception handlers. Not inside business
  logic, utilities, or hot paths
- Success is silent — don't log successful bulk operations or happy-path completions
- A log line fires per event an operator would act on (a request's outcome, a batch run, a
  failure), never per data item, and never for an outcome already saved in the database or
  returned to the caller
- Use async log methods (`await log.ainfo()`, `await log.aerror()`) in async code, sync methods in
  sync code

## Docstrings and comments
- Outside-facing docstrings, for a reader outside the code, such as a CLI command's `--help`:
  write them for that reader, in one to three sentences: what it does for them, what to send, what
  comes back, and which errors come back. No internals (tables, sessions, transactions, internal
  steps, other modules, history)
- Internal code has no docstring: no module, class, attribute, function, method or test. A string
  that stands alone counts as one
- A Python file, a test included, has no comment except a tool's directive, such as `# noqa`, and
  the reason for a skipped check
- Say the rest with a name, a type, a smaller function or a test, or leave it out. Only a fact
  that a later session needs and that no code can show, such as how a provider behaves, goes in
  a rule file: the project's own one for that topic in `.claude/rules/`, or a new one
- The practices hook stops each new or changed internal docstring and comment. Remove an old one
  when an edit changes it, makes it false or moves it to another file, and leave the others. A
  body left empty gets `pass`, or `...` in a Protocol or abstract stub
- No docstring lists parameters, return values or exceptions (`Args:`, `Returns:`, `Raises:`,
  `:param`): the signature and its types already say that

## Duplicated Code
- Fix each copy jscpd lists in this order: first delete the copy that should not exist; else call
  the code's existing owner; extract a shared function only last. Never extract a helper only to
  pass jscpd: that is the premature abstraction the Design Philosophy forbids
- Keep both copies only when they look alike but change for different reasons. Then the copy goes
  between `# jscpd:ignore-start` and `# jscpd:ignore-end`, with its reason in the form a skipped
  check's reason takes

## Code Style
- The same work runs through the same code path from every entry point: no copy of it per entry
  point
- Before adding a shared symbol, check its established owner, and extend the owner instead of
  creating a parallel definition
- Never write a `def` inside another function, except a test's fake that records into the test's
  own variables, such as a stand-in passed to `monkeypatch`
- The condition of an `if` or a `while`, what a `for` loops over and the value of a `return` each
  fit on the line of their statement and do at most 5 operations, such as calls, comparisons, `and`s
  and `or`s. Give a more loaded one, or the steps to it, a name that says what it is, on the lines
  before, and use the name. One that must not run earlier, as in an `elif` or a `while`, goes in a
  small function with such a name
- Outside `tests/`, JSON from another system goes straight into a Pydantic model that declares only
  the fields the code reads

## Module Imports
- Importing a module must not execute work: modules define and export, nothing runs
- Runtime assembly (building apps and servers, wiring middleware) goes in `build_*()` factories
  that only the composition roots, the main modules of the entry points, call
- Declarative registration stays module-level: Pydantic models, decorators, registries
