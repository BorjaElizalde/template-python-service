# From the python-service template: change the template, not this copy.
import ast
import io
import re
import tokenize
from collections.abc import Iterable
from dataclasses import dataclass

from practice import Edit

# A comment that tells a tool something, rather than a reader.
DIRECTIVE = re.compile(
    r"#\s*(fmt|noqa|type|pyright|nosec|pragma|ruff|jscpd|gitleaks:allow)\b|#!", re.IGNORECASE
)
QUOTED = re.compile(r"\"(\\.|[^\"\\])*\"|'(\\.|[^'\\])*'")


@dataclass(frozen=True)
class PythonFile:
    tree: ast.Module
    # The comment on each line that has one, from its `#`, by the line's index.
    comments: dict[int, str]


def parse_python(lines: list[str]) -> PythonFile | None:
    text = "\n".join(lines)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    tokens = tokenize.generate_tokens(io.StringIO(text).readline)
    comments = {
        token.start[0] - 1: token.string.rstrip()
        for token in tokens
        if token.type == tokenize.COMMENT
    }
    return PythonFile(tree, comments)


def line_comment(line: str) -> str | None:
    # The comment of a TOML, YAML, INI or Makefile line. A `#` glued to the text before it is no
    # comment in YAML or in a shell recipe line (`url: https://x.test/#frag`).
    if line.lstrip().startswith("#"):
        return line.strip()
    if '"""' in line or "'''" in line:
        return None
    match = re.search(r"\s(#.*)$", QUOTED.sub('""', line))
    return match.group(1).strip() if match else None


def text_comments(lines: list[str]) -> dict[int, str]:
    return {at: comment for at, line in enumerate(lines) if (comment := line_comment(line))}


def comments_above(lines: list[str], at: int, comments: dict[int, str]) -> str:
    # Where the reason for a skipped check or a loosened config goes when it does not fit on its
    # line: the comment lines directly above, without their `#`, one per line.
    above: list[str] = []
    for line_at in range(at - 1, -1, -1):
        comment = comments.get(line_at)
        if (
            comment is None
            or not lines[line_at].lstrip().startswith("#")
            or DIRECTIVE.match(comment)
        ):
            break
        above.append(re.sub(r"^#\s?", "", comment))
    return "\n".join(reversed(above))


def plain_comment(comment: str) -> bool:
    return re.match(r"#\s*[a-z0-9]", comment, re.IGNORECASE) is not None and not DIRECTIVE.match(
        comment
    )


def added_code(edit: Edit, nodes: Iterable[ast.expr | ast.excepthandler]) -> list[str]:
    # The first line of each node whose line the edit adds, in file order, but for an old line that
    # the edit only gave a comment or took one from.
    before = {without_comment(line) for line in edit.removed}
    lines = [
        edit.new[node.lineno - 1]
        for node in sorted(nodes, key=lambda node: node.lineno)
        if node.lineno - 1 in edit.added
    ]
    return [line for line in lines if without_comment(line) not in before]


def without_comment(line: str) -> str:
    return re.sub(r"\s*#.*$", "", line).strip()
