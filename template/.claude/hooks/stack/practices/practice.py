# From the python-service template: change the template, not this copy.
import re
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Edit:
    rel: str
    old: list[str]
    new: list[str]
    # The index in new of each line the edit adds: a set difference on trimmed lines, not a diff, so
    # a line that only moves or changes indentation is never judged again.
    added: frozenset[int]
    removed: list[str]


@dataclass(frozen=True)
class Stack:
    package: str
    parts: frozenset[str]


@dataclass(frozen=True)
class Finding:
    level: Literal["stop", "remind"]
    text: str


# A config change that needs a reason, and the lines the edit adds to it, on or above one of which
# the reason goes; none for a removed entry, whose reason goes in any comment the edit adds.
@dataclass(frozen=True)
class Change:
    text: str
    lines: tuple[int, ...]


def short(line: str) -> str:
    line = line.lstrip()
    return line if len(line) <= 90 else line[:87] + "..."


def and_more(items: list[str]) -> str:
    return f" (and {len(items) - 1} more)" if len(items) > 1 else ""


DURABILITY = (
    "Will it still be true, and still make sense, in a year, to a reader who never saw today's"
    " change? Say what holds, not what changed: no versions it moved from, no past bugs, no"
    ' "now", "no longer", "since" or "used to".'
)

# The tools whose docs a stop for a skipped check or a loosened config sends the agent to first.
CHECKERS = "ruff, basedpyright, bandit, pytest, jscpd"


def reason_form(text: str) -> bool:
    # A Tried sentence starts the text or follows a full stop, a `#` or a line break.
    why, *tried = re.split(r"(?:^|[.#\n])\s*tried\s", text, flags=re.IGNORECASE)
    return (
        bool(tried)
        and re.search("[a-z]", why, re.IGNORECASE) is not None
        and all(re.search(r"\bbut\s+\S", sentence, re.IGNORECASE) for sentence in tried)
    )


def reason_steps(doing: str, it: str) -> str:
    return (
        f"First stop and check whether {doing} is really the only way. Read the current"
        f" documentation: the rule's page in the tool's docs ({CHECKERS}) and the docs of any"
        " library involved; a newer version often adds a setting, an idiom or a typed API that"
        " makes the skip unnecessary. Then look for a cleaner approach: fix the code so the check"
        " passes, narrow the construct, restructure, or use the idiom the rule's docs give as its"
        f" fix. If one works, use it and drop {it}.\n"
        f"Keep {it} only if no approach leaves the project easier to maintain. Its reason then says"
        " why this is the most maintainable option and why each alternative was discarded, in this"
        " form: <why this is right here>. Tried <alternative>, but <why it was discarded>. Write"
        ' one "Tried ..., but ..." sentence per alternative, the rule\'s documented fix among them.'
        " The hook checks only this form; review judges whether the reason holds.\n"
    )
