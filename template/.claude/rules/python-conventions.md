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
- Every except outside `tests/` says why it earns its keep in a one-line comment, on the except
  line or directly above or below it: the failure that can really happen there and why handling
  it beats the boundary. If no such sentence holds, remove the except

## JSON from outside
- Outside `tests/`, JSON from another system, such as a web answer, goes straight into a Pydantic
  model that declares only the fields the code reads: `Order.model_validate(response.json())`.
  Nothing else reports a field name that the code spells wrong, or a field that the provider leaves
  out. An answer from another of our services takes a model too: it guards nothing, it gives the
  data a type
- The practices hook stops a new `.json()` that stands in no validator. It cannot see JSON read
  another way, such as `json.loads(response.text)`, or a client library that returns plain dicts.
  The rule holds there too

## Logging
- Boundary-only logging: log at the boundaries and in exception handlers. Not inside business
  logic, utilities, or hot paths
- Success is silent — don't log successful bulk operations or happy-path completions
- A log line fires per event an operator would act on (a request's outcome, a batch run, a
  failure), never per data item, and never for an outcome already saved in the database or
  returned to the caller
- Use async log methods (`await log.ainfo()`, `await log.aerror()`) in async code, sync methods in
  sync code

## Docstrings
- Outside-facing docstrings, for a reader outside the code, such as a CLI command's `--help`:
  write them for that reader, in one to three sentences: what it does for them, what to send, what
  comes back, and which errors come back. No internals (tables, sessions, transactions, internal
  steps, other modules, history)
- Functions, methods, classes and tests may have a docstring, at a very high bar: one or two
  sentences on why it exists or how a caller must use it (a contract to respect, a required order
  of calls, a side effect to expect), and only when a reader can't tell that from the code and the
  name. Nothing the code or the name already says. A contract callers must respect goes in the
  function's or class's docstring
- No docstring lists parameters, return values or exceptions (`Args:`, `Returns:`, `Raises:`,
  `:param`): the signature and its types already say that
- No module docstrings
- A docstring that fails its bar keeps only what passes it, as a docstring or a one-line comment
  where it applies. A body left empty gets `pass`, or `...` in a Protocol or abstract stub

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

## Module Imports
- Importing a module must not execute work: modules define and export, nothing runs
- Runtime assembly (building apps and servers, wiring middleware) goes in `build_*()` factories
  that only the composition roots, the main modules of the entry points, call
- Declarative registration stays module-level: Pydantic models, decorators, registries
