#!/usr/bin/env bash
# From the python-service template: change the template, not this copy.
# The python-service layer's practice checks, which the agentic practices guard runs on each Edit
# and Write: the edit as JSON on stdin, one JSON finding per line on stdout. --no-project keeps uv
# from finding and syncing the project, so the checks run before it has a .venv: uv runs the
# working directory's .venv when there is one, else a Python of 3.11 or later, the first with
# tomllib. -S leaves out the site module, so no installed package reaches the checks.
exec uv run --no-project --python '>=3.11' python -S "$(dirname "$0")/practices"
