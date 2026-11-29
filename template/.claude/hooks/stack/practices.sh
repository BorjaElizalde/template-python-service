#!/usr/bin/env bash
# From the python-service template: change the template, not this copy.
# The python-service layer's practice checks, which the agentic practices guard runs on each Edit
# and Write: the edit as JSON on stdin, one JSON finding per line on stdout. --no-project keeps uv
# off the project's .venv, so the checks run before it exists; 3.11 is the first Python with
# tomllib, and uv takes its newest managed one. -S skips the site module, which no check reads.
exec uv run --no-project --python '>=3.11' python -S "$(dirname "$0")/practices"
