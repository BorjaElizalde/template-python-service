#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# Prints what /usage shows: opens a throwaway Claude session on its own tmux socket, in the
# caller's folder, types /usage, prints the screen and closes the session. Sends no prompt.
set -uo pipefail
t() { tmux -L weekly-usage "$@"; }
screen() { t capture-pane -p -J 2>/dev/null; }
wait_for() { # wait_for <pattern> <seconds>: the screen shows the pattern within that many seconds
  local shown
  for _ in $(seq 1 "$2"); do
    shown=$(screen)
    [[ $shown =~ $1 ]] && return 0
    sleep 1
  done
  return 1
}

t kill-server 2>/dev/null
t new-session -d -x 150 -y 50 -c "$PWD" claude
wait_for 'shortcuts|❯' 40 || {
  echo "the session did not start:"
  screen
  t kill-server
  exit 1
}
sleep 2
t send-keys '/usage'
sleep 1
t send-keys Enter
wait_for 'Current week' 20
sleep 1
screen | grep -v '^\s*$' | sed '/contributing to your usage/,$d'
t kill-server
