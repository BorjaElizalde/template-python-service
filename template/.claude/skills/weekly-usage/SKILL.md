---
name: weekly-usage
description: Use when the owner asks how the usage, the weekly usage or the limits are going. Reads the numbers that /usage shows.
allowed-tools: Bash(bash:*)
---

Run `bash "${CLAUDE_SKILL_DIR}/scripts/usage.sh"`. The script opens a throwaway Claude session on
its own tmux socket, types `/usage`, prints the screen and closes the session. It sends no prompt,
so it costs no usage.

Answer with the weekly figures first: the percentage used and when it resets.
