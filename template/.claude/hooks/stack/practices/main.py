# From the python-service template: change the template, not this copy.
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import TypedDict

from checks import findings
from practice import Edit, Stack


class AddedLine(TypedDict):
    line: str
    at: int


# The edit as the agentic guard hands it over.
class GuardEdit(TypedDict):
    rel: str
    old: list[str]
    new: list[str]
    added: list[AddedLine]
    removed: list[str]


class Answers(TypedDict):
    package: str
    parts: list[str]


payload: GuardEdit = json.load(sys.stdin)
answers: Answers = json.loads((Path(__file__).parent.parent / "stack.json").read_text())
edit = Edit(
    rel=payload["rel"],
    old=payload["old"],
    new=payload["new"],
    added_at=frozenset(line["at"] for line in payload["added"]),
    removed=payload["removed"],
)
for finding in findings(edit, Stack(package=answers["package"], parts=frozenset(answers["parts"]))):
    print(json.dumps(asdict(finding)))
