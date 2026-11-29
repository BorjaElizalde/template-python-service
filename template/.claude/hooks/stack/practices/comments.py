# From the python-service template: change the template, not this copy.
# REMIND: every new prose comment, with one more line when it reads like history.
import re
from collections.abc import Iterator

from practice import DURABILITY, Edit, Finding, and_more, short
from source import PythonFile, line_comment, plain_comment

# Words that tell what changed rather than what holds. Version-bound only where the word alone has
# ordinary uses ("since the lock is held", "a dropped connection").
HISTORY = re.compile(
    r"\b(no longer|anymore|used to)\b"
    r"|\b(since|as of)\s+v?\d+\.\d+"
    r"|\bv?\d+\.\d+(\.\d+)*\s+(dropped|removed|added|deprecated|renamed|changed)\b"
    r"|\b(dropped|removed|added|deprecated|renamed)\s+in\s+v?\d+\.\d+",
    re.IGNORECASE,
)


def in_python(edit: Edit, new: PythonFile, old: PythonFile | None) -> Iterator[Finding]:
    before: set[str] = set(old.comments.values()) if old else set()
    added = [new.comments[at] for at in sorted(edit.added & new.comments.keys())]
    yield from remind([comment for comment in added if comment not in before])


def in_text(edit: Edit) -> Iterator[Finding]:
    before = {line_comment(line) for line in edit.old}
    added = [line_comment(edit.new[at]) for at in sorted(edit.added)]
    yield from remind([comment for comment in added if comment and comment not in before])


def remind(comments: list[str]) -> Iterator[Finding]:
    prose = [comment for comment in comments if plain_comment(comment)]
    if not prose:
        return
    history = next((found.group() for comment in prose if (found := HISTORY.search(comment))), None)
    yield Finding(
        "remind",
        "Practices hook, comment rule (in .claude/rules/). This edit adds a comment:"
        f" `{short(prose[0])}`{and_more(prose)}. Keep it only if that rule allows it. {DURABILITY}"
        + (
            f"\nIt reads like history (`{history}`): say what holds and why, not what changed."
            if history
            else ""
        ),
    )
