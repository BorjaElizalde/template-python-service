# From the python-service template: change the template, not this copy.
import json
import sys
from dataclasses import asdict
from pathlib import Path

from checks import findings
from practice import Edit, Stack

edit = json.load(sys.stdin)
answers = json.loads((Path(__file__).parent.parent / "stack.json").read_text())
for finding in findings(
    Edit(
        rel=edit["rel"],
        old=edit["old"],
        new=edit["new"],
        added=frozenset(line["at"] for line in edit["added"]),
        removed=edit["removed"],
    ),
    Stack(package=answers["package"], parts=frozenset(answers["parts"])),
):
    print(json.dumps(asdict(finding)))
