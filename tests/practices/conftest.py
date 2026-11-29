# The suite of the python-service practice checks. Run: uvx --python 3.11 pytest tests/practices
# pytest loads this file before the tests, so the checks' folder is on the path when a test imports
# them: the checks import each other by module name, as practices.sh runs them.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "template/.claude/hooks/stack/practices"))
