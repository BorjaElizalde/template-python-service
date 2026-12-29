---
name: gate
description: Use when a change must pass its local checks, or a current-session green gate may still apply.
---

## Gate

1. Run `bash "${CLAUDE_SKILL_DIR}/scripts/run-gate.sh" --fingerprint`.
2. Reuse a successful `/gate` result only when it is in the current session and its
   fingerprint exactly matches. Report the reuse.
3. Otherwise run the tests that cover what the branch changes, and no others: CI runs them all on
   the PR. When they pass, run `bash "${CLAUDE_SKILL_DIR}/scripts/run-gate.sh"`.
