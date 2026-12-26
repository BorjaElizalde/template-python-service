# From the python-service template: change the template, not this copy.
import re
from collections.abc import Iterator

from practice import SAY_IT_IN_CODE, Edit, Finding, and_more, short
from skipped_checks import skipped_check_lines
from source import PythonFile, line_comment, plain_comment, text_comments

# Version-bound only where the word alone has ordinary uses ("since the lock is held").
HISTORY = re.compile(
    (
        r"\b(no longer|anymore|used to)\b"
        r"|\b(since|as of)\s+v?\d+\.\d+"
        r"|\bv?\d+\.\d+(\.\d+)*\s+(dropped|removed|added|deprecated|renamed|changed)\b"
        r"|\b(dropped|removed|added|deprecated|renamed)\s+in\s+v?\d+\.\d+"
    ),
    re.IGNORECASE,
)
DURABILITY = (
    "Will it still be true, and still make sense, in a year, to a reader who never saw today's"
    " change? Say what holds, not what changed: no versions it moved from, no past bugs, no"
    ' "now", "no longer", "since" or "used to".'
)


def in_python(edit: Edit, new: PythonFile, old: PythonFile | None) -> Iterator[Finding]:
    before = set((old.comments if old else text_comments(edit.old)).values())
    judged = sorted((edit.added_at & new.comments.keys()) - skipped_check_lines(edit.new, new))
    added = [new.comments[at] for at in judged if new.comments[at] not in before]
    if not added:
        return
    bullets = "\n".join(f"- `{short(comment)}`" for comment in added)
    text = (
        "Stopped by the practices hook, comment rule (Docstrings and comments in .claude/rules/)."
        " This edit adds or changes a comment in Python code that is not the reason for a skipped"
        f" check:\n{bullets}\n{SAY_IT_IN_CODE} The reason for a skipped check stays, in the form"
        " that the skipped-checks rule gives: on the lines directly above its directive, or after"
        " it where the tool reads one there."
    )
    yield Finding("stop", text)


def in_text(edit: Edit) -> Iterator[Finding]:
    before = {line_comment(line) for line in edit.old}
    added = [line_comment(edit.new[at]) for at in sorted(edit.added_at)]
    prose = [
        comment for comment in added if comment and comment not in before and plain_comment(comment)
    ]
    if not prose:
        return
    history = next((found.group() for comment in prose if (found := HISTORY.search(comment))), None)
    note = (
        f"\nIt reads like history (`{history}`): say what holds and why, not what changed."
        if history
        else ""
    )
    text = (
        "Practices hook, comment rule (in .claude/rules/). This edit adds a comment:"
        f" `{short(prose[0])}`{and_more(prose)}. Keep it only if that rule allows it. {DURABILITY}"
    )
    yield Finding("remind", text + note)
