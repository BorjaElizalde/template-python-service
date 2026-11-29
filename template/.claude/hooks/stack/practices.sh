#!/usr/bin/env bash
# From the python-service template: change the template, not this copy.
# The python-service layer's practice checks, which the agentic practices guard runs on each Edit
# and Write: the edit as JSON on stdin, one JSON finding per line on stdout. They run on the Python
# that the project's requires-python names. --no-project keeps uv from reading and syncing the
# project, so the checks run before it has a .venv and while pyproject.toml holds conflict markers:
# uv runs the working directory's .venv when its Python matches, else another that does. -S leaves
# out the site module, so no installed package reaches the checks.
HERE="$(dirname "$0")"
PYTHON="$(awk -F"[\"']" '/^requires-python *=/ { print $2; exit }' "$HERE/../../../pyproject.toml")"
exec uv run --no-project --python "$PYTHON" python -S "$HERE/practices/main.py"
