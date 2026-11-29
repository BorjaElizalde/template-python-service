import sys
from pathlib import Path

# The checks import each other by module name, as practices.sh runs them.
sys.path.insert(0, str(Path(__file__).parents[2] / "template/.claude/hooks/stack/practices"))
